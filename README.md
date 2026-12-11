# Lọc tiếng ồn mic (Noise Filter)

Ứng dụng Windows lọc tiếng ồn khỏi mic **theo thời gian thực** cho **mọi ứng dụng gọi**: Google Meet, Zoom, Zalo, Messenger, Microsoft Teams, Discord, Skype…

Làm ra cho nhà ở gần quốc lộ: tiếng **xe tải, máy xúc, tàu thuyền, người rao bán dạo** bị lọc đi, người bên kia chỉ nghe thấy giọng bạn.

<p align="center">
  <a href="https://github.com/dngson/noise-filter/releases/download/v0.4.0/NoiseFilter.zip">
    <img src="https://img.shields.io/badge/T%E1%BA%A2I%20V%E1%BB%80-NoiseFilter.zip%20(v0.4.0)-2ea043?style=for-the-badge&logo=windows&logoColor=white" alt="Tải NoiseFilter.zip">
  </a>
  <br>
  <sub>Windows 10/11 64-bit · khoảng 50 MB · cần cài <a href="https://vb-audio.com/Cable/">VB-Cable</a> trước (xem <a href="#31-cài-vb-cable-chỉ-làm-một-lần">bước 3.1</a>) · <a href="https://github.com/dngson/noise-filter/releases">các phiên bản khác</a></sub>
</p>

- Chạy hoàn toàn trên máy, **không gửi âm thanh lên mạng**, không cần Internet.
- **Không dùng camera**, không xin quyền camera.
- Dùng được với **tai nghe** lẫn **loa/mic laptop**.
- Nhẹ: chỉ tốn khoảng 1% CPU trên laptop Core i5/i7 đời 11, độ trễ thêm khoảng 40–60 ms (người nghe không nhận ra).

