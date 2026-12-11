"""Acoustic echo cancellation (WebRTC AEC3). One call processes one 480-sample frame."""
from __future__ import annotations

from typing import Protocol

import numpy as np

from noise_filter.engine import FRAME, SAMPLE_RATE


class EchoCanceller(Protocol):
    def process(self, mic: np.ndarray, ref: np.ndarray) -> np.ndarray: ...
    def reset(self) -> None: ...


def _clean(x: np.ndarray) -> np.ndarray:
    if x.shape != (FRAME,):
        raise ValueError(f"frame must have shape ({FRAME},), got {x.shape}")
    return np.clip(np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0), -1.0, 1.0).astype(np.float32)


class WebRtcEchoCanceller:
    """Removes what the speakers play (ref) from what the mic hears.

    Only echo cancellation is switched on; noise removal stays with DeepFilterNet.
    """

    def __init__(self):
        from pywebrtc_audio import AudioProcessor

        self._ap = AudioProcessor(sample_rate=SAMPLE_RATE, num_channels=1, echo_cancellation=True)

    def process(self, mic: np.ndarray, ref: np.ndarray) -> np.ndarray:
        return np.asarray(self._ap.process(_clean(mic), _clean(ref)), np.float32)

    def reset(self) -> None:
        self._ap.reset()
