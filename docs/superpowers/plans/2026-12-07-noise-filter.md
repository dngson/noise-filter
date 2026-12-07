# Noise Filter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Windows tray app that captures the real mic, removes road noise with DeepFilterNet on CPU in real time, and writes clean audio to the VB-Cable virtual mic so any call app can use it.

**Architecture:** An audio engine (capture stream → worker thread running a frame pipeline → output stream to "CABLE Input") is a separate package behind a small control interface; the tray/settings UI only talks to that interface, so the engine can later be swapped for Rust. The pipeline processes 480-sample frames at 48 kHz through a pluggable `Denoiser`, falls back to passthrough on any denoiser error or sustained overrun, and never outputs silence because of a failure.

**Tech Stack:** Python, numpy, sounddevice (PortAudio, WASAPI shared with auto-convert), onnxruntime (DeepFilterNet3 streaming ONNX — confirmed by Task 1), pystray + Pillow (tray), tkinter (settings window), psutil (bench), PyInstaller (zip build), pytest.

**Spec:** `docs/superpowers/specs/2026-12-07-noise-filter-design.md`

## Global Constraints

- Windows 11 only. Models run on CPU only; never require a GPU.
- Sample rate inside the pipeline: 48000 Hz, mono, float32. Frame (hop) size: 480 samples (10 ms).
- Added end-to-end latency (mic in → CABLE Input out) must be ≤ ~100 ms.
- Performance limits are judged on the weaker machine: Intel Core i5-1135G7. App CPU target: < ~25% of total CPU, no dropouts over a 1-hour run.
- Only free models and libraries. No RNNoise mode in this version.
- App never installs drivers. VB-Cable is installed by the user; output device is the playback device whose name contains `CABLE Input`.
- On any processing failure the output switches to passthrough (unfiltered) — the virtual mic must never go silent because of an app error.
- Distribution: unsigned zip folder (PyInstaller onedir) + Vietnamese README. No installer, no auto-update.
- All user-visible UI text is Vietnamese.
- Python: the dev machine has Python 3.14. Use a project venv; if a dependency lacks 3.14 wheels, Task 1 picks the newest Python version that has all wheels and records it in `README.md`.

## Review Focus

1. **Mic unplugged or switched mid-call** — the app must not crash; status shows "no mic", it retries every 2 s and resumes on its own. → test in Task 6.
2. **VB-Cable not installed** — the app starts, shows the install guide with the official link, and does not throw. → test in Task 6 (engine status) and Task 8 (UI text).
3. **Denoiser raises or runs too slow** — output switches to passthrough, status DEGRADED, audio keeps flowing. → tests in Task 4.
4. **App launched twice** — two engines writing to CABLE Input would double the audio; the second launch must exit and focus nothing else. → test in Task 8.
5. **Settings file missing, empty, or corrupt JSON** — app falls back to defaults and overwrites on next save. → test in Task 2.

---

### Task 1: Spike — prove real-time DeepFilterNet streaming on CPU (GO / NO-GO gate)

Throwaway code under `spike/`. No TDD. This task decides the denoiser backend for the rest of the plan.

**Files:**
- Create: `spike/bench_onnx.py`, `spike/RESULT.md`
- Create: `models/` (the chosen model file lands here, e.g. `models/dfn3_streaming.onnx`)

**Interfaces:**
- Produces: a model file in `models/` and, in `spike/RESULT.md`, the exact ONNX input/output names, shapes and dtypes for one streaming step (frame in, state in, attenuation limit in → frame out, state out), plus measured numbers.

