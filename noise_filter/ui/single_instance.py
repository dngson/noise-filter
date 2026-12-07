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


# ---- "show yourself": a second launch asks the running copy to open its window ----------------
# A named auto-reset event carries no data, so another process can do no more than make the
# settings window appear.
SHOW_EVENT = "Local\\NoiseFilterShow"
EVENT_MODIFY_STATE = 0x0002
WAIT_OBJECT_0 = 0

_k32.CreateEventW.restype = wintypes.HANDLE
_k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
_k32.OpenEventW.restype = wintypes.HANDLE
_k32.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_k32.SetEvent.argtypes = [wintypes.HANDLE]
_k32.WaitForSingleObject.restype = wintypes.DWORD
_k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]


def create_show_event(name: str = SHOW_EVENT) -> int | None:
    """In the running app: the event later launches signal. None if it cannot be made."""
    handle = _k32.CreateEventW(None, False, False, name)
    if not handle:
        return None
    _handles.append(handle)
    return handle


def show_requested(handle: int | None) -> bool:
    """Non-blocking: True once per signal_show()."""
    if not handle:
        return False
    return _k32.WaitForSingleObject(handle, 0) == WAIT_OBJECT_0


def signal_show(name: str = SHOW_EVENT) -> None:
    """In a second launch: ask the running app to show its window. Silently does nothing if
    there is no running app to ask."""
    handle = _k32.OpenEventW(EVENT_MODIFY_STATE, False, name)
    if not handle:
        return
    try:
        _k32.SetEvent(handle)
    finally:
        _k32.CloseHandle(handle)
