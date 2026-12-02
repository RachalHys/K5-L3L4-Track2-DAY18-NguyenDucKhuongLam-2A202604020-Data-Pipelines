# Kết quả thực hành — Lab 18

[Báo cáo cá nhân](../../report/individual/2A202604020_NguyenDucKhuongLam.md) trình bày cách làm và nhận xét. Thư mục này lưu output chạy thật và các lệnh đối chiếu. Lệnh chạy từ root repo bằng môi trường uv.

## Kết quả hoàn thiện

| Phạm vi | Log | Kết quả |
|---|---|---|
| Core M1–M5 | [Kiểm tra core](pytest-core.txt) | 10 đạt |
| Edge và FROZEN | [Kiểm tra edge](pytest-edge.txt) | 18 đạt |
| Tính nhất quán tài liệu | [Kiểm tra sau rà soát](pytest-content-ta.txt) | 5 đạt |
| File khóa | [FROZEN](frozen-final.txt) | 17/17 khớp bản phát hành |
| Chạy chương trình | [Smoke](smoke-final.txt) | Thành công, cả năm phần có kết quả |

[Kết quả đối chiếu cuối](final-observations.json) được tạo từ phiên bản code hoàn thiện. File lưu đầu ra M1–M5, thông tin môi trường, SHA-256 code/dữ liệu và kiểm tra thêm về crash liên tiếp, tombstone, schema có nhiều lỗi.

[Rà soát trước khi nộp](review-final.txt) đối chiếu chữ ký hàm, file khóa, liên kết, kết quả từng phần và vệ sinh bài nộp.

[Đối chiếu theo rubric](ta-review.txt) kiểm tra riêng trạng thái cuối và phép tính COD trực tiếp từ dữ liệu sự kiện, độc lập với consumer/sink của bài làm.

## Bằng chứng theo milestone

| Phần | Kiểm tra | Quan sát |
|---|---|---|
| M1 | [Hai test đạt](pytest-m1-review.txt) | [Seed mặc định và tùy chỉnh](m1-review.json) |
| M2 | [Ba test đạt](pytest-m2.txt) | [Transaction, rollback và routing](m2-outbox.json) |
| M3 | [Hai test chính](pytest-m3.txt), [năm test biên](pytest-m3-edge.txt) | [Bốn lượt đối chứng](m3-crash-replay.json), [14 vị trí crash](m3-boundary-checks.json) |
| M4 | [Một test đạt](pytest-m4.txt) | [Lag, heartbeat và reclaim](m4-slot-hygiene.json) |
| M5 | [Hai test đạt](pytest-m5.txt) | [Schema trên phiên bản hoàn thiện](final-observations.json) |

M3 gồm merge không crash, merge có replay, append không crash và append có replay. Merge giữ 5 dòng, 2.650.000 đồng và cùng SHA-256; append tăng từ 12 lên 16 dòng, thêm 3.050.000 đồng do replay bốn thông điệp đầu.

Các JSON theo milestone phản ánh code tại lúc thu thập; hash toàn file có thể khác sau khi hoàn thiện các phần tiếp theo và dọn thông báo smoke. Phiên bản cuối được đối chiếu trong `final-observations.json`. Các mốc thực hiện nằm trong lịch sử Git.

## Môi trường và tự kiểm

Các lệnh setup đã dùng:

```bash
uv venv --python /usr/bin/python3 .venv
uv pip install --python .venv/bin/python -r lab/config/requirements.txt
```

Các lệnh tạo log nộp bài:

```bash
set -o pipefail
uv run --no-project python lab/tools/check_frozen.py 2>&1 | tee lab/results/frozen-final.txt
uv run --no-project python lab/tools/test_lab.py lab/tests/autograder -q 2>&1 | tee lab/results/pytest-core.txt
uv run --no-project python lab/tools/test_lab.py lab/tests/test_edge_cases.py lab/tests/test_frozen.py -q 2>&1 | tee lab/results/pytest-edge.txt
uv run --no-project python lab/tools/test_lab.py lab/tests/test_content_scope.py -q 2>&1 | tee lab/results/pytest-content.txt
uv run --no-project python lab/src/template.py 2>&1 | tee lab/results/smoke-final.txt
```

Đọc summary và exit code của từng lệnh. Để kiểm tra riêng một milestone, thêm `-k m1` đến `-k m5` vào lệnh autograder. Khi lưu lượt bổ sung, dùng tên mới để giữ output cũ; không sửa tay log hoặc JSON. Phần Docker/dbt là tham khảo, không có log pytest riêng.

## Log ban đầu và kiểm tra bổ sung

<details>
<summary>Các lượt trước khi hoàn thiện toàn bài</summary>

- [Core starter](pytest-core-baseline.txt): 10 test thất bại do các TODO chưa triển khai.
- [Edge starter](pytest-edge-baseline.txt): 15 đạt, 3 thất bại ở các TODO M3.
- [Test M1 ban đầu](pytest-m1.txt) và [quan sát ban đầu](m1-delete-visibility.json).
- [Output kiểm tra mở rộng M1](m1-review-checks.txt), [FROZEN](frozen-m1-review.txt), [smoke](smoke-m1-review.txt) và [18 kiểm tra tính toàn vẹn](pytest-m1-integrity.txt).
- [Đối chiếu M1–M4](pytest-m1-m4.txt): tám test đạt, hai test M5 chưa được chọn.
- [Kiểm tra nội dung ban đầu](pytest-content.txt): năm test đạt trước lượt rà soát bổ sung.
- [Các trường hợp schema bổ sung](m5-schema-evolution.json): lượt kiểm tra M5 trước khi dọn thông báo smoke; gồm giá trị mặc định 0, false, null và trường tùy chọn.

Các log này giữ nguyên trạng thái của từng lượt, không thay cho kết quả kiểm tra cuối.

</details>

## Tái lập kiểm tra bổ sung M1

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