- [ ] **Step 1:** `git init`, add `.gitignore` (venv, `__pycache__`, `dist/`, `build/`), commit the spec and this plan.
- [ ] **Step 2:** Create the venv and install `numpy onnxruntime sounddevice soundfile psutil`. If any wheel is missing for Python 3.14, recreate the venv on the newest Python that has them and note it.
- [ ] **Step 3:** Obtain a DeepFilterNet3 **streaming** ONNX model (one call = one 480-sample frame with explicit state tensors). Preferred source: the `torchDF` streaming export in the `grazder/DeepFilterNet` fork of DeepFilterNet; export it in a separate throwaway venv if no prebuilt file is published. Record source URL, commit hash and license (DeepFilterNet is MIT/Apache-2.0) in `RESULT.md`.
- [ ] **Step 4:** `spike/bench_onnx.py`: load the model with onnxruntime (`intra_op_num_threads=1`), feed 60 s of a WAV (any speech+noise recording; record one at the window if none) frame by frame, write the output WAV, print per-frame time p50/p99, real-time factor, process CPU %.
- [ ] **Step 5:** Run on the i7-1165G7 dev machine **and** the i5-1135G7 ThinkBook.
  Expected GO: on the i5, p99 frame time < 5 ms, RTF < 0.5, output WAV audibly removes traffic noise without robotic voice.
- [ ] **Step 6:** Write `RESULT.md`: GO/NO-GO, numbers for both machines, ONNX I/O signature, algorithmic latency of the model (frames of lookahead), and the attenuation-limit input's units and valid range.
- [ ] **Step 7:** If NO-GO: try `libDF` (Rust `deep_filter` crate) behind a small Python binding with the same frame API, re-measure. If that also fails, **stop and report to the user** (spec §7) before any later task.
- [ ] **Step 8:** Commit `spike/`, `models/` (use git LFS only if the model is > 50 MB).

---

### Task 2: Package skeleton + settings

**Files:**
- Create: `pyproject.toml`, `noise_filter/__init__.py`, `noise_filter/config.py`
- Test: `tests/test_config.py`

**Interfaces:**
- Produces:
  - `@dataclass class Settings: input_device: str | None = None; filter_enabled: bool = True; atten_db: float = 40.0; monitor: bool = False; autostart: bool = False`
  - `ATTEN_MIN_DB = 10.0`, `ATTEN_MAX_DB = 100.0` (slider ends: "nhẹ" … "mạnh"; adjust to the range found in Task 1 RESULT.md if it differs)
  - `default_settings_path() -> Path` → `%APPDATA%\noise-filter\settings.json`
  - `load_settings(path: Path) -> Settings`, `save_settings(s: Settings, path: Path) -> None`

- [ ] **Step 1: Write failing tests**

```python
def test_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    save_settings(Settings(input_device="Realtek Mic", atten_db=55.0, autostart=True), p)
    assert load_settings(p) == Settings(input_device="Realtek Mic", atten_db=55.0, autostart=True)

def test_missing_file_gives_defaults(tmp_path):
    assert load_settings(tmp_path / "nope.json") == Settings()

@pytest.mark.parametrize("content", ["", "{not json", "[]", '{"atten_db": "loud"}'])
def test_corrupt_file_gives_defaults(tmp_path, content):
    p = tmp_path / "s.json"; p.write_text(content, encoding="utf-8")
    assert load_settings(p) == Settings()

def test_atten_clamped(tmp_path):
    p = tmp_path / "s.json"; p.write_text('{"atten_db": 500}', encoding="utf-8")
    assert load_settings(p).atten_db == ATTEN_MAX_DB

def test_unknown_keys_ignored(tmp_path):
    p = tmp_path / "s.json"; p.write_text('{"foo": 1, "monitor": true}', encoding="utf-8")
    assert load_settings(p) == Settings(monitor=True)
```

- [ ] **Step 2:** `pytest tests/test_config.py -v` → FAIL (module not found).
- [ ] **Step 3:** Implement. `save_settings` creates the parent folder and writes atomically (write temp file, `os.replace`). Any type mismatch → defaults for the whole file.
- [ ] **Step 4:** `pytest tests/test_config.py -v` → PASS.
- [ ] **Step 5:** Commit `feat: settings load/save`.

---

### Task 3: Denoiser backends

**Files:**
- Create: `noise_filter/engine/__init__.py`, `noise_filter/engine/denoiser.py`
- Test: `tests/test_denoiser.py`

