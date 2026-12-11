"""Warn when Windows plays sound into the virtual cable, so the user hears nothing."""
import tkinter as tk

import pytest

from noise_filter.app import App
from noise_filter.engine import win_default
from noise_filter.engine.devices import Device
from noise_filter.ui import texts
from tests.fakes import FakeEngine

CABLE = "CABLE Input (VB-Audio Virtual Cable)"
CABLE_16 = "CABLE In 16ch (VB-Audio Virtual Cable)"
SPEAKERS = "Speakers (Realtek(R) Audio)"


class FakeAutostart:
    def set_enabled(self, on, exe_path): pass


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


def make(tmp_path, names):
    clock = Clock()
    app = App(FakeEngine(), tmp_path / "s.json", output_device=lambda: Device(5, "Headphones"),
              autostart=FakeAutostart(), exe_path="x.exe",
              default_outputs=lambda: list(names), clock=clock)
    return app, clock


@pytest.mark.parametrize("names, expected", [
    ([SPEAKERS, SPEAKERS], False),
    ([CABLE, SPEAKERS], True),      # default device only
    ([SPEAKERS, CABLE], True),      # communications device only (call apps use this one)
    ([CABLE_16, SPEAKERS], True),
    ([], False),                    # Windows could not say: stay quiet
])
def test_cable_as_speaker_is_detected(tmp_path, names, expected):
    app, _ = make(tmp_path, names)
    app.poll()
    assert app.cable_is_speaker is expected


def test_change_is_picked_up_while_running_and_listeners_told_once(tmp_path):
    names = [SPEAKERS]
    app, clock = make(tmp_path, names)
    seen = []
    app.listeners.append(lambda: seen.append(app.cable_is_speaker))
    app.poll()
    names[:] = [CABLE]
    app.poll()                       # too soon to ask Windows again
    assert app.cable_is_speaker is False and seen == []
    clock.t += 2.0
    app.poll()
    clock.t += 2.0
    app.poll()
    assert app.cable_is_speaker is True and seen == [True]
    names[:] = [SPEAKERS]
    clock.t += 2.0
    app.poll()
    assert app.cable_is_speaker is False and seen == [True, False]


def test_failing_lookup_does_not_raise(tmp_path):
    app, _ = make(tmp_path, [])
    app._default_outputs = lambda: 1 / 0
    app.poll()
    assert app.cable_is_speaker is False


def test_window_shows_box_only_while_cable_is_the_speaker(tmp_path):
    from noise_filter.ui.settings_window import SettingsWindow
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display for tk")
    root.withdraw()
    try:
        names = [SPEAKERS]
        app, clock = make(tmp_path, names)
        win = SettingsWindow(root, app)
        app.listeners.append(win.sync)
        win.sync()
        assert not win.speaker_box.winfo_manager()
        names[:] = [CABLE]
        clock.t += 2.0
        app.poll()
        assert win.speaker_box.winfo_manager()
        names[:] = [SPEAKERS]
        clock.t += 2.0
        app.poll()
        assert not win.speaker_box.winfo_manager()
    finally:
        root.destroy()


def test_tray_notifies_once_each_time_it_starts(tmp_path):
    from noise_filter.ui.tray import Tray
    app, _ = make(tmp_path, [])
    tray = Tray(app, post=lambda f: None, open_settings=lambda: None, quit=lambda: None)
    sent = []
    tray._icon.notify = lambda message, title=None: sent.append(message)
    for flag in (False, True, True, False, True):
        tray.speaker_warning(flag)
    assert sent == [texts.SPEAKER_IS_CABLE_WARNING] * 2


def test_real_windows_lookup_returns_names():
    names = win_default.default_output_names()
    assert isinstance(names, list) and all(isinstance(n, str) and n for n in names)