> 🧪 **Đang ở giai đoạn beta**: đã chạy tốt trên máy phát triển nhưng chưa thử rộng rãi. Gặp lỗi gì, hãy báo ở mục [Issues](https://github.com/dngson/noise-filter/issues). Xem thay đổi giữa các phiên bản trong [CHANGELOG.md](CHANGELOG.md).

> Lưu ý: giọng người khác nói gần mic (ví dụ người rao) vẫn có thể lọt một phần, vì bộ lọc giữ lại mọi giọng người. Tiếng máy móc, xe cộ, gió, quạt… được lọc gần như sạch.

---

## Mục lục

1. [Cách hoạt động](#1-cách-hoạt-động)
2. [Yêu cầu và cấu hình đề xuất](#2-yêu-cầu-và-cấu-hình-đề-xuất)
3. [Cài đặt lần đầu](#3-cài-đặt-lần-đầu)
4. [Chọn mic trong ứng dụng gọi](#4-chọn-mic-trong-ứng-dụng-gọi)
5. [Sử dụng hằng ngày](#5-sử-dụng-hằng-ngày)
6. [Cửa sổ cài đặt](#6-cửa-sổ-cài-đặt)
7. [Biểu tượng và trạng thái](#7-biểu-tượng-và-trạng-thái)
8. [Xử lý sự cố](#8-xử-lý-sự-cố)
9. [Gỡ cài đặt](#9-gỡ-cài-đặt)
10. [Câu hỏi thường gặp](#10-câu-hỏi-thường-gặp)
11. [Dành cho người phát triển](#11-dành-cho-người-phát-triển)
12. [Giấy phép](#12-giấy-phép)

---

## 1. Cách hoạt động

```
 Mic thật ──► Khử tiếng vọng ──► Lọc tiếng ồn (DeepFilterNet3) ──► "CABLE Input"
                    ▲                                                │  (VB-Cable: mic ảo)
              Tiếng đang phát ra loa                                 ▼
                              Meet / Zoom / Zalo… chọn mic ──► "CABLE Output"
```

Ứng dụng lấy tiếng từ mic thật, lọc bằng mô hình AI miễn phí **DeepFilterNet3**, rồi đưa vào một "dây cáp âm thanh ảo" tên là **VB-Cable**. Ứng dụng gọi chỉ cần chọn đầu ra của dây cáp này (**CABLE Output**) làm mic, nên ứng dụng gọi nào cũng dùng được mà không phải cài thêm gì vào nó.

## 2. Yêu cầu và cấu hình đề xuất

### 2.1. Phần cứng

| | Tối thiểu | Đề xuất |
|---|---|---|
| Hệ điều hành | Windows 10 64-bit | Windows 11 64-bit |
| CPU | Intel Core i5 đời 8 / AMD Ryzen 5 2500U, 4 nhân | Intel Core i5 đời 11 (vd. i5-1135G7) / Ryzen 5 4500U trở lên |
| RAM | 4 GB | 8 GB trở lên |
| Ổ đĩa trống | 150 MB | 150 MB |
| Card đồ hoạ | Không cần: bộ lọc chạy hoàn toàn trên CPU | — |
| Phần mềm phụ | **VB-Cable** (miễn phí), xem bước 3.1 | — |

Không cần cài Python hay thứ gì khác. Bản giải nén khoảng 100 MB, file zip khoảng 50 MB.

Số đo thực tế trên Intel Core i7-1165G7: mỗi khung 10 ms âm thanh lọc xong trong khoảng **0,5 ms**, CPU dùng **dưới 1%**. Ngưỡng an toàn mà `NoiseFilterBench.exe` kiểm tra là dưới 5 ms mỗi khung và CPU dưới 25%, nên máy yếu hơn vài lần vẫn chạy tốt. Không chắc máy mình đủ mạnh thì chạy `NoiseFilterBench.exe`: dòng cuối ghi **ĐẠT** là được.

### 2.2. Thiết bị âm thanh

| Thiết bị | Đánh giá |
|---|---|
| **Tai nghe có mic** (có dây hoặc USB) | ⭐ **Tốt nhất.** Mic gần miệng, tiếng bên kia không lọt lại vào mic, dùng được *Nghe thử* |
| Mic rời USB đặt gần miệng | Tốt |
| Mic + loa sẵn có của laptop | Dùng được, bật **Khử tiếng vọng**. Thỉnh thoảng vẫn có thể lọt một chút tiếng vọng |
| Tai nghe **Bluetooth** | Dùng được, nhưng mic Bluetooth chất lượng thấp (chế độ đàm thoại) và mở chậm hơn. Nên ưu tiên tai nghe có dây |

### 2.3. Cài đặt trong Noise Filter

| Môi trường | Mức lọc đề xuất |
|---|---|
| Phòng yên tĩnh, thỉnh thoảng có xe qua | 20–35% (mặc định là 33%) |
| Gần đường lớn, xe tải và máy xúc liên tục | 45–65% |
| Rất ồn (công trường, máy nổ sát nhà) | 65–100%. Nghe thử xem giọng có bị méo không |

- Bật **Khởi động cùng Windows** nếu bạn gọi thường xuyên, để khỏi quên mở app.
- Kéo dần thanh **Mức lọc** trong lúc dùng *Nghe thử* (đeo tai nghe) để tìm mức vừa đủ sạch mà giọng không méo.

### 2.4. Cài đặt trong ứng dụng gọi

- **Mic:** `CABLE Output`. **Loa:** giữ loa hoặc tai nghe thật.
- **Khử tiếng ồn có sẵn của app gọi:** đặt **Thấp** hoặc **Tắt** (Zoom, Teams, Discord *Krisp*, Meet *Lọc tiếng ồn*). Hai bộ lọc chồng nhau dễ làm giọng bị méo hoặc mất chữ.
- **Tự điều chỉnh âm lượng mic** (*Automatically adjust microphone volume*): nên tắt nếu thấy âm lượng lúc to lúc nhỏ.
- **Khử tiếng vọng** (*echo cancellation*) của app gọi: giữ bật nếu dùng loa ngoài. Nó thường không đủ khi mic là CABLE Output, nên hãy bật cả **Khử tiếng vọng** trong Noise Filter.

### 2.5. Cài đặt Windows

- **Chế độ năng lượng:** khi gọi, cắm sạc và chọn **Best performance** (*Settings → System → Power & battery → Power mode*). Chế độ tiết kiệm pin có thể làm tiếng bị giật.
- **Âm lượng mic thật:** khoảng 70–90% (*Settings → System → Sound → mic của bạn → Input volume*). Quá to dễ bị rè, quá nhỏ bộ lọc khó tách giọng.
- **Định dạng âm thanh (tuỳ chọn):** đặt mic và CABLE ở **48000 Hz** (*Sound → More sound settings → Properties → Advanced*) để tránh chuyển đổi tần số không cần thiết. Để mặc định cũng vẫn chạy được.
- **Loa mặc định:** luôn là loa hoặc tai nghe thật, **không phải** `CABLE Input`.

## 3. Cài đặt lần đầu

### 3.1. Cài VB-Cable (chỉ làm một lần)

1. Vào trang chính thức: <https://vb-audio.com/Cable/>
2. Bấm nút **Download** màu cam có **logo Windows**, gói **`VBCABLE_Driver_PackXX.zip`** (bản "New Package"). Không tải gói Mac.
3. **Giải nén** toàn bộ file zip ra một thư mục. Không chạy thẳng bên trong file zip.
4. Bấm **chuột phải** vào **`VBCABLE_Setup_x64.exe`** rồi chọn **Run as administrator**.
5. Bấm **Install Driver** và chờ thông báo cài xong.
6. **Khởi động lại máy.** Bắt buộc: nếu chưa khởi động lại, CABLE sẽ không hoạt động.

Kiểm tra: mở **Settings → System → Sound**. Mục *Input* có **CABLE Output**, mục *Output* có **CABLE Input** là đã cài đúng.

> ⚠️ Sau khi cài VB-Cable, Windows đôi khi tự chọn **CABLE Input** làm loa mặc định, khiến máy **mất tiếng**. Nếu bị vậy, vào **Settings → System → Sound → Output** và chọn lại loa hoặc tai nghe thật của bạn.

### 3.2. Cài Noise Filter

1. **[Bấm vào đây để tải NoiseFilter.zip](https://github.com/dngson/noise-filter/releases/download/v0.4.0/NoiseFilter.zip)**, hoặc chọn phiên bản khác ở trang [Releases](https://github.com/dngson/noise-filter/releases), hoặc nhận từ người gửi cho bạn.
2. Giải nén vào một thư mục cố định, ví dụ `D:\Apps\NoiseFilter`. Nếu bật "Khởi động cùng Windows" thì đừng để trong thư mục *Downloads* hay *Temp* rồi xoá đi sau.
3. Mở thư mục **NoiseFilter** và chạy **`NoiseFilter.exe`**.
4. Nếu Windows hiện màn hình xanh **"Windows đã bảo vệ máy tính của bạn"** (*Windows protected your PC*), bấm **Thông tin bổ sung** (*More info*) rồi **Vẫn chạy** (*Run anyway*).
   *Ứng dụng không có chữ ký số trả phí nên Windows cảnh báo. Việc này là bình thường và chỉ xảy ra lần đầu.*
5. Lần chạy đầu, cửa sổ **Lọc tiếng ồn** tự mở ra. Chọn mic của bạn ở ô **Mic của bạn** là xong.
6. Cũng ở lần chạy đầu, ứng dụng tự tạo lối tắt **Noise Filter** trong **Start Menu** và ngoài **Desktop**. Từ lần sau bạn chỉ cần bấm **Start**, gõ *Noise Filter* rồi Enter, không phải tìm lại thư mục. Nếu chuyển thư mục đi nơi khác, chạy `NoiseFilter.exe` ở chỗ mới một lần là lối tắt tự trỏ lại. Lối tắt đã xoá sẽ không bị tạo lại.

Nội dung thư mục sau khi giải nén:

| File | Dùng để |
|---|---|
| `NoiseFilter.exe` | Ứng dụng chính |
| `NoiseFilterBench.exe` | Kiểm tra máy có đủ mạnh không (xem mục 8) |
| `README_VI.txt` | Hướng dẫn ngắn |
| `_internal\` | Thư viện và mô hình AI. **Đừng xoá hay di chuyển riêng.** |

## 4. Chọn mic trong ứng dụng gọi

Trong ứng dụng gọi, đổi **mic (Microphone / Input)** thành **CABLE Output (VB-Audio Virtual Cable)**. **Loa / tai nghe (Speaker / Output) giữ nguyên** như cũ.

| Ứng dụng | Đường đi |
|---|---|
| **Google Meet** | Trong cuộc họp: **⋮ (Tuỳ chọn khác) → Cài đặt → Âm thanh → Micrô** |
| **Zoom** | **Cài đặt (⚙) → Âm thanh → Micrô**. Nên đặt *Khử tiếng ồn nền* (*Suppress background noise*) về **Thấp** để Zoom không lọc chồng lên |
| **Zalo PC** | Trong cuộc gọi: biểu tượng **⚙ / mũi tên cạnh nút mic** → chọn mic |
| **Messenger / Facebook (trình duyệt)** | Bấm biểu tượng 🔒 cạnh địa chỉ web → *Quyền micrô*, hoặc trong cuộc gọi: **⚙ Cài đặt → Micrô** |
| **Microsoft Teams** | **⋯ → Cài đặt → Thiết bị → Micrô**. Nên đặt *Khử tiếng ồn* về **Thấp** hoặc **Tắt** |
| **Discord** | **Cài đặt người dùng → Giọng nói & Video → Thiết bị đầu vào** |

**Mẹo:** muốn mọi ứng dụng tự dùng mic đã lọc, vào **Settings → System → Sound → Input** và chọn **CABLE Output** làm mic mặc định. Khi đó **phải bật Noise Filter** mỗi lần gọi, vì nếu ứng dụng đang tắt thì mic sẽ im lặng.

## 5. Sử dụng hằng ngày

1. Mở **Noise Filter** từ Start Menu hoặc Desktop, hoặc bật **Khởi động cùng Windows** để ứng dụng tự chạy.
2. Một **chấm tròn màu** xuất hiện ở **khay hệ thống** (góc phải dưới, cạnh đồng hồ; có thể nằm trong mũi tên **^**). **Màu xanh lá** nghĩa là đang lọc.
3. Gọi như bình thường. Người bên kia nghe giọng bạn đã được lọc sạch.

Thao tác với chấm tròn ở khay hệ thống:

| Thao tác | Kết quả |
|---|---|
| **Bấm đúp** | Mở cửa sổ cài đặt |
| **Chuột phải → Tắt lọc / Bật lọc** | Tạm bỏ lọc (tiếng đi thẳng, chưa lọc) hoặc lọc lại |
| **Chuột phải → Cài đặt…** | Mở cửa sổ cài đặt |
| **Chuột phải → Thử lại** | Chỉ hiện khi có lỗi; kết nối lại mic và cáp |
| **Chuột phải → Thoát** | Tắt hẳn ứng dụng |

Đóng cửa sổ cài đặt (dấu **X**) **không** tắt ứng dụng: nó vẫn chạy ở khay hệ thống.

## 6. Cửa sổ cài đặt

Cửa sổ chia thành các khung, từ trên xuống:

| Mục | Ý nghĩa |
|---|---|
| **Trạng thái** (trên cùng) | Chấm màu và chữ, xem mục 7. Khi có lỗi, nút **Thử lại** hiện ngay bên cạnh |
| **Micro → Mic của bạn** | Mic thật cần lọc. Vừa cắm tai nghe mới thì bấm mở danh sách để ứng dụng tìm lại. *Không chọn "CABLE Output" ở đây.* |
| **Micro → Tiếng vào / Sau khi lọc** | Thanh mức âm: **Tiếng vào** là mic gốc, **Sau khi lọc** là tiếng gửi đi. Khi bạn im lặng mà đường xá ồn, thanh *Tiếng vào* nhảy còn thanh *Sau khi lọc* gần như đứng yên là bộ lọc đang hoạt động tốt |
| **Lọc tiếng ồn** (công tắc) | Tắt thì tiếng đi thẳng, không lọc |
| **Mức lọc** (0–100%) | Mặc định 33%. Kéo về **Mạnh** nếu vẫn còn ồn; kéo về **Nhẹ** nếu giọng bị méo, rè hoặc "như robot" |
| **Khử tiếng vọng** (công tắc) | Mặc định bật. Bỏ tiếng loa ngoài lọt vào mic để bên kia không nghe lại giọng họ. Tạm ngưng trong lúc đang *Nghe thử*. Nếu ứng dụng không nghe được tiếng loa, khung này hiện cảnh báo màu cam và mic vẫn chạy bình thường |
| **Nghe thử** (công tắc) | Nghe lại chính giọng đã lọc của mình. **Chỉ dùng khi đeo tai nghe**: dùng loa sẽ bị hú, nên ứng dụng tự chặn và hiện cảnh báo màu cam ngay bên dưới |
| **Dùng trong cuộc gọi** | Nhắc chọn mic **CABLE Output** trong ứng dụng gọi. Nếu chưa cài VB-Cable, chỗ này hiện hướng dẫn và link tải |
| **Khởi động cùng Windows** | Tự chạy khi đăng nhập Windows |

Cài đặt được lưu tự động tại `%APPDATA%\noise-filter\settings.json`.

## 7. Biểu tượng và trạng thái

| Màu chấm | Trạng thái | Cần làm gì |
|---|---|---|
| 🟢 Xanh lá | **Đang lọc** | Không cần làm gì |
| ⚪ Xám | **Đã tắt lọc** | Chuột phải → **Bật lọc** |
| 🟠 Cam | **Lỗi bộ lọc – đang cho tiếng đi thẳng** | Máy quá tải hoặc vừa thức dậy từ chế độ ngủ. Ứng dụng tự thử lại sau khoảng 10 giây; muốn ngay thì bấm **Thử lại**. Nếu bị thường xuyên, xem mục 8 |
| 🔴 Đỏ | **Chưa cài VB-Cable** | Cài VB-Cable (mục 3.1) và **khởi động lại máy** |
| 🔴 Đỏ | **Không tìm thấy mic** | Cắm mic hoặc tai nghe; ứng dụng tự thử lại mỗi 2 giây |

Đưa chuột lên chấm tròn để xem chữ trạng thái.

## 8. Xử lý sự cố

**Người bên kia không nghe thấy gì**
- Kiểm tra chấm tròn có đang **xanh lá** không.
- Trong ứng dụng gọi, mic phải là **CABLE Output**, không phải *CABLE Input*.
- Trong cửa sổ cài đặt, thanh **Tiếng vào** phải nhảy khi bạn nói. Nếu không nhảy, chọn lại **Mic của bạn**.
- Kiểm tra mic có bị tắt tiếng (mute) trong ứng dụng gọi hay bằng phím trên laptop không.

**Máy mất tiếng sau khi cài VB-Cable**
- Vào **Settings → System → Sound → Output** và chọn lại loa hoặc tai nghe thật.
- Khi Noise Filter đang chạy, nó tự báo nếu Windows đang phát âm thanh vào cáp ảo.
- Có thể bị lại khi rút tai nghe hoặc ngắt tai nghe Bluetooth. Khi đó vào **Settings → System → Sound → More sound settings → Playback**, chuột phải loa thật và chọn **Set as Default Device**.

**Vẫn còn tiếng ồn**
- Kéo **Mức lọc** về phía **mạnh**.
- Tiếng **người nói** gần mic (người rao, TV) là giọng người nên có thể lọt một phần; đây là giới hạn của bộ lọc.
- Để mic gần miệng hơn hoặc dùng tai nghe có mic.

**Giọng bị méo, rè, "như robot" hoặc mất chữ**
- Kéo **Mức lọc** về phía **nhẹ**.
- Tắt bớt khử ồn trong chính ứng dụng gọi (Zoom, Teams) để hai bộ lọc không chồng lên nhau.

**Tiếng bị giật, ngắt quãng, hoặc chấm hay chuyển cam**
- Đóng bớt chương trình nặng (game, render video, nhiều tab Chrome).
- Cắm sạc và chọn chế độ năng lượng **Best performance** (*Hiệu suất tốt nhất*).
- Chạy **`NoiseFilterBench.exe`** trong thư mục ứng dụng, chờ khoảng 1 phút. Dòng cuối ghi **Kết quả: ĐẠT** là máy đủ mạnh; **KHÔNG ĐẠT** thì chụp màn hình gửi cho người đưa bạn ứng dụng.
  (Tiêu chí: mỗi khung 10 ms xử lý xong dưới 5 ms ở mức p99, CPU dưới 25%.)

**Bên kia nghe thấy tiếng vọng của chính họ**
- Do loa ngoài phát tiếng họ và mic thu lại. Bật **Khử tiếng vọng** trong cửa sổ cài đặt.
- Loa của ứng dụng gọi phải trùng với **loa mặc định của Windows** (*Settings → System → Sound → Output*), vì ứng dụng nghe tiếng từ loa đó để khử.
- Vẫn còn nghe thấy: vặn nhỏ loa. **Đeo tai nghe** là hết hẳn.

**Không thấy chấm tròn ở khay hệ thống**
- Bấm mũi tên **^** cạnh đồng hồ. Có thể kéo chấm ra ngoài thanh tác vụ để luôn thấy.
- Chạy lại `NoiseFilter.exe`. Ứng dụng chỉ chạy một bản nên mở thêm cũng không sinh bản thứ hai.

**Windows chặn không cho chạy**
- Màn hình SmartScreen: **Thông tin bổ sung → Vẫn chạy**.
- Phần mềm diệt virus báo nhầm: thêm thư mục NoiseFilter vào danh sách ngoại lệ. Ứng dụng đóng gói bằng PyInstaller nên đôi khi bị báo nhầm.

## 9. Gỡ cài đặt

1. Chuột phải chấm tròn → **Thoát**.
2. Nếu đã bật *Khởi động cùng Windows*: mở cài đặt và bỏ chọn trước khi thoát. Hoặc vào **Task Manager → Startup apps** và tắt **NoiseFilter**.
3. Xoá thư mục NoiseFilter, thư mục `%APPDATA%\noise-filter`, và lối tắt **Noise Filter** ngoài Desktop và trong `%APPDATA%\Microsoft\Windows\Start Menu\Programs`.
4. (Tuỳ chọn) Gỡ VB-Cable: chạy lại `VBCABLE_Setup_x64.exe` bằng quyền quản trị, bấm **Remove Driver**, rồi khởi động lại máy.

## 10. Câu hỏi thường gặp

**Có ghi âm hay gửi giọng tôi đi đâu không?**
Không. Âm thanh chỉ đi từ mic qua bộ lọc vào cáp ảo, ngay trên máy. Khi bật **Khử tiếng vọng**, ứng dụng nghe cả tiếng đang phát ra loa để biết cần bỏ gì khỏi mic. Ứng dụng không kết nối mạng và không lưu âm thanh.

**Có cần mạng không?**
Không. Riêng ứng dụng gọi thì vẫn cần mạng như bình thường.

**Có dùng camera không?**
Không. Ứng dụng chỉ đọc mic.

**Dùng loa laptop được không?**
Được, giữ **Khử tiếng vọng** bật. Đeo tai nghe vẫn tốt hơn, vì không còn tiếng vọng nào, và có thể dùng *Nghe thử*.

**Loa của tôi tên khác, ứng dụng có nhận được không?**
Được, tên gì cũng được: loa laptop, tai nghe Bluetooth, loa màn hình, loa USB… Ứng dụng tự dùng loa mà Windows đang chọn. Bạn đổi loa giữa cuộc gọi thì ứng dụng đổi theo, không cần chỉnh gì.

**Chọn "CABLE Input" làm loa được không?**
Không nên. Đó không phải loa thật mà là đầu vào của "dây cáp ảo" VB-Cable: tiếng chạy vào dây cáp nên bạn **không nghe thấy gì**, và **Khử tiếng vọng** cũng không hoạt động. Vào **Settings → System → Sound → Output** rồi chọn lại loa hoặc tai nghe thật.

**Lỡ đổi tên thiết bị CABLE trong Windows thì sao?**
Ứng dụng tìm dây cáp ảo theo tên, nên đổi tên là nó không nhận ra nữa và báo **Chưa cài VB-Cable** dù bạn đã cài. Vào **Settings → System → Sound**, bấm vào thiết bị đó, chọn **Rename** để đặt lại đúng tên **CABLE Input** (bên phát) và **CABLE Output** (bên mic), rồi thoát và mở lại ứng dụng.

**Ứng dụng gọi đã có khử ồn rồi, cần app này làm gì?**
Khử ồn có sẵn của nhiều ứng dụng (nhất là Zalo, Messenger) yếu với tiếng ồn lớn, liên tục như xe tải hay máy xúc. App này dùng một mô hình AI chuyên lọc tiếng ồn và áp dụng cho mọi ứng dụng cùng lúc.

**Tốn pin không?**
Một chút: khoảng vài % CPU khi chạy. Không gọi thì bấm **Tắt lọc** hoặc **Thoát**.

**Có chạy trên Mac hay Linux không?**
Hiện chỉ hỗ trợ Windows.

---

## 11. Dành cho người phát triển

### Kiến trúc

- **Bộ lọc:** DeepFilterNet3 qua C API của libDF (`models/df.dll`, v0.5.6), gọi bằng `ctypes`. Âm thanh mono 48 kHz, float32, khung 480 mẫu (10 ms).
- **Âm thanh:** `sounddevice` (PortAudio, WASAPI có `auto_convert`). Mic → luồng worker → vòng đệm (`FrameRing`) → **CABLE Input**.
- **Độ bền:**
  - Tự thử lại khi thiếu cáp hoặc mic (mỗi 2 giây).
  - Watchdog phát hiện luồng âm thanh bị treo.
  - Khi bộ lọc lỗi hoặc quá tải thì cho tiếng đi thẳng và tự phục hồi (chờ 10 giây, lần sau gấp đôi).
- **Giao diện:** biểu tượng khay `pystray` chạy trên luồng riêng, cửa sổ cài đặt `tkinter`. Callback của khay đi qua hàng đợi và được xử lý trên luồng tk.
- **Khác:** mutex đảm bảo chỉ chạy một bản; khởi động cùng Windows qua khoá `HKCU\...\Run`.

| Thư mục / file | Nội dung |
|---|---|
| `noise_filter/engine/` | `denoiser.py` (bọc df.dll), `pipeline.py` (lọc từng khung, phục hồi), `engine.py` (luồng, vòng đệm, trạng thái), `echo.py` (khử vọng WebRTC AEC3), `loopback.py` (thu tiếng loa), `devices.py` (tìm mic và CABLE), `smoke.py` |
| `noise_filter/ui/` | `tray.py`, `settings_window.py`, `texts.py` (mọi chữ tiếng Việt), `autostart.py`, `single_instance.py` |
| `noise_filter/app.py` | Điều phối giữa cài đặt và engine, điểm khởi động `run()` |
| `noise_filter/bench.py` | Đo hiệu năng |
| `models/` | `df.dll`, `DeepFilterNet3_onnx.tar.gz`, giấy phép |
| `packaging/`, `noise_filter.spec`, `build.ps1` | Đóng gói PyInstaller |
| `docs/superpowers/` | Thiết kế và kế hoạch triển khai |

### Cài môi trường (Windows, Python 3.12+, phát triển trên 3.14)

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install --require-hashes -r requirements.lock
.\.venv\Scripts\python -m pip install --no-deps -e .
```

`requirements.lock` ghim đúng phiên bản và mã băm SHA-256 của từng thư viện (Windows x64, Python 3.14), nên lần build nào cũng dùng cùng một bộ thư viện và pip từ chối gói bị tráo. `build.ps1` kiểm tra lại file này trước khi build. Muốn nâng thư viện thì sửa phiên bản trong file rồi tạo lại mã băm (`pip download --no-deps -r ...` rồi `pip hash`).

### Chạy

```powershell
.\.venv\Scripts\python -m noise_filter                          # ứng dụng ở khay hệ thống
.\.venv\Scripts\python -m noise_filter --bench 10               # đo CPU/độ trễ trong 10 giây
.\.venv\Scripts\python -m noise_filter.engine.smoke 5 --monitor # chạy engine 5 giây, in thống kê
```

### Test

```powershell
.\.venv\Scripts\python -m pytest
```

### Đóng gói

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Script chạy test rồi PyInstaller, tạo ra `dist\NoiseFilter\` (`NoiseFilter.exe`, `NoiseFilterBench.exe`, `README_VI.txt`) và `dist\NoiseFilter.zip`. Bản build không ký số nên SmartScreen cảnh báo ở lần chạy đầu.

### Build lại `df.dll` (khi cần nâng cấp DeepFilterNet)

Cần Rust (đã dùng rustc 1.100). Chi tiết ở [spike/RESULT.md](spike/RESULT.md).

```bash
git clone --depth 1 --branch v0.5.6 https://github.com/Rikorose/DeepFilterNet.git
cd DeepFilterNet
cargo update -p time      # crate `time` cũ không build được với rustc mới
cargo rustc --release -p deep_filter --features capi --lib --crate-type cdylib
# -> target/release/df.dll : chép vào models/df.dll
#    mô hình: models/DeepFilterNet3_onnx.tar.gz trong cùng repo
```

## 12. Giấy phép

- Mô hình và thư viện **DeepFilterNet** © Hendrik Schröter, giấy phép **MIT / Apache-2.0** (`models/LICENSE-MIT`, `models/LICENSE-APACHE`).
- **pywebrtc-audio** (khử vọng, dựa trên WebRTC của Google) và **PyAudioWPatch** (thu tiếng loa): giấy phép **Apache-2.0**. WebRTC đi kèm dùng giấy phép **BSD-3-Clause**, PortAudio dùng giấy phép **MIT**. Toàn văn nằm trong thư mục `_internal/licenses` của bản đóng gói.
- **VB-Cable** là phần mềm *donationware* của VB-Audio, cài riêng và không đóng gói kèm.
