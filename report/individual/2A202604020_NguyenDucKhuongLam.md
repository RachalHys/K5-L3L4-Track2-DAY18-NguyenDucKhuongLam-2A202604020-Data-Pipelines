# Báo cáo cá nhân · Lab 18

## 1. Thông tin

| Thông tin | Nội dung |
|---|---|
| Họ và tên | Nguyễn Đức Khương Lam |
| MSSV | 2A202604020 |
| Khóa / bài lab | K5 · L3/L4 · Track2 · Day18 |
| Repo bài nộp | [Data Pipelines](https://github.com/RachalHys/K5-L3L4-Track2-DAY18-NguyenDucKhuongLam-2A202604020-Data-Pipelines) |
| Môi trường | Linux WSL2, Python 3.12.3, pytest 8.4.2; quản lý môi trường bằng uv 0.11.33 |

## 2. Tóm tắt cách làm

Bài lab tìm hiểu cách giữ dữ liệu vận đơn LogiX-VN nhất quán khi có cập nhật, xóa hoặc đọc lại sự kiện. Bài làm lần lượt so sánh batch với CDC, áp dụng transactional outbox, thử crash/replay, xử lý WAL bị giữ lại và kiểm tra thay đổi schema.

Môi trường Python được tách riêng và cài đúng các gói của đề. Cả năm phần được thực hiện trên engine SQLite của lab; WAL, slot, broker và registry là mô phỏng cục bộ.

## 3. Kết quả và bằng chứng

### M1 — Delete Visibility

Sau khi nạp 10 vận đơn, chương trình cập nhật LX-HOP-001 qua ba trạng thái rồi xóa cứng LX-DEL-001. Batch còn 9 vận đơn và không thấy dòng đã xóa. Vận đơn được cập nhật chỉ còn trạng thái cuối COD_COLLECTED.

CDC ghi nhận một delete event, một tombstone và đủ chuỗi CREATED → IN_TRANSIT → DELIVERY_FAILED → COD_COLLECTED. Tombstone có nội dung rỗng nên được xử lý riêng. Kết quả cho thấy batch phản ánh trạng thái hiện tại, còn CDC giữ được lịch sử thay đổi. Slot được tạo trước khi nạp dữ liệu để ghi nhận cả trạng thái ban đầu.

### M2 — Transactional Outbox

Đơn và outbox event được ghi trong cùng transaction. Khi thành công, mỗi bảng có một bản ghi tương ứng; khi tiêm lỗi giữa hai lần ghi, cả hai bảng đều rỗng. Trường hợp trùng event ID cũng rollback đơn mới và giữ nguyên dữ liệu đã có.

Sự kiện được chuyển đúng topic, payload và headers. Dùng mã vận đơn làm key giúp các sự kiện của cùng vận đơn vào một partition và giữ thứ tự. Payload JSON, dictionary và prefix topic tùy chỉnh đều được kiểm tra.

### M3 — Crash-and-Replay Proof

Bốn lượt đối chứng dùng cùng dữ liệu nhưng có broker và sink riêng. Lượt crash dừng sau bốn thông điệp, khi dữ liệu đã được ghi nhưng offset chưa xác nhận, sau đó đọc lại từ vị trí cũ.

| Lượt đối chứng | Số dòng | Tổng COD (đồng) |
|---|---:|---:|
| Merge không crash | 5 | 2.650.000 |
| Merge có replay | 5 | 2.650.000 |
| Append không crash | 12 | 7.850.000 |
| Append có replay | 16 | 10.900.000 |

Merge sau replay khớp với lượt đối chứng cả về số dòng, tổng COD và mã băm dữ liệu. Append đã có 12 dòng khi không crash vì giữ cả các lần cập nhật và bản tin retry, đồng thời không xóa dòng cũ. Replay làm tăng thêm **4 dòng và 3.050.000 đồng**; đây là phần tăng riêng do đọc lại bốn thông điệp đầu.

Kiểm tra thêm tại 14 vị trí crash và hai lần crash liên tiếp vẫn cho merge khớp mốc. Offset chưa tiến khi crash; sau replay, lần đọc tiếp theo không còn thông điệp. Tombstone cũng được xử lý an toàn.

### M4 — Replication Slot Hygiene

Khi connector dừng và nguồn có thêm 12 lần ghi, lag tăng lên **50.918 byte**, vượt ngưỡng **32.768 byte** và phát cảnh báo. Sau khi connector hoạt động lại và phát heartbeat, lag về **0 byte**. Drop slot rồi reclaim đưa lượng WAL giữ lại về **0 byte**.

Các lượt với số lần ghi và ngưỡng khác cũng cho kết quả phù hợp. Heartbeat dùng khi tiếp tục connector; drop slot dùng khi chủ động dừng luồng CDC đó.

### M5 — Schema Evolution BACKWARD

Schema mới được so với phiên bản gần nhất đã đăng ký. Kết quả trên bốn schema của đề:

| Schema | Thay đổi | Kết quả |
|---|---|---|
| v1 | Bản đầu tiên | Chấp nhận, đăng ký version 1 |
| v2 | Thêm phí COD có giá trị mặc định | Chấp nhận, đăng ký version 2 |
| v3 | Thêm mã thông quan bắt buộc, không có mặc định | Từ chối và nêu trường gây lỗi |
| v4 | Đổi tiền COD từ số nguyên sang chuỗi | Từ chối và nêu kiểu dữ liệu thay đổi |

Sau hai lần từ chối, registry vẫn có hai phiên bản và giữ v2 làm bản mới nhất. Phần kiểm tra áp dụng đúng các quy tắc BACKWARD giản lược của lab.

### Bằng chứng

| Phần | Kiểm tra | Kết quả chi tiết |
|---|---|---|
| M1 | [Hai test đạt](../../lab/results/pytest-m1-review.txt) | [Batch và CDC](../../lab/results/m1-review.json) |
| M2 | [Ba test đạt](../../lab/results/pytest-m2.txt) | [Outbox và routing](../../lab/results/m2-outbox.json) |
| M3 | [Hai test đạt](../../lab/results/pytest-m3.txt) | [Bốn lượt đối chứng](../../lab/results/m3-crash-replay.json) |
| M4 | [Một test đạt](../../lab/results/pytest-m4.txt) | [Lag và phục hồi](../../lab/results/m4-slot-hygiene.json) |
| M5 | [Hai test đạt](../../lab/results/pytest-m5.txt) | [Schema và lý do từ chối trên bản hoàn thiện](../../lab/results/final-observations.json) |

Các kết quả được [đối chiếu lại trên phiên bản hoàn thiện](../../lab/results/final-observations.json). Lệnh chạy và log ban đầu nằm trong [danh mục bằng chứng](../../lab/results/README.md). Phần tham khảo Docker/dbt không thực hiện.

## 4. Quyết định kỹ thuật

Outbox được ghi cùng transaction để giữ dữ liệu nghiệp vụ và sự kiện nhất quán. Phía consumer ghi dữ liệu trước, chỉ xác nhận offset sau khi hoàn tất batch để có thể đọc lại khi crash.

Merge giữ trạng thái theo mã vận đơn; engine kiểm tra thứ tự sự kiện và giữ dấu xóa để dữ liệu cũ không ghi đè dữ liệu mới hoặc làm sống lại dòng đã xóa. Append được dùng làm đối chứng, trong đó lượt không crash giúp tách ảnh hưởng của kiểu lưu khỏi ảnh hưởng của replay.

## 5. Khó khăn và cách xử lý

Lúc chuẩn bị, máy chưa nhận lệnh Python theo cách viết trong hướng dẫn. Sau khi tạo môi trường riêng bằng uv, các lệnh của lab chạy được bình thường.

Phần cần chú ý nhất là phân biệt sự kiện xóa với tombstone và tách chênh lệch của append khỏi phần tăng do replay. Bài làm xử lý tombstone trước khi đọc nội dung và dùng đủ bốn lượt đối chứng để giải thích kết quả.

## 6. Tự đánh giá và sử dụng AI

Cả năm phần đã hoàn thành các kiểm tra theo đề. Lượt tự kiểm cuối đạt [10/10 test core](../../lab/results/pytest-core.txt), [18/18 test edge và FROZEN](../../lab/results/pytest-edge.txt); [17/17 file khóa nguyên vẹn](../../lab/results/frozen-final.txt). M3 có đủ bốn lượt đối chứng và xác nhận dữ liệu merge đúng sau replay.

Kết quả phản ánh engine mô phỏng trong lab, chưa phải vận hành một hệ thống PostgreSQL/Kafka/Debezium thật.

Tôi sử dụng Codex (OpenAI) hỗ trợ xây dựng và rà soát bài làm, phân tích kết quả và biên tập báo cáo.

## 7. Tài liệu tham khảo

- [Hướng dẫn thực hành](../../docs/student_guide.md) và [bài tập](../../docs/exercises.md): trình tự thực hiện và đầu ra cần đối chiếu.
- [Checkpoint](../../docs/CHECKPOINTS.md), [rubric](../../docs/RUBRIC.md) và [hướng dẫn nộp bài](../../docs/SUBMISSION.md): tiêu chí hoàn thành và bằng chứng.
- [Phạm vi mô phỏng](../../docs/references/README.md), [engine được cấp](../../lab/src/pipeline_engine.py) và [mã nguồn bài làm](../../lab/src/template.py): cơ sở giải thích hành vi và kết quả.
