"""PyInstaller entry for NoiseFilter.exe (windowed)."""
import sys

from noise_filter.__main__ import main

sys.exit(main(sys.argv[1:]))
