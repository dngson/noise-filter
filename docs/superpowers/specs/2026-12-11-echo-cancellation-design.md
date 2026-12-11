# Thiết kế: Khử tiếng vọng khi dùng loa ngoài

Ngày: 2026-12-11 · Issue: [#1](https://github.com/dngson/noise-filter/issues/1) · Branch: `feat/echo-cancellation` (chưa merge)

## 1. Mục đích

Khi gọi bằng loa ngoài, tiếng người bên kia phát ra loa, mic thu lại và gửi ngược về cho họ. Cần khử phần đó mà vẫn giữ giọng người dùng.

Đo ngày 2026-12-11 trên loa và mic laptop, mức lọc 42 dB: lúc loa phát giọng nói, tiếng ra sau bộ lọc ồn còn -33,0 dBFS (mic gốc -29,4); lúc im lặng là -80,9 dBFS. Bộ lọc ồn không khử được vọng.

## 2. Mục tiêu / Không làm / Thất bại nếu

**Mục tiêu**
- Người bên kia không nghe lại tiếng của chính họ khi người dùng dùng loa ngoài.
- Dùng được với mọi app gọi, không phải cài đặt gì thêm.

**Không làm**
- Không khử vọng khi app gọi phát tiếng ra thiết bị khác loa mặc định của Windows.
- Không dùng phần lọc ồn và tự chỉnh âm lượng của WebRTC (lọc ồn vẫn là DeepFilterNet).
- Không merge, không phát hành bản mới.

**Thất bại nếu**
- Giọng người dùng bị mất chữ hoặc méo rõ khi hai bên nói cùng lúc.
- Phần khử vọng lỗi làm mic ảo im lặng.
- Người đeo tai nghe thấy giọng mình tệ hơn trước.

## 3. Ràng buộc

- Âm thanh mono 48 kHz, khung 10 ms, như hiện tại.
- Thư viện mới ghim phiên bản và mã băm trong `requirements.lock`, và phải đóng gói được vào bản zip.
- Cùng giới hạn hiệu năng cũ: dưới 5 ms mỗi khung, CPU dưới 25%.

## 4. Các hướng đã cân nhắc

| Hướng | Được | Mất |
|---|---|---|
| **A. Bộ khử vọng WebRTC (ĐÃ CHỌN)** | Giữ giọng 48 kHz, dùng được với mọi app gọi | Thêm 2 thư viện |
| B. Bộ khử vọng có sẵn của Windows | Không thêm thư viện khử vọng | Phải viết lại phần thu mic; giọng ra tần số thấp hơn |
| C. Tự viết thuật toán | Không phụ thuộc ai | Khó đạt chất lượng đủ dùng |

Người dùng chọn **A**.

## 5. Thiết kế

```
Loa mặc định ──(thu lại: WASAPI loopback, PyAudioWPatch)──┐ tín hiệu tham chiếu
                                                          ▼
Mic thật ──► Khử vọng (WebRTC, pywebrtc-audio) ──► Lọc ồn (DeepFilterNet) ──► CABLE Input
```

- Khử vọng chạy **trước** lọc ồn.
- Công tắc **Khử tiếng vọng**, mặc định **bật**, lưu trong cài đặt. Độc lập với công tắc lọc ồn: tắt lọc ồn thì vẫn khử vọng.
- Loa không phát gì thì tham chiếu là im lặng.
- Đổi loa mặc định (cắm/rút tai nghe) thì phần thu loa chuyển theo, không cần mở lại app.
- Không thu được loa, hoặc thư viện lỗi: mic đi tiếp như chưa có khử vọng, cửa sổ cài đặt hiện một dòng cảnh báo. Không bao giờ làm mic ảo im lặng.
- Âm thanh loa chỉ dùng để khử vọng, không lưu, không gửi đi.

## 6. Tiêu chí thành công

- Chạy lại bài đo ở mục 1: đoạn loa phát, sau vài giây đầu, giảm ít nhất 40 dB so với -33 dBFS (tức dưới -73 dBFS, gần như không nghe thấy).
- Người dùng nghe bản ghi lúc vừa nói vừa phát video: giọng vẫn rõ.
- Gọi thử bằng loa ngoài: bên kia không nghe vọng.
- Test cũ vẫn đạt; có test tự động cho phần khử vọng và trường hợp lỗi.

## 7. Rủi ro

- Tiếng loa và tiếng mic lệch thời gian hoặc trôi đồng hồ làm khử vọng kém. Cần đo trên máy thật sớm.
- `pywebrtc-audio` còn mới (0.2.0). Nếu không đạt tiêu chí, dừng lại và hỏi người dùng.
- Trên `main` đang có thay đổi chưa commit sửa cùng một số file (`app.py`, `settings_window.py`, `texts.py`); lúc merge có thể xung đột.

## 8. Để người xây dựng quyết định

Cấu trúc mã, bộ đệm, cách canh độ trễ, cách phát hiện loa mặc định đổi, câu chữ cảnh báo.

## 9. Quyết định do Claude đề xuất

Công tắc mặc định bật; khử vọng độc lập với lọc ồn; hành vi khi lỗi. Mốc giảm 40 dB do người dùng yêu cầu nâng (đề xuất ban đầu 20 dB).
