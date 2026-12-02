# Bằng chứng chạy bài — Lab 18

Kết quả thực thi được lưu tại đây và dẫn từ [báo cáo cá nhân](../../report/individual/2A202604020_NguyenDucKhuongLam.md). Lệnh chạy từ root repo, dùng môi trường uv đã cài theo `lab/config/requirements.txt`. JSON và log được giữ nguyên; khi chạy thêm lượt đối chiếu, dùng tên mới để giữ bằng chứng cũ.

## Danh mục bằng chứng

| File | Phạm vi và kết quả |
|---|---|
| [pytest-core-baseline.txt](pytest-core-baseline.txt) | Starter trước khi triển khai: 10 test chức năng thất bại |
| [pytest-edge-baseline.txt](pytest-edge-baseline.txt) | Starter: 15 đạt, 3 thất bại; lỗi thuộc các TODO M3 |
| [pytest-m1.txt](pytest-m1.txt) | Lượt kiểm tra M1 ban đầu: 2 đạt, 8 bỏ chọn |
| [m1-delete-visibility.json](m1-delete-visibility.json) | Quan sát ban đầu với seed mặc định và seed tùy chỉnh |
| [pytest-m1-review.txt](pytest-m1-review.txt) | Kiểm tra M1 sau rà soát: 2 đạt, 8 bỏ chọn |
| [m1-review.json](m1-review.json) | Kết quả, đầu vào tùy chỉnh, môi trường, thời điểm UTC và SHA-256 code/seed |
| [m1-review-checks.txt](m1-review-checks.txt) | Output ba nhóm kiểm tra mở rộng M1 |
| [frozen-m1-review.txt](frozen-m1-review.txt) | Kiểm tra tính toàn vẹn 17 file FROZEN |
| [smoke-m1-review.txt](smoke-m1-review.txt) | Starter chạy thành công; M2–M5 còn TODO |
| [pytest-m1-integrity.txt](pytest-m1-integrity.txt) | 18 kiểm tra FROZEN và tính nhất quán tài liệu của gói lab đều đạt |

Các file baseline phản ánh phiên bản starter, không phải kết quả của code M1 hiện tại. Hash trong `m1-review.json` nhận diện toàn bộ `template.py` và seed tại lượt rà soát; khi tiếp tục M2–M5, hash code có thể thay đổi dù hành vi M1 được giữ nguyên.

## M2 — Transactional Outbox

M2: [pytest-m2.txt](pytest-m2.txt) ghi 3 test đạt; [m2-outbox.json](m2-outbox.json) lưu commit/rollback, lỗi trùng event ID và routing của payload JSON/dictionary. Tái lập kiểm tra chuẩn bằng `uv run --no-project python lab/tools/test_lab.py lab/tests/autograder -k m2 -v`.

## M3 — Crash và replay

[pytest-m3.txt](pytest-m3.txt) ghi hai test đạt; [pytest-m3-edge.txt](pytest-m3-edge.txt) ghi năm test biên đạt. [Bốn lượt đối chứng](m3-crash-replay.json) lưu count, tổng COD và SHA-256 đầy đủ. [Kiểm tra bổ sung](m3-boundary-checks.json) lưu 14 vị trí crash, offset trước/sau replay và đầu vào tùy chỉnh.

```bash
uv run --no-project python lab/tools/test_lab.py lab/tests/autograder -k m3 -v
uv run --no-project python lab/tools/test_lab.py lab/tests/test_edge_cases.py -q
uv run --no-project python - <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path('lab/src').resolve()))
from template import run_crash_and_replay_proof
print(json.dumps(run_crash_and_replay_proof(), indent=2))
PY
```

## M4 — Replication Slot Hygiene

M4: [pytest-m4.txt](pytest-m4.txt) ghi một test đạt. [Kết quả slot hygiene](m4-slot-hygiene.json) đối chiếu lag, heartbeat, reclaim, các mức ghi 0/1/12/25 và ngưỡng bằng đúng lag. Tái lập bằng `uv run --no-project python lab/tools/test_lab.py lab/tests/autograder -k m4 -v`.

[Lượt đối chiếu M1–M4](pytest-m1-m4.txt) đạt tám test, bỏ chọn hai test M5 chưa triển khai.

## Môi trường

Các lệnh setup đã dùng:

```bash
uv venv --python /usr/bin/python3 .venv
uv pip install --python .venv/bin/python -r lab/config/requirements.txt
```

## Kiểm tra chuẩn M1

```bash
set -o pipefail
uv run --no-project python lab/tools/check_frozen.py 2>&1 | tee lab/results/frozen-m1-review.txt
uv run --no-project python lab/tools/test_lab.py lab/tests/autograder -k m1 -v 2>&1 | tee lab/results/pytest-m1-review.txt
uv run --no-project python lab/src/template.py 2>&1 | tee lab/results/smoke-m1-review.txt
```

`8 deselected` là tám test M2–M5 không được chọn trong lượt M1. Smoke chạy sạch cũng chưa chứng minh các TODO còn lại đã đúng. Đọc summary và exit code của từng lệnh.

## Kiểm tra mở rộng M1

<details>
<summary>Cách tái lập lượt kiểm tra bổ sung</summary>

