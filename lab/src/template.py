"""LAB 18 — Day 18: Data Pipelines (LogiX-VN Zero-Key Edition).

Five Core Milestones:
- Milestone 1 (Core): run_delete_visibility_drill
- Milestone 2 (Core): write_order_and_outbox_atomic, route_outbox_event
- Milestone 3 (Core — Primary Grading Proof): consume_batch_with_sink, run_crash_and_replay_proof
- Milestone 4 (Core): run_slot_hygiene_drill
- Milestone 5 (Core): check_schema_evolution_backward

Run smoke test anytime:
    python lab/src/template.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from pipeline_engine import (
    CodSinkTable,
    KafkaMessage,
    LocalKafkaBroker,
    LocalSchemaRegistry,
    SimulatedCrashError,
    SourceDatabase,
)

RAW_DATA_DIR = Path(__file__).resolve().parent.parent / "raw-data"


# =============================================================================
# MILESTONE 1 (Core · 15m): Delete Visibility — Batch vs. Log-Based CDC
# =============================================================================
def run_delete_visibility_drill(
    seed_path: Optional[Path] = None,
    delete_shipment_id: str = "LX-DEL-001",
    hop_shipment_id: str = "LX-HOP-001",
) -> Dict[str, Any]:
    """Demonstrate that nightly batch misses hard-delete & intermediate states,
    while log-based CDC emits intermediate updates, delete event (op='d'), and tombstone (value=None).

    Expected return keys:
        - batch_shipment_ids: List[str]
        - batch_saw_delete: bool  (should be False)
        - batch_saw_intermediate_failed: bool  (should be False)
        - cdc_delete_events: List[Dict[str, Any]]  (events with op == 'd' for delete_shipment_id)
        - tombstone_events: List[Dict[str, Any]]  (events with key == delete_shipment_id and value is None)
        - cdc_hop_statuses: List[str]  (ordered statuses captured in WAL for hop_shipment_id)
    """
    if seed_path is None:
        seed_path = RAW_DATA_DIR / "logix_shipments_seed.json"
    shipments = json.loads(seed_path.read_text(encoding="utf-8"))

    db = SourceDatabase()
    # Start before the inserts so CDC also captures each shipment's initial state.
    db.create_replication_slot("logix_m1_slot", start_lsn=0)
    for shipment in shipments:
        db.insert_shipment(shipment)

    for status, updated_at_ms in (
        ("IN_TRANSIT", 1764661000000),
        ("DELIVERY_FAILED", 1764662000000),
        ("COD_COLLECTED", 1764663000000),
    ):
        db.update_shipment_status(hop_shipment_id, status, updated_at_ms)
    db.hard_delete_shipment(delete_shipment_id, 1764664000000)

    batch_rows = db.extract_nightly_batch(since_ts_ms=0)
    batch_shipment_ids = [row["shipment_id"] for row in batch_rows]
    cdc_events = db.read_cdc_events(
        "logix_m1_slot", include_tombstones=True, advance_slot=True
    )
    cdc_delete_events = []
    tombstone_events = []
    cdc_hop_statuses = []
    for event in cdc_events:
        value = event["value"]
        # Tombstones have no payload; handle them before reading op or after.
        if value is None:
            if event["key"] == delete_shipment_id:
                tombstone_events.append(event)
            continue
        if event["key"] == delete_shipment_id and value["op"] == "d":
            cdc_delete_events.append(event)
        if event["key"] == hop_shipment_id and value["after"] is not None:
            cdc_hop_statuses.append(value["after"]["status"])

    return {
        "batch_shipment_ids": batch_shipment_ids,
        "batch_saw_delete": delete_shipment_id in batch_shipment_ids,
        "batch_saw_intermediate_failed": any(
            row["shipment_id"] == hop_shipment_id and row["status"] == "DELIVERY_FAILED"
            for row in batch_rows
        ),
        "cdc_delete_events": cdc_delete_events,
        "tombstone_events": tombstone_events,
        "cdc_hop_statuses": cdc_hop_statuses,
    }


# =============================================================================
# MILESTONE 2 (Core · 20m): Transactional Outbox & Keyed Routing
# =============================================================================
def write_order_and_outbox_atomic(
    db: SourceDatabase,
    order: Dict[str, Any],
    event_id: str,
    event_type: str = "ShipmentCreated",
    fail_after_order: bool = False,
) -> bool:
    """Insert order into `cod_shipments` and outbox record into `outbox_events`
    inside ONE atomic SQLite transaction (`with db.transaction():`).

    If `fail_after_order=True`, raise RuntimeError AFTER inserting the order and BEFORE
    inserting the outbox record so the transaction rolls back BOTH writes.
    Return True on commit.
    """
    with db.transaction():
        db.insert_shipment(order)
        if fail_after_order:
            raise RuntimeError("Simulated mid-tx failure")
        db.insert_outbox_event({
            "id": event_id,
            "aggregatetype": "Shipment",
            "aggregateid": order["shipment_id"],
            "type": event_type,
            "payload": order,
        })
    return True


def route_outbox_event(
    broker: LocalKafkaBroker,
    outbox_record: Dict[str, Any],
    topic_prefix: str = "logix",
) -> KafkaMessage:
    """Simulate Debezium Outbox Event Router SMT.

    Routing rules:
        - Destination topic: f"{topic_prefix}.outbox.event.{outbox_record['aggregatetype']}"
        - Kafka message key: outbox_record["aggregateid"] (guarantees per-shipment partition ordering)
        - Kafka message value: parsed JSON dict from outbox_record["payload"]
        - Headers: {"event_id": outbox_record["id"], "event_type": outbox_record["type"]}
    """
    payload = outbox_record["payload"]
    if isinstance(payload, str):
        payload = json.loads(payload)
    return broker.produce(
        topic=f"{topic_prefix}.outbox.event.{outbox_record['aggregatetype']}",
        key=str(outbox_record["aggregateid"]),
        value=payload,
        headers={"event_id": outbox_record["id"], "event_type": outbox_record["type"]},
    )


# =============================================================================
# MILESTONE 3 (Core · 30m — Primary Grading Proof): Crash-and-Replay Proof
# =============================================================================
def consume_batch_with_sink(
    broker: LocalKafkaBroker,
    topic: str,
    group_id: str,
    sink: CodSinkTable,
    crash_after_n: Optional[int] = None,
) -> int:
    """Consume uncommitted messages from `broker` (in LSN order via `poll_ordered_by_lsn`)
    and apply them to `sink` using at-least-once semantics (write sink BEFORE committing offset).

    Requirements:
        1. Safely skip tombstone records (`msg.value is None`).
        2. For sink.mode == 'merge':
           - op in ('c', 'u', 'r'): call sink.upsert_shipment(...) using `after` fields + `lsn`
           - op == 'd': call sink.delete_shipment(shipment_id, lsn)
        3. For sink.mode == 'append':
           - op in ('c', 'u', 'r'): call sink.append_shipment(...) using `after` fields + `lsn`
           - op == 'd': ignore (append-only sink cannot delete existing rows)
        4. If `crash_after_n` is set and processed_count == crash_after_n:
           raise SimulatedCrashError(...) BEFORE committing offsets!
        5. After the batch completes without crashing, commit the next offset (`msg.offset + 1`)
           for every touched partition.
        6. Return number of processed messages.
    """
    messages = broker.poll_ordered_by_lsn(topic, group_id)
    processed = 0
    max_offset_by_partition = {}
    for msg in messages:
        max_offset_by_partition[msg.partition] = max(
            max_offset_by_partition.get(msg.partition, -1), msg.offset
        )
        if msg.value is not None:
            op = msg.value["op"]
            lsn = int(msg.value["lsn"])
            if op in ("c", "u", "r"):
                row = msg.value["after"]
                write = sink.upsert_shipment if sink.mode == "merge" else sink.append_shipment
                write(
                    row["shipment_id"], row["depot_id"], row["cod_amount_vnd"], row["status"], lsn
                )
            elif op == "d" and sink.mode == "merge":
                before = msg.value.get("before") or {}
                sink.delete_shipment(before.get("shipment_id", msg.key), lsn)
        processed += 1
        if crash_after_n is not None and processed == crash_after_n:
            raise SimulatedCrashError(f"Consumer crashed after {processed} messages")

    # Commit only after the whole batch succeeds, including tombstone offsets.
    for partition, highest_offset in max_offset_by_partition.items():
        broker.commit_offset(topic, group_id, partition, highest_offset + 1)
    return processed


def run_crash_and_replay_proof(
    events_path: Optional[Path] = None,
    crash_after_n: int = 4,
) -> Dict[str, Any]:
    """Run the primary LAB 18 grading proof on `raw-data/logix_cod_events.jsonl`:
    1. Golden Run (Merge Sink, no crash) -> golden_count, golden_total_cod_vnd, golden_sha256
    2. Crash-and-Replay on Merge Sink (crash after `crash_after_n` msgs before offset commit,
       catch SimulatedCrashError, then replay from prior uncommitted offsets) -> merge_* metrics
    3. Append WITHOUT crash -> append_baseline_* control metrics
    4. Crash-and-Replay on Append Sink -> append_* metrics and replay_extra_rows

    Expected return keys:
        - golden_count: int
        - golden_total_cod_vnd: int
        - golden_sha256: str
        - merge_count: int
        - merge_total_cod_vnd: int
        - merge_sha256: str
        - merge_matches_golden: bool
        - append_count: int
        - append_total_cod_vnd: int
        - append_sha256: str
        - append_corrupted: bool
        - append_baseline_count: int (same append workload, no crash)
        - append_baseline_total_cod_vnd: int
        - append_baseline_sha256: str
        - replay_extra_rows: int (append_count - append_baseline_count)
    """
    if events_path is None:
        events_path = RAW_DATA_DIR / "logix_cod_events.jsonl"
    events = [
        json.loads(line)
        for line in events_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    topic = "logix.public.cod_shipments"

    def run(mode: str, crash_after: Optional[int]) -> CodSinkTable:
        broker = LocalKafkaBroker()
        broker.create_topic(topic, num_partitions=6)
        for event in events:
            broker.produce(topic, key=event["key"], value=event["value"])
        sink = CodSinkTable(mode=mode)
        try:
            consume_batch_with_sink(broker, topic, "logix-proof", sink, crash_after)
        except SimulatedCrashError:
            consume_batch_with_sink(broker, topic, "logix-proof", sink)
        return sink

    result = {}
    for prefix, mode, crash_after in (
        ("golden", "merge", None),
        ("merge", "merge", crash_after_n),
        ("append_baseline", "append", None),
        ("append", "append", crash_after_n),
    ):
        sink = run(mode, crash_after)
        result[f"{prefix}_count"] = sink.row_count()
        result[f"{prefix}_total_cod_vnd"] = sink.total_cod_vnd()
        result[f"{prefix}_sha256"] = sink.sha256_checksum()
    metrics = ("count", "total_cod_vnd", "sha256")
    result["merge_matches_golden"] = all(
        result[f"merge_{metric}"] == result[f"golden_{metric}"] for metric in metrics
    )
    result["append_corrupted"] = any(
        result[f"append_{metric}"] != result[f"golden_{metric}"] for metric in metrics
    )
    result["replay_extra_rows"] = result["append_count"] - result["append_baseline_count"]
    return result


# =============================================================================
# MILESTONE 4 (Core · 15m): Replication Slot Hygiene Drill
# =============================================================================
def run_slot_hygiene_drill(
    wal_alert_threshold_bytes: int = 32768,
    noise_writes: int = 12,
) -> Dict[str, Any]:
    """Simulate stopped connector -> WAL retention alert -> recovery via heartbeat & drop slot.

    Steps:
        1. Create SourceDatabase and replication slot "logix_cod_slot" at LSN 0.
        2. Pause connector (`pause_connector`), then generate non-CDC WAL load (`write_noise_events`).
        3. Measure `lag_while_paused_bytes` and check `alert_triggered = lag_while_paused_bytes > wal_alert_threshold_bytes`.
        4. Recovery A (Heartbeat): `resume_connector` -> `emit_heartbeat` -> measure `lag_after_heartbeat_bytes`.
        5. Recovery B (Long-term stop): `drop_replication_slot` -> `reclaim_wal` -> measure `retained_wal_after_drop_bytes`.
    """
    db = SourceDatabase()
    db.create_replication_slot("logix_cod_slot", start_lsn=0)
    db.pause_connector("logix_cod_slot")
    db.write_noise_events(count=noise_writes, bytes_each=4096)
    lag_while_paused = db.get_slot_lag_bytes("logix_cod_slot")

    db.resume_connector("logix_cod_slot")
    db.emit_heartbeat("logix_cod_slot")
    lag_after_heartbeat = db.get_slot_lag_bytes("logix_cod_slot")

    db.drop_replication_slot("logix_cod_slot")
    db.reclaim_wal()
    return {
        "lag_while_paused_bytes": lag_while_paused,
        "alert_triggered": lag_while_paused > wal_alert_threshold_bytes,
        "lag_after_heartbeat_bytes": lag_after_heartbeat,
        "retained_wal_after_drop_bytes": db.total_retained_wal_bytes(),
    }


# =============================================================================
# MILESTONE 5 (Core · 15m): Schema Evolution Compatibility Check (BACKWARD)
# =============================================================================
def check_schema_evolution_backward(
    registry: LocalSchemaRegistry,
    subject: str,
    candidate_schema: Dict[str, Any],
) -> Dict[str, Any]:
    """Validate `candidate_schema` against the latest registered schema under BACKWARD compatibility.

    BACKWARD rules (new consumer reading old producer data):
        - If no previous schema exists for `subject`: compatible=True, register and return.
        - Adding a new field WITH a `"default"` key (or `required=False` with default): ALLOWED.
        - Adding a new field WITHOUT `"default"` when `required=True`: BREAKING (reject).
        - Changing an existing field's `"type"`: BREAKING (reject).
        - If compatible, register via `registry.register_raw(subject, candidate_schema)`.

    Expected return keys:
        - compatible: bool
        - registered_version: Optional[int]
        - breaking_fields: List[str]
        - reasons: List[str]
    """
    previous_schema = registry.get_latest_schema(subject)
    breaking_fields = []
    reasons = []
    if previous_schema is not None:
        previous_fields = {field["name"]: field for field in previous_schema["fields"]}
        for field in candidate_schema["fields"]:
            name = field["name"]
            if name not in previous_fields:
                if field.get("required", False) and "default" not in field:
                    breaking_fields.append(name)
                    reasons.append(f"New required field '{name}' has no default")
            elif field.get("type") != previous_fields[name].get("type"):
                breaking_fields.append(name)
                reasons.append(
                    f"Field '{name}' changed type from {previous_fields[name].get('type')} "
                    f"to {field.get('type')}"
                )

    compatible = not breaking_fields
    return {
        "compatible": compatible,
        "registered_version": registry.register_raw(subject, candidate_schema) if compatible else None,
        "breaking_fields": breaking_fields,
        "reasons": reasons,
    }


def main() -> None:
    """Run all five milestones on the supplied local data."""
    print("=== LAB 18 Data Pipelines — Smoke Run ===")
    m1 = run_delete_visibility_drill()
    print(f"[M1 Delete Visibility]  batch_saw_delete={m1['batch_saw_delete']} | tombstones={len(m1['tombstone_events'])}")

    db = SourceDatabase()
    m2_ok = write_order_and_outbox_atomic(
        db,
        {"shipment_id": "LX-SMOKE-1", "depot_id": "HN-CG", "cod_amount_vnd": 100000, "status": "CREATED"},
        event_id="evt-smoke-1",
    )
    print(f"[M2 Outbox Atomic]      committed={m2_ok}")

    m3 = run_crash_and_replay_proof()
    print(
        f"[M3 Crash & Replay]     merge_matches_golden={m3['merge_matches_golden']} "
        f"| append_corrupted={m3['append_corrupted']}"
    )

    m4 = run_slot_hygiene_drill()
    print(
        f"[M4 Slot Hygiene]       alert_triggered={m4['alert_triggered']} "
        f"| lag_after_hb={m4['lag_after_heartbeat_bytes']}"
    )

    schema_file = RAW_DATA_DIR / "schema_versions.json"
    if schema_file.exists():
        schemas = json.loads(schema_file.read_text(encoding="utf-8"))
        reg = LocalSchemaRegistry(compatibility="BACKWARD")
        r1 = check_schema_evolution_backward(reg, schemas["subject"], schemas["v1_baseline"])
        print(f"[M5 Schema BACKWARD]    v1_compatible={r1['compatible']}")
    print("Smoke run completed.")


if __name__ == "__main__":
    main()
