"""App controller: settings <-> engine, plus the real entry point `run()`."""
from __future__ import annotations

import os
import queue
import sys
import time
import traceback
from dataclasses import replace
from pathlib import Path
from typing import Callable

from noise_filter.config import Settings, default_settings_path, load_settings, save_settings
from noise_filter.engine import devices, win_default
from noise_filter.ui import autostart as autostart_mod
from noise_filter.ui import texts

SPEAKER_CHECK_S = 2.0


class App:
    def __init__(self, engine, settings_path: Path, *,
                 output_device: Callable = devices.default_output_device,
                 autostart=autostart_mod, exe_path: str | None = None,
                 resolve_input: Callable = devices.resolve_input,
                 default_outputs: Callable = win_default.default_output_names,
                 clock: Callable[[], float] = time.monotonic):
        self.engine = engine
        self.path = Path(settings_path)
        self.first_run = not self.path.exists()
        self.settings = load_settings(self.path)
        self.warning: str | None = None
        self._output_device = output_device
        self._autostart = autostart
        self._exe = exe_path or sys.executable
        self._resolve_input = resolve_input
        self._started = False
        self._default_outputs = default_outputs
        self._clock = clock
        self._next_speaker_check = 0.0
        self.cable_is_speaker = False   # Windows plays into the cable: the user hears nothing
        self.listeners: list[Callable[[], None]] = []

    def start(self) -> None:
        self.settings = self._apply(replace(self.settings))
        self.engine.start(self.settings.input_device)
        self._started = True

    def on_change(self, s: Settings, warning: str | None = None) -> None:
        prev = self.settings
        s = self._apply(replace(s))
        if warning:
            self.warning = warning
        if self._started and s.input_device != prev.input_device:
            self.engine.start(s.input_device)
        if s.autostart != prev.autostart:
            try:
                self._autostart.set_enabled(s.autostart, self._exe)
            except OSError:
                s.autostart = prev.autostart
        self.settings = s
        try:
            save_settings(s, self.path)
        except (OSError, ValueError):
            pass   # settings still apply for this session
        for fn in list(self.listeners):
            fn()

    def install_shortcuts(self, folders, make=None) -> None:
        """Start Menu/Desktop shortcuts for this exe; after a move, also re-point autostart."""
        from noise_filter.ui import shortcuts
        prev = self.settings.shortcuts_for
        if os.path.normcase(prev) == os.path.normcase(self._exe):
            return
        kwargs = {"make": make} if make else {}
        made_for = shortcuts.ensure_shortcuts(self._exe, prev, folders, **kwargs)
        if made_for == prev:
            return
        if prev and self.settings.autostart:
            try:
                self._autostart.set_enabled(True, self._exe)
            except OSError:
                pass
        self.settings = replace(self.settings, shortcuts_for=made_for)
        try:
            save_settings(self.settings, self.path)
        except (OSError, ValueError):
            pass

    def input_label(self) -> str | None:
        """The mic to show: the open one, else the one the engine would pick (it may not be open yet)."""
        current = self.engine.current_input()
        if current:
            return current
        try:
            dev = self._resolve_input(self.settings.input_device)
        except Exception:
            dev = None
        return dev.name if dev else None

    def poll(self) -> None:
        """Called on the UI thread every tick: picks up changes the engine made on its own."""
        self._check_speaker()
        if self.engine.take_monitor_dropped() and self.settings.monitor:
            self.on_change(replace(self.settings, monitor=False), warning=texts.MONITOR_DEVICE_CHANGED)

    def _check_speaker(self) -> None:
        now = self._clock()
        if now < self._next_speaker_check:
            return
        self._next_speaker_check = now + SPEAKER_CHECK_S
        try:
            names = self._default_outputs()
        except Exception:
            names = []
        # "CABLE Input" and "CABLE In 16ch" are both ends of the virtual cable.
        is_cable = any("CABLE" in n for n in names)
        if is_cable != self.cable_is_speaker:
            self.cable_is_speaker = is_cable
            for fn in list(self.listeners):
                fn()

    def toggle_filter(self) -> None:
        self.on_change(replace(self.settings, filter_enabled=not self.settings.filter_enabled))

    def retry(self) -> None:
        self.engine.retry()

    def quit(self) -> None:
        self.engine.stop()

    def _apply(self, s: Settings) -> Settings:
        self.engine.set_enabled(s.filter_enabled)
        self.engine.set_atten_db(s.atten_db)
        self.engine.set_echo_cancel(s.echo_cancel)
        self.warning = None
        if s.monitor:
            try:
                out = self._output_device()
            except Exception:
                out = None
            if out is not None and devices.looks_like_speaker(out.name):
                self.warning = texts.MONITOR_SPEAKER_WARNING
                s.monitor = False
        self.engine.set_monitor(s.monitor)
        return s


