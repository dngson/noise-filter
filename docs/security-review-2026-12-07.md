# Báo cáo kiểm thử tấn công: Noise Filter (07/12/2026)

**Phạm vi:** toàn bộ mã nguồn trong `noise_filter/`, `packaging/`, `build.ps1`, `noise_filter.spec`, và bản phát hành `v0.1.0-beta`.
**Cách làm:** đọc toàn bộ mã để tìm bề mặt tấn công, rồi viết mã thử (PoC) cho từng giả thuyết và fuzz file cài đặt. Một lỗi chỉ được tính là có thật khi PoC tái hiện được. Mỗi lỗi đã vá đều có test: test đỏ trên mã cũ và xanh sau khi vá.

## Mô hình đe doạ

Noise Filter là ứng dụng desktop chạy dưới quyền người dùng thường. Nó không mở cổng mạng, không gửi âm thanh đi đâu, và không cần quyền quản trị. Kẻ tấn công thực tế có ba loại:

1. **Phần mềm khác trên máy** ghi được vào `%APPDATA%` hoặc thư mục cài app. Kẻ này đã có quyền ngang người dùng, nên mục tiêu thực tế là làm app hỏng hoặc chạy mã qua app.
2. **Dữ liệu hỏng tự nhiên**, ví dụ file cài đặt bị ghi dở khi mất điện hoặc tên thiết bị âm thanh lạ.
3. **Chuỗi cung ứng:** ai đó đưa cho người dùng một file zip đã bị sửa.

## Tóm tắt

