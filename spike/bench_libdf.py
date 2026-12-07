"""Throwaway spike: real-time DeepFilterNet3 via libDF C API (df.dll) on CPU.

Usage: python spike/bench_libdf.py [input.wav] [seconds] [atten_db]
"""
import ctypes
import sys
import time
from pathlib import Path

import numpy as np
import psutil
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
DLL = ROOT / "models" / "df.dll"
MODEL = ROOT / "models" / "DeepFilterNet3_onnx.tar.gz"

inp = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "spike" / "street_noisy.wav"
seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
atten = float(sys.argv[3]) if len(sys.argv) > 3 else 100.0

lib = ctypes.CDLL(str(DLL))
lib.df_create.restype = ctypes.c_void_p
lib.df_create.argtypes = [ctypes.c_char_p, ctypes.c_float]
lib.df_get_frame_length.restype = ctypes.c_size_t
lib.df_get_frame_length.argtypes = [ctypes.c_void_p]
lib.df_process_frame.restype = ctypes.c_float
lib.df_process_frame.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float)]
lib.df_set_atten_lim.argtypes = [ctypes.c_void_p, ctypes.c_float]
lib.df_free.argtypes = [ctypes.c_void_p]

t0 = time.perf_counter()
st = lib.df_create(str(MODEL).encode(), atten)
print(f"df_create: {(time.perf_counter() - t0) * 1000:.0f} ms")
hop = lib.df_get_frame_length(st)
print(f"frame length: {hop}")

audio, sr = sf.read(inp, dtype="float32")
assert sr == 48000 and audio.ndim == 1
reps = int(np.ceil(seconds * sr / len(audio)))
audio = np.tile(audio, reps)[: int(seconds * sr)]
n = len(audio) // hop
audio = audio[: n * hop]
out = np.zeros_like(audio)

fin = np.zeros(hop, np.float32)
fout = np.zeros(hop, np.float32)
pin = fin.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
pout = fout.ctypes.data_as(ctypes.POINTER(ctypes.c_float))

proc = psutil.Process()
proc.cpu_percent()
times = np.zeros(n)
wall0 = time.perf_counter()
for i in range(n):
    fin[:] = audio[i * hop:(i + 1) * hop]
    t = time.perf_counter()
    lib.df_process_frame(st, pin, pout)
    times[i] = time.perf_counter() - t
    out[i * hop:(i + 1) * hop] = fout
wall = time.perf_counter() - wall0
cpu_one_core = proc.cpu_percent()  # % of one core over the run (run is faster than real time)
lib.df_free(st)

audio_secs = n * hop / sr
rtf = wall / audio_secs
# Real-time CPU share of the whole machine: busy time per audio second / logical cores
rt_cpu_total = rtf * 100 / psutil.cpu_count()
ms = times * 1000
print(f"frames={n} audio={audio_secs:.1f}s wall={wall:.2f}s RTF={rtf:.3f}")
print(f"frame ms p50={np.percentile(ms, 50):.3f} p99={np.percentile(ms, 99):.3f} max={ms.max():.3f}")
print(f"cpu during run (one core=100): {cpu_one_core:.0f}%  -> est. real-time share of total CPU: {rt_cpu_total:.1f}%")

# Noise reduction on the first 0.5 s of the clip (assumed noise-only lead-in) vs whole clip
clip = int(10 * sr) // hop * hop
lead = int(0.5 * sr)
rms = lambda a: float(np.sqrt(np.mean(a ** 2)) + 1e-12)
print(f"lead-in RMS in={20*np.log10(rms(audio[:lead])):.1f} dBFS out={20*np.log10(rms(out[:lead])):.1f} dBFS")
print(f"whole-clip RMS in={20*np.log10(rms(audio[:clip])):.1f} dBFS out={20*np.log10(rms(out[:clip])):.1f} dBFS")
sf.write(ROOT / "spike" / "street_enhanced.wav", out[:clip], sr)
print("wrote spike/street_enhanced.wav")