def run_jobs(jobs: queue.Queue) -> None:
    """Run every queued UI job. One failing job must not stop the rest, or the pump dies with it
    and the tray menu (Quit included) stops responding."""
    while True:
        try:
            job = jobs.get_nowait()
        except queue.Empty:
            return
        try:
            job()
        except Exception:
            traceback.print_exc()


LOG_MAX_BYTES = 1_000_000


def open_log(path: Path, max_bytes: int = LOG_MAX_BYTES):
    """Log file for the windowed exe, which has no console: errors would otherwise vanish.
    A file past max_bytes is started afresh, so it never grows without bound."""
    from datetime import datetime

    from noise_filter import __version__
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        big = path.stat().st_size > max_bytes
    except OSError:
        big = False
    f = open(path, "w" if big else "a", encoding="utf-8", errors="replace", buffering=1)
    f.write(f"--- Noise Filter {__version__}, {datetime.now():%Y-%m-%d %H:%M:%S} ---\n")
    return f


def run() -> int:
    from noise_filter.ui import single_instance
    if not single_instance.acquire():
        single_instance.signal_show()   # the running copy brings its window up
        return 0
    show_event = single_instance.create_show_event()

    if sys.stderr is None:   # windowed exe: keep tracebacks in a file next to the settings
        try:
            sys.stderr = sys.stdout = open_log(default_settings_path().parent / "log.txt")
        except OSError:
            pass

    import tkinter as tk

    from noise_filter.engine.denoiser import DfNativeDenoiser, dll_path, model_path
    from noise_filter.engine.engine import AudioEngine, EngineStatus
    from noise_filter.ui.settings_window import SettingsWindow
    from noise_filter.ui.tray import Tray

    engine = AudioEngine(lambda: DfNativeDenoiser(dll_path(), model_path()))
    app = App(engine, default_settings_path())
    app.start()
    if getattr(sys, "frozen", False):   # packaged exe only, never a dev run
        from noise_filter.ui import shortcuts
        try:
            app.install_shortcuts(shortcuts.default_folders())
        except OSError:
            pass

    root = tk.Tk()
    root.withdraw()
    root.title(texts.APP_NAME)
    try:
        from noise_filter.ui import icon
        root.iconphoto(True, tk.PhotoImage(master=root, file=str(icon.icon_path())))
    except (tk.TclError, OSError):
        pass   # a missing logo must never stop the app
    window = SettingsWindow(root, app)
    app.listeners.append(window.sync)

    # pystray calls back on its own thread; everything that touches tk or the app goes through here.
    jobs: queue.Queue = queue.Queue()

    def pump() -> None:
        try:
            run_jobs(jobs)
            app.poll()
            if single_instance.show_requested(show_event):
                window.show()
            tray.refresh(engine.status())
            tray.speaker_warning(app.cable_is_speaker)
        finally:
            root.after(100, pump)

    def shutdown() -> None:
        tray.stop()
        app.quit()
        root.destroy()

    tray = Tray(app, post=jobs.put, open_settings=window.show, quit=shutdown)
    tray.start()
    if app.first_run or engine.status() in (EngineStatus.NO_CABLE, EngineStatus.NO_MIC):
        window.show()
    root.after(100, pump)
    try:
        root.mainloop()
    finally:
        engine.stop()
    return 0
