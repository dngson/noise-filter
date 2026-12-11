"""AudioEngine: mic -> echo canceller -> FramePipeline -> VB-Cable (+ optional monitor).
The only API the UI uses."""
from __future__ import annotations

import queue
import threading
import time
from collections import deque
from enum import Enum
from typing import Any, Callable, Protocol

import numpy as np

from noise_filter.engine import FRAME, SAMPLE_RATE
from noise_filter.engine import devices as dev
from noise_filter.engine.devices import Device
from noise_filter.engine.denoiser import Denoiser
from noise_filter.engine.echo import EchoCanceller, WebRtcEchoCanceller
from noise_filter.engine.loopback import Capture, ReferenceBuffer, default_render_id, open_loopback
from noise_filter.engine.pipeline import FramePipeline, PipelineState

RETRY_S = 2.0
TARGET_DEPTH = 3
MAX_DEPTH = 8
MAX_QUEUED = 50   # input blocks waiting for the worker (~0.5 s); older audio is useless
ECHO_CHECK_S = 2.0   # how often to look for a new default speaker, or retry a failed capture


class EngineStatus(Enum):
    FILTERING = "filtering"
    BYPASS = "bypass"
    DEGRADED = "degraded"
    NO_CABLE = "no_cable"
    NO_MIC = "no_mic"
    STOPPED = "stopped"


class Stream(Protocol):
    def close(self) -> None: ...


class StreamFactory(Protocol):
    def open_input(self, device: Device, callback, on_finished: Callable[[], None]) -> Stream: ...
    def open_output(self, device: Device, callback, on_finished: Callable[[], None]) -> Stream: ...


class SoundDeviceStreams:
    """Real streams: 48 kHz mono float32, 480-sample blocks, WASAPI auto-convert."""

    def _open(self, cls, device, callback, on_finished):
        import sounddevice as sd
        s = cls(device=device.index, samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                blocksize=FRAME, callback=callback, finished_callback=on_finished,
                extra_settings=sd.WasapiSettings(auto_convert=True))
        try:
            s.start()
        except Exception:
            s.close()
            raise
        return s

    def open_input(self, device, callback, on_finished):
        import sounddevice as sd
        return self._open(sd.InputStream, device, callback, on_finished)

    def open_output(self, device, callback, on_finished):
        import sounddevice as sd
        return self._open(sd.OutputStream, device, callback, on_finished)


class _FailedDenoiser:
    """Stands in when the real denoiser cannot be created: the pipeline degrades to passthrough."""

    def process(self, frame, atten_db):
        raise RuntimeError("denoiser unavailable")

    def reset(self):
        pass


class FrameRing:
    """Output buffer: primes to TARGET_DEPTH, trims to TARGET_DEPTH above MAX_DEPTH, zeros on underrun."""

    def __init__(self):
        self._q: deque[np.ndarray] = deque()
        self._lock = threading.Lock()
        self._primed = False
        self.underruns = 0   # dropouts after audio had started (diagnostics for clock drift)
        self.trims = 0

    def push(self, frame: np.ndarray) -> None:
        with self._lock:
            self._q.append(frame)
            if len(self._q) > MAX_DEPTH:
                self.trims += 1
                while len(self._q) > TARGET_DEPTH:
                    self._q.popleft()

    def pull_into(self, out: np.ndarray) -> None:
        with self._lock:
            if not self._primed and len(self._q) >= TARGET_DEPTH:
                self._primed = True
            if self._primed and self._q:
                frame = self._q.popleft()
                n = min(len(frame), len(out))
                out[:n] = frame[:n]
                out[n:] = 0
            else:
                if self._primed:
                    self.underruns += 1
                self._primed = False
                out[:] = 0

    def clear(self) -> None:
        with self._lock:
            self._q.clear()
            self._primed = False

    def __len__(self) -> int:
        with self._lock:
            return len(self._q)


def _default_schedule(delay: float, fn: Callable[[], None]) -> Any:
    t = threading.Timer(delay, fn)
    t.daemon = True
    t.start()
    return t


