# Thư viện VOL

Chọn **Reading / Listening → VOL → tập → Test**. Hai bộ đề dùng chung cách lưu bài, đồng hồ, cờ, nộp bài và chấm điểm. Điểm VOL dùng khóa của bộ VOL và chỉ mang tính tham khảo. Câu chọn nhiều đáp án được tính theo nhóm như Cambridge.

| Tập | Reading | Listening |
|---|---:|---:|
| 1 | 10 | 10 |
| 2 | 9 | 9 |
| 3 | 0 | 0 |
| 4 | 10 | 9 |
| 5 | 10 | 10 |
| 6 | 9 | 6 |
| 7 | 16 | 11 |
| 8 | 12 | 8 |
| 9 | 9 | 9 |
| **Tổng** | **85** | **72** |

## Những phần còn thiếu

- VOL 3 chưa có đề Reading và thiếu audio Listening trong tài liệu hiện có.
- VOL 2 thiếu Reading Test 8. Listening Test 5 chưa đối chiếu đủ khóa.
- VOL 4 Listening Test 2 có lỗi audio Part 2. VOL 6 Reading Test 3 thiếu câu 30.
- Xem lý do trên thẻ đề hoặc trong `library/vol/catalog.json`. Đề chưa đủ dữ liệu bị khóa.
- 250/288 Part có transcript dài hơn 500 ký tự. Các Part thiếu hoặc chưa khớp không dùng transcript của bài khác. Chưa có bộ lời giải tiếng Việt cho VOL.

## Bố cục và dữ liệu

Phiên bản 2 có 255 bài đọc dạng chữ và 288 Part Listening. Trong 1.230 nhóm câu có 445 nhóm điền trong đoạn, 15 bảng điền và 151 bảng chọn. 36 nhóm vẫn cần bản đồ hoặc sơ đồ minh họa. Dùng **Source** để mở trang gốc khi cần kiểm tra chữ nhận dạng từ bản quét.

[Xem bài đọc VOL 1 Test 2 ở 1280 × 720](screenshots/vol-reading-inline.png). Bạn có thể chọn chữ, đánh dấu, ghi chú và nhập trực tiếp trong đoạn. [Xem bảng của VOL 2 Reading Test 3](screenshots/vol-reading-table.png). Bảng rộng cuộn riêng trong khung câu hỏi.

[Xem màn hình Listening VOL 7 Test 1](screenshots/vol-listening.png). Khi luyện cả đề, chọn Part để đổi cả trang câu hỏi và bản ghi. Khi thi sát thật, chuyển trang chỉ đổi câu hỏi đang xem.

## Lưu ý khi đối chiếu

- VOL 1 Reading Test 7 thiếu câu 27 và VOL 6 Reading Test 2 thiếu câu 24–26 trên bản đề. Bốn câu này được biên soạn bổ sung theo bài đọc, có ghi chú ngay trên đề và tính vào điểm luyện tập.
- VOL 6 Reading Test 2 có khóa Passage 2 của một bài khác. Khóa câu 14–23 được dựng lại theo bài đọc. VOL 4 Reading Test 1 câu 33 và Test 2 câu 20 đã sửa nhầm lẫn giữa F và FALSE. VOL 8 Reading Test 4 câu 40 chấp nhận thêm chữ cái J. VOL 8 Reading Test 3 được đánh số lại theo thứ tự do bản in lặp số 20.
- Lượt làm dạng ảnh cũ chỉ chuyển sang giao diện chữ khi bản đề, bản trình bày và khóa tương thích. Bài làm và điểm cũ vẫn được lưu nguyên. Ghi chú gắn với tọa độ trang cũ có thể không hiện đúng vị trí trên văn bản mới.

## Kiểm tra dữ liệu

Đề dạng chữ, khóa và transcript ở `library/vol/`. Ảnh gốc ở `library/assets/`. Audio nằm trong `library/audio/`. Không cần OCR hay truy cập mạng khi làm bài.

Chạy `python scripts/audit_vol.py` bằng Python 3.11 trở lên để kiểm tra số câu, khóa, thứ tự ô điền, trang gốc và SHA-256 của đề và audio. Chạy `python -m pytest tests/test_vol.py` để kiểm tra API, đọc audio theo khoảng byte, tương thích lịch sử, sao lưu và chấm toàn bộ khóa. Các phép kiểm tra này không xác nhận từng đáp án đúng về nội dung. Vì vậy dữ liệu mang trạng thái `imported`.
