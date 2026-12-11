import threading
import time

import numpy as np
import pytest

from noise_filter.engine import engine as engine_module
from noise_filter.engine.engine import AudioEngine, EngineStatus
from tests.fakes import Boom, BoomEcho, FakeEcho, FakeLoopback, Halver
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


def test_retry_under_no_cable_does_not_reset_a_running_denoiser(make):
    e, s, _ = make()
    e.start(None)
    for _ in range(5):
        s.push(ONES)
    s.live("out", "CABLE")[0].on_finished()          # cable endpoint went away; mic still live
    assert e.status() is EngineStatus.NO_CABLE
    e.retry()                                         # UI thread
    assert e._denoiser.resets == 0


def test_worker_survives_unexpected_error(make):
    e, s, _ = make()
    e.start(None)
    def broken(frame): raise ValueError("bug")
    e._pipeline.process = broken
    for _ in range(10):
        s.push(ONES)
    assert np.allclose(pull_until_nonzero(e, s), 1.0)  # passthrough, cable not silent


class SwitchableDevices:
    def __init__(self, devs):
        self.devs, self.fail, self.refreshes = devs, False, 0
    def query(self):
        if self.fail:
            raise OSError("PortAudio error")
        return self.devs
    def refresh(self):
        self.refreshes += 1


def engine_with(devices, streams=None):
    sched = FakeScheduler()
    streams = streams or FakeStreams()
    e = AudioEngine(Halver, streams, query=devices.query, hostapis=lambda: APIS,
                    schedule=sched, stall_s=30.0, refresh=devices.refresh)
    return e, streams, sched


def test_retry_timer_survives_device_query_error():
    d = SwitchableDevices([x for x in DEVS if "CABLE" not in x["name"]])
    e, s, sched = engine_with(d)
    try:
        e.start(None)
        assert e.status() is EngineStatus.NO_CABLE
        d.fail = True
        sched.fire()                                  # must not raise, must keep retrying
        assert sched.pending and e.status() in (EngineStatus.NO_CABLE, EngineStatus.NO_MIC)
        d.fail, d.devs = False, DEVS
        sched.fire()
        assert e.status() is EngineStatus.FILTERING
    finally:
        e.stop()


def test_reopen_after_fault_refreshes_device_list():
    d = SwitchableDevices([x for x in DEVS if "CABLE" not in x["name"]])
    e, s, sched = engine_with(d)
    try:
        e.start(None)
        assert d.refreshes == 0                       # fresh PortAudio at startup
        d.devs = DEVS                                 # VB-Cable appears
        sched.fire()
        assert d.refreshes == 1 and e.status() is EngineStatus.FILTERING
    finally:
        e.stop()


def test_refresh_devices_reopens_streams():
    d = SwitchableDevices(DEVS)
    e, s, _ = engine_with(d)
    try:
        e.start(None)
        first = s.live("in")[0]
        names = e.refresh_devices()
        assert d.refreshes == 1 and first.closed and s.live("in")
        assert names == ["Microphone (Realtek Audio)"]
        assert e.status() is EngineStatus.FILTERING
    finally:
        e.stop()


def test_ring_counts_underruns_and_trims(make):
    e, s, _ = make()
    e.start(None)
    for _ in range(3):
        s.push(ONES)
    assert wait_for(lambda: e.buffered_frames() == 3)
    for _ in range(4):
        s.pull()
    assert e.ring_stats() == (1, 0)
    for _ in range(12):
        s.push(ONES)
    assert wait_for(lambda: e.processed_frames() == 15)
    assert e.ring_stats()[1] == 1


def apis_with_default_output(index):
    return [APIS[0], {**APIS[1], "default_output_device": index}]


def test_monitor_never_follows_default_output_to_another_device():
    # F1: the monitor was turned on for the headphones; Windows then switches to the speakers.
    state = {"out": 5}   # Headphones
    sched = FakeScheduler()
    s = FakeStreams()
    e = AudioEngine(Halver, s, query=lambda: DEVS, hostapis=lambda: apis_with_default_output(state["out"]),
                    schedule=sched, stall_s=30.0, refresh=lambda: None)
    try:
        e.start(None)
        e.set_monitor(True)
        assert s.live("out", "Headphones")
        state["out"] = 4     # headphones unplugged: default is now the speakers
        e.refresh_devices()  # any reopen: opening the mic list, a mic glitch, Retry
        assert not s.live("out", "Speakers") and not s.live("out", "Headphones")
        assert e.take_monitor_dropped() is True
        assert e.take_monitor_dropped() is False   # reported once
        state["out"] = 5     # headphones back: stays off until the user turns it on again
        e.refresh_devices()
        assert not s.live("out", "Headphones")
    finally:
        e.stop()


def test_monitor_reopens_on_same_device(make):
    e, s, _ = make()
    e.start(None)
    e.set_monitor(True)
    e.refresh_devices()
    assert s.live("out", "Speakers") and e.take_monitor_dropped() is False


def test_input_queue_is_bounded(make):
    # S4: a stuck worker must not let the input queue grow forever.
    import threading
    gate = threading.Event()

    class Stuck(Halver):
        def process(self, f, a):
            gate.wait(5)
            return f

    e, s, _ = make(denoiser=Stuck)
    try:
        e.start(None)
        for _ in range(500):
            s.push(ONES)
        assert e._q.qsize() <= 100
    finally:
        gate.set()


