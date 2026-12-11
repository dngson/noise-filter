# Echo Cancellation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người bên kia không nghe lại tiếng của chính họ khi người dùng gọi bằng loa ngoài.

**Architecture:** Thu tiếng đang phát ở loa mặc định bằng WASAPI loopback làm tham chiếu, cho mic đi qua bộ khử vọng WebRTC (AEC3) trong luồng worker của `AudioEngine`, trước `FramePipeline`. Mọi lỗi ở nhánh này chỉ làm mic đi thẳng.

**Tech Stack:** Python 3.14, numpy, sounddevice, `pywebrtc-audio==0.2.0`, `PyAudioWPatch==0.2.12.9`, ctypes, tkinter, pytest.

**Spec:** `docs/superpowers/specs/2026-12-11-echo-cancellation-design.md`

## Global Constraints

- Làm trong worktree `.worktrees/echo-cancellation`, branch `feat/echo-cancellation`. Không merge, không push, không đổi `__version__`.
- Dùng `.venv` riêng của worktree (`python -m venv .venv`, cài theo README), không cài vào `.venv` của thư mục chính.
- Âm thanh mono 48 kHz float32, khung 480 mẫu.
- Thư viện mới ghim phiên bản và SHA-256 trong `requirements.lock`.
- Chỉ bật khử vọng của WebRTC; không bật `noise_suppression`, `auto_gain_control`.
- Công tắc "Khử tiếng vọng" mặc định bật, độc lập với công tắc lọc ồn.
- Lỗi ở khử vọng không bao giờ làm mic ảo im lặng.
- Âm thanh loa không được ghi ra đĩa hay gửi đi.
- Dưới 5 ms mỗi khung, CPU dưới 25%.
- Chữ trên giao diện bằng tiếng Việt, nằm trong `noise_filter/ui/texts.py`.

## Review Focus

1. Loa không phát gì (loopback không trả dữ liệu): tham chiếu là số 0, giọng người dùng giữ nguyên. (Task 2)
2. Loa mặc định là `CABLE Input`: không dùng làm tham chiếu, nếu không app tự khử giọng người dùng. (Task 2)
3. Không mở được loopback (không có thiết bị phát, driver từ chối): mic vẫn ra cáp, hiện cảnh báo. (Task 3)
4. Đổi loa mặc định giữa cuộc gọi: tham chiếu chuyển sang loa mới. (Task 3)
5. Tham chiếu dồn lại do lệch đồng hồ: bộ đệm bị cắt bớt, độ trễ không tăng mãi. (Task 2)

---

### Task 1: Bộ khử vọng và thư viện

**Files:**
- Create: `noise_filter/engine/echo.py`, `tests/test_echo.py`
- Modify: `pyproject.toml`, `requirements.lock`

**Interfaces:**
- Produces: `class WebRtcEchoCanceller` với `process(mic: np.ndarray, ref: np.ndarray) -> np.ndarray` (cả hai 480 mẫu float32, trả 480 mẫu float32) và `reset() -> None`.

- [ ] **Step 1:** Thêm `pywebrtc-audio` và `PyAudioWPatch` vào `dependencies`; thêm hai dòng ghim kèm hash (`pip download --no-deps` rồi `pip hash`) vào `requirements.lock`; cài vào `.venv` của worktree bằng `--require-hashes`.
- [ ] **Step 2:** Viết test với tiếng vọng giả lập

```python
def test_removes_delayed_copy_of_reference():
    rng = np.random.default_rng(1)
    far = (rng.standard_normal(48000 * 8) * 0.1).astype(np.float32)
    mic = np.concatenate((np.zeros(1440, np.float32), far[:-1440])) * np.float32(0.3)   # 30 ms
    ec = WebRtcEchoCanceller()
    out = np.concatenate([ec.process(mic[i:i+480], far[i:i+480]) for i in range(0, len(far), 480)])
    tail = slice(48000 * 4, None)
    assert db(out[tail]) < db(mic[tail]) - 30

def test_silent_reference_keeps_voice():
    # tín hiệu giống giọng nói (sóng 300 Hz điều biên), ref toàn 0
    assert abs(db(out[tail]) - db(mic[tail])) < 3
```

