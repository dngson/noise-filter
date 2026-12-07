"""Bench mode: how fast does the denoiser run on this machine?"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import psutil

from noise_filter.engine import FRAME, SAMPLE_RATE
from noise_filter.engine.denoiser import Denoiser

P99_LIMIT_MS = 5.0
CPU_LIMIT_PCT = 25.0


@dataclass
class BenchResult:
    frames: int
    p50_ms: float
    p99_ms: float
    rtf: float
    cpu_percent_total: float


def run_bench(denoiser: Denoiser, seconds: float = 60.0) -> BenchResult:
    n = int(round(seconds * SAMPLE_RATE / FRAME))
    rng = np.random.default_rng(0)
    audio = (rng.standard_normal(n * FRAME) * 0.05).astype(np.float32)
    times = np.zeros(n)
    proc = psutil.Process()
    proc.cpu_percent()
    wall0 = time.perf_counter()
    for i in range(n):
        frame = audio[i * FRAME:(i + 1) * FRAME]
        t = time.perf_counter()
        denoiser.process(frame, 100.0)
        times[i] = time.perf_counter() - t
    wall = time.perf_counter() - wall0
    busy_one_core = proc.cpu_percent() / 100.0   # fraction of one core while running flat out
    rtf = wall / (n * FRAME / SAMPLE_RATE)
    # Share of the whole machine the filter would use when running in real time.
    cpu_total = busy_one_core * rtf * 100.0 / (psutil.cpu_count() or 1)
    ms = times * 1000.0
    return BenchResult(n, float(np.percentile(ms, 50)), float(np.percentile(ms, 99)), rtf, cpu_total)


def format_result(r: BenchResult) -> str:
    ok = r.p99_ms < P99_LIMIT_MS and r.cpu_percent_total < CPU_LIMIT_PCT
    return "\n".join([
        f"Số khung đã xử lý: {r.frames}",
        f"Thời gian mỗi khung: trung vị {r.p50_ms:.2f} ms, p99 {r.p99_ms:.2f} ms (giới hạn < {P99_LIMIT_MS:.0f} ms)",
        f"Hệ số thời gian thực (RTF): {r.rtf:.3f}",
        f"CPU ước tính khi chạy thật: {r.cpu_percent_total:.1f} % (giới hạn < {CPU_LIMIT_PCT:.0f} %)",
        f"Kết quả: {'ĐẠT' if ok else 'KHÔNG ĐẠT'}",
    ])