def test_hung_denoiser_passes_audio_through_and_reports_degraded(make):
    # S4: df.dll hangs (no crash): the call must not go silent behind a green dot.
    import threading
    gate = threading.Event()

    class Stuck(Halver):
        def process(self, f, a):
            gate.wait(5)
            return f * np.float32(0.5)

    e, s, _ = make(denoiser=Stuck, hang_s=0.05)
    try:
        e.start(None)
        s.push(ONES)                                   # worker enters the hung call
        time.sleep(0.15)
        for _ in range(10):
            s.push(ONES)
        assert e.status() is EngineStatus.DEGRADED
        assert np.allclose(pull_until_nonzero(e, s), 1.0)   # raw mic, not silence
    finally:
        gate.set()
    assert wait_for(lambda: e.status() is EngineStatus.FILTERING)


# ---- echo cancellation ------------------------------------------------------

def echo_engine(make, loopback=None, canceller=FakeEcho, speaker=lambda: "spk-1", **kw):
    loopback = loopback or FakeLoopback()
    e, s, _ = make(echo_factory=canceller, loopback=loopback, render_id=speaker, **kw)
    return e, s, loopback


def send_mic(e, s):
    for _ in range(10):
        s.push(ONES)
    return pull_until_nonzero(e, s)


def test_echo_is_removed_before_denoiser(make):
    e, s, lb = echo_engine(make)
    e.start(None)
    lb.feed(0.25)
    assert np.allclose(send_mic(e, s), 0.375)
    assert not e.echo_failed()


def test_echo_runs_with_noise_filter_off(make):
    e, s, lb = echo_engine(make)
    e.set_enabled(False)
    e.start(None)
    lb.feed(0.25)
    assert np.allclose(send_mic(e, s), 0.75)


def test_echo_off_leaves_mic_alone(make):
    e, s, lb = echo_engine(make)
    e.start(None)
    lb.feed(0.25)
    e.set_echo_cancel(False)
    assert not lb.live()
    assert np.allclose(send_mic(e, s), 0.5)
    e.set_echo_cancel(True)
    assert len(lb.live()) == 1


def test_stop_closes_the_speaker_capture(make):
    e, s, lb = echo_engine(make)
    e.start(None)
    e.stop()
    assert lb.opened and not lb.live()


def test_loopback_failure_keeps_mic_flowing(make):
    e, s, _ = echo_engine(make, loopback=FakeLoopback(fail=True))
    e.start(None)
    assert np.allclose(send_mic(e, s), 0.5)
    assert e.echo_failed()
    assert e.status() is EngineStatus.FILTERING
    e.set_echo_cancel(False)
    assert not e.echo_failed()


def test_canceller_crash_keeps_mic_flowing(make):
    e, s, _ = echo_engine(make, canceller=BoomEcho)
    e.start(None)
    assert np.allclose(send_mic(e, s), 0.5)
    assert e.echo_failed()
    assert e.status() is EngineStatus.FILTERING


def test_new_default_speaker_reopens_loopback(make, monkeypatch):
    monkeypatch.setattr(engine_module, "ECHO_CHECK_S", 0.02)
    speaker = ["speakers"]
    e, s, lb = echo_engine(make, speaker=lambda: speaker[0])
    e.start(None)
    first = lb.live()[0]
    speaker[0] = "headphones"
    assert wait_for(lambda: first.closed and len(lb.live()) == 1)
    time.sleep(0.1)
    assert len(lb.opened) == 2   # no reopening while nothing changes


def test_loopback_is_retried_until_it_works(make, monkeypatch):
    monkeypatch.setattr(engine_module, "ECHO_CHECK_S", 0.02)
    lb = FakeLoopback(fail=True)
    e, s, _ = echo_engine(make, loopback=lb)
    e.start(None)
    assert e.echo_failed()
    lb.fail = False
    assert wait_for(lambda: lb.live() and not e.echo_failed())


def test_monitor_playback_is_not_cancelled_from_the_voice(make):
    # The monitor plays the user's own voice on the default output, which is also
    # the echo reference: cancelling then would remove the voice itself.
    e, s, lb = echo_engine(make)
    e.start(None)
    e.set_monitor(True)
    assert len(s.live("out")) == 2
    lb.feed(0.25)
    assert np.allclose(send_mic(e, s), 0.5)


def test_slow_speaker_retry_does_not_stall_the_mic(make, monkeypatch):
    # Opening the capture takes 50-380 ms; the cable buffer only holds 30 ms.
    monkeypatch.setattr(engine_module, "ECHO_CHECK_S", 0.02)
    retrying, release, calls = threading.Event(), threading.Event(), []

    def slow_loopback(on_audio):
        calls.append(1)
        if len(calls) > 1:
            retrying.set()
            release.wait(3.0)
        raise OSError("no loopback")

    e, s, _ = echo_engine(make, loopback=slow_loopback)
    e.start(None)
    try:
        assert retrying.wait(2.0)
        for _ in range(10):
            s.push(ONES)
        assert np.allclose(pull_until_nonzero(e, s, timeout=0.5), 0.5)
    finally:
        release.set()


def test_capture_that_dies_is_reopened(make, monkeypatch):
    monkeypatch.setattr(engine_module, "ECHO_CHECK_S", 0.02)
    e, s, lb = echo_engine(make)
    e.start(None)
    first = lb.live()[0]
    first.alive = False   # e.g. the speaker's format was changed in Sound settings
    assert wait_for(lambda: first.closed and len(lb.live()) == 1)


def test_capture_that_dies_and_cannot_reopen_is_reported(make, monkeypatch):
    monkeypatch.setattr(engine_module, "ECHO_CHECK_S", 0.02)
    e, s, lb = echo_engine(make)
    e.start(None)
    lb.fail = True
    lb.live()[0].alive = False
    assert wait_for(e.echo_failed)
