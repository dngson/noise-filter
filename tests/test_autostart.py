import winreg

import pytest

from noise_filter.ui.autostart import is_enabled, set_enabled

TEST_KEY = r"Software\noise-filter-test\Run"
EXE = r"C:\x\NoiseFilter.exe"


@pytest.fixture(autouse=True)
def cleanup():
    yield
    for k in (TEST_KEY, r"Software\noise-filter-test"):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, k)
        except OSError:
            pass


def test_autostart_roundtrip():
    set_enabled(True, EXE, key=TEST_KEY)
    assert is_enabled(key=TEST_KEY)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, TEST_KEY) as k:
        assert winreg.QueryValueEx(k, "NoiseFilter")[0] == '"' + EXE + '"'
    set_enabled(False, "", key=TEST_KEY)
    assert not is_enabled(key=TEST_KEY)


def test_disable_when_absent_is_noop():
    set_enabled(False, "", key=TEST_KEY)
    assert not is_enabled(key=TEST_KEY)
