# Nhật ký thay đổi

Phiên bản theo dạng `MAJOR.MINOR.PATCH` ([Semantic Versioning](https://semver.org/lang/vi/)):

- **MAJOR**: thay đổi làm cách dùng cũ không còn đúng (ví dụ file cài đặt cũ không đọc được nữa).
- **MINOR**: thêm tính năng mới, dùng như cũ vẫn được.
- **PATCH**: chỉ sửa lỗi.

Khi còn `0.x.y`, ứng dụng vẫn đang thử nghiệm (beta).
Số phiên bản nằm ở một chỗ duy nhất: `noise_filter/__init__.py` (`__version__`). Mỗi bản phát hành có tag git `vMAJOR.MINOR.PATCH`.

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