**Interfaces:**
- Consumes: model path and ONNX I/O signature from Task 1 `RESULT.md`; `ATTEN_MIN_DB`, `ATTEN_MAX_DB` from `noise_filter.config` (Task 2).
- Produces:
  - `FRAME = 480`, `SAMPLE_RATE = 48000` (in `noise_filter/engine/__init__.py`)
  - `class Denoiser(Protocol): def process(self, frame: np.ndarray, atten_db: float) -> np.ndarray; def reset(self) -> None` — `frame` is float32 shape `(480,)`, returns float32 shape `(480,)`.
  - `class PassthroughDenoiser` — returns the input unchanged.
  - `class DfOnnxDenoiser(model_path: Path)` — holds the model's streaming state between calls; `reset()` zeroes state.
  - `def model_path() -> Path` — `models/<file>` in dev, `sys._MEIPASS/models/<file>` when frozen.

- [ ] **Step 1: Write failing tests**

```python
def test_passthrough_identity():
    x = np.random.default_rng(0).standard_normal(480).astype(np.float32) * 0.1
    assert np.array_equal(PassthroughDenoiser().process(x, 40.0), x)

def test_df_shape_dtype():
    y = DfOnnxDenoiser(model_path()).process(np.zeros(480, np.float32), 40.0)
    assert y.shape == (480,) and y.dtype == np.float32

def test_df_silence_stays_quiet():
    d = DfOnnxDenoiser(model_path())
    out = np.concatenate([d.process(np.zeros(480, np.float32), 40.0) for _ in range(100)])
    assert np.max(np.abs(out)) < 1e-3

def test_df_reduces_stationary_noise():
    d = DfOnnxDenoiser(model_path()); rng = np.random.default_rng(1)
    noise = (rng.standard_normal(480 * 300) * 0.05).astype(np.float32)
    out = np.concatenate([d.process(f, 100.0) for f in noise.reshape(-1, 480)])
    rms = lambda a: np.sqrt(np.mean(a[480 * 100:] ** 2))   # skip warm-up
    assert 20 * np.log10(rms(out) / rms(noise)) < -10

def test_df_lower_atten_keeps_more_noise():
    # same noise, atten 10 dB vs 100 dB: 10 dB output RMS must be higher
    ...

def test_df_reset_clears_state():
    # process noise, reset(), process zeros → output near zero immediately after warm-up of 5 frames
    ...
```

- [ ] **Step 2:** `pytest tests/test_denoiser.py -v` → FAIL.
- [ ] **Step 3:** Implement with onnxruntime, `SessionOptions.intra_op_num_threads = 1`, CPU provider only. Clamp `atten_db` to `[ATTEN_MIN_DB, ATTEN_MAX_DB]`.
- [ ] **Step 4:** `pytest tests/test_denoiser.py -v` → PASS.
- [ ] **Step 5:** Commit `feat: denoiser backends`.

---

### Task 4: Frame pipeline (bypass, fail-safe, levels, pre-stage slot)

**Files:**
- Create: `noise_filter/engine/pipeline.py`
- Test: `tests/test_pipeline.py`

