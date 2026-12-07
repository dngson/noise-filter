"""Settings window (tkinter). Closing it hides it; the tray keeps running."""
from __future__ import annotations

import tkinter as tk
import webbrowser
from dataclasses import replace
from tkinter import ttk

from noise_filter.config import ATTEN_MAX_DB, ATTEN_MIN_DB
from noise_filter.engine import devices
from noise_filter.engine.engine import EngineStatus
from noise_filter.ui import texts

FAULTS = (EngineStatus.DEGRADED, EngineStatus.NO_CABLE, EngineStatus.NO_MIC)


class SettingsWindow:
    def __init__(self, root: tk.Tk, app):
        self.app = app
        self.win = tk.Toplevel(root)
        self.win.title(texts.APP_TITLE)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.hide)
        self.win.withdraw()
        self._visible = False

        f = ttk.Frame(self.win, padding=14)
        f.grid(sticky="nsew")
        f.columnconfigure(1, weight=1)
        row = 0

        ttk.Label(f, text=texts.LABEL_MIC).grid(row=row, column=0, sticky="w", pady=4)
        self.mic = tk.StringVar()
        self.mic_box = ttk.Combobox(f, textvariable=self.mic, state="readonly", width=44,
                                    postcommand=lambda: self._fill_mics(refresh=True))
        self.mic_box.grid(row=row, column=1, columnspan=2, sticky="ew", pady=4)
        self.mic_box.bind("<<ComboboxSelected>>", lambda e: self._mic_changed())
        row += 1

        self.enabled = tk.BooleanVar()
        ttk.Checkbutton(f, text=texts.LABEL_FILTER, variable=self.enabled,
                        command=self._changed).grid(row=row, column=0, columnspan=3, sticky="w", pady=4)
        row += 1

        ttk.Label(f, text=texts.LABEL_ATTEN).grid(row=row, column=0, sticky="w")
        sf = ttk.Frame(f)
        sf.grid(row=row, column=1, columnspan=2, sticky="ew")
        ttk.Label(sf, text=texts.LABEL_ATTEN_LOW).pack(side="left")
        self.atten = tk.DoubleVar()
        # While dragging only the engine follows; the setting is saved once, on release.
        scale = ttk.Scale(sf, from_=ATTEN_MIN_DB, to=ATTEN_MAX_DB, variable=self.atten, length=260,
                          command=lambda v: app.engine.set_atten_db(round(float(v), 1)))
        scale.pack(side="left", padx=6)
        scale.bind("<ButtonRelease-1>", lambda e: self._changed())
        scale.bind("<KeyRelease>", lambda e: self._changed())
        ttk.Label(sf, text=texts.LABEL_ATTEN_HIGH).pack(side="left")
        row += 1

        self.monitor = tk.BooleanVar()
        ttk.Checkbutton(f, text=texts.LABEL_MONITOR, variable=self.monitor,
                        command=self._changed).grid(row=row, column=0, columnspan=3, sticky="w", pady=(8, 0))
        row += 1
        self.warning = ttk.Label(f, foreground="#b35c00", wraplength=380)
        self.warning.grid(row=row, column=0, columnspan=3, sticky="w")
        row += 1

        self.level_in = self._level_bar(f, row, texts.LABEL_LEVEL_IN); row += 1
        self.level_out = self._level_bar(f, row, texts.LABEL_LEVEL_OUT); row += 1

        self.autostart = tk.BooleanVar()
        ttk.Checkbutton(f, text=texts.LABEL_AUTOSTART, variable=self.autostart,
                        command=self._changed).grid(row=row, column=0, columnspan=3, sticky="w", pady=(8, 4))
        row += 1

        ttk.Separator(f).grid(row=row, column=0, columnspan=3, sticky="ew", pady=6); row += 1
        sr = ttk.Frame(f)
        sr.grid(row=row, column=0, columnspan=3, sticky="ew"); row += 1
        ttk.Label(sr, text=texts.LABEL_STATUS + ":").pack(side="left")
        self.status = ttk.Label(sr, font=("Segoe UI", 9, "bold"))
        self.status.pack(side="left", padx=6)
        self.retry_btn = ttk.Button(sr, text=texts.MENU_RETRY, command=app.retry)

        self.guide = ttk.Label(f, text=texts.CABLE_GUIDE, wraplength=380)
        self.link = tk.Label(f, text=texts.CABLE_LINK, fg="#0a58ca", cursor="hand2",
                             font=("Segoe UI", 9, "underline"))
        self.link.bind("<Button-1>", lambda e: webbrowser.open(devices.CABLE_DOWNLOAD_URL))
        self._guide_row = row
        row += 2
        ttk.Label(f, text=texts.CALL_APP_HINT, foreground="#555", wraplength=380).grid(
            row=row, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self._shown_status: EngineStatus | None = None

    @staticmethod
    def _level_bar(parent, row, label):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w")
        bar = ttk.Progressbar(parent, maximum=90, length=300)
        bar.grid(row=row, column=1, columnspan=2, sticky="ew", pady=2)
        return bar

    # ---- show / hide / sync ----------------------------------------------
    def show(self) -> None:
        self.sync()
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()
        if not self._visible:
            self._visible = True
            self._tick()

    def hide(self) -> None:
        self._visible = False
        self.win.withdraw()

    def sync(self) -> None:
        s = self.app.settings
        self._fill_mics()
        self.mic.set(self.app.input_label() or texts.LABEL_NO_MIC_ITEM)
        self.enabled.set(s.filter_enabled)
        self.atten.set(s.atten_db)
        self.monitor.set(s.monitor)
        self.autostart.set(s.autostart)
        self.warning.configure(text=self.app.warning or "")

    def _fill_mics(self, refresh: bool = False) -> None:
        if refresh:   # opening the list: pick up headsets plugged in after launch
            names = self.app.engine.refresh_devices()
        else:
            try:
                names = [d.name for d in devices.list_input_devices()]
            except Exception:
                names = []
        self.mic_box.configure(values=names or [texts.LABEL_NO_MIC_ITEM])

    def _mic_changed(self) -> None:
        mic = self.mic.get()
        if mic not in ("", texts.LABEL_NO_MIC_ITEM):
            self.app.on_change(replace(self.app.settings, input_device=mic))

    def _changed(self) -> None:
        s = replace(self.app.settings,
                    filter_enabled=bool(self.enabled.get()),
                    atten_db=round(float(self.atten.get()), 1),
                    monitor=bool(self.monitor.get()),
                    autostart=bool(self.autostart.get()))
        if s != self.app.settings:
            self.app.on_change(s)

    def _tick(self) -> None:
        if not self._visible:
            return
        i, o = self.app.engine.levels()
        self.level_in["value"] = i + 90
        self.level_out["value"] = o + 90
        st = self.app.engine.status()
        if st is not self._shown_status:
            self._shown_status = st
            self.status.configure(text=texts.STATUS_TEXT[st])
            if st in FAULTS:
                self.retry_btn.pack(side="left", padx=6)
            else:
                self.retry_btn.pack_forget()
            if st is EngineStatus.NO_CABLE:
                self.guide.grid(row=self._guide_row, column=0, columnspan=3, sticky="w", pady=(6, 0))
                self.link.grid(row=self._guide_row + 1, column=0, columnspan=3, sticky="w")
            else:
                self.guide.grid_remove()
                self.link.grid_remove()
        self.win.after(100, self._tick)
