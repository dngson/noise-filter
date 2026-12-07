import time

import numpy as np
import pytest

from noise_filter.engine.engine import AudioEngine, EngineStatus
from tests.fakes import Boom, Halver
from tests.test_devices import APIS, DEVS

ONES = np.ones(480, np.float32)


class FakeStream:
    def __init__(self, kind, device, callback, on_finished):
        self.kind, self.device, self.callback, self.on_finished = kind, device, callback, on_finished
        self.closed = False

    def close(self):
        self.closed = True


class FakeStreams:
    def __init__(self, fail_input=False):
        self.fail_input = fail_input
        self.opened = []

    def open_input(self, device, callback, on_finished):
        if self.fail_input:
            raise OSError("device unavailable")
        s = FakeStream("in", device, callback, on_finished); self.opened.append(s); return s

    def open_output(self, device, callback, on_finished):
        s = FakeStream("out", device, callback, on_finished); self.opened.append(s); return s

    def live(self, kind, name_part=""):
        return [s for s in self.opened if s.kind == kind and not s.closed and name_part in s.device.name]

    def push(self, frame):
        self.live("in")[0].callback(frame.reshape(-1, 1).copy(), len(frame), None, None)

    def pull(self, name_part="CABLE"):
        out = np.full((480, 1), 7.0, np.float32)
        self.live("out", name_part)[0].callback(out, 480, None, None)
        return out[:, 0]


class FakeScheduler:
    def __init__(self):
        self.pending = []

    def __call__(self, delay, fn):
        self.pending.append((delay, fn))

    def fire(self):
        jobs, self.pending = self.pending, []
        for _, fn in jobs:
            fn()


def wait_for(cond, timeout=2.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.005)
    return False


@pytest.fixture
def make():
    engines = []

    def _make(denoiser=Halver, devs=DEVS, streams=None, **kw):
        streams = streams or FakeStreams()
        sched = FakeScheduler()
        e = AudioEngine(lambda: denoiser(), streams, query=lambda: devs, hostapis=lambda: APIS,
                        schedule=sched, stall_s=30.0, **kw)
        engines.append(e)
        return e, streams, sched
    yield _make
    for e in engines:
        e.stop()


def pull_until_nonzero(e, s, timeout=2.0):
    got = []
    assert wait_for(lambda: (got.append(s.pull()), np.any(got[-1] != 0))[1], timeout)
    return got[-1]


def test_frames_flow_through_denoiser(make):
    e, s, _ = make()
    e.start(None)
    for _ in range(10):
        s.push(ONES)
    assert np.allclose(pull_until_nonzero(e, s), 0.5)
    assert e.status() is EngineStatus.FILTERING
    assert e.current_input() == "Microphone (Realtek Audio)"


def test_odd_block_sizes_are_reframed(make):
    e, s, _ = make()
    e.start(None)
    for _ in range(20):
        s.push(np.ones(300, np.float32))
    assert np.allclose(pull_until_nonzero(e, s), 0.5)


def test_status_no_cable(make):
    e, s, sched = make(devs=[d for d in DEVS if "CABLE" not in d["name"]])
    e.start(None)
    assert e.status() is EngineStatus.NO_CABLE
    assert sched.pending and sched.pending[0][0] == 2.0


def test_status_no_mic_when_input_errors(make):
    e, s, sched = make(streams=FakeStreams(fail_input=True))
    e.start(None)
    assert e.status() is EngineStatus.NO_MIC
    assert sched.pending and not s.live("out")  # nothing left open


def test_reconnects_after_mic_returns(make):
    streams = FakeStreams(fail_input=True)
    e, s, sched = make(streams=streams)
    e.start(None)
    assert e.status() is EngineStatus.NO_MIC
    streams.fail_input = False
    sched.fire()
    assert e.status() is EngineStatus.FILTERING


def test_input_stream_finishing_gives_no_mic_and_retry(make):
    e, s, sched = make()
    e.start(None)
    s.live("in")[0].on_finished()
    assert e.status() is EngineStatus.NO_MIC
    sched.fire()
    assert e.status() is EngineStatus.FILTERING and len(s.live("in")) == 1


def test_stalled_input_gives_no_mic(make):
    e, s, sched = make()
    e._stall_s = 0.1
    e.start(None)
    assert wait_for(lambda: e.status() is EngineStatus.NO_MIC)
    assert sched.pending


def test_disable_gives_bypass(make):
    e, s, _ = make()
    e.start(None)
    e.set_enabled(False)
    for _ in range(10):
        s.push(ONES)
    assert np.allclose(pull_until_nonzero(e, s), 1.0)
    assert e.status() is EngineStatus.BYPASS


def test_denoiser_exception_gives_degraded_and_audio_continues(make):
    e, s, _ = make(denoiser=Boom)
    e.start(None)
    for _ in range(10):
        s.push(ONES)
    assert np.allclose(pull_until_nonzero(e, s), 1.0)
    assert e.status() is EngineStatus.DEGRADED


def test_denoiser_factory_failure_gives_degraded(make):
    def broken():
        raise OSError("df.dll missing")
    e, s, _ = make(denoiser=broken)
    e.start(None)
    for _ in range(10):
        s.push(ONES)
    assert np.allclose(pull_until_nonzero(e, s), 1.0)
    assert e.status() is EngineStatus.DEGRADED


def test_underrun_outputs_zeros_not_exception(make):
    e, s, _ = make()
    e.start(None)
    assert np.array_equal(s.pull(), np.zeros(480, np.float32))


def test_drift_trims_buffer(make):
    e, s, _ = make()
    e.start(None)
    for _ in range(20):
        s.push(ONES)
    assert wait_for(lambda: e.processed_frames() == 20)
    assert 3 <= e.buffered_frames() <= 8


def test_monitor_opens_default_output(make):
    e, s, _ = make()
    e.start(None)
    e.set_monitor(True)
    assert s.live("out", "Speakers")
    for _ in range(10):
        s.push(ONES)
    assert wait_for(lambda: np.allclose(s.pull("Speakers"), 0.5))
    e.set_monitor(False)
    assert not s.live("out", "Speakers")


def test_stop_closes_all_streams(make):
    e, s, sched = make()
    e.start(None)
    e.set_monitor(True)
    e.stop()
    assert all(x.closed for x in s.opened) and e.status() is EngineStatus.STOPPED
    sched.fire()  # a late retry after stop must not reopen anything
    assert all(x.closed for x in s.opened)