Lượt bổ sung kiểm tra đủ thứ tự trạng thái, payload delete/tombstone, đầu vào tùy chỉnh và tính độc lập giữa các lần gọi. Seed tùy chỉnh có một vận đơn khác vẫn ở `DELIVERY_FAILED` để phát hiện trường hợp tính nhầm cờ trạng thái của vận đơn đang theo dõi. Dữ liệu tạm được tạo ngoài raw-data và tự xóa sau khi dùng.

Đoạn lệnh dưới tạo JSON bằng kết quả thực thi, sau khi các assertion đạt. JSON dùng chế độ tạo mới; đổi tên JSON và log nếu cần chạy thêm lượt. Chạy phần này trước kiểm tra tính nhất quán tài liệu để có đủ file bằng chứng được liên kết.

```bash
set -o pipefail
uv run --no-project python - <<'PY' 2>&1 | tee lab/results/m1-review-checks.txt
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path('lab/src').resolve()))
from template import run_delete_visibility_drill

seed_path = Path('lab/raw-data/logix_shipments_seed.json')
seed_rows = json.loads(seed_path.read_text(encoding='utf-8'))
default = run_delete_visibility_drill()
assert default['batch_shipment_ids'] == sorted(
    row['shipment_id'] for row in seed_rows if row['shipment_id'] != 'LX-DEL-001'
)
assert default['batch_saw_delete'] is False
assert default['batch_saw_intermediate_failed'] is False
assert default['cdc_hop_statuses'] == [
    'CREATED', 'IN_TRANSIT', 'DELIVERY_FAILED', 'COD_COLLECTED'
]
assert len(default['cdc_delete_events']) == 1
deleted = default['cdc_delete_events'][0]
assert deleted['key'] == 'LX-DEL-001'
assert deleted['value']['op'] == 'd' and deleted['value']['after'] is None
assert deleted['value']['before'] == next(
    row for row in seed_rows if row['shipment_id'] == 'LX-DEL-001'
)
assert default['tombstone_events'] == [{'key': 'LX-DEL-001', 'value': None}]

custom_rows = [
    {**seed_rows[0], 'shipment_id': 'CUSTOM-HOP', 'status': 'QUEUED'},
    {**seed_rows[1], 'shipment_id': 'CUSTOM-DEL'},
    {**seed_rows[2], 'shipment_id': 'UNRELATED-FAILED', 'status': 'DELIVERY_FAILED'},
]
with TemporaryDirectory(prefix='lab18-m1-') as directory:
    custom_path = Path(directory) / 'seed.json'
    custom_path.write_text(json.dumps(custom_rows), encoding='utf-8')
    custom = run_delete_visibility_drill(custom_path, 'CUSTOM-DEL', 'CUSTOM-HOP')
assert custom['batch_shipment_ids'] == ['CUSTOM-HOP', 'UNRELATED-FAILED']
assert custom['batch_saw_delete'] is False
assert custom['batch_saw_intermediate_failed'] is False
assert custom['cdc_hop_statuses'] == [
    'QUEUED', 'IN_TRANSIT', 'DELIVERY_FAILED', 'COD_COLLECTED'
]
assert len(custom['cdc_delete_events']) == 1
assert custom['cdc_delete_events'][0]['key'] == 'CUSTOM-DEL'
assert custom['cdc_delete_events'][0]['value']['op'] == 'd'
assert custom['cdc_delete_events'][0]['value']['after'] is None
assert custom['cdc_delete_events'][0]['value']['before'] == custom_rows[1]
assert custom['tombstone_events'] == [{'key': 'CUSTOM-DEL', 'value': None}]
assert run_delete_visibility_drill() == default

checks = ['default_seed', 'custom_seed_and_ids', 'repeat_isolation']
evidence = {
    'created_at_utc': datetime.now(timezone.utc).isoformat(),
    'environment': {
        'python': platform.python_version(), 'platform': platform.platform(),
        'pytest': version('pytest'),
    },
    'template_sha256': hashlib.sha256(Path('lab/src/template.py').read_bytes()).hexdigest(),
    'seed_sha256': hashlib.sha256(seed_path.read_bytes()).hexdigest(),
    'checks_passed': checks,
    'default_seed': default, 'custom_seed_input': custom_rows, 'custom_seed': custom,
}
with Path('lab/results/m1-review.json').open('x', encoding='utf-8') as output:
    json.dump(evidence, output, ensure_ascii=False, indent=2)
    output.write('\n')
for check in checks:
    print(f'PASS: {check}')
print('Observed results: lab/results/m1-review.json')
print('Template SHA-256:', evidence['template_sha256'])
print('Seed SHA-256:', evidence['seed_sha256'])
PY
```

</details>

Sau khi có đủ bằng chứng được liên kết, kiểm tra tính toàn vẹn và nội dung tài liệu:

```bash
set -o pipefail
uv run --no-project python lab/tools/test_lab.py lab/tests/test_frozen.py lab/tests/test_content_scope.py -q 2>&1 | tee lab/results/pytest-m1-integrity.txt
```

## Kiểm tra cuối bài

Theo [quy định nộp bài](../../docs/SUBMISSION.md), sau khi hoàn thành các milestone cần tạo `pytest-core.txt` và `pytest-edge.txt` bằng lệnh kiểm tra toàn bộ. Hai file này chưa được tạo ở mốc M1. Báo cáo M3 cần dẫn đủ merge không crash, merge có replay, append không crash và append có replay, đồng thời nêu phần tăng thêm do replay.

Phần Docker/dbt là tham khảo, không yêu cầu log pytest riêng. Giữ secret, cache và môi trường ảo ngoài bài nộp.