| # | Mức độ | Lỗi | Trạng thái |
|---|--------|-----|-----------|
| 1 | **Trung bình** | Một tác vụ khay lỗi làm "chết" khay: menu, kể cả **Thoát**, ngừng phản hồi | Đã vá |
| 2 | **Trung bình** | `settings.json` chứa chuỗi có ký tự surrogate lẻ: mọi lần lưu cài đặt sau đó đều ném lỗi (dẫn tới lỗi #1) | Đã vá |
| 3 | **Thấp** | `settings.json` lồng sâu (`[[[[…`) làm app **crash ngay khi mở, mỗi lần mở**, cho tới khi xoá file | Đã vá |
| 4 | **Thấp** | `NoiseFilterBench.exe inf` / `1e12` làm bench crash (OverflowError / MemoryError) | Đã vá |
| 5 | **Thấp (phòng thủ chiều sâu)** | Tạo lối tắt gọi `powershell` theo tên, nên Windows tìm cả thư mục chứa exe trước System32 | Đã vá |
| 6 | **Thông tin** | Bản zip phát hành không ký số và chưa công bố mã băm SHA-256 | Công bố mã băm từ bản v0.2.0 |
| 7 | **Thông tin** | Mutex chống chạy 2 bản (`Local\NoiseFilterSingleInstance`) có thể bị phần mềm khác cùng phiên chiếm trước, làm app không mở được | Chấp nhận rủi ro |

Không tìm thấy lỗi thực thi mã từ xa, leo thang đặc quyền, rò rỉ dữ liệu hay đường gửi âm thanh ra ngoài.

---

## Chi tiết

### #1: Một lỗi trong tác vụ khay làm khay "chết" (Trung bình)

**Vị trí:** hàm `pump()` trong `noise_filter/app.py`, hàm `run()`.

Mọi thao tác từ menu khay (Bật/Tắt lọc, Cài đặt, Thử lại, Thoát) được đưa vào hàng đợi và chạy trong `pump()`. Lời gọi `root.after(100, pump)` để hẹn lần chạy tiếp lại nằm *sau* vòng lặp. Vì vậy chỉ cần một tác vụ ném ngoại lệ là `pump()` dừng hẳn. Biểu tượng khay ngừng đổi màu, và mọi lựa chọn trên menu, kể cả **Thoát**, không còn tác dụng. Người dùng chỉ còn cách tắt bằng Task Manager.

**Cách kích hoạt:** dùng lỗi #2 (bất kỳ lần lưu cài đặt nào ném `ValueError`), rồi bấm "Tắt lọc" trên khay.

**Vá:** thêm `run_jobs()`. Nó chạy từng tác vụ trong `try/except`, ghi lỗi ra stderr rồi chạy tiếp. Lời gọi `root.after` được đặt trong `finally`.
**Test:** `tests/test_app.py::test_run_jobs_survives_a_failing_job`.

### #2: Chuỗi không mã hoá được làm mọi lần lưu thất bại (Trung bình)

**Vị trí:** `load_settings` / `save_settings` trong `noise_filter/config.py`, và `App.on_change`.

JSON cho phép chuỗi dạng `"\ud800"` (surrogate lẻ). `load_settings` chấp nhận chuỗi đó vì nó vẫn là `str`. Nhưng khi ghi lại, UTF-8 không mã hoá được ký tự này nên ném `UnicodeEncodeError`, một lớp con của `ValueError`. `on_change` chỉ bắt `OSError`, nên ngoại lệ lọt ra ngoài và gây ra lỗi #1.

**PoC:** ghi `{"input_device": "\ud800"}` vào `%APPDATA%\noise-filter\settings.json`, mở app, rồi đổi bất kỳ cài đặt nào.

**Vá:**
- `load_settings` từ chối chuỗi không mã hoá được UTF-8 và trả về cài đặt mặc định, giống cách đang xử lý mọi file hỏng khác.
- `on_change` và `install_shortcuts` bắt cả `ValueError` khi lưu.

**Test:** `test_unwritable_strings_give_defaults` và `test_unsavable_settings_do_not_raise`.

### #3: JSON lồng sâu làm app crash khi khởi động (Thấp)

**Vị trí:** `load_settings`.

Với 100 000 dấu `[` lồng nhau, `json.loads` ném `RecursionError`. Mã cũ chỉ bắt `OSError` và `ValueError`, nên app crash trước khi kịp hiện khay. Lỗi lặp lại ở mọi lần mở cho tới khi người dùng tự tìm và xoá file.

**Vá:** bắt thêm `RecursionError` và trả về cài đặt mặc định.
**Test:** `test_deeply_nested_json_gives_defaults`, với cả mảng và object.

### #4: Tham số thời lượng bench không bị giới hạn (Thấp)

**Vị trí:** `_parse_seconds` trong `noise_filter/__main__.py`.

`_parse_seconds("inf")` trả về `inf` và làm `int(round(inf))` ném `OverflowError`. Còn `1e12` làm `np.zeros(n)` cố cấp phát hàng terabyte và ném `MemoryError`.

**Vá:** giá trị không hữu hạn quay về mặc định 60 s. Các giá trị khác bị kẹp trong khoảng [1, 3600] s.
**Test:** `test_bench_seconds_are_bounded`.

### #5: Gọi PowerShell theo tên (Thấp, phòng thủ chiều sâu)

**Vị trí:** `make_link` trong `noise_filter/ui/shortcuts.py`.

Khi gọi `subprocess.run(["powershell", …])`, Windows `CreateProcess` tìm `powershell.exe` theo thứ tự: thư mục chứa exe đang chạy, rồi mới tới System32. PoC cho thấy Python 3.14 không còn tìm trong thư mục làm việc hiện tại. Tuy vậy, nếu có `powershell.exe` nằm cạnh `NoiseFilter.exe` thì nó sẽ được chạy thay cho PowerShell thật. Kẻ ghi được vào thư mục cài app thì cũng thay được chính `NoiseFilter.exe`, nên mức độ thực tế thấp. Dù vậy, không có lý do gì để mở thêm cửa này.

Các đường dẫn đưa cho PowerShell đã đi qua biến môi trường từ trước, không ghép vào câu lệnh, nên **không** có lỗi chèn lệnh.

**Vá:** gọi bằng đường dẫn tuyệt đối `%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe`.
**Test:** `test_powershell_is_called_by_absolute_system_path`.

### #6: Bản phát hành không có cách kiểm tra toàn vẹn (Thông tin)

`NoiseFilter.zip` không có chữ ký số, và `df.dll` là bản nhị phân đã build sẵn được commit vào repo. Nếu ai đó gửi cho người dùng một bản zip đã bị sửa, người dùng không có cách nào kiểm tra.

**Cách xử lý:** từ bản v0.2.0, mỗi bản phát hành ghi mã băm SHA-256 của zip trong phần ghi chú phát hành. Người dùng kiểm tra bằng lệnh PowerShell `Get-FileHash NoiseFilter.zip`.
**Đề xuất cho sau:** ký số bằng chứng chỉ code-signing, hoặc ít nhất dùng GitHub artifact attestation. Có thể build `df.dll` trong CI theo công thức ở `spike/RESULT.md` để kiểm chứng được nguồn gốc.

### #7: Chiếm mutex chống chạy 2 bản (Thông tin, chấp nhận)

Một tiến trình khác trong cùng phiên đăng nhập có thể tạo trước mutex `Local\NoiseFilterSingleInstance`. Khi đó app tưởng mình đã chạy và tự thoát. Kẻ làm được việc này đã có quyền ngang người dùng và tắt app bằng cách khác cũng được. Sửa lỗi này, ví dụ bằng ACL cho mutex, không đáng với độ phức tạp nó thêm vào.

---

## Những gì đã thử và **không** phải lỗi

| Hướng tấn công | Kết quả |
|---|---|
| `atten_db` là `NaN`, `Infinity`, `-Infinity`, `1e999`, `true` | Bị kẹp về [10, 100] hoặc trả về mặc định |
| `input_device` dài 10 triệu ký tự hoặc chứa ký tự NUL | Nạp và lưu bình thường, không crash |
| Kiểu sai (`"autostart": "yes"`, `"monitor": 1`, `"shortcuts_for": 5`) | Trả về mặc định |
| File có BOM, rỗng, không phải JSON, là mảng | Trả về mặc định |
| Chọn chính "CABLE Output" làm mic (sửa file cài đặt) để tạo vòng hồi tiếp | Bị chặn: danh sách mic loại mọi thiết bị có chữ "CABLE" |
| "Nghe thử" ra thẳng VB-Cable, gây vọng vào cuộc gọi | Bị chặn trong `_open_monitor` |
| Khung âm thanh chứa NaN/Inf hoặc biên độ cực lớn, có thể làm `df.dll` panic và kéo sập tiến trình | Đã được làm sạch trước khi gọi DLL |
| Cài app vào thư mục có dấu tiếng Việt (`Thư mục Ứng dụng`) | `df.dll` nạp mô hình bình thường |
| Nạp DLL giả từ thư mục hiện tại | `ctypes.CDLL` dùng đường dẫn tuyệt đối và cờ tìm kiếm an toàn của Python ≥ 3.8 |
| Chèn lệnh qua đường dẫn exe khi tạo lối tắt hoặc khoá Run | Đường dẫn đi qua biến môi trường hoặc được đặt trong ngoặc kép; Windows không cho `"` trong tên file |
| Mạng / quyền riêng tư | App không mở socket nào; liên kết duy nhất là trang tải VB-Cable cố định, chỉ mở khi người dùng bấm |
| Bí mật trong repo | Không có khoá hay token. Email tác giả trong commit là công khai (đã biết) |

## Việc nên làm tiếp (chưa làm)

- Ký số cho `NoiseFilter.exe` để bỏ cảnh báo SmartScreen và chống giả mạo.
- Build `df.dll` trong CI thay vì commit bản nhị phân.
- Hàng đợi âm thanh vào (`AudioEngine._q`) không có giới hạn. Hiện tại nó tự cân bằng vì bộ lọc tự chuyển sang chế độ cho tiếng đi thẳng khi quá tải, nên không gây lỗi, nhưng đặt giới hạn cứng sẽ chắc chắn hơn.
