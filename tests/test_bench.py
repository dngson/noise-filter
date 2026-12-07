import pytest
from noise_filter.bench import BenchResult, format_result, run_bench
from noise_filter.engine.denoiser import PassthroughDenoiser


def test_run_bench_counts_frames():
    r = run_bench(PassthroughDenoiser(), 1.0)
    assert r.frames == 100 and r.p50_ms >= 0 and r.rtf > 0 and r.cpu_percent_total >= 0


def test_format_pass():
    assert "ĐẠT" in format_result(BenchResult(6000, 1.0, 4.9, 0.1, 24.9)) \
        and "KHÔNG ĐẠT" not in format_result(BenchResult(6000, 1.0, 4.9, 0.1, 24.9))


def test_format_fail_on_p99():
    assert "KHÔNG ĐẠT" in format_result(BenchResult(6000, 1.0, 5.0, 0.1, 2.0))


def test_format_fail_on_cpu():
    assert "KHÔNG ĐẠT" in format_result(BenchResult(6000, 1.0, 2.0, 0.1, 25.0))


def test_cli_bench_parses_seconds(monkeypatch, capsys):
    import noise_filter.__main__ as m
    seen = {}
    monkeypatch.setattr(m, "_bench", lambda s: seen.update(s=s) or 0)
    assert m.main(["--bench", "2"]) == 0 and seen["s"] == 2.0
    assert m.main(["--bench"]) == 0 and seen["s"] == 60.0


@pytest.mark.parametrize("arg,expected", [("inf", 60.0), ("nan", 60.0), ("1e12", 3600.0), ("-5", 1.0), ("30", 30.0)])
def test_bench_seconds_are_bounded(arg, expected):
    from noise_filter.__main__ import _parse_seconds
    assert _parse_seconds([arg]) == expected
