import tkinter as tk

import pytest

from noise_filter.app import App
from noise_filter.config import Settings, load_settings
from noise_filter.engine.devices import Device
from noise_filter.engine.engine import EngineStatus
from noise_filter.ui import texts
from noise_filter.ui.settings_window import SettingsWindow, db_to_pct, pct_label, pct_to_db
from tests.fakes import FakeEngine


class FakeAutostart:
    def set_enabled(self, on, exe_path): pass


def test_pct_maps_the_whole_db_range():
    assert db_to_pct(10.0) == 0.0
    assert db_to_pct(100.0) == 100.0
    assert pct_to_db(0.0) == 10.0
    assert pct_to_db(100.0) == 100.0


def test_pct_round_trips_saved_db():
    for db in (10.0, 37.5, 70.0, 100.0):
        assert round(pct_to_db(db_to_pct(db)), 1) == db


def test_pct_label_is_a_whole_percent():
    assert pct_label(70.0) == "67%"
    assert pct_label(10.0) == "0%"
    assert pct_label(100.0) == "100%"


@pytest.fixture
def ui(tmp_path):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display for tk")
    root.withdraw()
    eng = FakeEngine()
    app = App(eng, tmp_path / "s.json", output_device=lambda: Device(5, "Headphones"),
              autostart=FakeAutostart(), exe_path="x.exe")
    app.on_change(Settings(atten_db=70.0))
    win = SettingsWindow(root, app)
    win.sync()
    yield win, app, eng, tmp_path
    root.destroy()


def test_window_shows_saved_level_as_percent(ui):
    win, *_ = ui
    assert win.pct_text.cget("text") == "67%"


def test_moving_slider_saves_db_and_updates_percent(ui):
    win, app, eng, tmp_path = ui
    win.pct.set(100.0)
    win._slid(100.0)
    win._changed()
    assert win.pct_text.cget("text") == "100%"
    assert ("set_atten_db", 100.0) in eng.calls
    assert load_settings(tmp_path / "s.json").atten_db == 100.0


def test_level_meters_sit_in_the_mic_card(ui):
    win, *_ = ui
    assert win.level_in.master is win.level_out.master
    assert str(win.level_in.master).startswith(str(win.mic_card))
    assert str(win.mic_box).startswith(str(win.mic_card))


def test_no_cable_shows_install_box_instead_of_call_hint(ui):
    win, app, eng, _ = ui
    eng._status = EngineStatus.NO_CABLE
    win._visible = True
    win._tick()
    assert win.cable_box.winfo_manager() and not win.call_hint.winfo_manager()
    assert win.retry_btn.winfo_manager()
    eng._status = EngineStatus.FILTERING
    win._tick()
    assert not win.cable_box.winfo_manager() and win.call_hint.winfo_manager()
    assert not win.retry_btn.winfo_manager()


def test_warning_box_only_when_there_is_a_warning(ui):
    win, app, *_ = ui
    assert not win.warn_box.winfo_manager()
    app.warning = texts.MONITOR_SPEAKER_WARNING
    win.sync()
    assert win.warn_box.winfo_manager()
    assert win.warn_text.cget("text") == texts.MONITOR_SPEAKER_WARNING


def test_echo_switch_saves_the_choice(ui):
    win, app, eng, tmp_path = ui
    assert win.echo.get() is True
    win.echo_switch.toggle()
    assert ("set_echo_cancel", False) in eng.calls
    assert load_settings(tmp_path / "s.json").echo_cancel is False


def test_echo_warning_follows_the_engine(ui):
    win, app, eng, _ = ui
    win._visible = True
    win._tick()
    assert not win.echo_warn_box.winfo_manager()
    eng.echo_broken = True
    win._tick()
    assert win.echo_warn_box.winfo_manager()
    eng.echo_broken = False
    win._tick()
    assert not win.echo_warn_box.winfo_manager()
