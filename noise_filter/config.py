"""User settings: load/save as JSON in %APPDATA%\\noise-filter\\settings.json."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path

ATTEN_MIN_DB = 10.0
ATTEN_MAX_DB = 100.0


@dataclass
class Settings:
    input_device: str | None = None
    filter_enabled: bool = True
    atten_db: float = 40.0
    monitor: bool = False
    autostart: bool = False
    shortcuts_for: str = ""   # exe path the Start Menu/Desktop shortcuts point to
    echo_cancel: bool = True


def default_settings_path() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "noise-filter" / "settings.json"


def _writable(value: str) -> bool:
    try:
        value.encode("utf-8")   # a lone surrogate would make every later save fail
    except UnicodeEncodeError:
        return False
    return True


def _valid_type(name: str, value: object) -> bool:
    if name == "input_device":
        return value is None or (isinstance(value, str) and _writable(value))
    if name == "shortcuts_for":
        return isinstance(value, str) and _writable(value)
    if name == "atten_db":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, bool)


def load_settings(path: Path) -> Settings:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):   # RecursionError: absurdly nested JSON
        return Settings()
    if not isinstance(data, dict):
        return Settings()
    known = {f.name for f in fields(Settings)}
    values = {k: v for k, v in data.items() if k in known}
    if not all(_valid_type(k, v) for k, v in values.items()):
        return Settings()
    if "atten_db" in values:
        values["atten_db"] = min(ATTEN_MAX_DB, max(ATTEN_MIN_DB, float(values["atten_db"])))
    return Settings(**values)


def save_settings(s: Settings, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(asdict(s), f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
