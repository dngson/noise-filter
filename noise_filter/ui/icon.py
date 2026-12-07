"""App logo: one PNG shipped inside the package (works from source and from the PyInstaller bundle)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image


def icon_path() -> Path:
    return Path(__file__).parent / "assets" / "icon.png"


@lru_cache(maxsize=4)
def logo(size: int) -> Image.Image:
    with Image.open(icon_path()) as im:
        return im.convert("RGBA").resize((size, size), Image.LANCZOS)
