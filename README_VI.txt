LỌC TIẾNG ỒN MIC - HƯỚNG DẪN
============================
(Xem số phiên bản ở tiêu đề cửa sổ cài đặt, hoặc rê chuột lên chấm tròn ở khay.)

Ứng dụng lọc tiếng ồn (xe tải, máy xúc, tàu thuyền, người rao...) khỏi mic
của bạn, cho mọi ứng dụng gọi: Google Meet, Zoom, Zalo, Messenger, Teams,
Discord...
Không dùng camera, không gửi âm thanh đi đâu, chạy hoàn toàn trên máy.
Lưu ý: giọng người khác nói gần mic (người rao, TV) có thể lọt một phần.


1. CÀI VB-CABLE (chỉ làm một lần)
---------------------------------
   - Vào https://vb-audio.com/Cable/
   - Bấm nút "Download" màu cam có logo Windows (gói VBCABLE_Driver_PackXX.zip).
   - Giải nén toàn bộ ra một thư mục (không chạy bên trong file zip).
   - Chuột phải "VBCABLE_Setup_x64.exe" > Run as administrator > Install Driver.
   - KHỞI ĐỘNG LẠI MÁY sau khi cài.
   - Nếu sau khi cài, máy MẤT TIẾNG: vào Settings > System > Sound > Output,
     chọn lại loa hoặc tai nghe thật (đừng để "CABLE Input").


2. CHẠY ỨNG DỤNG
----------------
   - Giải nén NoiseFilter.zip vào một thư mục cố định, ví dụ D:\Apps\NoiseFilter
     (đừng để trong Downloads rồi xoá đi).
   - Chạy "NoiseFilter.exe".
   - Lần chạy đầu, ứng dụng tự tạo lối tắt "Noise Filter" ở Start Menu và
     ngoài Desktop. Từ lần sau chỉ cần bấm Start, gõ "Noise Filter", không
     phải tìm lại thư mục. (Nếu chuyển thư mục đi chỗ khác, chạy exe ở chỗ
     mới một lần, lối tắt sẽ tự trỏ lại.)
   - Nếu Windows hiện "Windows đã bảo vệ máy tính của bạn":
     bấm "Thông tin bổ sung" > "Vẫn chạy".
     (Ứng dụng không có chữ ký số nên Windows cảnh báo, đây là bình thường.)
   - Lần đầu, cửa sổ cài đặt tự mở: chọn mic của bạn ở ô "Mic của bạn".
   - Một chấm tròn xuất hiện ở khay hệ thống (góc phải dưới, cạnh đồng hồ;
     có thể nằm trong mũi tên ^). Bấm đúp vào chấm để mở cài đặt.
   - Đóng cửa sổ (dấu X) không tắt ứng dụng, nó vẫn chạy ở khay hệ thống.
     Bấm lại lối tắt "Noise Filter" thì cửa sổ cài đặt hiện lên lại.
   - Thư mục "_internal" chứa thư viện và mô hình AI: đừng xoá.


3. TRONG ỨNG DỤNG GỌI: CHỌN MIC LÀ "CABLE Output"
-------------------------------------------------
   Loa/tai nghe giữ nguyên như cũ, chỉ đổi MIC.

   - Google Meet : trong cuộc họp, dấu 3 chấm > Cài đặt > Âm thanh > Micrô
   - Zoom        : Cài đặt > Âm thanh > Micrô
                   (nên đặt "Khử tiếng ồn nền" về Thấp)
   - Zalo PC     : trong cuộc gọi, bánh răng / mũi tên cạnh nút mic
   - Messenger   : trong cuộc gọi, Cài đặt > Micrô
   - Teams       : ... > Cài đặt > Thiết bị > Micrô (khử tiếng ồn: Thấp/Tắt)
   - Discord     : Cài đặt người dùng > Giọng nói & Video > Thiết bị đầu vào

   Mẹo: đặt "CABLE Output" làm mic mặc định của Windows
   (Settings > System > Sound > Input) để mọi ứng dụng tự dùng. Khi đó
   phải luôn mở Noise Filter khi gọi, nếu không mic sẽ im lặng.