**Interfaces:**
- Consumes: `Denoiser`, `PassthroughDenoiser`, `FRAME` from Task 3.
- Produces:
  - `class PipelineState(Enum): FILTERING, BYPASS, DEGRADED`
  - `FrameStage = Callable[[np.ndarray], np.ndarray]` — slot for the future echo-cancel stage (spec §5.1c, stage 2). Runs before the denoiser.
  - `class FramePipeline(denoiser: Denoiser, pre_stages: list[FrameStage] = [], budget_ms: float = 10.0, overrun_limit: int = 20, clock: Callable[[], float] = time.perf_counter)`
    - `process(frame: np.ndarray) -> np.ndarray`
    - `enabled: bool` (False → BYPASS, frame returned unchanged), `atten_db: float`
    - `state -> PipelineState`
    - `levels() -> tuple[float, float]` — input and output RMS in dBFS of the last frame, floor −90.0
    - `try_recover() -> None` — resets denoiser and leaves DEGRADED (called by the UI's "Thử lại" action)

- [ ] **Step 1: Write failing tests** (test doubles in `tests/fakes.py`, reused by Tasks 6 and 8: `Halver` multiplies by 0.5; `Recorder(order)` appends `"denoise"` and returns the frame; `Boom` raises)

```python
class Boom:   # Denoiser that raises
    def process(self, f, a): raise RuntimeError("x")
    def reset(self): pass

def test_bypass_returns_input():
    p = FramePipeline(Halver()); p.enabled = False
    x = np.ones(480, np.float32)
    assert np.array_equal(p.process(x), x) and p.state is PipelineState.BYPASS

def test_filtering_uses_denoiser():   # Halver multiplies by 0.5
    p = FramePipeline(Halver())
    assert np.allclose(p.process(np.ones(480, np.float32)), 0.5) and p.state is PipelineState.FILTERING

def test_exception_falls_back_to_passthrough():
    p = FramePipeline(Boom()); x = np.ones(480, np.float32)
    assert np.array_equal(p.process(x), x)
    assert p.state is PipelineState.DEGRADED
    assert np.array_equal(p.process(x), x)        # stays passthrough, no re-raise

def test_sustained_overrun_degrades():
    # fake clock advances 15 ms per process() call, budget 10 ms, overrun_limit 20
    # → after 20 consecutive overruns state is DEGRADED, after 19 it is still FILTERING
    ...

def test_single_overrun_does_not_degrade():
    # one 15 ms frame followed by 2 ms frames → stays FILTERING (counter resets)
    ...

def test_pre_stage_runs_before_denoiser():
    order = []
    p = FramePipeline(Recorder(order), pre_stages=[lambda f: (order.append("pre"), f)[1]])
    p.process(np.zeros(480, np.float32))
    assert order == ["pre", "denoise"]

def test_levels_dbfs():
    p = FramePipeline(Halver()); p.process(np.full(480, 1.0, np.float32))
    i, o = p.levels()
    assert i == pytest.approx(0.0, abs=0.01) and o == pytest.approx(-6.02, abs=0.05)

def test_levels_floor_on_silence():
    p = FramePipeline(Halver()); p.process(np.zeros(480, np.float32))
    assert p.levels() == (-90.0, -90.0)

def test_try_recover_leaves_degraded():
    ...
```

- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement. Output is clipped to [−1, 1].
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: frame pipeline with fail-safe passthrough`.

---

### Task 5: Device discovery

**Files:**
- Create: `noise_filter/engine/devices.py`
- Test: `tests/test_devices.py`

**Interfaces:**
- Produces (all take an optional `query: Callable[[], list[dict]] = sd.query_devices` and `hostapis: Callable = sd.query_hostapis` for tests; only WASAPI devices are returned):
  - `@dataclass(frozen=True) class Device: index: int; name: str`
  - `list_input_devices() -> list[Device]` — excludes any device whose name contains `CABLE`
  - `find_cable_input() -> Device | None` — output device whose name contains `CABLE Input`
  - `default_output_device() -> Device | None`
  - `resolve_input(saved_name: str | None) -> Device | None` — exact name match, else the system default input, else first in list
  - `looks_like_speaker(name: str) -> bool` — case-insensitive match on `speaker`, `loa`, `realtek(r) audio` without `headphone`/`tai nghe`
  - `CABLE_DOWNLOAD_URL = "https://vb-audio.com/Cable/"`

- [ ] **Step 1: Write failing tests** with a fake device list containing: "Microphone (Realtek Audio)" in, "CABLE Output (VB-Audio Virtual Cable)" in, "CABLE Input (VB-Audio Virtual Cable)" out, "Speakers (Realtek(R) Audio)" out, "Headphones (Realtek(R) Audio)" out, and an MME duplicate of the mic.

```python
def test_inputs_exclude_cable_and_non_wasapi(): assert [d.name for d in list_input_devices(q, h)] == ["Microphone (Realtek Audio)"]
def test_find_cable(): assert find_cable_input(q, h).name.startswith("CABLE Input")
def test_find_cable_missing(): assert find_cable_input(q_without_cable, h) is None
def test_resolve_saved_name(): ...
def test_resolve_unknown_falls_back_to_default(): ...
@pytest.mark.parametrize("name,exp", [("Speakers (Realtek(R) Audio)", True), ("Loa ngoài", True),
                                      ("Headphones (Realtek(R) Audio)", False), ("Tai nghe Bluetooth", False)])
def test_looks_like_speaker(name, exp): assert looks_like_speaker(name) is exp
```

- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: device discovery`.

---

### Task 6: Audio engine (the swappable boundary)

**Files:**
- Create: `noise_filter/engine/engine.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Consumes: Tasks 3–5.
- Produces — this is the only API the UI may use (Rust replacement must match it):
  - `class EngineStatus(Enum): FILTERING, BYPASS, DEGRADED, NO_CABLE, NO_MIC, STOPPED`
  - `class AudioEngine(denoiser_factory: Callable[[], Denoiser], stream_factory: StreamFactory = SoundDeviceStreams())`
    - `start(input_name: str | None) -> None`, `stop() -> None`
    - `set_enabled(on: bool)`, `set_atten_db(db: float)`, `set_monitor(on: bool)` (monitor = extra output stream of processed audio to the default output device)
    - `status() -> EngineStatus`, `levels() -> tuple[float, float]`, `current_input() -> str | None`
    - `retry() -> None` (calls `FramePipeline.try_recover`)
  - `class StreamFactory(Protocol)`: `open_input(device: Device, callback) -> Stream`, `open_output(device: Device, callback) -> Stream` — real impl opens `sd.InputStream`/`sd.OutputStream` at 48000 Hz, mono, float32, `blocksize=480`, `extra_settings=sd.WasapiSettings(auto_convert=True)`.

Design decisions:
- Input callback copies frames into a `queue.Queue`; one worker thread runs `FramePipeline.process` and writes into an output ring buffer; output callback reads, filling with zeros on underrun.
- Ring buffer target depth 3 frames; if it exceeds 8 frames (clock drift), drop the oldest frames down to 3.
- Stream error / input device gone → status NO_MIC, close streams, retry `start(current_input)` every 2 s on a timer thread.
- No CABLE Input → status NO_CABLE, retry every 2 s (user may install VB-Cable while the app runs; note VB-Cable usually needs a reboot).

- [ ] **Step 1: Write failing tests** using a fake `StreamFactory` that exposes the callbacks so the test can push frames in and pull frames out synchronously.

```python
def test_frames_flow_through_denoiser(): # push 10 frames of 1.0 with Halver → pulled output (after buffering) is 0.5
def test_status_no_cable(): # fake devices without CABLE Input → start() → status() is NO_CABLE, no exception
def test_status_no_mic_when_input_errors(): # fake input stream raises on open → NO_MIC
def test_reconnects_after_mic_returns(): # fake retry timer fired manually → start succeeds → FILTERING
def test_disable_gives_bypass(): ...
def test_denoiser_exception_gives_degraded_and_audio_continues(): ...
def test_underrun_outputs_zeros_not_exception(): ...
def test_drift_trims_buffer(): # push 20 frames without pulling → buffer depth ≤ 8 after, then 3
def test_stop_closes_all_streams(): ...
```

- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Manual smoke test** — `python -m noise_filter.engine.smoke` (small script in the same module, `if __name__ == "__main__"`): runs the real engine for 30 s; record from "CABLE Output" in Windows Voice Recorder and listen.
- [ ] **Step 6:** Commit `feat: audio engine`.

---

### Task 7: Bench mode and CLI entry

**Files:**
- Create: `noise_filter/bench.py`, `noise_filter/__main__.py`
- Test: `tests/test_bench.py`

**Interfaces:**
- Produces:
  - `run_bench(denoiser: Denoiser, seconds: float = 60.0) -> BenchResult` — feeds white noise at 0.05 RMS frame by frame as fast as possible, measuring per-frame time.
  - `@dataclass class BenchResult: frames: int; p50_ms: float; p99_ms: float; rtf: float; cpu_percent_total: float`
  - `format_result(r: BenchResult) -> str` — Vietnamese, includes PASS/FAIL vs p99 < 5 ms and CPU < 25 %.
  - CLI: `python -m noise_filter` starts the app (Task 8); `python -m noise_filter --bench [seconds]` prints the bench report and exits.

- [ ] **Step 1:** Tests: `run_bench(PassthroughDenoiser(), 1.0).frames == 100`; `format_result` shows "ĐẠT" when p99 < 5 and cpu < 25, else "KHÔNG ĐẠT".
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement (CPU % from `psutil.Process().cpu_percent()` divided by `psutil.cpu_count()`). **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `feat: bench mode`.

---

### Task 8: Tray icon, settings window, autostart, single instance

**Files:**
- Create: `noise_filter/ui/tray.py`, `noise_filter/ui/settings_window.py`, `noise_filter/ui/autostart.py`, `noise_filter/ui/single_instance.py`, `noise_filter/ui/texts.py`, `noise_filter/app.py`
- Test: `tests/test_autostart.py`, `tests/test_single_instance.py`, `tests/test_app.py`

**Interfaces:**
- Consumes: `AudioEngine` API (Task 6), `Settings` (Task 2), `devices.list_input_devices`, `looks_like_speaker`, `default_output_device`, `CABLE_DOWNLOAD_URL` (Task 5).
- Produces:
  - `autostart.set_enabled(on: bool, exe_path: str, key: str = r"Software\Microsoft\Windows\CurrentVersion\Run", value: str = "NoiseFilter")`, `autostart.is_enabled(key=..., value=...) -> bool` — HKCU via `winreg`. The value written is `"<exe_path>"` with quotes.
  - `single_instance.acquire(name: str = "Local\\NoiseFilterSingleInstance") -> bool` — named mutex via `ctypes`; False if already held.
  - `texts.py` — every Vietnamese UI string, including:
    - status: `FILTERING: "Đang lọc"`, `BYPASS: "Đã tắt lọc"`, `DEGRADED: "Lỗi bộ lọc – đang cho tiếng đi thẳng"`, `NO_CABLE: "Chưa cài VB-Cable"`, `NO_MIC: "Không tìm thấy mic"`
    - cable guide: `"Chưa có mic ảo VB-Cable. Tải và cài từ trang chính thức, khởi động lại máy, rồi mở lại app."`
    - monitor warning: `"Bạn đang dùng loa – Nghe thử sẽ gây hú. Hãy cắm tai nghe."`
    - menu: `"Bật lọc"`, `"Tắt lọc"`, `"Cài đặt…"`, `"Thoát"`, `"Thử lại"`
  - `app.App(engine, settings_path)` — `on_change(settings)` applies a changed `Settings` to the engine and saves it. Tray icon colours: green FILTERING, grey BYPASS, orange DEGRADED, red NO_CABLE/NO_MIC (Pillow-drawn 64×64 circles).

Layout (spec §5.2): mic dropdown, filter on/off, attenuation slider "nhẹ … mạnh" (`ATTEN_MIN_DB`…`ATTEN_MAX_DB`), "Nghe thử" checkbox, input/output level bars refreshed every 100 ms, "Khởi động cùng Windows" checkbox, status line, and when NO_CABLE the guide text with a clickable link to `CABLE_DOWNLOAD_URL`. pystray runs detached; tkinter owns the main thread.

- [ ] **Step 1: Write failing tests**

```python
def test_autostart_roundtrip():   # uses key r"Software\noise-filter-test\Run", deleted in teardown
    set_enabled(True, r"C:\x\NoiseFilter.exe", key=TEST_KEY); assert is_enabled(key=TEST_KEY)
    set_enabled(False, "", key=TEST_KEY); assert not is_enabled(key=TEST_KEY)

def test_single_instance_second_acquire_fails():
    name = f"Local\\nf-test-{uuid4()}"
    assert acquire(name) is True
    assert subprocess.run([sys.executable, "-c", f"from noise_filter.ui.single_instance import acquire; import sys; sys.exit(0 if acquire({name!r}) else 1)"]).returncode == 1

def test_app_applies_and_saves_settings(tmp_path):   # FakeEngine records calls
    app = App(FakeEngine(), tmp_path / "s.json")
    app.on_change(Settings(filter_enabled=False, atten_db=70.0))
    assert fake.calls[-2:] == [("set_enabled", False), ("set_atten_db", 70.0)]
    assert load_settings(tmp_path / "s.json").atten_db == 70.0

def test_monitor_on_speaker_warns_and_stays_off():   # default output "Speakers (Realtek(R) Audio)"
    # on_change(monitor=True) → engine.set_monitor not called with True, app.warning == texts.MONITOR_SPEAKER_WARNING
    ...

def test_every_status_has_text_and_colour():
    assert set(STATUS_TEXT) == set(EngineStatus) and set(STATUS_COLOUR) == set(EngineStatus)
```

- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. `__main__` calls `single_instance.acquire()` first; if False, exit 0 silently. **Step 4:** Run → PASS.
- [ ] **Step 5: Manual check:** `python -m noise_filter` — tray icon appears green, settings window opens from the menu, slider changes are audible in "Nghe thử" with headphones, closing the window keeps the tray running, "Thoát" stops audio. Launch a second time → nothing new appears.
- [ ] **Step 6:** Commit `feat: tray app`.

---

### Task 9: Build the zip and Vietnamese README

**Files:**
- Create: `build.ps1`, `noise_filter.spec` (PyInstaller), `README_VI.txt`, `README.md` (dev notes: venv, Python version, how to run tests, how to build)

**Interfaces:**
- Consumes: everything above. Produces `dist/NoiseFilter/NoiseFilter.exe` and `dist/NoiseFilter.zip`.

- [ ] **Step 1:** PyInstaller onedir, windowed (no console), bundle `models/`. The `--bench` flag must still print: build a second console exe `NoiseFilterBench.exe` in the same folder from the same entry point.
- [ ] **Step 2:** `README_VI.txt` covers, in this order: cài VB-Cable (link, khởi động lại máy) → giải nén, chạy `NoiseFilter.exe` → nếu SmartScreen hiện "Windows đã bảo vệ máy tính của bạn" bấm "Thông tin bổ sung" → "Vẫn chạy" → trong Meet/Zoom/Zalo chọn mic "CABLE Output" → nên đeo tai nghe → chạy `NoiseFilterBench.exe` nếu máy bị giật và gửi kết quả.
- [ ] **Step 3:** Run `./build.ps1`. Expected: `dist/NoiseFilter.zip` exists; unzip into a fresh folder on a path with spaces and Vietnamese characters (e.g. `D:\Thử nghiệm\`), run `NoiseFilter.exe` → tray icon appears; run `NoiseFilterBench.exe 10` → report printed.
- [ ] **Step 4:** Commit `build: zip package and README`.

---

### Task 10: Acceptance on both machines (manual, with the user)

**Files:**
- Create: `docs/acceptance-2026-12.md` (results log)

- [ ] **Step 1:** On the i5-1135G7 ThinkBook, from the zip: `NoiseFilterBench.exe 60` → ĐẠT.
- [ ] **Step 2:** Record 2 min from "CABLE Output" while traffic / excavator / boat noise is present, filter on vs off. Expected: those noises nearly gone, voice clear and natural; vendor calls clearly quieter (partial leak accepted).
- [ ] **Step 3:** Call a friend with **headphones** on two different apps (e.g. Meet and Zalo). Expected: they hear no road noise.
- [ ] **Step 4:** Call with **laptop speakers**. Expected: the other side hears no echo of themselves. If they do → log it and **stop**: spec §5.1c stage 2 (own echo cancellation using WASAPI loopback as reference, inserted via `pre_stages`) needs its own plan.
- [ ] **Step 5:** Run the app for 1 hour during a real call on the i5: no dropouts, Task Manager shows app CPU < ~25%.
- [ ] **Step 6:** Unplug and replug a USB/headset mic mid-call → status goes "Không tìm thấy mic", then back to "Đang lọc" within ~2 s of replugging. Set the mic to 44.1 kHz in Windows Sound settings → app still works.
- [ ] **Step 7:** Repeat Steps 1–3 on the i7 dev machine. Commit the log.
