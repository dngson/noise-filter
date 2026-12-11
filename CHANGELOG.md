# Nhật ký thay đổi

Phiên bản theo dạng `MAJOR.MINOR.PATCH` ([Semantic Versioning](https://semver.org/lang/vi/)):

- **MAJOR**: thay đổi làm cách dùng cũ không còn đúng (ví dụ file cài đặt cũ không đọc được nữa).
- **MINOR**: thêm tính năng mới, dùng như cũ vẫn được.
- **PATCH**: chỉ sửa lỗi.

Khi còn `0.x.y`, ứng dụng vẫn đang thử nghiệm (beta).
Số phiên bản nằm ở một chỗ duy nhất: `noise_filter/__init__.py` (`__version__`). Mỗi bản phát hành có tag git `vMAJOR.MINOR.PATCH`.

## [0.4.0] - 2026-12-11

### Mới
- Khử tiếng vọng khi dùng loa ngoài ([#1](https://github.com/dngson/noise-filter/issues/1)): công tắc "Khử tiếng vọng", mặc định bật. Giảm mạnh tiếng loa lọt vào mic; thỉnh thoảng vẫn có thể lọt một mẩu nhỏ 1–2 giây.
- Cảnh báo khi Windows đang phát âm thanh vào cáp ảo (loa mặc định là **CABLE Input**), khiến bạn không nghe thấy gì: hiện thông báo Windows và khung màu cam trong cửa sổ cài đặt, kèm link mở cài đặt âm thanh.

## [0.3.0] - 2026-12-07

### Mới
- Cửa sổ cài đặt được thiết kế lại, gom các mục giống nhau vào từng khung: Trạng thái (kèm nút Thử lại) ở trên cùng; Micro gồm chọn mic và hai thanh "Tiếng vào" / "Sau khi lọc"; Lọc tiếng ồn gồm công tắc và Mức lọc; Nghe thử kèm cảnh báo loa ngay bên dưới; Dùng trong cuộc gọi gồm hướng dẫn chọn CABLE Output hoặc link tải VB-Cable.
- Mức lọc hiện theo phần trăm (0–100%, tương ứng 10–100 dB như trước). Cài đặt cũ vẫn giữ nguyên.

## [0.2.2] - 2026-12-07

### Mới
- Logo mới cho app: icon của file exe, lối tắt, cửa sổ cài đặt và khay hệ thống.
- Icon ở khay giữ một chấm màu nhỏ ở góc để báo trạng thái (xanh = đang lọc, cam/đỏ = lỗi, xám = tắt).

## [0.2.1] - 2026-12-07

Chỉ sửa lỗi, xem `docs/review-2026-12-07-round2.md`.

### Sửa
- "Nghe thử" không còn tự chuyển sang loa ngoài khi Windows đổi thiết bị phát (ví dụ rút tai nghe). Nghe thử tự tắt và hiện lời nhắc, tránh tiếng vọng/rú vào cuộc gọi và tránh người xung quanh nghe được cuộc gọi.
- Bấm lối tắt "Noise Filter" khi ứng dụng đang chạy ẩn ở khay thì cửa sổ cài đặt hiện lên (trước đây không có gì xảy ra).
- Nếu bộ lọc bị treo, tiếng mic đi thẳng sang cuộc gọi và chấm chuyển màu cam, thay vì cuộc gọi im lặng trong khi chấm vẫn xanh. Hàng đợi âm thanh có giới hạn, không phình bộ nhớ.
- Lỗi được ghi vào `%APPDATA%\noise-filter\log.txt` (tối đa khoảng 1 MB).
- Kéo thanh "Mức lọc" chỉ lưu file cài đặt khi thả chuột.

### Bảo mật
- `df.dll` được build lại để không còn chứa đường dẫn thư mục người dùng của máy build.
- Thư viện được ghim phiên bản kèm mã băm SHA-256 trong `requirements.lock`; `build.ps1` kiểm tra trước khi build.

## [0.2.0] - 2026-12-07

### Thêm
- Lần chạy đầu tự tạo lối tắt "Noise Filter" ở Start Menu và Desktop; chuyển thư mục app thì lối tắt và mục "Khởi động cùng Windows" tự trỏ lại.
- Hiện số phiên bản trên tiêu đề cửa sổ cài đặt, chữ khi rê chuột lên khay, dòng đầu của bench, và trong Properties > Details của file exe.

### Sửa (bảo mật, xem `docs/security-review-2026-12-07.md`)
- Một tác vụ khay lỗi không còn làm treo cả menu khay.
- File cài đặt có chuỗi lỗi mã hoá hoặc JSON lồng quá sâu không còn làm app crash; app quay về cài đặt mặc định.
- Bench giới hạn thời lượng trong 1–3600 giây.
- Gọi PowerShell bằng đường dẫn tuyệt đối khi tạo lối tắt.

## [0.1.0] - 2026-12-07

Bản beta đầu tiên (tag `v0.1.0-beta`): lọc ồn thời gian thực bằng DeepFilterNet3, gửi ra VB-Cable, biểu tượng khay, cửa sổ cài đặt, bench đo hiệu năng.