4. CỬA SỔ CÀI ĐẶT
-----------------
   - Mic của bạn : mic thật cần lọc (KHÔNG chọn CABLE ở đây). Cắm tai nghe
                   mới thì mở lại danh sách để ứng dụng tìm.
   - Bật lọc     : bỏ chọn thì tiếng đi thẳng, không lọc.
   - Mức lọc     : còn ồn thì kéo về "mạnh"; giọng méo/rè thì kéo về "nhẹ".
   - Khử tiếng vọng : bật sẵn. Giữ bật khi dùng loa ngoài để bên kia không
                   nghe lại giọng họ.
   - Nghe thử    : nghe lại giọng đã lọc. CHỈ dùng khi đeo tai nghe.
                   Nếu rút tai nghe ra, Nghe thử tự tắt để tiếng không phát ra loa.
   - Vào / Ra    : thanh mức âm trước và sau khi lọc.
   - Khởi động cùng Windows : tự chạy khi bật máy.


5. MÀU CHẤM TRÒN
----------------
   Xanh lá : Đang lọc - mọi thứ bình thường.
   Xám     : Đã tắt lọc - chuột phải > Bật lọc.
   Cam     : Lỗi bộ lọc, đang cho tiếng đi thẳng (thường do máy quá tải hoặc
             vừa thức dậy từ chế độ ngủ). Tự thử lại sau khoảng 10 giây, hoặc
             chuột phải > Thử lại.
   Đỏ      : Chưa cài VB-Cable (làm bước 1) hoặc Không tìm thấy mic (cắm mic).
   Đưa chuột lên chấm tròn để xem chữ trạng thái.
   Khi gặp lỗi, ứng dụng ghi chi tiết vào file %APPDATA%\noise-filter\log.txt
   (gửi file này kèm khi báo lỗi).


6. XỬ LÝ SỰ CỐ
--------------
   * Người bên kia không nghe thấy gì:
     - Chấm có đang xanh lá không?
     - Mic trong ứng dụng gọi phải là "CABLE Output" (không phải CABLE Input).
     - Mở cài đặt, nói thử: thanh "Vào" phải nhảy. Không nhảy thì chọn lại mic.

   * Vẫn còn ồn: kéo "Mức lọc" về mạnh, để mic gần miệng hơn.

   * Giọng méo, rè, như robot: kéo "Mức lọc" về nhẹ; tắt bớt khử ồn trong
     ứng dụng gọi.

   * Bên kia nghe tiếng vọng của chính họ: bật "Khử tiếng vọng"; loa trong
     ứng dụng gọi phải là loa mặc định của Windows. Vẫn còn thì vặn nhỏ loa
     hoặc đeo tai nghe.

   * Tiếng bị giật, ngắt quãng, hoặc chấm hay chuyển cam:
     - Đóng bớt chương trình nặng, cắm sạc, chọn chế độ "Best performance".
     - Chạy "NoiseFilterBench.exe" trong cùng thư mục, chờ khoảng 1 phút.
       Chụp màn hình kết quả (dòng cuối "Kết quả: ĐẠT / KHÔNG ĐẠT") và gửi
       cho người đưa bạn ứng dụng.

   * Phần mềm diệt virus chặn: thêm thư mục NoiseFilter vào ngoại lệ
     (báo nhầm, thường gặp với ứng dụng đóng gói bằng Python).


7. TẮT VÀ GỠ CÀI ĐẶT
--------------------
   - Tắt: chuột phải chấm tròn > Thoát.
   - Gỡ: bỏ chọn "Khởi động cùng Windows" > Thoát > xoá thư mục NoiseFilter,
     thư mục %APPDATA%\noise-filter và lối tắt "Noise Filter" ở Desktop và
     Start Menu (thư mục %APPDATA%\Microsoft\Windows\Start Menu\Programs).
   - Gỡ VB-Cable (nếu muốn): chạy lại VBCABLE_Setup_x64.exe bằng quyền
     quản trị > Remove Driver > khởi động lại máy.
