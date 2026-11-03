# Chữa bài Reading offline

Sau khi nộp, chọn **Chấm và chữa bài**. Điểm và đáp án chỉ mở từ bước này. Tab **Chữa bài** ưu tiên câu sai/bỏ trống; chuyển sang **Tất cả** để ôn cả câu đúng. Bấm một trích dẫn để cuộn đến đoạn tương ứng bên trái. Trích dẫn dài được rút gọn ở panel; vùng trong bài đọc vẫn giữ đầy đủ. **Đề bài** giữ bảng, đoạn điền và các ô đã khóa theo bố cục gốc; nút **Xem câu trong bố cục đề** đưa tới đúng câu. Bấm **Tổng kết điểm** để xem thống kê.

Lời giải tiếng Việt được biên soạn từ bài đọc và khóa của ứng dụng, không phải lời giải chính thức do Cambridge phát hành. Dẫn chứng có viền/gạch chân xanh độc lập với năm màu highlight và Note đã lưu. Với Not Given, trích dẫn chỉ là ngữ cảnh; phần chữa chỉ rõ thông tin còn thiếu.

## Dữ liệu và lịch sử

`library/explanations/` chứa các bộ lời giải hoàn chỉnh cùng manifest kiểm tra tài nguyên. Mỗi bộ gắn fingerprint nội dung, câu hỏi và khóa, bỏ qua metadata thuần bố cục. API `/api/attempts/{id}/review` chỉ trả lời giải sau chấm và chỉ cho Reading.

SQLite có bảng `attempt_reviews` riêng. Lần chấm/mở chữa đầu tiên gắn bản lời giải phù hợp với snapshot của lượt làm; cập nhật thư viện về sau không tự thay bản này. Không sửa payload, điểm, đáp án, revision hoặc thời gian của lượt đã có. Nếu đề cũ không khớp bộ lời giải, app hiển thị “Chưa có lời giải phù hợp”.

ZIP phiên bản 3 chứa cả bản lời giải đã gắn. Bản mới vẫn nhập ZIP 1–2; bản app cũ chưa hỗ trợ nhập ZIP 3. Lời giải không được đặt trong `dist/` hay `frontend/public/`.

## Biên soạn và kiểm tra

Nguồn biên soạn nằm ở `library/preparation/reading-explanations/`. Mỗi câu cần lý do theo nội dung, dẫn chứng do người biên soạn chọn và phân tích phương án; câu Not Given phải nêu thông tin không có. Trắc nghiệm một đáp án yêu cầu phân tích riêng tất cả phương án nhiễu. Các câu ghép được đối chiếu với lập luận riêng của từng câu.

Chạy `python -X utf8 scripts/build_reading_explanations.py` để dựng lại. Tham số `--check` kiểm tra tính tái lập. Vị trí chữ dùng UTF-16 và được kiểm tra lại với trích dẫn chính xác. Hash tài nguyên bỏ khác biệt CRLF/LF để dùng được khi Git checkout trên Windows.

Chạy `python -X utf8 scripts/audit_reading_explanations.py --write` để xuất báo cáo đủ 1.280 câu; thêm `--require-complete` để yêu cầu toàn bộ đã có lời giải. Kiểm tra cấu trúc và vị trí không thay thế việc kiểm tra ý nghĩa. Chỉ những bộ đã biên soạn đủ 40 câu và được đối chiếu mới được mở; app không dựng lời giải từ tìm kiếm từ khóa lúc học.

Đã biên soạn đủ 32 đề Cambridge 13–20, tổng 1.280 câu. Báo cáo `library/preparation/reading-explanations-report.json` ghi 1.279 câu đã đối chiếu, một câu xung đột nguồn, không có câu thiếu hoặc sai cấu trúc. Tính tái lập được kiểm tra bằng `build_reading_explanations.py --check`; không cần mạng hay mô hình khi học.

Cambridge 20 Test 2 câu 30 có xung đột thật trong nguồn: trang đáp án 127 của bản gõ lại ghi NG, nhưng bài đọc mô tả fastball làm trận đấu ít hoạt động hơn, trái với nhận định “more exciting”. App hiện khung cảnh báo và phân tích đoạn này, giữ nguyên khóa NOT GIVEN cùng điểm lịch sử theo phạm vi cập nhật. Câu này được đánh dấu `sourceConflict`, không tuyên bố đã xác minh đáp án. Không dùng kết quả của câu xung đột để kết luận cách hiểu của người học sai.

## Phạm vi kiểm thử

Kiểm thử API bao gồm khóa trước chấm, không lộ dữ liệu qua API làm bài/static, bất biến lịch sử, fingerprint bố cục/nội dung, dữ liệu lỗi, giới hạn từ, nhóm không xét thứ tự, chọn trùng và ZIP mới/cũ. Kiểm thử frontend kiểm tra vị trí UTF-16, nhiều dẫn chứng, màu/Note chồng nhau và ngữ cảnh câu điền trực tiếp.

Kiểm tra trực tiếp trên Chrome hiện chưa thực hiện được: công cụ điều khiển trình duyệt lỗi khi mở/đọc tab, kể cả sau khi đặt lại phiên. Chưa có ảnh nghiệm thu 1280 × 720 hoặc xác nhận Edge cho thay đổi này. Không dùng ảnh giả để thay bằng chứng giao diện.
