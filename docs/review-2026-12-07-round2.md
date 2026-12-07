# Rà soát lần 2: Noise Filter 0.2.0 (07/12/2026)

Rà lại toàn bộ mã sau bản 0.2.0, tìm cả lỗi chức năng lẫn lỗi bảo mật chưa được xét ở [lần 1](security-review-2026-12-07.md). Mỗi lỗi ghi ở đây đều đã được tái hiện. **Tất cả đã được vá trong bản 0.2.1** (xem cột Trạng thái).

## Lỗi chức năng

| # | Mức độ | Lỗi | Trạng thái (0.2.1) |
|---|--------|-----|-----------------|
| F1 | **Cao** | "Nghe thử" có thể tự chuyển sang loa ngoài, gây vọng/rú vào cuộc gọi | Đã vá: nghe thử gắn với thiết bị lúc bật; thiết bị đổi thì tự tắt và nhắc |
| F2 | **Trung bình** | Mở app lần 2 khi app đang chạy thì không có gì hiện ra | Đã vá: named event `Local\NoiseFilterShow` |
| F3 | Thấp | Exe dạng cửa sổ không ghi log, lỗi bị nuốt mất | Đã vá: `%APPDATA%\noise-filter\log.txt`, tối đa ~1 MB |
| F4 | Thấp | Kéo thanh "Mức lọc" ghi file cài đặt ở mỗi bước nhích | Đã vá: chỉ lưu khi thả chuột |

### F1: "Nghe thử" chuyển sang loa ngoài

Vị trí: `AudioEngine._open_monitor` trong `noise_filter/engine/engine.py`.

Việc kiểm tra "thiết bị ra có phải loa không" (`looks_like_speaker`) chỉ chạy trong `App._apply`, tức là lúc người dùng bật ô "Nghe thử". Mỗi lần mở lại luồng âm thanh, engine lấy thiết bị ra *mặc định hiện tại* mà không kiểm tra lại. Các lần mở lại xảy ra khi mở danh sách mic, khi mic chập chờn, hoặc khi bấm "Thử lại".

**PoC:**
1. Thiết bị ra mặc định là `Headphones`. Bật nghe thử: luồng mở trên `Headphones`.
2. Đổi thiết bị mặc định sang `Speakers (Realtek(R) Audio)`, giống như khi rút tai nghe.
3. Gọi `refresh_devices()`: luồng nghe thử mở trên `Speakers`.

Hậu quả: tiếng phát ra loa, mic thu lại và đưa vào cuộc gọi. Người trong phòng cũng nghe được tiếng trong cuộc gọi qua loa, nên đây còn là vấn đề riêng tư (xem S3).

Ghi chú: `looks_like_speaker` chỉ nhận ra tên có chữ "speaker", "loa" hoặc "Realtek(R) Audio". Loa Bluetooth, loa màn hình HDMI hay soundbar có thể lọt qua. Cách vá an toàn hơn: chỉ mở nghe thử trên đúng thiết bị đã có lúc bật, nếu thiết bị đổi thì tự tắt nghe thử.

### F2: Mở lần 2 không thấy gì

Vị trí: `run()` trong `noise_filter/app.py` và `single_instance.acquire`.

Từ 0.2.0 có lối tắt ở Start Menu nên người dùng hay bấm lại khi app đang ẩn ở khay. Bản thứ 2 thấy mutex đã tồn tại nên thoát với mã 0, không hiện gì.

Đã thử trên máy: đóng cửa sổ cài đặt (dấu X) rồi chạy lại `NoiseFilter.exe`. Bản thứ 2 thoát, cửa sổ vẫn ẩn.

Khi vá: dùng một named event (`Local\NoiseFilterShow`) để chỉ gửi tín hiệu "hiện cửa sổ" và không truyền dữ liệu, nhờ vậy không mở thêm bề mặt tấn công.

## Bảo mật

Không tìm thấy lỗi bảo mật mới ở mức trung bình trở lên.

| # | Mức độ | Phát hiện |
|---|--------|-----------|
| S1 | Thông tin | `df.dll` chứa tên người dùng Windows của máy build (`C:\Users\<tên>\.cargo\registry\…`, khoảng 600 lần), do Rust ghi đường dẫn mã nguồn vào thông báo panic. File này nằm trong repo công khai và trong zip phát hành. |
| S2 | Thông tin | Thư viện phụ thuộc trong `pyproject.toml` không ghim phiên bản. Mỗi lần build có thể kéo bản khác, nên bản build không tái lập được và dễ bị ảnh hưởng nếu một gói trên PyPI bị chiếm. |
| S3 | Thấp | Lỗi F1 cũng là vấn đề riêng tư: tiếng trong cuộc gọi có thể phát ra loa cho người xung quanh nghe. |
| S4 | Thấp (chưa có PoC) | Nếu `df.dll` bị treo (không crash), luồng xử lý dừng mà chấm vẫn xanh, cuộc gọi im lặng, và hàng đợi âm thanh vào tăng không giới hạn (khoảng 190 KB/giây). |

**Đã xử lý trong 0.2.1:**
- **S1:** build lại `df.dll` với `RUSTFLAGS="--remap-path-prefix=C:\Users\<tên>=~"`.
- **S2:** `requirements.lock` ghim phiên bản kèm mã băm; `build.ps1` chạy `pip install --require-hashes` trước khi build.
- **S3:** vá cùng F1.
- **S4:** hàng đợi giới hạn 50 khối (~0,5 giây). Bộ lọc kẹt quá 1 giây thì chấm chuyển cam và tiếng mic đi thẳng, đến khi bộ lọc chạy lại.

### Đã thử và không phải lỗi

| Hướng tấn công | Kết quả |
|---|---|
| Thiết bị USB đặt tên chứa lệnh Tcl (`[set x 1]`, `{`, `}`, `\`, xuống dòng) để chèn lệnh qua danh sách mic hoặc tiêu đề cửa sổ | tkinter tự escape, giá trị trả về nguyên vẹn, không lệnh nào chạy |
| Zip phát hành lộ đường dẫn máy build trong mã Python | Không có. Chỉ `df.dll` lộ (S1) |
| `shortcuts_for` hoặc `autostart` bị sửa trong `settings.json` | Chỉ làm app tạo lại lối tắt hoặc khoá Run trỏ về **chính exe đang chạy**, không trỏ được tới file khác |
| `%SystemRoot%` hoặc `%APPDATA%` bị đổi | Chỉ tiến trình cùng quyền người dùng làm được, nên không tạo thêm quyền mới |
