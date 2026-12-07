"""Entry point: `python -m noise_filter` starts the app; `--bench [seconds]` runs the bench."""
from __future__ import annotations

import sys


def _bench(seconds: float) -> int:
    from noise_filter.bench import format_result, run_bench
    from noise_filter.engine.denoiser import DfNativeDenoiser, dll_path, model_path
    try:  # Vietnamese text on a legacy-codepage console
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    print("Đang đo hiệu năng bộ lọc, vui lòng chờ…", flush=True)
    d = DfNativeDenoiser(dll_path(), model_path())
    try:
        print(format_result(run_bench(d, seconds)))
    finally:
        d.close()
    return 0


def _parse_seconds(args: list[str], default: float = 60.0) -> float:
    for a in args:
        try:
            return max(1.0, float(a))
        except ValueError:
            continue
    return default


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--bench" in args:
        args.remove("--bench")
        return _bench(_parse_seconds(args))
    from noise_filter.app import run
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
