# noise-filter

Real-time mic noise filter for Windows calls. Mic → DeepFilterNet3 (libDF C API,
`models/df.dll`, CPU) → VB-Cable "CABLE Input"; call apps pick "CABLE Output".
Tray app (pystray) + tkinter settings window. User guide: `README_VI.txt`.

Design: `docs/superpowers/specs/2026-12-07-noise-filter-design.md`
Plan: `docs/superpowers/plans/2026-12-07-noise-filter.md`

## Dev setup (Windows, Python 3.12+; developed on 3.14)

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

`models/` must contain `df.dll` (libDF v0.5.6 C API, built with the `capi` feature)
and `DeepFilterNet3_onnx.tar.gz`.

## Run

```powershell
.\.venv\Scripts\python -m noise_filter              # tray app
.\.venv\Scripts\python -m noise_filter --bench 10   # CPU/latency bench
.\.venv\Scripts\python -m noise_filter.engine.smoke 5 --monitor
```

## Tests

```powershell
.\.venv\Scripts\python -m pytest
```

## Build the zip

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Produces `dist/NoiseFilter/` (`NoiseFilter.exe`, `NoiseFilterBench.exe`, `README_VI.txt`)
and `dist/NoiseFilter.zip`. Unsigned: SmartScreen warns on first run.
