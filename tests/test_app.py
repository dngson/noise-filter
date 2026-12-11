from noise_filter.app import App
from noise_filter.config import Settings, load_settings, save_settings
from noise_filter.engine.devices import Device
from noise_filter.engine.engine import EngineStatus
from noise_filter.ui import texts
from noise_filter.ui.texts import STATUS_COLOUR, STATUS_TEXT
from tests.fakes import FakeEngine

HEADPHONES = lambda: Device(5, "Headphones (Realtek(R) Audio)")
SPEAKERS = lambda: Device(4, "Speakers (Realtek(R) Audio)")


class FakeAutostart:
    def __init__(self): self.calls = []
    def set_enabled(self, on, exe_path): self.calls.append(on)


def make(tmp_path, output=HEADPHONES, engine=None):
    eng = engine or FakeEngine()
    auto = FakeAutostart()
    app = App(eng, tmp_path / "s.json", output_device=output, autostart=auto, exe_path="x.exe")
    return app, eng, auto


def in_order(calls, *expected):
    it = iter(calls)
    return all(e in it for e in expected)


def test_app_applies_and_saves_settings(tmp_path):
    app, eng, _ = make(tmp_path)
    app.on_change(Settings(filter_enabled=False, atten_db=70.0))
    assert in_order(eng.calls, ("set_enabled", False), ("set_atten_db", 70.0))
    assert load_settings(tmp_path / "s.json").atten_db == 70.0


def test_start_applies_saved_settings_then_starts(tmp_path):
    save_settings(Settings(input_device="USB Mic", atten_db=55.0), tmp_path / "s.json")
    app, eng, _ = make(tmp_path)
    app.start()
    assert in_order(eng.calls, ("set_enabled", True), ("set_atten_db", 55.0), ("start", "USB Mic"))


def test_monitor_on_speaker_warns_and_stays_off(tmp_path):
    app, eng, _ = make(tmp_path, output=SPEAKERS)
    app.on_change(Settings(monitor=True))
    assert ("set_monitor", True) not in eng.calls
    assert app.warning == texts.MONITOR_SPEAKER_WARNING
    assert app.settings.monitor is False and load_settings(tmp_path / "s.json").monitor is False


def test_monitor_on_headphones_turns_on(tmp_path):
    app, eng, _ = make(tmp_path)
    app.on_change(Settings(monitor=True))
    assert ("set_monitor", True) in eng.calls and app.warning is None


def test_input_change_restarts_engine_on_new_mic(tmp_path):
    app, eng, _ = make(tmp_path)
    app.start()
    app.on_change(Settings(input_device="USB Mic"))
    assert eng.calls[-1] == ("start", "USB Mic")


def test_autostart_only_written_on_change(tmp_path):
    app, eng, auto = make(tmp_path)
    app.on_change(Settings(atten_db=50.0))
    assert auto.calls == []
    app.on_change(Settings(autostart=True))
    assert auto.calls == [True]


def test_toggle_filter(tmp_path):
    app, eng, _ = make(tmp_path)
    app.toggle_filter()
    assert app.settings.filter_enabled is False and ("set_enabled", False) in eng.calls


def test_every_status_has_text_and_colour():
    assert set(STATUS_TEXT) == set(EngineStatus) and set(STATUS_COLOUR) == set(EngineStatus)
    assert STATUS_TEXT[EngineStatus.FILTERING] == "Đang lọc"
    assert STATUS_TEXT[EngineStatus.NO_CABLE] == "Chưa cài VB-Cable"


def test_input_label_falls_back_to_resolved_mic_when_engine_has_none(tmp_path):
    eng = FakeEngine()
    eng.current_input = lambda: None
    app = App(eng, tmp_path / "s.json", output_device=HEADPHONES, autostart=FakeAutostart(),
              exe_path="x.exe", resolve_input=lambda saved: Device(1, "Microphone Array"))
    assert app.input_label() == "Microphone Array"


def test_input_label_is_none_when_no_mic_anywhere(tmp_path):
    eng = FakeEngine()
    eng.current_input = lambda: None
    app = App(eng, tmp_path / "s.json", output_device=HEADPHONES,
              autostart=FakeAutostart(), exe_path="x.exe", resolve_input=lambda saved: None)
    assert app.input_label() is None


def test_install_shortcuts_records_exe_and_skips_next_time(tmp_path):
    app, _, _ = make(tmp_path)
    made = []
    app.install_shortcuts([tmp_path / "desk"], make=lambda link, exe: made.append(exe))
    assert made == ["x.exe"]
    assert load_settings(tmp_path / "s.json").shortcuts_for == "x.exe"
    app2, _, _ = make(tmp_path)
    app2.install_shortcuts([tmp_path / "desk"], make=lambda link, exe: made.append(exe))
    assert made == ["x.exe"]


def test_moved_exe_repoints_enabled_autostart(tmp_path):
    save_settings(Settings(autostart=True, shortcuts_for="old.exe"), tmp_path / "s.json")
    app, _, auto = make(tmp_path)
    app.install_shortcuts([], make=lambda link, exe: None)
    assert auto.calls == [True]


def test_unsavable_settings_do_not_raise(tmp_path):
    app, eng, _ = make(tmp_path)
    app.on_change(Settings(input_device="\ud800", atten_db=60.0))
    assert app.settings.atten_db == 60.0


def test_run_jobs_survives_a_failing_job():
    import queue
    from noise_filter.app import run_jobs
    q, done = queue.Queue(), []
    q.put(lambda: 1 / 0)
    q.put(lambda: done.append("quit"))
    run_jobs(q)
    assert done == ["quit"] and q.empty()


def test_monitor_dropped_by_engine_turns_setting_off_and_warns(tmp_path):
    # F1: the engine turned the monitor off because the default output changed.
    eng = FakeEngine()
    app, eng, _ = make(tmp_path, engine=eng)
    app.on_change(Settings(monitor=True))
    seen = []
    app.listeners.append(lambda: seen.append(app.warning))
    eng.monitor_dropped = True
    app.poll()
    assert app.settings.monitor is False and load_settings(tmp_path / "s.json").monitor is False
    assert app.warning == texts.MONITOR_DEVICE_CHANGED and seen[-1] == texts.MONITOR_DEVICE_CHANGED
    eng.calls.clear()
    app.poll()                                   # nothing new: no change, no save
    assert eng.calls == []


def test_log_file_is_created_and_trimmed(tmp_path):
    from noise_filter.app import open_log
    path = tmp_path / "noise-filter" / "log.txt"
    f = open_log(path, max_bytes=100)
    f.write("x" * 500 + "\n"); f.close()
    assert path.stat().st_size > 100
    f = open_log(path, max_bytes=100)             # next launch starts a fresh file
    f.close()
    text = path.read_text(encoding="utf-8")
    assert "x" * 500 not in text and "Noise Filter" in text


def test_start_turns_echo_cancel_on_by_default(tmp_path):
    app, eng, _ = make(tmp_path)
    app.start()
    assert in_order(eng.calls, ("set_echo_cancel", True), ("start", None))
