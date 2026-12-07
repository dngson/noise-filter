"""Manual smoke test: run the real engine and print status/levels once a second.

Usage: python -m noise_filter.engine.smoke [seconds] [--monitor]
Record from "CABLE Output" (e.g. Windows Sound Recorder) while it runs, then listen.
"""
import sys
import time

from noise_filter.engine.denoiser import DfNativeDenoiser, dll_path, model_path
from noise_filter.engine.engine import AudioEngine


def main(argv: list[str]) -> int:
    seconds = float(next((a for a in argv if not a.startswith("--")), 30))
    eng = AudioEngine(lambda: DfNativeDenoiser(dll_path(), model_path()))
    eng.set_monitor("--monitor" in argv)
    eng.start(None)
    try:
        for _ in range(int(seconds)):
            time.sleep(1)
            i, o = eng.levels()
            print(f"{eng.status().name:9} in={i:6.1f} dBFS out={o:6.1f} dBFS mic={eng.current_input()} underruns/trims={eng.ring_stats()}", flush=True)
    finally:
        eng.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
