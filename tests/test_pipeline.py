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


class ManualClock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t


class BoomResetFails(Boom):
    def reset(self): raise RuntimeError("df_create failed")


def degrade_by_overrun(d, clk, **kw):
    p = FramePipeline(d, budget_ms=-1, overrun_limit=2, clock=clk, **kw)  # every frame overruns
    p.process(ONES); p.process(ONES)
    assert p.state is PipelineState.DEGRADED
    return p


def test_request_recover_is_noop_when_not_degraded():
    d = Halver(); p = FramePipeline(d)
    p.request_recover(); p.process(ONES)
    assert d.resets == 0 and p.state is PipelineState.FILTERING


def test_request_recover_resets_on_the_processing_thread():
    d = Halver(); p = FramePipeline(d, clock=StepClock([15] * 20 + [2]))
    for _ in range(20):
        p.process(ONES)
    p.request_recover()
    assert d.resets == 0                      # not on the caller's thread
    assert np.allclose(p.process(ONES), 0.5)  # reset happens inside process()
    assert d.resets == 1 and p.state is PipelineState.FILTERING


def test_failed_reset_stays_degraded():
    p = FramePipeline(BoomResetFails())
    p.process(ONES)
    p.request_recover()
    assert np.array_equal(p.process(ONES), ONES)
    assert p.state is PipelineState.DEGRADED


def test_overrun_degrade_auto_recovers_with_backoff():
    d, clk = Halver(), ManualClock()
    p = degrade_by_overrun(d, clk, auto_recover_s=10)
    clk.t = 9.0; p.process(ONES)
    assert d.resets == 0
    clk.t = 10.5; p.process(ONES)
    assert d.resets == 1
    p.process(ONES)                           # overruns again -> degraded at 10.5
    assert p.state is PipelineState.DEGRADED
    clk.t = 25.0; p.process(ONES)
    assert d.resets == 1                      # second wait is 20 s
    clk.t = 31.0; p.process(ONES)
    assert d.resets == 2


def test_exception_degrade_does_not_auto_recover():
    class CountingBoom(Boom):
        resets = 0
        def reset(self): self.resets += 1
    d, clk = CountingBoom(), ManualClock()
    p = FramePipeline(d, clock=clk, auto_recover_s=10)
    p.process(ONES)
    clk.t = 1000.0; p.process(ONES)
    assert d.resets == 0 and p.state is PipelineState.DEGRADED
