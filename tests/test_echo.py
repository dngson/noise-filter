import numpy as np

from noise_filter.engine.echo import WebRtcEchoCanceller

SECONDS = 8
DELAY = 1440  # 30 ms from speaker to mic
TAIL = slice(48000 * 4, None)


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-12)


def run(ec, mic, ref):
    return np.concatenate([ec.process(mic[i:i + 480], ref[i:i + 480]) for i in range(0, len(mic), 480)])


def speech_like(seconds, seed=1):
    """Noise bursts with pauses. AEC3 treats steady noise as room noise and keeps it,
    so the far end in this test has to start and stop the way speech does."""
    rng = np.random.default_rng(seed)
    out = np.zeros(48000 * seconds, np.float32)
    i = 0
    while i < len(out):
        n = int(rng.uniform(0.08, 0.25) * 48000)
        k = int(rng.integers(8, 60))
        burst = np.convolve(rng.standard_normal(n + k), np.ones(k) / k, "valid")[:n] * np.hanning(n)
        burst *= rng.uniform(0.05, 0.15) / (burst.std() + 1e-9)
        part = out[i:i + n]
        part[:] = burst[:len(part)]
        i += n + int(rng.uniform(0.02, 0.2) * 48000)
    return out


def test_removes_delayed_copy_of_reference():
    far = speech_like(SECONDS)
    mic = np.concatenate((np.zeros(DELAY, np.float32), far[:-DELAY])) * np.float32(0.3)
    out = run(WebRtcEchoCanceller(), mic, far)
    assert out.dtype == np.float32 and len(out) == len(mic)
    assert db(out[TAIL]) < db(mic[TAIL]) - 25


def test_silent_reference_keeps_voice():
    t = np.arange(48000 * SECONDS) / 48000
    voice = (0.2 * np.sin(2 * np.pi * 300 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 3 * t))).astype(np.float32)
    out = run(WebRtcEchoCanceller(), voice, np.zeros_like(voice))
    assert abs(db(out[TAIL]) - db(voice[TAIL])) < 3


def test_bad_samples_do_not_get_through():
    frame = np.full(480, np.nan, np.float32)
    frame[0] = np.inf
    out = WebRtcEchoCanceller().process(frame, frame)
    assert np.isfinite(out).all()
