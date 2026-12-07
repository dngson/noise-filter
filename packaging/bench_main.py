"""PyInstaller entry for NoiseFilterBench.exe (console): `NoiseFilterBench.exe [seconds]`."""
import sys

from noise_filter.__main__ import main

code = main(["--bench", *sys.argv[1:]])
if sys.stdin is not None and sys.stdin.isatty():
    try:  # double-clicked: keep the window open so the result can be read
        input("\nNhấn Enter để đóng…")
    except EOFError:
        pass
sys.exit(code)