- [ ] **Step 3:** Chạy `.venv\Scripts\python.exe -m pytest tests/test_echo.py -q`, mong đợi FAIL (chưa có module).
- [ ] **Step 4:** Viết `WebRtcEchoCanceller` bọc `pywebrtc_audio.AudioProcessor(sample_rate=48000, echo_cancellation=True)`; `process` làm sạch NaN và clip về [-1, 1] như `DfNativeDenoiser`.
- [ ] **Step 5:** Chạy lại test, mong đợi PASS. Commit `feat: WebRTC echo canceller wrapper (#1)`.

### Task 2: Thu tiếng loa

**Files:**
- Create: `noise_filter/engine/loopback.py`, `tests/test_loopback.py`

**Interfaces:**
- Produces:
  - `class ReferenceBuffer`: `push(samples: np.ndarray) -> None`, `pull() -> np.ndarray` (đúng 480 mẫu, thiếu thì bù 0), `clear() -> None`, `__len__` (số mẫu đang chờ). Quá 9600 mẫu (200 ms) thì cắt còn 1440.
  - `to_mono_48k(data: np.ndarray, channels: int, rate: int) -> np.ndarray` (data xen kẽ float32).
  - `open_loopback(on_audio: Callable[[np.ndarray], None]) -> Stream` (có `close()`); `on_audio` nhận mono 48 kHz. Raise `OSError` khi không có loopback hoặc loa mặc định có "CABLE" trong tên.
  - `default_render_id() -> str | None`: id loa mặc định hiện tại của Windows (ctypes, `IMMDeviceEnumerator.GetDefaultAudioEndpoint`), `None` nếu hỏi không được.

- [ ] **Step 1:** Test

```python
def test_empty_buffer_gives_silence():
    assert np.array_equal(ReferenceBuffer().pull(), np.zeros(480, np.float32))

def test_backlog_is_trimmed_keeping_newest():
    b = ReferenceBuffer()
    b.push(np.arange(12000, dtype=np.float32))
    assert len(b) == 1440
    assert b.pull()[0] == 12000 - 1440

def test_stereo_44k_becomes_mono_48k():
    x = np.tile(np.array([0.2, 0.4], np.float32), 441)
    y = to_mono_48k(x, 2, 44100)
    assert len(y) == 480 and np.allclose(y, 0.3, atol=1e-6)

def test_cable_as_default_speaker_is_refused(fake_pyaudio):
    fake_pyaudio.default_name = "CABLE Input (VB-Audio Virtual Cable) [Loopback]"
    with pytest.raises(OSError):
        open_loopback(lambda a: None)
```

- [ ] **Step 2:** Chạy `pytest tests/test_loopback.py -q`, mong đợi FAIL.
- [ ] **Step 3:** Viết module. `open_loopback` tạo `pyaudiowpatch.PyAudio()` mới mỗi lần (để đọc lại danh sách thiết bị), dùng `get_default_wasapi_loopback()`, mở ở tần số và số kênh gốc của thiết bị, chế độ callback; `close()` đóng stream rồi `terminate()`.
- [ ] **Step 4:** Test PASS. Commit `feat: capture speaker audio as echo reference (#1)`.

### Task 3: Ghép vào engine

**Files:**
- Modify: `noise_filter/engine/engine.py`, `tests/test_engine.py`, `tests/fakes.py`

**Interfaces:**
- Consumes: `WebRtcEchoCanceller`, `ReferenceBuffer`, `open_loopback`, `default_render_id`.
- Produces: `AudioEngine(..., echo_factory=WebRtcEchoCanceller, loopback=open_loopback, render_id=default_render_id)`, `set_echo_cancel(on: bool) -> None`, `echo_failed() -> bool` (True khi đang bật mà không khử được). Khi test truyền `query=`, ba mặc định này là `None` (tắt), giống cách `refresh` đang làm.

