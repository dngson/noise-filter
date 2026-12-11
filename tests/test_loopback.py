import sys
import types

import numpy as np
import pytest

from noise_filter.engine.loopback import ReferenceBuffer, default_render_id, open_loopback, to_mono_48k


def test_empty_buffer_gives_silence():
    assert np.array_equal(ReferenceBuffer().pull(), np.zeros(480, np.float32))


def test_samples_come_out_in_order_and_short_reads_are_padded():
    b = ReferenceBuffer()
    b.push(np.arange(1, 301, dtype=np.float32))
    b.push(np.arange(301, 601, dtype=np.float32))
    assert np.array_equal(b.pull(), np.arange(1, 481, dtype=np.float32))
    second = b.pull()
    assert np.array_equal(second[:120], np.arange(481, 601, dtype=np.float32))
    assert not second[120:].any()


def test_backlog_is_trimmed_keeping_newest():
    b = ReferenceBuffer()
    b.push(np.arange(12000, dtype=np.float32))
    assert len(b) == 1440
    assert b.pull()[0] == 12000 - 1440


def test_clear_empties_the_buffer():
    b = ReferenceBuffer()
    b.push(np.ones(480, np.float32))
    b.clear()
    assert len(b) == 0


def test_stereo_44k_becomes_mono_48k():
    x = np.tile(np.array([0.2, 0.4], np.float32), 441)
    y = to_mono_48k(x, 2, 44100)
    assert len(y) == 480 and np.allclose(y, 0.3, atol=1e-6)


class FakeStream:
    def __init__(self, kw):
        self.kw = kw
        self.closed = False
        self.active = True

    def is_active(self):
        return self.active

    def stop_stream(self):
        pass

    def close(self):
        self.closed = True


class FakePyAudio:
    def __init__(self, module):
        self.module = module
        self.terminated = False
        module.instances.append(self)

    def get_default_wasapi_loopback(self):
        if self.module.default_name is None:
            raise LookupError("no loopback device")
        return {"index": 7, "name": self.module.default_name,
                "maxInputChannels": 2, "defaultSampleRate": 48000.0}

    def open(self, **kw):
        self.stream = FakeStream(kw)
        return self.stream

    def terminate(self):
        self.terminated = True


@pytest.fixture
def fake_pyaudio(monkeypatch):
    module = types.ModuleType("pyaudiowpatch")
    module.default_name = "Speakers (Realtek) [Loopback]"
    module.instances = []
    module.paFloat32 = 1
    module.paContinue = 0
    module.PyAudio = lambda: FakePyAudio(module)
    monkeypatch.setitem(sys.modules, "pyaudiowpatch", module)
    return module


def test_captured_audio_arrives_as_mono(fake_pyaudio):
    got = []
    capture = open_loopback(got.append)
    stream = fake_pyaudio.instances[0].stream
    assert stream.kw["input_device_index"] == 7 and stream.kw["channels"] == 2
    data = np.tile(np.array([0.2, 0.4], np.float32), 480).tobytes()
    assert stream.kw["stream_callback"](data, 480, None, 0) == (None, 0)
    assert len(got[0]) == 480 and np.allclose(got[0], 0.3)
    capture.close()
    assert stream.closed and fake_pyaudio.instances[0].terminated


def test_cable_as_default_speaker_is_refused(fake_pyaudio):
    fake_pyaudio.default_name = "CABLE Input (VB-Audio Virtual Cable) [Loopback]"
    with pytest.raises(OSError):
        open_loopback(lambda a: None)
    assert fake_pyaudio.instances[0].terminated


def test_no_loopback_device_is_an_oserror(fake_pyaudio):
    fake_pyaudio.default_name = None
    with pytest.raises(OSError):
        open_loopback(lambda a: None)
    assert fake_pyaudio.instances[0].terminated


def test_default_render_id_is_stable_or_unknown():
    first = default_render_id()
    assert first is None or first.startswith("{")
    assert default_render_id() == first


def test_capture_reports_whether_its_stream_still_runs(fake_pyaudio):
    capture = open_loopback(lambda a: None)
    stream = fake_pyaudio.instances[0].stream
    assert capture.is_alive()
    stream.active = False
    assert not capture.is_alive()


def test_bad_block_does_not_kill_the_capture(fake_pyaudio):
    def explode(samples):
        raise ValueError("bad block")

    open_loopback(explode)
    callback = fake_pyaudio.instances[0].stream.kw["stream_callback"]
    assert callback(np.zeros(960, np.float32).tobytes(), 480, None, 0) == (None, 0)


def test_backlog_that_never_drains_is_pulled_back():
    # A hiccup leaves 150 ms queued; the reference would stay that late for the rest of the call.
    b = ReferenceBuffer()
    b.push(np.ones(480 * 15, np.float32))
    for _ in range(200):
        b.push(np.ones(480, np.float32))
        b.pull()
    assert len(b) <= 480 * 3


def test_bursty_delivery_loses_nothing():
    b = ReferenceBuffer()
    b.push(np.arange(1, 481 * 1, dtype=np.float32)[:480])
    sent, got = [np.arange(1, 481, dtype=np.float32)], []
    next_value = 481
    for i in range(600):
        if i % 4 == 3:   # four blocks arrive together every 40 ms
            block = np.arange(next_value, next_value + 480 * 4, dtype=np.float32)
            next_value += 480 * 4
            sent.append(block)
            b.push(block)
        got.append(b.pull())
    heard = np.concatenate(got)
    heard = heard[heard != 0]
    assert np.array_equal(heard, np.concatenate(sent)[:len(heard)])
