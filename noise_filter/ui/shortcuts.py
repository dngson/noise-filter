"""Start Menu / Desktop shortcuts, made when the packaged exe first runs (or after it moves)."""
from __future__ import annotations

import ctypes
import os
import subprocess
from pathlib import Path
from typing import Callable, Iterable

LINK_NAME = "Noise Filter.lnk"

_CSIDL_PROGRAMS = 0x02            # Start Menu\Programs
_CSIDL_DESKTOPDIRECTORY = 0x10
_CREATE_NO_WINDOW = 0x08000000

_PS = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:NF_LINK);"
       "$s.TargetPath=$env:NF_TARGET;"
       "$s.WorkingDirectory=(Split-Path -Parent $env:NF_TARGET);"
       "$s.IconLocation=$env:NF_TARGET+',0';"
       "$s.Description='Loc tieng on mic';"
       "$s.Save()")


def _powershell() -> str:
    """Full path, so a powershell.exe planted next to NoiseFilter.exe or in the working
    directory is never the one that runs."""
    root = os.environ.get("SystemRoot") or r"C:\Windows"
    return os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")


def make_link(link: Path, target: str) -> None:
    """Write a .lnk via the WScript.Shell COM object (paths go through env, never the command line)."""
    link = Path(link)
    link.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "NF_LINK": str(link), "NF_TARGET": target}
    r = subprocess.run([_powershell(), "-NoProfile", "-NonInteractive", "-Command", _PS],
                       env=env, capture_output=True, timeout=30, creationflags=_CREATE_NO_WINDOW)
    if r.returncode != 0 or not link.is_file():
        raise OSError(f"could not create shortcut {link}")


def _shell_folder(csidl: int) -> Path:
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf) != 0:
        raise OSError(f"no shell folder {csidl}")
    return Path(buf.value)


def default_folders() -> list[Path]:
    return [_shell_folder(_CSIDL_PROGRAMS), _shell_folder(_CSIDL_DESKTOPDIRECTORY)]


def ensure_shortcuts(exe: str, made_for: str, folders: Iterable[Path],
                     make: Callable[[Path, str], None] = make_link) -> str:
    """Create shortcuts to `exe` unless they were already made for this exact path.

    Returns the path to record as `made_for`: `exe` on success, the old value on failure
    (so the next start tries again). A shortcut the user deleted is not brought back.
    """
    if os.path.normcase(exe) == os.path.normcase(made_for or ""):
        return made_for
    try:
        for folder in folders:
            make(Path(folder) / LINK_NAME, exe)
    except (OSError, subprocess.SubprocessError):
        return made_for
    return exe
