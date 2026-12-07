import numpy as np
import pytest

from noise_filter.engine.pipeline import FramePipeline, PipelineState
from tests.fakes import Boom, Halver, Recorder, StepClock

ONES = np.ones(480, np.float32)


def test_bypass_returns_input():
    p = FramePipeline(Halver()); p.enabled = False
    assert np.array_equal(p.process(ONES), ONES) and p.state is PipelineState.BYPASS


def test_filtering_uses_denoiser():
    p = FramePipeline(Halver())
    assert np.allclose(p.process(ONES), 0.5) and p.state is PipelineState.FILTERING


def test_exception_falls_back_to_passthrough():
    p = FramePipeline(Boom())
    assert np.array_equal(p.process(ONES), ONES)
    assert p.state is PipelineState.DEGRADED
    assert np.array_equal(p.process(ONES), ONES)


def test_sustained_overrun_degrades():
    p = FramePipeline(Halver(), budget_ms=10, overrun_limit=20, clock=StepClock([15]))
    for _ in range(19):
        p.process(ONES)
    assert p.state is PipelineState.FILTERING
    p.process(ONES)
    assert p.state is PipelineState.DEGRADED
    assert np.array_equal(p.process(ONES), ONES)  # degraded = passthrough


def test_single_overrun_does_not_degrade():
    p = FramePipeline(Halver(), clock=StepClock([15] + [2] * 5 + [15] * 19 + [2]))
    for _ in range(40):
        p.process(ONES)
    assert p.state is PipelineState.FILTERING


def test_pre_stage_runs_before_denoiser():
    order = []
    p = FramePipeline(Recorder(order), pre_stages=[lambda f: (order.append("pre"), f)[1]])
    p.process(np.zeros(480, np.float32))
    assert order == ["pre", "denoise"]


def test_levels_dbfs():
    p = FramePipeline(Halver()); p.process(np.full(480, 1.0, np.float32))
    i, o = p.levels()
    assert i == pytest.approx(0.0, abs=0.01) and o == pytest.approx(-6.02, abs=0.05)


def test_levels_floor_on_silence():
    p = FramePipeline(Halver()); p.process(np.zeros(480, np.float32))
    assert p.levels() == (-90.0, -90.0)


def test_output_is_clipped():
    class Loud:
        def process(self, f, a): return f * 4
        def reset(self): pass
    out = FramePipeline(Loud()).process(ONES * 0.5)
    assert out.max() == 1.0


def test_try_recover_leaves_degraded():
    d = Halver()
    p = FramePipeline(d, clock=StepClock([15] * 20 + [2]))
    for _ in range(20):
        p.process(ONES)
    assert p.state is PipelineState.DEGRADED
    p.try_recover()
    assert p.state is PipelineState.FILTERING and d.resets == 1
    assert np.allclose(p.process(ONES), 0.5)


def test_enable_after_bypass_returns_to_filtering():
    p = FramePipeline(Halver()); p.enabled = False; p.process(ONES)
    p.enabled = True; p.process(ONES)
    assert p.state is PipelineState.FILTERING
