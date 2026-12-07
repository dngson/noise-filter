# Thiết kế: App lọc tiếng ồn mic (noise-filter)

Ngày: 2026-12-07

## 1. Mục đích và lý do

Nhà người dùng gần quốc lộ. Khi gọi video/họp online, mic thu lẫn tiếng xe tải, máy xúc, tàu thuyền và tiếng người rao bán dạo (thường qua loa). Người dùng muốn một app trên Windows: **mở lên là lọc**, chỉ giữ giọng của họ, để người bên kia không nghe thấy tiếng ồn.

Người dùng không chỉ dùng Google Meet, nên việc lọc phải hoạt động với **mọi app gọi** (Meet, Zoom, Zalo, Teams, Discord…). Người dùng muốn tự xây dựng app dựa trên **mô hình có sẵn, miễn phí**, không phụ thuộc phần mềm trả phí (Krisp giới hạn bản miễn phí; NVIDIA Broadcast cần card RTX mà máy không có).

## 2. Mục tiêu / Không làm / Thất bại nếu

**Mục tiêu**
- Lọc tiếng ồn mic theo thời gian thực, dùng được cho mọi app gọi qua một mic ảo.
- Lọc tốt các tiếng ồn lớn, thay đổi liên tục: xe tải, máy xúc, còi tàu, tiếng rao.
- Bật app là chạy, thao tác tối thiểu.

**Không làm (bản đầu)**
- Không lọc tiếng phát ra loa (tiếng ồn phía người bên kia).
- Không xử lý camera — người dùng không bật camera.
- Không hỗ trợ macOS/Linux.
- Không tự huấn luyện mô hình riêng.
- Không nhận diện giọng riêng của người dùng: tiếng rao qua loa và tiếng người khác nói **được phép lọt một phần** (người dùng đã chấp nhận).
- Không làm bộ cài đặt, ký số phần mềm, hay tự cập nhật.
- Không có chế độ nhẹ RNNoise (đã thống nhất bỏ; có thể thêm sau nếu máy nặng).

**Thất bại nếu (dù kỹ thuật vẫn "chạy")**
- Giọng người dùng bị méo, rè, mất chữ, nghe như robot.
- Độ trễ đủ lớn để người bên kia nhận ra (> ~100 ms tổng thêm vào).
- App lỗi giữa cuộc gọi làm **mic ảo im lặng** mà người dùng không biết.
- Máy nóng/giật làm cuộc gọi chập chờn.

## 3. Ràng buộc

- **Hai máy, cả hai đều dùng app:**
  - Máy phát triển: Intel Core i7-1165G7, NVIDIA MX330 (không dùng GPU), Windows 11.
  - Lenovo ThinkBook: Intel Core i5-1135G7 (4 nhân / 8 luồng, 2.4 GHz). Đây là máy **yếu hơn → mọi giới hạn hiệu năng đo trên máy này**.
  - Mô hình chạy **trên CPU**. Thử nghiệm đầu tiên và bài chạy 1 giờ phải chạy trên cả hai máy; người dùng có thể ngồi ở cả hai.
- **Người dùng:** chính người dùng và vài người bạn. Bạn bè có thể dùng mic, tần số lấy mẫu khác nhau.
- **Âm thanh ra:** người dùng lúc đeo tai nghe, lúc dùng loa laptop.
- Máy đã có Python, Node, Rust, .NET.
- Windows không cho app thường tạo mic ảo → cần driver âm thanh ảo. Dùng **VB-Cable** (miễn phí). Người dùng tự cài một lần (cần quyền admin). App **không** tự cài driver.
- Chỉ dùng mô hình và thư viện miễn phí.

## 4. Các hướng đã cân nhắc

| Hướng | Mô tả | Đánh đổi |
|---|---|---|
| **A. App Python + DeepFilterNet + VB-Cable (ĐÃ CHỌN)** | App khay hệ thống, xử lý âm thanh bằng DeepFilterNet trên CPU, xuất ra VB-Cable | Lọc tốt nhất với tiếng ồn không ổn định; dễ chỉnh/đổi mô hình. Trễ ~40–60 ms; file .exe đóng gói nặng |
| B. Equalizer APO + plugin RNNoise | Chỉ cấu hình, không viết code | Nhanh, nhẹ; nhưng RNNoise yếu với tiếng ồn lớn/tiếng rao qua loa; không có app bật/tắt |
| C. App Rust + DeepFilterNet bản gốc | Một .exe gọn | Trễ thấp nhất; làm lâu hơn, khó thử nghiệm |

