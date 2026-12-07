"""Denoiser backends. One call processes one 480-sample float32 frame."""
from __future__ import annotations

import ctypes
import sys
from pathlib import Path
from typing import Protocol

import numpy as np

from noise_filter.config import ATTEN_MAX_DB, ATTEN_MIN_DB
from noise_filter.engine import FRAME

MODEL_FILE = "DeepFilterNet3_onnx.tar.gz"
DLL_FILE = "df.dll"


def _models_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS")) / "models"
    return Path(__file__).resolve().parents[2] / "models"


def model_path() -> Path:
    return _models_dir() / MODEL_FILE


def dll_path() -> Path:
    return _models_dir() / DLL_FILE


class Denoiser(Protocol):
    def process(self, frame: np.ndarray, atten_db: float) -> np.ndarray: ...
    def reset(self) -> None: ...


class PassthroughDenoiser:
    def process(self, frame: np.ndarray, atten_db: float) -> np.ndarray:
        return frame

    def reset(self) -> None:
        pass


class DfNativeDenoiser:
    """DeepFilterNet3 through the libDF C API (df.dll).

    A panic inside the DLL aborts the process, so every frame is sanitized
    (finite, clipped to [-1, 1], exactly FRAME samples) before the call.
    """

    def __init__(self, dll: Path, model: Path):
        self._lib = lib = ctypes.CDLL(str(dll))
        lib.df_create.restype = ctypes.c_void_p
        lib.df_create.argtypes = [ctypes.c_char_p, ctypes.c_float]
        lib.df_get_frame_length.restype = ctypes.c_size_t
        lib.df_get_frame_length.argtypes = [ctypes.c_void_p]
        lib.df_process_frame.restype = ctypes.c_float
        lib.df_process_frame.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_float)] * 2
        lib.df_set_atten_lim.argtypes = [ctypes.c_void_p, ctypes.c_float]
        lib.df_free.argtypes = [ctypes.c_void_p]
        if not Path(model).is_file():
            raise FileNotFoundError(model)
        self._model = str(model).encode("utf-8")
        self._in = np.zeros(FRAME, np.float32)
        self._out = np.zeros(FRAME, np.float32)
        self._pin = self._in.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
        self._pout = self._out.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
        self._atten = ATTEN_MAX_DB
        self._st = None
        self._create()

    def _create(self) -> None:
        self._st = self._lib.df_create(self._model, self._atten)
        if not self._st or self._lib.df_get_frame_length(self._st) != FRAME:
            raise RuntimeError("libDF state could not be created")

    def process(self, frame: np.ndarray, atten_db: float) -> np.ndarray:
        if frame.shape != (FRAME,):
            raise ValueError(f"frame must have shape ({FRAME},), got {frame.shape}")
        atten = min(ATTEN_MAX_DB, max(ATTEN_MIN_DB, float(atten_db)))
        if atten != self._atten:
            self._lib.df_set_atten_lim(self._st, atten)
            self._atten = atten
        np.clip(np.nan_to_num(frame, nan=0.0, posinf=0.0, neginf=0.0), -1.0, 1.0, out=self._in)
        self._lib.df_process_frame(self._st, self._pin, self._pout)
        return self._out.copy()

    def reset(self) -> None:
        self.close()
        self._create()

    def close(self) -> None:
        if self._st:
            self._lib.df_free(self._st)
            self._st = None