class AudioEngine:
    def __init__(self, denoiser_factory: Callable[[], Denoiser],
                 stream_factory: StreamFactory | None = None, *,
                 query: Callable | None = None, hostapis: Callable | None = None,
                 schedule: Callable[[float, Callable[[], None]], Any] = _default_schedule,
                 stall_s: float = 1.5, refresh: Callable[[], None] | None = None,
                 hang_s: float = 1.0,
                 echo_factory: Callable[[], EchoCanceller] | None = None,
                 loopback: Callable[[Callable[[np.ndarray], None]], Capture] | None = None,
                 render_id: Callable[[], str | None] | None = None):
        self._factory = denoiser_factory
        if refresh is None:   # injected device lists come with nothing to refresh
            refresh = dev.refresh if query is None else (lambda: None)
        self._refresh = refresh
        if query is None:     # real devices: use the real speaker capture too
            echo_factory = echo_factory or WebRtcEchoCanceller
            loopback = loopback or open_loopback
            render_id = render_id or default_render_id
        self._echo_factory = echo_factory
        self._loopback = loopback
        self._render_id = render_id or (lambda: None)
        self._streams = stream_factory or SoundDeviceStreams()
        self._dev_kw = {k: v for k, v in (("query", query), ("hostapis", hostapis)) if v is not None}
        self._schedule = schedule
        self._stall_s = stall_s
        self._hang_s = hang_s
        self._lock = threading.RLock()
        self._denoiser: Denoiser | None = None
        self._pipeline: FramePipeline | None = None
        self._enabled = True
        self._atten = 40.0
        self._monitor = False
        self._monitor_target: str | None = None   # the output the user turned the monitor on for
        self._monitor_dropped = False
        self._running = False
        self._want: str | None = None
        self._current: str | None = None
        self._fault: EngineStatus | None = None
        self._retry_pending = False
        self._generation = 0
        self._in = None
        self._out = None
        self._mon = None
        self._q: queue.Queue = queue.Queue(maxsize=MAX_QUEUED)
        self._cable_ring = FrameRing()
        self._mon_ring = FrameRing()
        self._worker: threading.Thread | None = None
        self._last_frame = 0.0
        self._processed = 0
        self._busy_since = 0.0   # when the worker entered the denoiser; 0 when not in it
        self._echo_on = True
        self._echo: EchoCanceller | None = None
        self._capture: Capture | None = None
        self._reference = ReferenceBuffer()
        self._speaker: str | None = None   # default speaker when the capture was opened
        self._capture_failed = False
        self._echo_crashed = False
        self._echo_checked = 0.0
        self._watch_stop: threading.Event | None = None

    # ---- public API -------------------------------------------------------
    def start(self, input_name: str | None) -> None:
        with self._lock:
            self._want = input_name
            self._running = True
            self._ensure_pipeline()
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._work, name="nf-worker", daemon=True)
                self._worker.start()
            if self._watch_stop is None:
                self._watch_stop = threading.Event()
                threading.Thread(target=self._watch_echo, args=(self._watch_stop,),
                                 name="nf-echo", daemon=True).start()
            self._open()

    def stop(self) -> None:
        with self._lock:
            self._running = False
            self._generation += 1
            if self._watch_stop is not None:
                self._watch_stop.set()
                self._watch_stop = None
            self._close_streams()
            self._fault = None
            worker, self._worker = self._worker, None
        if worker is not None:
            worker.join(timeout=2.0)

    def set_enabled(self, on: bool) -> None:
        self._enabled = bool(on)
        if self._pipeline:
            self._pipeline.enabled = self._enabled

    def set_atten_db(self, db: float) -> None:
        self._atten = float(db)
        if self._pipeline:
            self._pipeline.atten_db = self._atten

    def set_monitor(self, on: bool) -> None:
        """Turning it on pins the monitor to today's default output: if Windows later switches the
        default (headphones unplugged -> speakers), the monitor turns itself off instead of following."""
        with self._lock:
            if on and not self._monitor:
                try:
                    out = dev.default_output_device(**self._dev_kw)
                except Exception:
                    out = None
                self._monitor_target = out.name if out else None
            self._monitor = bool(on)
            if not on:
                self._monitor_target = None
            if self._out is None:
                return
            if on and self._mon is None:
                self._open_monitor()
            elif not on and self._mon is not None:
                self._safe_close(self._mon)
                self._mon = None

    def set_echo_cancel(self, on: bool) -> None:
        with self._lock:
            self._echo_on = bool(on)
            if not on:
                self._close_echo()
                self._capture_failed = self._echo_crashed = False
            elif self._in is not None and self._capture is None:
                self._open_echo()

    def echo_failed(self) -> bool:
        """True while echo cancellation is on but the mic is going out without it."""
        return self._echo_on and self._running and (self._capture_failed or self._echo_crashed)

    def take_monitor_dropped(self) -> bool:
        """True once after the monitor turned itself off because the default output changed."""
        dropped, self._monitor_dropped = self._monitor_dropped, False
        return dropped

    def status(self) -> EngineStatus:
        if not self._running:
            return EngineStatus.STOPPED
        if self._fault is not None:
            return self._fault
        if self._hung():
            return EngineStatus.DEGRADED
        state = self._pipeline.state if self._pipeline else PipelineState.DEGRADED
        return {PipelineState.FILTERING: EngineStatus.FILTERING,
                PipelineState.BYPASS: EngineStatus.BYPASS,
                PipelineState.DEGRADED: EngineStatus.DEGRADED}[state]

    def levels(self) -> tuple[float, float]:
        return self._pipeline.levels() if self._pipeline else (-90.0, -90.0)

    def current_input(self) -> str | None:
        return self._current

    def retry(self) -> None:
        with self._lock:
            if isinstance(self._denoiser, _FailedDenoiser):
                self._denoiser = None
                self._ensure_pipeline(force=True)
            elif self._pipeline:
                self._pipeline.request_recover()   # the worker resets the denoiser, never this thread
            if self._running and self._fault is not None:
                self._open()

    def refresh_devices(self) -> list[str]:
        """Re-read the device list (new headsets, VB-Cable just installed) and return the mic names.
        Streams are closed and reopened around it, so audio skips briefly."""
        with self._lock:
            self._close_streams()
            try:
                self._refresh()
            except Exception:
                pass
            if self._running:
                self._open(refresh=False)
            try:
                return [d.name for d in dev.list_input_devices(**self._dev_kw)]
            except Exception:
                return []

    # diagnostics (tests, bench)
    def ring_stats(self) -> tuple[int, int]:
        """(underruns, trims) of the cable buffer since start."""
        return self._cable_ring.underruns, self._cable_ring.trims

    def buffered_frames(self) -> int:
        return len(self._cable_ring)

    def processed_frames(self) -> int:
        return self._processed

    # ---- internals --------------------------------------------------------
    def _ensure_pipeline(self, force: bool = False) -> None:
        if self._denoiser is None:
            try:
                self._denoiser = self._factory()
            except Exception:
                self._denoiser = _FailedDenoiser()
        if self._pipeline is None or force:
            self._pipeline = FramePipeline(self._denoiser)
            self._pipeline.enabled = self._enabled
            self._pipeline.atten_db = self._atten

    def _open(self, refresh: bool = True) -> None:
        self._close_streams()
        self._retry_pending = False
        try:
            if refresh and self._fault is not None:   # the device that failed may have changed
                self._refresh()
            cable = dev.find_cable_input(**self._dev_kw)
            mic = dev.resolve_input(self._want, **self._dev_kw) if cable is not None else None
        except Exception:
            return self._fail(self._fault or EngineStatus.NO_MIC)
        if cable is None:
            return self._fail(EngineStatus.NO_CABLE)
        if mic is None:
            return self._fail(EngineStatus.NO_MIC)
        gen = self._generation
        try:
            self._out = self._streams.open_output(cable, self._on_cable_out, lambda: self._on_finished(gen, EngineStatus.NO_CABLE))
        except Exception:
            return self._fail(EngineStatus.NO_CABLE)
        try:
            self._in = self._streams.open_input(mic, self._on_input, lambda: self._on_finished(gen, EngineStatus.NO_MIC))
        except Exception:
            return self._fail(EngineStatus.NO_MIC)
        self._current = mic.name
        self._fault = None
        self._last_frame = time.monotonic()
        if self._monitor:
            self._open_monitor()
        if self._echo_on:
            self._open_echo()

    def _open_echo(self) -> None:
        """Start capturing the speakers. On failure the mic simply goes through untouched."""
        self._close_echo()
        if self._loopback is None or self._echo_factory is None:
            return
        self._echo_checked = time.monotonic()
        try:
            self._speaker = self._render_id()
            echo = self._echo_factory()
            self._capture = self._loopback(self._reference.push)
        except Exception:
            self._capture_failed = True
            return
        self._capture_failed = False
        self._echo = echo

    def _close_echo(self) -> None:
        self._echo = None
        capture, self._capture = self._capture, None
        if capture is not None:
            self._safe_close(capture)
        self._reference.clear()

    def _watch_echo(self, stop: threading.Event) -> None:
        """Opening a capture takes up to a few hundred ms, far more than the cable buffer
        holds, so it is never done on the audio worker."""
        while not stop.wait(min(0.1, ECHO_CHECK_S)):
            try:
                self._check_echo()
            except Exception:
                pass

    def _check_echo(self) -> None:
        if time.monotonic() - self._echo_checked < ECHO_CHECK_S:
            return
        with self._lock:
            if not (self._running and self._echo_on and self._in is not None):
                return
            self._echo_checked = time.monotonic()
            speaker = self._render_id()
            moved = speaker is not None and speaker != self._speaker
            dead = self._capture is not None and not self._capture.is_alive()
            if moved or dead or self._echo is None:
                self._open_echo()

    def _cancel_echo(self, frame: np.ndarray) -> np.ndarray:
        echo = self._echo
        if echo is None:
            return frame
        reference = self._reference.pull()
        if self._mon is not None:   # the speakers are playing this very voice back
            return frame
        try:
            out = echo.process(frame, reference)
        except Exception:
            self._echo = None
            self._echo_crashed = True
            return frame
        self._echo_crashed = False
        return out

    def _open_monitor(self) -> None:
        out = dev.default_output_device(**self._dev_kw)
        if out is None or "CABLE" in out.name:   # never echo the call into itself
            return
        if out.name != self._monitor_target:     # e.g. headphones gone, speakers now default
            self._monitor = False
            self._monitor_target = None
            self._monitor_dropped = True
            return
        self._mon_ring.clear()
        try:
            self._mon = self._streams.open_output(out, self._on_monitor_out, lambda: None)
        except Exception:
            self._mon = None

    def _fail(self, status: EngineStatus) -> None:
        self._close_streams()
        self._fault = status
        if self._running and not self._retry_pending:
            self._retry_pending = True
            gen = self._generation
            self._schedule(RETRY_S, lambda: self._retry_from_timer(gen))

    def _retry_from_timer(self, gen: int) -> None:
        with self._lock:
            if self._running and gen == self._generation:
                try:
                    self._open()
                except Exception:
                    self._fail(self._fault or EngineStatus.NO_MIC)

    def _on_finished(self, gen: int, status: EngineStatus) -> None:
        # Runs on PortAudio's thread, possibly while another thread holds self._lock
        # inside stream.close() waiting for this very callback: never take the lock here.
        if self._running and gen == self._generation and not self._closing:
            self._fault = status
            if not self._retry_pending:
                self._retry_pending = True
                self._schedule(RETRY_S, lambda: self._retry_from_timer(gen))

    _closing = False

    def _close_streams(self) -> None:
        self._closing = True
        try:
            self._generation += 1
            for s in (self._in, self._out, self._mon):
                if s is not None:
                    self._safe_close(s)
            self._in = self._out = self._mon = None
            self._close_echo()
        finally:
            self._closing = False
        self._cable_ring.clear()
        self._mon_ring.clear()
        while not self._q.empty():
            try:
                self._q.get_nowait()
            except queue.Empty:
                break

    @staticmethod
    def _safe_close(s) -> None:
        try:
            s.close()
        except Exception:
            pass

    # audio callbacks (stream threads) -------------------------------------
    def _on_input(self, indata, frames, time_info, status) -> None:
        frame = np.array(indata[:, 0] if indata.ndim == 2 else indata, dtype=np.float32, copy=True)
        if self._hung():   # the denoiser is stuck: send the raw mic rather than silence
            self._cable_ring.push(frame)
            if self._mon is not None:
                self._mon_ring.push(frame)
            return
        try:
            self._q.put_nowait(frame)
        except queue.Full:
            pass

    def _hung(self) -> bool:
        busy = self._busy_since
        return busy != 0.0 and time.monotonic() - busy > self._hang_s

    def _on_cable_out(self, outdata, frames, time_info, status) -> None:
        self._cable_ring.pull_into(outdata[:, 0] if outdata.ndim == 2 else outdata)

    def _on_monitor_out(self, outdata, frames, time_info, status) -> None:
        self._mon_ring.pull_into(outdata[:, 0] if outdata.ndim == 2 else outdata)

    # worker thread ---------------------------------------------------------
    def _work(self) -> None:
        pending = np.zeros(0, np.float32)
        while self._running:
            try:
                chunk = self._q.get(timeout=0.1)
            except queue.Empty:
                self._check_stall()
                continue
            self._last_frame = time.monotonic()
            pending = np.concatenate((pending, chunk)) if pending.size else chunk
            while pending.size >= FRAME:
                frame, pending = pending[:FRAME], pending[FRAME:]
                pipeline = self._pipeline
                self._busy_since = time.monotonic()
                try:
                    frame = self._cancel_echo(np.ascontiguousarray(frame))
                    out = pipeline.process(frame) if pipeline else frame
                except Exception:   # never let the worker die: a dead worker means a silent cable
                    out = frame
                finally:
                    hung, self._busy_since = self._hung(), 0.0
                if hung:   # stale by now, and the raw mic already went out in its place
                    continue
                self._cable_ring.push(out)
                if self._mon is not None:
                    self._mon_ring.push(out)
                self._processed += 1

    def _check_stall(self) -> None:
        with self._lock:
            if (self._running and self._fault is None and self._in is not None
                    and time.monotonic() - self._last_frame > self._stall_s):
                self._fail(EngineStatus.NO_MIC)
