"""Shared test doubles for the engine and UI tests."""
import numpy as np


class Halver:
    """Denoiser that multiplies the frame by 0.5."""
    def __init__(self):
        self.resets = 0

    def process(self, f, a):
        return f * np.float32(0.5)

    def reset(self):
        self.resets += 1


class Recorder:
    """Denoiser that records the call order and returns the frame."""
    def __init__(self, order):
        self.order = order

    def process(self, f, a):
        self.order.append("denoise")
        return f

    def reset(self):
        pass


class Boom:
    """Denoiser that always raises."""
    def process(self, f, a):
        raise RuntimeError("x")

    def reset(self):
        pass


class StepClock:
    """Clock for FramePipeline: each process() reads it twice (start, end).

    durations_ms[i] is how long the i-th process() call appears to take;
    the last value repeats.
    """
    def __init__(self, durations_ms):
        self.durations = list(durations_ms)
        self.t = 0.0
        self.calls = 0

    def __call__(self):
        if self.calls % 2 == 1:
            i = min(self.calls // 2, len(self.durations) - 1)
            self.t += self.durations[i] / 1000.0
        self.calls += 1
        return self.t


class FakeEngine:
    """Records every AudioEngine call as (name, arg)."""
    def __init__(self, status=None):
        from noise_filter.engine.engine import EngineStatus
        self.calls = []
        self._status = status or EngineStatus.FILTERING
        self.monitor_dropped = False

    def start(self, name): self.calls.append(("start", name))
    def stop(self): self.calls.append(("stop", None))
    def set_enabled(self, on): self.calls.append(("set_enabled", on))
    def set_atten_db(self, db): self.calls.append(("set_atten_db", db))
    def set_monitor(self, on): self.calls.append(("set_monitor", on))
    def retry(self): self.calls.append(("retry", None))
    def status(self): return self._status
    def levels(self): return (-90.0, -90.0)
    def current_input(self): return "Microphone (Realtek Audio)"

    def take_monitor_dropped(self):
        dropped, self.monitor_dropped = self.monitor_dropped, False
        return dropped
