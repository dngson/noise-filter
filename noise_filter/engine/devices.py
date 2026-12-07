"""Audio device discovery (WASAPI only)."""
from __future__ import annotations

import functools
import threading
from dataclasses import dataclass
from typing import Callable

import sounddevice as sd

CABLE_DOWNLOAD_URL = "https://vb-audio.com/Cable/"

Query = Callable[[], list]

# PortAudio lists devices once, at initialisation. refresh() re-initialises it; the lock keeps
# lookups on other threads from running while it does.
_LOCK = threading.RLock()


def _locked(fn):
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        with _LOCK:
            return fn(*a, **kw)
    return wrapper


def refresh() -> None:
    """Re-read the device list. Only call while this process has no audio streams open."""
    with _LOCK:
        sd._terminate()
        sd._initialize()


@dataclass(frozen=True)
class Device:
    index: int
    name: str


def _wasapi(hostapis: Query) -> tuple[int, dict] | None:
    for i, api in enumerate(hostapis()):
        if "WASAPI" in api.get("name", ""):
            return i, api
    return None


def _devices(kind: str, query: Query, hostapis: Query) -> list[Device]:
    w = _wasapi(hostapis)
    if w is None:
        return []
    key = "max_input_channels" if kind == "in" else "max_output_channels"
    return [Device(i, d["name"]) for i, d in enumerate(query())
            if d.get("hostapi") == w[0] and d.get(key, 0) > 0]


def _default(kind: str, query: Query, hostapis: Query) -> Device | None:
    w = _wasapi(hostapis)
    if w is None:
        return None
    idx = w[1].get("default_input_device" if kind == "in" else "default_output_device", -1)
    return next((d for d in _devices(kind, query, hostapis) if d.index == idx), None)


@_locked
def list_input_devices(query: Query = sd.query_devices, hostapis: Query = sd.query_hostapis) -> list[Device]:
    return [d for d in _devices("in", query, hostapis) if "CABLE" not in d.name]


@_locked
def find_cable_input(query: Query = sd.query_devices, hostapis: Query = sd.query_hostapis) -> Device | None:
    return next((d for d in _devices("out", query, hostapis) if "CABLE Input" in d.name), None)


@_locked
def default_output_device(query: Query = sd.query_devices, hostapis: Query = sd.query_hostapis) -> Device | None:
    return _default("out", query, hostapis)


@_locked
def resolve_input(saved_name: str | None, query: Query = sd.query_devices,
                  hostapis: Query = sd.query_hostapis) -> Device | None:
    inputs = list_input_devices(query, hostapis)
    if saved_name:
        match = next((d for d in inputs if d.name == saved_name), None)
        if match:
            return match
    default = _default("in", query, hostapis)
    if default is not None and default in inputs:
        return default
    return inputs[0] if inputs else None


def looks_like_speaker(name: str) -> bool:
    n = name.lower()
    if "headphone" in n or "tai nghe" in n:
        return False
    return "speaker" in n or "loa" in n or "realtek(r) audio" in n