Người dùng chọn **A** vì lọc đúng loại tiếng ồn tại nhà họ và dễ tinh chỉnh về sau. Tự viết driver mic ảo bị loại (quá nặng, cần ký driver).

## 5. Thiết kế

### 5.1 Luồng âm thanh

```
Mic thật (Realtek / Intel Smart Sound)
   │  thu 48 kHz, mono
   ▼
Bộ xử lý DeepFilterNet (streaming, theo khung ~10 ms)
   │  hoặc đi thẳng (bypass) khi tắt lọc
   ▼
"CABLE Input" (VB-Cable, thiết bị phát)
   │
   ▼
"CABLE Output" (VB-Cable, thiết bị thu) ← người dùng chọn làm mic trong Meet/Zoom/Zalo…
```

- Tần số lấy mẫu: 48 kHz (DeepFilterNet làm việc ở 48 kHz). Nếu mic thật hoặc VB-Cable không hỗ trợ 48 kHz thì resample.
- Xử lý **streaming**: mô hình giữ trạng thái giữa các khung, không chờ cả đoạn âm thanh.

### 5.1b Tách phần xử lý âm thanh khỏi giao diện

Phần xử lý âm thanh (thu → lọc → xuất) là một khối riêng, giao diện chỉ điều khiển nó qua một giao tiếp đơn giản (bật/tắt, mức lọc, chọn mic, đọc mức âm/trạng thái). Lý do: nếu Python không chạy kịp thời gian thực, có thể thay khối xử lý bằng Rust (hướng C) mà giữ nguyên giao diện.

### 5.1c Khi dùng loa (tiếng vọng)

Khi dùng loa, tiếng người bên kia lọt vào mic. DeepFilterNet giữ lại vì đó là giọng người, và việc lọc có thể làm bộ khử vọng của app gọi kém đi.
- **Giai đoạn 1:** thử gọi thật bằng loa (Meet, Zalo). Nếu bộ khử vọng của app gọi vẫn xử lý được → không làm gì thêm, chỉ khuyến nghị tai nghe trong hướng dẫn.
- **Giai đoạn 2 (chỉ khi giai đoạn 1 có vọng):** thêm bước khử vọng **trước** DeepFilterNet, dùng tín hiệu loa thu qua WASAPI loopback làm tham chiếu (vd. bộ khử vọng WebRTC). Kế hoạch nên chừa chỗ cho bước này trong chuỗi xử lý.
- "Nghe thử" chỉ dành cho tai nghe: hiện cảnh báo nếu thiết bị phát là loa, vì sẽ gây hú.

### 5.2 Giao diện

Biểu tượng ở khay hệ thống (system tray):
- Màu biểu tượng cho biết trạng thái: **đang lọc** / **tắt lọc (đi thẳng)** / **lỗi**.
- Menu chuột phải: Bật/Tắt lọc · Mở cài đặt · Thoát.

Cửa sổ cài đặt nhỏ:
```
┌ Lọc tiếng ồn ─────────────────────────┐
│ Mic:          [Realtek Microphone  ▼] │
│ Lọc:          [● Bật]                 │
│ Mức lọc:      nhẹ ──────●─── mạnh     │
│ Nghe thử:     [ ] (phát ra tai nghe)  │
│ Mức âm:  vào ▮▮▮▮▮▯▯▯  ra ▮▮▯▯▯▯▯▯   │
│ [ ] Khởi động cùng Windows            │
└───────────────────────────────────────┘
```

- **Mức lọc** điều khiển giới hạn suy giảm của DeepFilterNet (attenuation limit): nhẹ = giữ giọng tự nhiên hơn, mạnh = triệt ồn nhiều hơn.
- **Nghe thử**: phát âm thanh đã lọc ra tai nghe để người dùng tự kiểm tra trước khi gọi.
- **Mức âm vào/ra**: hai thanh mức để thấy app đang nhận và đang xuất âm thanh.

### 5.3 Hành vi

