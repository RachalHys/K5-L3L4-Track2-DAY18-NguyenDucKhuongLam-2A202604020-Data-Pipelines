# Báo cáo cá nhân · Lab 18

## 1. Thông tin

| Thông tin | Nội dung |
|---|---|
| Họ và tên | Nguyễn Đức Khương Lam |
| MSSV | 2A202604020 |
| Khóa / bài lab | K5 · L3/L4 · Track2 · Day18 |
| Repo bài nộp | [Data Pipelines](https://github.com/RachalHys/K5-L3L4-Track2-DAY18-NguyenDucKhuongLam-2A202604020-Data-Pipelines) |
| Môi trường thực hành | Linux WSL2, Python 3.12.3, pytest 8.4.2; quản lý môi trường bằng uv 0.11.33 |

## 2. Tóm tắt cách làm

Bài lab sử dụng dữ liệu vận đơn LogiX-VN để tìm hiểu cách giữ dữ liệu nhất quán trong pipeline. M1 so sánh trạng thái hiện tại với lịch sử thay đổi; M2 ghi đơn và sự kiện bằng transactional outbox. M3 kiểm tra dữ liệu khi consumer dừng giữa chừng rồi đọc lại sự kiện.

Các phần M1–M3 đã được triển khai và kiểm tra theo hướng dẫn. M4–M5 chưa hoàn thành. Toàn bộ chương trình chạy cục bộ bằng engine SQLite của lab; WAL, slot và broker là mô phỏng.

## 3. Kết quả và bằng chứng

### CP0 — Chuẩn bị môi trường

Môi trường Python được tách riêng và cài đúng các gói yêu cầu bằng uv. Chương trình ban đầu chạy được; các kiểm tra chức năng chưa đạt do các phần bài làm còn để trống. Log ban đầu được giữ để đối chiếu với kết quả sau khi làm bài.

### M1 — Delete Visibility

Từ 10 vận đơn ban đầu, chương trình cập nhật LX-HOP-001 qua ba trạng thái rồi xóa cứng LX-DEL-001. Replication slot được tạo trước khi nạp dữ liệu để CDC ghi nhận cả trạng thái ban đầu.

| Nội dung | Batch | CDC |
|---|---|---|
| Sau khi xóa vận đơn | Còn 9 vận đơn; không có LX-DEL-001 | Có một delete event và một tombstone của vận đơn này |
| Trạng thái của LX-HOP-001 | Chỉ còn COD_COLLECTED | Đủ CREATED → IN_TRANSIT → DELIVERY_FAILED → COD_COLLECTED |
| Nội dung xóa | Dòng đã mất khỏi kết quả đọc | Sự kiện xóa giữ thông tin trước đó; tombstone có nội dung rỗng |

Batch chỉ đọc trạng thái còn lại của bảng nên bỏ lỡ dòng đã xóa và các trạng thái trung gian. CDC giữ lịch sử thay đổi nên thể hiện được cả hai. Hai test M1 đều đạt. Kiểm tra thêm với seed và mã vận đơn khác cũng cho kết quả đúng, kể cả khi một vận đơn không liên quan đang ở trạng thái giao thất bại.

### M2 — Transactional Outbox

Đơn và outbox event được ghi trong cùng một transaction. Khi một lần ghi lỗi, transaction được rollback để tránh có đơn nhưng thiếu sự kiện.

| Trường hợp | Kết quả |
|---|---|
| Ghi thành công | Có một đơn và một outbox event tương ứng |
| Lỗi sau khi ghi đơn | Cả hai bảng đều rỗng |
| Lỗi trùng event ID ở outbox | Đơn mới không được giữ lại; dữ liệu đã có vẫn nguyên vẹn |
| Routing | Đúng topic, key, payload và hai header của sự kiện |

Ba test M2 đều đạt. Các sự kiện cùng mã vận đơn được đưa vào cùng partition để giữ thứ tự. Payload chuỗi JSON và dictionary đều được xử lý đúng; prefix topic tùy chỉnh cũng được kiểm tra.

### M3 — Crash-and-Replay Proof

Bốn lượt đối chứng dùng cùng dữ liệu nhưng có broker và sink riêng. Lượt crash dừng sau bốn thông điệp, khi dữ liệu đã ghi vào sink nhưng offset chưa được xác nhận. Sau đó consumer đọc lại từ vị trí cũ.

| Lượt đối chứng | Số dòng | Tổng COD (đồng) |
|---|---:|---:|
| Merge không crash | 5 | 2.650.000 |
| Merge có replay | 5 | 2.650.000 |
| Append không crash | 12 | 7.850.000 |
| Append có replay | 16 | 10.900.000 |

Merge sau replay khớp với lượt đối chứng cả về số dòng, tổng COD và mã băm của dữ liệu. Append đã có 12 dòng ngay khi không crash vì giữ cả các lần cập nhật và bản tin retry, đồng thời không xóa dòng cũ. Replay làm tăng thêm **4 dòng và 3.050.000 đồng**; đây là phần tăng riêng do đọc lại bốn thông điệp đầu.

Hai test M3 và năm test biên đều đạt. Kiểm tra thêm tại 14 vị trí crash vẫn cho merge khớp mốc. Khi crash, offset chưa tiến; sau replay, lần đọc tiếp theo không còn thông điệp. Kết quả chi tiết của các lượt được lưu kèm báo cáo để đối chiếu.

### M4 — Replication Slot Hygiene

Chưa triển khai.

### M5 — Schema Evolution BACKWARD

Chưa triển khai.

### Bằng chứng

| Phần | Kiểm tra | Kết quả chi tiết |
|---|---|---|
| M1 | [Hai test đạt](../../lab/results/pytest-m1-review.txt) | [Batch và CDC](../../lab/results/m1-review.json) |
| M2 | [Ba test đạt](../../lab/results/pytest-m2.txt) | [Outbox và routing](../../lab/results/m2-outbox.json) |
| M3 | [Hai test đạt](../../lab/results/pytest-m3.txt), [năm test biên đạt](../../lab/results/pytest-m3-edge.txt) | [Bốn lượt đối chứng](../../lab/results/m3-crash-replay.json), [kiểm tra bổ sung](../../lab/results/m3-boundary-checks.json) |

Lệnh chạy, log ban đầu và thông tin đối chiếu phiên bản được tập hợp trong [danh mục bằng chứng](../../lab/results/README.md). Phần tham khảo Docker/dbt chưa thực hiện.

## 4. Quyết định kỹ thuật

Ghi đơn và outbox cùng transaction giúp xử lý lỗi ngay trong lần ghi, giữ hai bảng nhất quán. Ở phía consumer, dữ liệu được ghi trước và offset chỉ được xác nhận sau khi hoàn tất batch. Nếu crash xảy ra, việc đọc lại là có thể dự kiến được.

Merge được chọn để giữ trạng thái hiện tại theo mã vận đơn. Engine kiểm tra thứ tự sự kiện và giữ dấu xóa, giúp sự kiện cũ không ghi đè dữ liệu mới hoặc làm sống lại dòng đã xóa. Append được giữ làm đối chứng để thấy rõ ảnh hưởng của việc lưu mọi lần thay đổi và replay.

## 5. Khó khăn và cách xử lý

Lúc chuẩn bị, máy chưa nhận lệnh Python theo cách viết trong hướng dẫn. Sau khi dùng bản Python có sẵn để tạo môi trường riêng bằng uv, các lệnh của lab chạy được bình thường.

Hai điểm cần chú ý khi xử lý CDC là tombstone có nội dung rỗng và sự kiện có thể được đọc lại. Tombstone được kiểm tra trước khi truy cập nội dung; đối chứng append không crash giúp tách phần sai khác vốn có của append khỏi phần tăng thêm do replay.

## 6. Tự đánh giá và sử dụng AI

| Checkpoint | Trạng thái |
|---|---|
| CP0 — Setup | Đã chuẩn bị môi trường và lưu log ban đầu |
| CP1 — M1 | Hoàn thành hai test và kiểm tra đầu vào tùy chỉnh |
| CP2 — M2 | Hoàn thành ba test; đối chiếu thêm lỗi outbox và routing |
| CP3 — M3 | Hoàn thành hai test chính, năm test biên và bốn lượt đối chứng |
| CP4 — M4 | Chưa triển khai |
| CP5 — M5 | Chưa triển khai |

M1–M3 đã có kết quả và bằng chứng theo tiêu chí của đề. Bài chưa tự kiểm toàn bộ ở mốc này vì M4–M5 chưa hoàn thành.

Tôi sử dụng Codex (OpenAI) hỗ trợ xây dựng và rà soát bài làm, phân tích kết quả và biên tập báo cáo.

## 7. Tài liệu tham khảo

- [Hướng dẫn thực hành](../../docs/student_guide.md) và [bài tập](../../docs/exercises.md): trình tự thực hiện và đầu ra cần đối chiếu.
- [Checkpoint](../../docs/CHECKPOINTS.md), [rubric](../../docs/RUBRIC.md) và [hướng dẫn nộp bài](../../docs/SUBMISSION.md): tiêu chí hoàn thành và bằng chứng.
- [Phạm vi mô phỏng](../../docs/references/README.md), [engine được cấp](../../lab/src/pipeline_engine.py) và [mã nguồn bài làm](../../lab/src/template.py): cơ sở giải thích hành vi và kết quả.

Bài làm sử dụng tài liệu và dữ liệu được cấp trong repo.
