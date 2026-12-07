import numpy as np
import pytest

from noise_filter.engine import FRAME
from noise_filter.engine.denoiser import DfNativeDenoiser, PassthroughDenoiser, dll_path, model_path


@pytest.fixture(scope="module")
def df():
    d = DfNativeDenoiser(dll_path(), model_path())
    yield d
    d.close()


def white(n_frames, rms=0.05, seed=1):
    rng = np.random.default_rng(seed)
    return (rng.standard_normal(FRAME * n_frames) * rms).astype(np.float32)


def run(d, signal, atten):
    return np.concatenate([d.process(f, atten) for f in signal.reshape(-1, FRAME)])


def rms(a):
    return float(np.sqrt(np.mean(a ** 2)) + 1e-12)


def test_passthrough_identity():
    x = np.random.default_rng(0).standard_normal(480).astype(np.float32) * 0.1
    assert np.array_equal(PassthroughDenoiser().process(x, 40.0), x)


def test_df_shape_dtype(df):
    y = df.process(np.zeros(480, np.float32), 40.0)
    assert y.shape == (480,) and y.dtype == np.float32


def test_df_silence_stays_quiet(df):
    df.reset()
    out = run(df, np.zeros(480 * 100, np.float32), 40.0)
    assert np.max(np.abs(out)) < 1e-3


def test_df_reduces_stationary_noise(df):
    df.reset()
    noise = white(300)
    out = run(df, noise, 100.0)
    assert 20 * np.log10(rms(out[480 * 100:]) / rms(noise[480 * 100:])) < -10


def test_df_lower_atten_keeps_more_noise(df):
    noise = white(300)
    df.reset()
    gentle = run(df, noise, 10.0)[480 * 100:]
    df.reset()
    strong = run(df, noise, 100.0)[480 * 100:]
    assert rms(gentle) > 2 * rms(strong)


def test_df_reset_clears_state(df):
    df.reset()
    run(df, white(100, rms=0.3), 100.0)
    df.reset()
    out = run(df, np.zeros(480 * 10, np.float32), 100.0)
    assert np.max(np.abs(out[480 * 5:])) < 1e-3


def test_df_survives_nan_and_loud_input(df):
    df.reset()
    bad = np.full(480, np.nan, np.float32)
    bad[:10] = np.inf
    bad[10:20] = 50.0
    y = df.process(bad, 40.0)
    assert np.all(np.isfinite(y))


def test_df_rejects_wrong_length(df):
    with pytest.raises(ValueError):
        df.process(np.zeros(479, np.float32), 40.0)
