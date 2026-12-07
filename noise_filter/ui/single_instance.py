"""One app per user session: a named Windows mutex held for the life of the process."""
import ctypes
from ctypes import wintypes

ERROR_ALREADY_EXISTS = 183
_handles: list[int] = []   # keep handles alive until the process exits

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateMutexW.restype = wintypes.HANDLE
_k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


def acquire(name: str = "Local\\NoiseFilterSingleInstance") -> bool:
    handle = _k32.CreateMutexW(None, False, name)
    if not handle:
        return True   # cannot tell; do not block the user from starting the app
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        _k32.CloseHandle(handle)
        return False
    _handles.append(handle)
    return True