- Mở app → tự chọn mic đã dùng lần trước (hoặc mic mặc định), bắt đầu lọc ngay.
- Lưu cài đặt (mic, mức lọc, khởi động cùng Windows) vào file cấu hình trong thư mục người dùng.
- Không tìm thấy VB-Cable → hiện hướng dẫn cài (link trang chính thức) thay vì lỗi khó hiểu.
- Mic bị rút/đổi thiết bị → báo trên biểu tượng, thử kết nối lại.
- **An toàn khi lỗi:** nếu bộ xử lý mô hình lỗi hoặc không theo kịp thời gian thực, chuyển sang **đi thẳng** (vẫn có tiếng, chỉ không lọc) và đổi biểu tượng sang trạng thái cảnh báo. Không bao giờ để mic ảo im lặng.

### 5.4 Đóng gói

- Đóng gói thành **file zip chạy ngay** (thư mục chứa exe, không cần cài Python, vd. PyInstaller) để gửi cho bạn bè.
- Không ký số: Windows SmartScreen sẽ cảnh báo lần đầu — hướng dẫn ghi rõ cách bấm "Vẫn chạy".
- Kèm hướng dẫn tiếng Việt ngắn cho người không rành máy: cài VB-Cable → mở app → chọn "CABLE Output" làm mic trong app gọi → nên đeo tai nghe.
- Có một chế độ đo hiệu năng (vd. tham số dòng lệnh) in ra CPU và độ trễ, để chạy thử trên ThinkBook hoặc máy bạn bè.

## 6. Tiêu chí thành công

- Ghi âm thử khi có tiếng xe tải/máy xúc/tàu thật ở nhà: bản đã lọc gần như không còn các tiếng đó, giọng vẫn rõ và tự nhiên. Tiếng rao nhỏ đi rõ rệt nhưng có thể còn lọt một phần (chấp nhận).
- Gọi thử bằng loa laptop: người bên kia không nghe thấy tiếng vọng của chính họ.
- Gọi thử với một người quen qua ít nhất hai app khác nhau (vd. Meet và Zalo): họ không nghe thấy tiếng ồn đường.
- Chạy liên tục 1 giờ trên i5-1135G7 không giật, không rơi tiếng, CPU dùng cho app ở mức thấp (mục tiêu < ~25% tổng).

## 7. Rủi ro đã biết

- **Chạy DeepFilterNet streaming trong Python:** gói `deepfilternet` chính thức dựa trên PyTorch và thiên về xử lý cả file; chạy streaming theo khung cần giữ trạng thái mô hình. Có thể cần dùng bản xuất ONNX hỗ trợ streaming (chạy bằng onnxruntime) hoặc thư viện Rust `libDF` qua binding. **Bước đầu tiên của kế hoạch phải là một thử nghiệm nhanh** xác nhận chạy được thời gian thực trên CPU máy này với độ trễ chấp nhận được.
- **Nếu không có cách Python nào chạy kịp** thời gian thực với độ trễ ~100 ms trên i5-1135G7: thay khối xử lý bằng Rust + `libDF` (giữ giao diện Python). Nếu vẫn không được, dừng lại và hỏi người dùng (nới giới hạn hay dùng mô hình nhẹ hơn).
- **Tiếng rao qua loa** là giọng người; mô hình sẽ để lọt một phần. Người dùng đã chấp nhận.
- VB-Cable là driver của bên thứ ba; app phụ thuộc vào việc người dùng cài đặt.

## 8. Để người xây dựng quyết định

- Thư viện âm thanh (vd. `sounddevice`/PortAudio, WASAPI), thư viện khay hệ thống và giao diện cài đặt.
- Cách chạy DeepFilterNet (PyTorch, ONNX, hay `libDF`) — chọn sau thử nghiệm ở mục 7.
- Kích thước bộ đệm, cách resample, định dạng file cấu hình.
- Cấu trúc mã nguồn và kiểm thử.

## 9. Các quyết định do Claude đề xuất (người dùng chưa trực tiếp chọn)

- Bỏ chế độ RNNoise ở bản đầu (người dùng đã đồng ý).
- Tính năng "Nghe thử", thanh mức âm, "Khởi động cùng Windows".
- Chuyển sang đi thẳng khi lỗi thay vì tắt tiếng.
- Nhớ mic và cài đặt lần trước.
- Tách khối xử lý âm thanh khỏi giao diện; dự phòng chuyển sang Rust.
- Xử lý tiếng vọng theo hai giai đoạn (thử trước, chỉ tự khử vọng khi cần).
- Phát hành dạng zip không ký số, kèm chế độ đo hiệu năng.
