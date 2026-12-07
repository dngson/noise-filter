# Spike result: real-time DeepFilterNet3 on CPU — **GO**

Date: 2026-12-07. Measured on the dev machine (Intel Core i7-1165G7, Windows 11, Python 3.14.10).
**i5-1135G7 (ThinkBook) measurement is still pending** — done in Task 10 with `NoiseFilterBench.exe`.

## Backend chosen: libDF C API (`df.dll`) via ctypes — not ONNX

- The streaming ONNX route (torchDF in the `grazder/DeepFilterNet` fork, branch `torchDF-changes`, commit `1097015d`) needs torch 2.1, numpy < 2 and a Rust build of `pyDF` just to export; that stack does not exist for Python 3.14. Dropped.
- The official Rust library `libDF` (Rikorose/DeepFilterNet, tag **v0.5.6**, commit `978576aa8400552a4ce9730838c635aa30db5e61`) has a C API with exactly the frame API we need. It builds on this machine.
- License: DeepFilterNet is dual MIT / Apache-2.0 (copies in `models/LICENSE-MIT`, `models/LICENSE-APACHE`).

### Build recipe (reproducible)

```bash
git clone --depth 1 --branch v0.5.6 https://github.com/Rikorose/DeepFilterNet.git
cd DeepFilterNet
cargo update -p time          # old `time` crate fails on rustc 1.100 (E0282)
# keep the build machine's user folder out of panic messages in the DLL (since 0.2.1)
export RUSTFLAGS='--remap-path-prefix=C:\Users\<you>=~'
cargo rustc --release -p deep_filter --features capi --lib --crate-type cdylib
# -> target/release/df.dll (16.7 MB); model: models/DeepFilterNet3_onnx.tar.gz (8.0 MB)
```
Toolchain used: rustc/cargo 1.100.0.

## Files

- `models/df.dll` — libDF with C API (x86_64 Windows MSVC)
- `models/DeepFilterNet3_onnx.tar.gz` — DeepFilterNet3 model (from the same repo tag, `models/`)
- `spike/bench_libdf.py` — the benchmark
- `spike/street_noisy.wav` — input: `torchDF/examples/A1CIM28ZUCA8RX_M_Street_Near_Regular_SP_Mobile_Primary.wav` from the grazder fork (10 s, 48 kHz mono, street noise + speech)
- `spike/street_enhanced.wav` — output, for listening

## C API signature (what the denoiser wrapper needs)

```c
void*  df_create(const char* model_tar_gz_path, float atten_lim_db);  // ~316 ms
size_t df_get_frame_length(void* st);                                   // = 480
float  df_process_frame(void* st, float* in480, float* out480);          // returns local SNR (dB)
void   df_set_atten_lim(void* st, float lim_db);
void   df_free(void* st);
```

- One call = one 480-sample frame (10 ms @ 48 kHz), float32, mono. State is kept inside `st`.
- `atten_lim_db`: maximum attenuation in dB. Library default is 100 (= effectively unlimited). Lower = gentler, keeps more noise. Slider range 10–100 dB fits.
- Algorithmic latency: STFT window 960 (20 ms) + lookahead `conv_lookahead=2`, `df_lookahead=2` frames → about 30–40 ms. Leaves ~60 ms for buffers within the 100 ms budget.

## Numbers (i7-1165G7, 60 s of audio, atten 100 dB, single thread)

| Metric | Value | GO threshold |
|---|---|---|
| frame time p50 | 0.96 ms | — |
| frame time p99 | 2.16 ms | < 4 ms ✅ |
| frame time max | 31 ms (one outlier, first frames / OS) | — |
| real-time factor | 0.091 | < 0.5 ✅ |
| real-time CPU share of whole machine | ≈ 1.1 % (8 logical cores) | < 25 % ✅ |
| noise-only lead-in RMS | −22.6 → −60.9 dBFS (≈ 38 dB less) | audibly less noise ✅ |

Not listened to by the implementer — the user should listen to `spike/street_enhanced.wav`.

## Risks found

- **A Rust panic inside `df_process_frame` aborts the whole process** (panics cannot cross the C boundary). Python cannot catch it, so the pipeline's "fall back to passthrough" cannot cover it. Mitigation in the wrapper: only pass finite float32 frames of exactly 480 samples (replace NaN/Inf with 0, clip to [−1, 1]).
- An occasional 31 ms frame was seen; the engine's output buffer must absorb single spikes (the pipeline's overrun rule only reacts to sustained overruns — fine).
- `onnxruntime` is no longer needed.
