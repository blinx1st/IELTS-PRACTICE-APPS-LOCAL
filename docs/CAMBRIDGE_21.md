# Cambridge 21 — 18/11/2026

Đã nhập 4 đề Academic Reading (12 passages, 160 câu) và 4 đề Listening (16 Parts, 160 câu) từ tài liệu người dùng cung cấp. Thư viện có tổng 36 đề mỗi kỹ năng. Đáp án, chấm điểm, thi thử và luyện từng passage/Part dùng luồng hiện tại; dữ liệu học cũ không bị sửa.

PDF có lớp chữ OCR. Bản nhập giữ Source để đối chiếu; sửa ngân hàng từ bị mất chữ I, nhãn đoạn B cùng dòng và nhóm câu bị tách sang trang tiếp theo. Ba bảng được dựng tương tác, các nhóm điền văn bản có ô tại chỗ trống; map Melby Coal Mine có ô chọn trên ảnh nguồn. Không coi kiểm tra số câu hay điểm chuẩn 40/40 là xác minh mọi chi tiết OCR.

Bốn audio là bản toàn đề. App lưu bản local theo SHA-256 và dùng các khoảng start/end cho từng Part, không đổi file nguồn. Mốc Part lấy từ nhận dạng local tiny.en và đối chiếu chủ đề/audioscript PDF: Oyster Bay, makeup, film resources, rubber; Steynford, coal mine, food product, cruise; ferry, street food, fabrics, invasive species; shopping, business exhibition, future houses, music therapy. Giữ các khoảng đọc/kiểm tra giữa Parts; bỏ phần hướng dẫn chuyển đáp án giấy và khoảng kiểm tra cuối đã có trong recording, sau đó app cộng 120 giây kiểm tra. Đây không phải transcript đồng bộ từng từ.

Mỗi nhóm có ảnh Source, khóa riêng, transcript chỉ cung cấp sau chấm. **Chưa biên soạn lời giải tiếng Việt có dẫn chứng cho Cambridge 21**; app vẫn chấm và hiện đáp án, đồng thời báo chưa có lời giải phù hợp. Các bộ lời giải Cambridge 13–20 giữ nguyên.

Chuẩn bị lại dữ liệu trên máy có nguồn:

```powershell
.venv\Scripts\python.exe -X utf8 scripts/prepare_cam21.py
# Dùng cache local nếu có; nếu không dùng timeline đã đóng gói, có đối chiếu hash audio.
.venv\Scripts\python.exe -X utf8 scripts/review_cam21.py
.venv\Scripts\python.exe -X utf8 scripts/check_library.py
.venv\Scripts\python.exe -X utf8 scripts/rebuild_listening.py --check
```

Thư viện chạy app, overrides, registry, manifest và bằng chứng timeline được đóng gói trong repository; cache ASR không phải phụ thuộc khi học. Báo cáo kiểm tra riêng: `library/preparation/cam21-import-report.json`. Những nguồn PDF/audio gốc được giữ nguyên.

Kiểm thử: 69 backend, 44 frontend và build. Audit cấu trúc Reading/Listening đủ 36 đề mỗi kỹ năng; các bài chuẩn và nhóm chọn nhiều đảo thứ tự chấm đủ 40/40. Chưa kiểm tra trực quan trên Chrome/Edge trong đợt nhập này.

Để dùng bản mới: dừng app, mở lại `MO_UNG_DUNG.cmd`, chọn Cambridge 21 ở Reading hoặc Listening; Ctrl+F5 nếu tab còn giao diện cũ.
