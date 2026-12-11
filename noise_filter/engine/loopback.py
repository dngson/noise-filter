"""What the speakers are playing, captured as the echo reference (WASAPI loopback)."""
from __future__ import annotations

import ctypes
import threading
import uuid
from typing import Callable, Protocol

import numpy as np

from noise_filter.engine import FRAME, SAMPLE_RATE

MAX_BACKLOG = SAMPLE_RATE // 5   # 200 ms; more means the reference has fallen behind
KEEP = FRAME * 3                 # what stays after trimming
SETTLE = 100                     # reads (1 s) over which the backlog is watched


class Capture(Protocol):
    def is_alive(self) -> bool: ...
    def close(self) -> None: ...


class ReferenceBuffer:
    """Samples from the loopback thread, handed to the worker one mic frame at a time.

    Windows sends nothing while the speakers are silent, so a short read is
    padded with zeros. A backlog that never drains below KEEP within a second
    is pure delay, left over from a hiccup or clock drift, and is dropped.
    """

    def __init__(self):
        self._data = np.zeros(0, np.float32)
        self._lock = threading.Lock()
        self._low, self._reads = MAX_BACKLOG, 0   # smallest backlog seen, over how many reads

    def push(self, samples: np.ndarray) -> None:
        with self._lock:
            data = np.concatenate((self._data, samples.astype(np.float32)))
            self._data = data[-KEEP:] if len(data) > MAX_BACKLOG else data

    def pull(self) -> np.ndarray:
        frame = np.zeros(FRAME, np.float32)
        with self._lock:
            n = min(FRAME, len(self._data))
            frame[:n] = self._data[:n]
            self._data = self._data[n:]
            self._low = min(self._low, len(self._data))
            self._reads += 1
            if self._reads >= SETTLE:
                if self._low > KEEP:
                    self._data = self._data[self._low - FRAME:]
                self._low, self._reads = MAX_BACKLOG, 0
        return frame

    def clear(self) -> None:
        with self._lock:
            self._data = np.zeros(0, np.float32)
            self._low, self._reads = MAX_BACKLOG, 0

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)


def to_mono_48k(data: np.ndarray, channels: int, rate: int) -> np.ndarray:
    """Interleaved float32 at the speaker's own format -> mono at SAMPLE_RATE."""
    mono = data.reshape(-1, channels).mean(axis=1) if channels > 1 else data
    if rate != SAMPLE_RATE:
        n = round(len(mono) * SAMPLE_RATE / rate)
        mono = np.interp(np.arange(n) * (rate / SAMPLE_RATE), np.arange(len(mono)), mono)
    return mono.astype(np.float32)


class _LoopbackCapture:
    def __init__(self, pa, stream):
        self._pa = pa
        self._stream = stream

    def is_alive(self) -> bool:
        """False once Windows has stopped the stream (format change, driver restart...)."""
        try:
            return bool(self._stream.is_active())
        except Exception:
            return False

    def close(self) -> None:
        for step in (self._stream.stop_stream, self._stream.close, self._pa.terminate):
            try:
                step()
            except Exception:
                pass  # the device may already be gone


def open_loopback(on_audio: Callable[[np.ndarray], None]) -> Capture:
    """Capture the default speaker. Raises OSError when that is not possible."""
    import pyaudiowpatch as pyaudio

    # A new PyAudio each time: PortAudio only reads the device list when it starts.
    pa = pyaudio.PyAudio()
    try:
        info = pa.get_default_wasapi_loopback()
        name = str(info["name"])
        if "cable" in name.lower():
            # That "speaker" carries our own output; cancelling it would erase the user.
            raise OSError(f"default speaker is the virtual cable: {name}")
        channels = int(info["maxInputChannels"])
        rate = int(info["defaultSampleRate"])

        def callback(data, frame_count, time_info, status):
            try:
                on_audio(to_mono_48k(np.frombuffer(data, np.float32), channels, rate))
            except Exception:
                pass  # an exception here would stop the stream for good
            return (None, pyaudio.paContinue)

        stream = pa.open(format=pyaudio.paFloat32, channels=channels, rate=rate, input=True,
                         input_device_index=info["index"], frames_per_buffer=rate // 100,
                         stream_callback=callback)
    except Exception as e:
        pa.terminate()
        if isinstance(e, OSError):
            raise
        raise OSError(f"cannot capture speaker audio: {e}") from e
    return _LoopbackCapture(pa, stream)


def _guid(text: str):
    return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


def _method(obj: ctypes.c_void_p, index: int, *argtypes):
    """Method `index` of a COM object's vtable, already bound to the object."""
    vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtable[index])
    return lambda *args: fn(obj, *args)


def default_render_id() -> str | None:
    """Windows' id for the current default speaker, or None if it cannot be asked.

    PortAudio's device list is frozen while streams are open, so a headphone
    plugged in during a call is only visible by asking Windows directly.
    """
    try:
        ole32 = ctypes.OleDLL("ole32")
    except (AttributeError, OSError):
        return None
    try:
        ole32.CoInitializeEx(None, 0)
        initialized = True
    except OSError:
        initialized = False  # this thread already uses COM in another mode
    enumerator, device, text = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    try:
        ole32.CoCreateInstance(
            ctypes.byref(_guid("BCDE0395-E52F-467C-8E3D-C4579291692E")), None, 23,
            ctypes.byref(_guid("A95664D2-9614-4F35-A746-DE8DB63617E6")), ctypes.byref(enumerator))
        get_default = _method(enumerator, 4, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))
        if get_default(0, 0, ctypes.byref(device)) < 0:  # eRender, eConsole
            return None
        if _method(device, 5, ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(text)) < 0:
            return None
        return ctypes.wstring_at(text)
    except OSError:
        return None
    finally:
        if text:
            ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
            ole32.CoTaskMemFree.restype = None
            ole32.CoTaskMemFree(text)
        for obj in (device, enumerator):
            if obj:
                _method(obj, 2)()  # Release
        if initialized:
            ole32.CoUninitialize()
