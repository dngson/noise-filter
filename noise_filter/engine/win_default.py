"""Ask Windows which output device is the default right now.

PortAudio (sounddevice) reads the device list once, when it starts, so it never sees the user or
Windows switching the speaker while we run. This asks the Core Audio API directly, via ctypes.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

_RENDER = 0
_ROLES = (0, 2)          # default device, default communications device
_CLSCTX_ALL = 23
_STGM_READ = 0
_VT_LPWSTR = 31


class _GUID(ctypes.Structure):
    _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD),
                ("d4", ctypes.c_ubyte * 8)]


class _PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", _GUID), ("pid", wintypes.DWORD)]


class _PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", wintypes.WORD), ("r1", wintypes.WORD), ("r2", wintypes.WORD),
                ("r3", wintypes.WORD), ("ptr", ctypes.c_void_p), ("pad", ctypes.c_void_p)]


def _guid(text: str) -> _GUID:
    g = _GUID()
    ctypes.oledll.ole32.CLSIDFromString(text, ctypes.byref(g))
    return g


def _call(obj: ctypes.c_void_p, index: int, argtypes: tuple, *args) -> None:
    """Call method number `index` of a COM object; a failed HRESULT raises OSError."""
    vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)(vtable[index])(obj, *args)


def _release(obj: ctypes.c_void_p) -> None:
    if obj:
        vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)(vtable[2])(obj)


def _friendly_name(enumerator: ctypes.c_void_p, role: int) -> str | None:
    device, store = ctypes.c_void_p(), ctypes.c_void_p()
    value = _PROPVARIANT()
    out = ctypes.POINTER(ctypes.c_void_p)
    try:
        # IMMDeviceEnumerator::GetDefaultAudioEndpoint
        _call(enumerator, 4, (ctypes.c_int, ctypes.c_int, out), _RENDER, role, ctypes.byref(device))
        # IMMDevice::OpenPropertyStore
        _call(device, 4, (wintypes.DWORD, out), _STGM_READ, ctypes.byref(store))
        key = _PROPERTYKEY(_guid("{a45c254e-df1c-4efd-8020-67d146a850e0}"), 14)   # FriendlyName
        # IPropertyStore::GetValue
        _call(store, 5, (ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT)),
              ctypes.byref(key), ctypes.byref(value))
        return ctypes.wstring_at(value.ptr) if value.vt == _VT_LPWSTR and value.ptr else None
    finally:
        ctypes.windll.ole32.PropVariantClear(ctypes.byref(value))
        _release(store)
        _release(device)


def default_output_names() -> list[str]:
    """Names of the default output and the default communications output; [] if unknown."""
    try:
        ole32 = ctypes.windll.ole32
    except AttributeError:   # not Windows
        return []
    initialised = ole32.CoInitializeEx(None, 2) >= 0   # fails harmlessly if COM is already up
    enumerator = ctypes.c_void_p()
    names: list[str] = []
    try:
        clsid = _guid("{BCDE0395-E52F-467C-8E3D-C4579291692E}")   # MMDeviceEnumerator
        iid = _guid("{A95664D2-9614-4F35-A746-DE8DB63617E6}")     # IMMDeviceEnumerator
        ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(clsid), None, _CLSCTX_ALL,
                                             ctypes.byref(iid), ctypes.byref(enumerator))
        for role in _ROLES:
            try:
                name = _friendly_name(enumerator, role)
            except OSError:      # no output device at all
                name = None
            if name:
                names.append(name)
    except OSError:
        pass
    finally:
        _release(enumerator)
        if initialised:
            ole32.CoUninitialize()
    return names
