# Sửa audio và giao diện Listening — 12/11/2026

## Nguyên nhân đã xác định

16 track của Cambridge 14, đủ bốn Tests/bốn Parts, có đuôi `.mp3` nhưng container thực là MP4/AAC. Endpoint cũ chọn MIME theo đuôi nên gửi `audio/mpeg` cho những track này. Endpoint mới đọc header để trả `audio/mp4`, vẫn hỗ trợ HTTP Range. Không đổi tên file, hash, manifest, URL trong snapshot hoặc lịch sử. Player thêm query `delivery=2` để trình duyệt yêu cầu lại tài nguyên với MIME đúng.

Các lỗi khác trong bộ phát được sửa: yêu cầu checkpoint chạy chồng đổi Part; sự kiện từ media cũ gửi vị trí sang Part mới; xóa nháp quá sớm khi claim; ghi đè trạng thái nộp bằng phản hồi checkpoint trễ; thiếu Play khi nộp trước khi nghe; thiếu thông báo lỗi tải lần đầu. Yêu cầu player có timeout và được thực hiện tuần tự. `sourcePart` tùy chọn giúp backend từ chối vị trí của track cũ; client cũ vẫn đọc được dữ liệu.

## Trải nghiệm mới

- Thanh audio có Part đang nghe, chế độ, Play/Pause, tiến trình và thời gian rõ ràng; tốc độ, âm lượng và A–B được nhóm riêng.
- Thi sát thật giữ 1×, không tua/Pause thủ công; đổi trang câu hỏi không đổi audio. Có chỉ báo khi trang đang xem khác Part đang phát.
- Luyện tập đổi Part sẽ dừng track cũ, mở đúng track mới. Thanh tua chỉ gửi vị trí khi thả chuột, dùng bàn phím hoặc rời ô, tránh gửi hàng loạt yêu cầu lúc kéo.
- Hết track trong luyện tập vẫn được điền và kiểm tra đáp án; chỉ Pause chủ động mới che nội dung. Có thể nghe lại từ đầu.
- Khi lỗi có Retry audio hoặc Reconnect; vị trí được giữ. Kết nối lại không tự coi bài đã gián đoạn là một lượt thi liên tục.
- Thêm tiêu đề Part và khoảng số câu phía trên câu hỏi. Bố cục một/hai cột và các ô điền trực tiếp được giữ.

## Kiểm tra đã thực hiện

Kiểm tra đủ 128 file: hash khớp manifest, 80 MPEG audio và 48 MP4/AAC. Trong số MP4/AAC có 16 track Cambridge 14 mang đuôi mp3. Giải mã toàn bộ 128 track bằng PyAV (khoảng 16,14 giờ audio) không gặp lỗi; thời lượng khớp manifest trong dung sai. Không đổi nội dung hoặc ghép lại track. Kiểm tra này không thay thế việc nghe đối chiếu ngữ nghĩa với transcript.

Kiểm thử HTTP trên toàn bộ 128 URL xác nhận `206`, Content-Type đúng, Content-Range đúng và byte trả về khớp file. Các kiểm thử player bao gồm timeline, thứ tự yêu cầu, nháp/Part/sequence, khóa sau nộp, checkpoint cũ, kết nối lại sau mất phản hồi chuyển Part, kết thúc luyện tập không khóa ô và phát lại bài đã nộp.

Kết quả: 67 backend, 44 frontend; production build đạt, npm audit không báo lỗ hổng. Reading và kiểm thử sao lưu/lịch sử cũ vẫn đạt.

Lệnh kiểm tra:

```powershell
.venv\Scripts\python.exe -X utf8 -m pytest -q
npm run test:ui
npm run build
.venv\Scripts\python.exe -X utf8 scripts/audit_listening.py
.venv\Scripts\python.exe -X utf8 scripts/audit_audio_delivery.py
# Tùy chọn cho máy chuẩn bị dữ liệu đã có PyAV:
.venv\Scripts\python.exe -X utf8 scripts/audit_audio_delivery.py --decode
```

PyAV không phải phụ thuộc để mở app. Báo cáo chẩn đoán mặc định nằm trong `tmp/listening-audio-audit.json` và không đi theo Git.

Chưa xác nhận trực quan/phát loa trên Chrome/Edge của máy hiện tại: công cụ trình duyệt báo browser access host và native pipe không khả dụng. Không có ảnh nghiệm thu mới; kiểm thử tự động không được coi là đã nghe thử trong trình duyệt.

## Dùng bản sửa

Đóng app bằng `DUNG_UNG_DUNG.cmd`, mở lại bằng `MO_UNG_DUNG.cmd`. Khi cập nhật từ GitHub trên máy khác, chạy `CAI_DAT_LAN_DAU.cmd` trước. Nếu tab cũ vẫn hiện bộ phát cũ, bấm Ctrl+F5. Mở Listening, chọn chế độ, kiểm tra âm thanh rồi Start. Nếu có lỗi, thử Retry audio; nếu mất kết nối điều khiển, dùng Reconnect rồi Resume.
