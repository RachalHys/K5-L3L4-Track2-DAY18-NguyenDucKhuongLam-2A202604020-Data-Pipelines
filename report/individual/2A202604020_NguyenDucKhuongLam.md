# Báo cáo cá nhân · Lab 18

## 1. Thông tin

| Thông tin | Nội dung |
|---|---|
| Họ và tên | Nguyễn Đức Khương Lam |
| MSSV | 2A202604020 |
| Khóa / bài lab | K5 · L3/L4 · Track2 · Day18 |
| Repo bài nộp | [Data-Pipelines](https://github.com/RachalHys/K5-L3L4-Track2-DAY18-NguyenDucKhuongLam-2A202604020-Data-Pipelines) |
| Phiên bản hiện tại | Hoàn thành CP0/M1–M2; các mốc code và bằng chứng lưu trong lịch sử Git |
| Môi trường thực hành | Linux WSL2, Python 3.12.3, pytest 8.4.2; uv 0.11.33 quản lý `.venv` |

## 2. Tóm tắt cách làm

M1 sử dụng dữ liệu vận đơn LogiX-VN để so sánh một lần đọc batch với lịch sử thay đổi CDC. Sau khi tạo replication slot, chương trình nạp 10 vận đơn, cập nhật một vận đơn qua ba trạng thái rồi xóa cứng một vận đơn khác. Kết quả được lấy từ `SourceDatabase`.

M1 đạt hai kiểm tra về batch/CDC; M2 đạt ba kiểm tra về transaction và routing. Kiểm tra bổ sung đối chiếu tham số tùy chỉnh, rollback khi outbox lỗi và nội dung message. M3–M5 chưa triển khai.

Engine dùng SQLite trong RAM để mô phỏng WAL và replication slot. Kết quả này giải thích hành vi trong lab, chưa phải bằng chứng đã vận hành PostgreSQL, Kafka hoặc Debezium thật.

## 3. Kết quả và bằng chứng

### CP0 — Chuẩn bị môi trường

Môi trường `.venv` được tạo bằng uv và cài `pytest==8.4.2` từ requirements của đề. Core chạy cục bộ, không cần API key hoặc Docker. Lệnh tái lập và danh mục output nằm trong [README kết quả](../../lab/results/README.md).

Lượt starter ghi nhận [10 test core thất bại](../../lab/results/pytest-core-baseline.txt) và [15 đạt, 3 thất bại ở edge/FROZEN](../../lab/results/pytest-edge-baseline.txt). Các log này được giữ làm mốc trước khi triển khai. Ở lượt rà soát M1, [checker xác nhận 17/17 file FROZEN nguyên vẹn](../../lab/results/frozen-m1-review.txt) và [smoke chạy thành công](../../lab/results/smoke-m1-review.txt).

### M1 — Delete Visibility

Hàm [run_delete_visibility_drill](../../lab/src/template.py) tạo slot `logix_m1_slot` tại LSN 0 trước khi insert seed. Vận đơn `LX-HOP-001` được cập nhật lần lượt qua `IN_TRANSIT`, `DELIVERY_FAILED` và `COD_COLLECTED`; sau đó `LX-DEL-001` bị xóa cứng. Batch đọc trạng thái hiện tại với `since_ts_ms=0`, còn CDC đọc sự kiện theo thứ tự LSN và gồm cả tombstone.

| Nội dung đối chiếu | Batch | CDC |
|---|---|---|
| Dữ liệu sau thao tác | Còn 9 vận đơn trong kết quả | Giữ lịch sử tạo, cập nhật và xóa |
| `LX-DEL-001` | Không còn trong danh sách | Có một sự kiện `op="d"`, `before` chứa dòng trước xóa, `after=null` |
| Tombstone của `LX-DEL-001` | Không có bản ghi sự kiện | Có một sự kiện cùng key với `value=null` |
| Trạng thái `LX-HOP-001` | Chỉ còn `COD_COLLECTED` | `CREATED → IN_TRANSIT → DELIVERY_FAILED → COD_COLLECTED` |
| Quan sát trạng thái trung gian | `batch_saw_intermediate_failed=false` | Có `DELIVERY_FAILED` trong lịch sử |

Kết quả cho thấy một lần batch sau các thao tác chỉ phản ánh trạng thái còn lại của bảng. Dòng bị xóa không còn để trả về và các lần cập nhật trước đã bị trạng thái cuối ghi đè. CDC giữ các thay đổi trong WAL mô phỏng, nên vẫn thấy trạng thái trung gian và delete event. Tombstone là sự kiện có payload null, được xử lý riêng trước khi đọc `op` hoặc `after`.

[Lượt kiểm tra chuẩn sau rà soát](../../lab/results/pytest-m1-review.txt) đạt **2 passed, 8 deselected**. Tám test còn lại thuộc M2–M5 không được chọn trong lượt này. [Kết quả mở rộng](../../lab/results/m1-review.json) và [output kiểm tra](../../lab/results/m1-review-checks.txt) đối chiếu thêm ba nhóm:

- Seed mặc định: kiểm tra đủ danh sách batch, thứ tự bốn trạng thái và nội dung delete/tombstone.
- Seed và ID tùy chỉnh: vận đơn theo dõi bắt đầu ở `QUEUED`; một vận đơn khác vẫn ở `DELIVERY_FAILED`, nhưng không làm sai cờ trạng thái trung gian của vận đơn theo dõi.
- Gọi lại sau lượt tùy chỉnh: kết quả mặc định giữ nguyên, không mang trạng thái của lượt trước.

JSON rà soát lưu cả đầu vào tùy chỉnh, thời điểm UTC, môi trường và SHA-256 của code/seed để đối chiếu phiên bản. [Lượt kiểm tra tài liệu và FROZEN](../../lab/results/pytest-m1-integrity.txt) đạt **18/18**, xác nhận các tài nguyên được cấp và tính nhất quán tài liệu của gói lab.

### M2 — Transactional Outbox

Hai lần ghi đơn và outbox nằm trong cùng `db.transaction()`. Nếu có lỗi sau khi ghi đơn hoặc khi insert outbox, toàn bộ transaction được rollback. Khi thành công, event được chuyển tới topic theo `aggregatetype`, dùng `aggregateid` làm key.

| Trường hợp | Kết quả quan sát |
|---|---|
| Ghi thành công | Một đơn và một outbox event, cùng shipment ID |
| Lỗi giữa hai lần ghi | Hai bảng đều rỗng; WAL không còn sự kiện của transaction lỗi |
| Trùng event ID khi ghi outbox | Đơn mới bị rollback; đơn và event đã có được giữ nguyên |
| Routing JSON hoặc dictionary | Cùng payload; topic nhận đúng prefix tùy chọn |
| Key và headers | Key `LX-1001`; headers có `event_id=evt-m2`, `event_type=ShipmentCreated` |

[Ba test M2 đều đạt](../../lab/results/pytest-m2.txt), gồm commit, rollback và giữ thứ tự sự kiện của cùng vận đơn trong một partition. [Output bổ sung](../../lab/results/m2-outbox.json) lưu các bảng sau transaction và message thực tế. Topic mặc định của mẫu là `logix.outbox.event.Shipment`; payload chuỗi JSON được giải mã trước khi produce.

### M3 — Crash-and-Replay Proof

Chưa triển khai. Bốn lượt đối chứng merge/append có và không crash, cùng count, tổng COD và SHA-256 sẽ được ghi sau khi chạy thực tế.

### M4 — Replication Slot Hygiene

Chưa triển khai và chưa có bằng chứng hoàn thành M4.

### M5 — Schema Evolution BACKWARD

Chưa triển khai và chưa có bằng chứng hoàn thành M5.

### Tham khảo Docker/dbt (tùy chọn, không cộng điểm)

Chưa thực hiện phần tham khảo tùy chọn.

## 4. Quyết định kỹ thuật

Slot được tạo trước khi nạp seed để CDC ghi nhận cả trạng thái ban đầu `CREATED`. Các sự kiện được duyệt theo thứ tự LSN do engine cung cấp; chỉ lấy trạng thái có `after` của đúng vận đơn được theo dõi. Cờ trạng thái trung gian của batch cũng lọc theo shipment ID để tránh nhầm với vận đơn khác đang giao thất bại.

Delete event và tombstone được thu thập riêng: delete mang thông tin dòng trước xóa, còn tombstone có `value=None`. Việc phân nhánh theo payload trước khi đọc trường bảo đảm xử lý được tombstone. Hai cờ của batch và các danh sách CDC đều được tính từ kết quả đọc thực tế.

M2 dùng transaction của engine thay vì ghi và tự xóa bù khi lỗi. Cách này giữ cả dữ liệu nghiệp vụ lẫn sự kiện nguyên tử. Key được chuyển thành chuỗi trước khi routing để cùng aggregate ID dùng cùng cách phân partition.

## 5. Khó khăn và cách xử lý

Khi setup, shell chưa có lệnh `python` ngoài môi trường ảo. Python 3.12.3 có sẵn qua `/usr/bin/python3`; uv dùng interpreter này để tạo `.venv`, sau đó các lệnh lab chạy bằng `uv run --no-project python`.

M1 chưa ghi nhận lỗi mới trong các lượt kiểm tra đã lưu. Hai tình huống cần chú ý là payload null và một vận đơn khác có trạng thái `DELIVERY_FAILED`; cả hai được kiểm tra trong bằng chứng M1.

## 6. Tự đánh giá và sử dụng AI

| Checkpoint | Trạng thái |
|---|---|
| CP0 — Setup | Đã tạo môi trường, chạy starter và lưu log ban đầu |
| CP1 — M1 | Đã triển khai, kiểm tra chuẩn và mở rộng; có báo cáo và bằng chứng |
| CP2 — M2 | Đạt 3/3 test; kiểm tra thêm payload, headers và lỗi ghi outbox |
| CP3–CP5 — M3–M5 | Chưa triển khai |
| Tự kiểm toàn bài và nộp | Chưa hoàn thành; M3–M5 còn TODO |

M1–M2 đã có bằng chứng cho các hành vi trong rubric. Tổng bài chưa đáp ứng điều kiện đạt vì M3–M5 chưa hoàn thành. Kiểm tra bổ sung chỉ bao phủ các trường hợp được nêu, trong phạm vi engine mô phỏng.

Tôi sử dụng Codex (OpenAI) hỗ trợ xây dựng và rà soát bài làm, phân tích kết quả và biên tập báo cáo.

## 7. Tài liệu tham khảo

- [Hướng dẫn thực hành](../../docs/student_guide.md) và [bài tập](../../docs/exercises.md): trình tự M1 và đầu ra cần đối chiếu.
- [Checkpoint](../../docs/CHECKPOINTS.md), [rubric](../../docs/RUBRIC.md) và [submission](../../docs/SUBMISSION.md): tiêu chí, bằng chứng và cấu trúc bài nộp.
- [Quy định lab](../../docs/RULES.md): phạm vi file, FROZEN, dữ liệu và tính trung thực của bằng chứng.
- [Phạm vi mô phỏng](../../docs/references/README.md) và [engine được cấp](../../lab/src/pipeline_engine.py): hành vi SQLite, WAL, slot và CDC trong lab.

Bài làm sử dụng tài liệu và dữ liệu được cấp trong repo; chưa dùng tài liệu kỹ thuật bên ngoài.
