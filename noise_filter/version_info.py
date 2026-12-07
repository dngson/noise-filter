"""Windows file-version resource for the PyInstaller exes (shown in Properties > Details)."""
from __future__ import annotations

from noise_filter import __version__


def file_version() -> tuple[int, int, int, int]:
    major, minor, patch = (int(x) for x in __version__.split("."))
    return (major, minor, patch, 0)


def version_resource(exe_name: str, description: str):
    """Build a PyInstaller VSVersionInfo; imported only at build time."""
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct,
                                                     StringTable, VarFileInfo, VarStruct,
                                                     VSVersionInfo)
    v = file_version()
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=v, prodvers=v),
        kids=[
            StringFileInfo([StringTable("040904B0", [
                StringStruct("ProductName", "Noise Filter"),
                StringStruct("FileDescription", description),
                StringStruct("FileVersion", __version__),
                StringStruct("ProductVersion", __version__),
                StringStruct("InternalName", exe_name),
                StringStruct("OriginalFilename", f"{exe_name}.exe"),
            ])]),
            VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
        ],
    )
