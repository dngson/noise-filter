"""Start with Windows: a value under HKCU\\...\\Run."""
import winreg

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "NoiseFilter"


def set_enabled(on: bool, exe_path: str, key: str = RUN_KEY, value: str = VALUE) -> None:
    if on:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.SetValueEx(k, value, 0, winreg.REG_SZ, f'"{exe_path}"')
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, value)
    except FileNotFoundError:
        pass


def is_enabled(key: str = RUN_KEY, value: str = VALUE) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.QueryValueEx(k, value)
        return True
    except FileNotFoundError:
        return False
