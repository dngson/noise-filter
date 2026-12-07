"""Per-frame processing: pre-stages -> denoiser, with bypass and fail-safe passthrough."""
from __future__ import annotations

import time
from enum import Enum
from typing import Callable

import numpy as np

from noise_filter.engine.denoiser import Denoiser

FrameStage = Callable[[np.ndarray], np.ndarray]
LEVEL_FLOOR_DB = -90.0


class PipelineState(Enum):
    FILTERING = "filtering"
    BYPASS = "bypass"
    DEGRADED = "degraded"


def _dbfs(frame: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(frame, dtype=np.float64))))
    if rms <= 0.0 or not np.isfinite(rms):
        return LEVEL_FLOOR_DB
    return max(LEVEL_FLOOR_DB, float(20.0 * np.log10(rms)))


class FramePipeline:
    def __init__(
        self,
        denoiser: Denoiser,
        pre_stages: list[FrameStage] | None = None,
        budget_ms: float = 10.0,
        overrun_limit: int = 20,
        clock: Callable[[], float] = time.perf_counter,
        auto_recover_s: float = 10.0,
    ):
        self._denoiser = denoiser
        self._pre = list(pre_stages or [])
        self._budget = budget_ms / 1000.0
        self._limit = overrun_limit
        self._clock = clock
        self._overruns = 0
        self._degraded = False
        self._recover_requested = False
        self._auto_base = auto_recover_s
        self._auto_wait = auto_recover_s
        self._auto_at: float | None = None   # set only when degraded by overrun
        self.enabled = True
        self.atten_db = 40.0
        self._levels = (LEVEL_FLOOR_DB, LEVEL_FLOOR_DB)

    @property
    def state(self) -> PipelineState:
        if not self.enabled:
            return PipelineState.BYPASS
        return PipelineState.DEGRADED if self._degraded else PipelineState.FILTERING

    def process(self, frame: np.ndarray) -> np.ndarray:
        if self.enabled and self._degraded:
            self._maybe_recover()
        out = frame
        if self.enabled and not self._degraded:
            t0 = self._clock()
            try:
                x = frame
                for stage in self._pre:
                    x = stage(x)
                out = np.clip(self._denoiser.process(x, self.atten_db), -1.0, 1.0).astype(np.float32, copy=False)
            except Exception:
                self._degraded = True
                self._auto_at = None   # a crash needs the user's "Thử lại", not a timer
                out = frame
            else:
                t1 = self._clock()
                if t1 - t0 > self._budget:
                    self._overruns += 1
                    if self._overruns >= self._limit:
                        self._degraded = True
                        self._auto_at = t1 + self._auto_wait
                else:
                    self._overruns = 0
        self._levels = (_dbfs(frame), _dbfs(out))
        return out

    def levels(self) -> tuple[float, float]:
        return self._levels

    def request_recover(self) -> None:
        """Thread-safe: ask the processing thread to reset the denoiser before its next frame."""
        if self._degraded:
            self._recover_requested = True

    def _maybe_recover(self) -> None:
        if self._recover_requested:
            self._recover_requested = False
            self._auto_wait = self._auto_base
            self.try_recover()
        elif self._auto_at is not None and self._clock() >= self._auto_at:
            self._auto_wait *= 2
            self.try_recover()

    def try_recover(self) -> None:
        """Reset the denoiser. Call only from the thread that runs process(), or while it is idle."""
        self._degraded = True   # a failed reset must leave the denoiser unused
        try:
            self._denoiser.reset()
        except Exception:
            if self._auto_at is not None:
                self._auto_at = self._clock() + self._auto_wait
            return
        self._overruns = 0
        self._auto_at = None
        self._degraded = False