- [ ] **Step 1:** Test, dùng `FakeEcho` (trả `mic - ref`) và `FakeLoopback` trong `tests/fakes.py`:
  - `test_echo_is_removed_before_denoiser`: ref = 0.25, mic = 1.0, denoiser `Halver` → cáp ra 0.375.
  - `test_echo_runs_with_noise_filter_off`: `set_enabled(False)` → cáp ra 0.75.
  - `test_echo_off_leaves_mic_alone`: `set_echo_cancel(False)` → loopback đã đóng, cáp ra 0.5.
  - `test_loopback_failure_keeps_mic_flowing`: loopback raise `OSError` → cáp ra 0.5, `echo_failed()` là True, `status()` vẫn FILTERING.
  - `test_canceller_crash_keeps_mic_flowing`: `process` raise → như trên.
  - `test_new_default_speaker_reopens_loopback`: đổi giá trị `render_id` trả về, chờ qua chu kỳ kiểm tra → loopback cũ đóng, cái mới mở.
- [ ] **Step 2:** Chạy `pytest tests/test_engine.py -q`, các test mới FAIL.
- [ ] **Step 3:** Cài đặt. Mở/đóng loopback cùng các stream khác (`_open`, `_close_streams`). Trong `_work`, gọi `echo.process(frame, ref.pull())` trước `pipeline.process`, trong `try` riêng. Cứ 2 s (hằng `ECHO_CHECK_S`, test chỉnh được) so `render_id()`, khác thì mở lại loopback; đang lỗi thì cũng thử lại theo chu kỳ này.
- [ ] **Step 4:** Toàn bộ `pytest -q` PASS. Commit `feat: cancel speaker echo before noise filter (#1)`.

### Task 4: Cài đặt và giao diện

**Files:**
- Modify: `noise_filter/config.py`, `noise_filter/app.py`, `noise_filter/ui/settings_window.py`, `noise_filter/ui/texts.py`, `tests/fakes.py`, `tests/test_config.py`, `tests/test_app.py`, `tests/test_settings_window.py`

**Interfaces:**
- Consumes: `set_echo_cancel`, `echo_failed`.
- Produces: `Settings.echo_cancel: bool = True`.

- [ ] **Step 1:** Test: file cài đặt cũ không có khoá này → `echo_cancel is True`; `App.start()` gọi `("set_echo_cancel", True)`; gạt công tắc lưu `False`; `echo_failed()` True thì cửa sổ hiện dòng cảnh báo, False thì ẩn.
- [ ] **Step 2:** Chạy test, FAIL.
- [ ] **Step 3:** Thêm thẻ mới giữa "Lọc tiếng ồn" và "Nghe thử", kiểu như `_build_monitor`: tiêu đề `Khử tiếng vọng`, gợi ý `Dùng khi bật loa ngoài.`, cảnh báo `Không nghe được tiếng loa nên chưa khử vọng được. Hãy đeo tai nghe.` cập nhật trong `_tick`.
- [ ] **Step 4:** `pytest -q` PASS. Commit `feat: echo cancellation switch in settings (#1)`.

### Task 5: Đo trên máy thật, đóng gói, tài liệu

**Files:**
- Modify: `noise_filter.spec`, `README.md`, `README_VI.txt`, `CHANGELOG.md`

- [ ] **Step 1:** Viết script đo tạm (ngoài repo): chạy `AudioEngine` thật, phát giọng mẫu 12 s ra loa, thu từ `CABLE Output`; chạy hai lần, khử vọng tắt và bật. Mong đợi: khi bật, mức RMS từ giây thứ 5 dưới -73 dBFS. Không đạt thì thử `stream_delay_ms` (0, 40, 80, 120); vẫn không đạt thì dừng và báo người dùng số đo được.
- [ ] **Step 2:** Chạy `powershell -ExecutionPolicy Bypass -File .\build.ps1`; chạy exe trong `dist`, kiểm tra `log.txt` không có lỗi import. Thiếu module thì thêm vào `hiddenimports`.
- [ ] **Step 3:** Cập nhật README (mục sự cố "Bên kia nghe thấy tiếng vọng", bảng cửa sổ cài đặt, giấy phép hai thư viện), README_VI.txt, CHANGELOG mục `[Chưa phát hành]`.
- [ ] **Step 4:** `pytest -q` PASS. Commit `docs: echo cancellation (#1)`.
- [ ] **Step 5:** Người dùng thử: ghi âm vừa phát video vừa nói (giọng phải rõ) và gọi thật bằng loa ngoài.
