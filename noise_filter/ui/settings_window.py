"""Settings window (tkinter). Closing it hides it; the tray keeps running.

Layout, top to bottom: status card, a warning when Windows plays into the cable, then one card per topic (mic + meters,
filter on/off + level in %, echo cancellation, monitor + its warning, how to use it in a call),
then the autostart box.
"""
from __future__ import annotations

import os
import tkinter as tk
import webbrowser
from dataclasses import replace
from tkinter import ttk

from noise_filter.config import ATTEN_MAX_DB, ATTEN_MIN_DB
from noise_filter.engine import devices
from noise_filter.engine.engine import EngineStatus
from noise_filter.ui import texts

FAULTS = (EngineStatus.DEGRADED, EngineStatus.NO_CABLE, EngineStatus.NO_MIC)

BG = "#f3f5f4"
CARD = "#ffffff"
BORDER = "#e3e7e5"
TEXT = "#1b1f1d"
MUTED = "#55605b"
ACCENT = "#1d7f46"
OFF = "#8a948f"
WRAP = 340

FONT = ("Segoe UI", 10)
SMALL = ("Segoe UI", 9)
TITLE = ("Segoe UI Semibold", 10)


def db_to_pct(db: float) -> float:
    """Attenuation in dB (10–100) shown as 0–100 %."""
    return (db - ATTEN_MIN_DB) / (ATTEN_MAX_DB - ATTEN_MIN_DB) * 100.0


def pct_to_db(pct: float) -> float:
    return ATTEN_MIN_DB + pct / 100.0 * (ATTEN_MAX_DB - ATTEN_MIN_DB)


def pct_label(db: float) -> str:
    return f"{round(db_to_pct(db))}%"


def _hex(rgb, k: float = 1.0) -> str:
    return "#%02x%02x%02x" % tuple(int(c * k) for c in rgb)


class Switch(tk.Canvas):
    """A small on/off switch bound to a BooleanVar; click or Space toggles it."""
    W, H = 44, 24

    def __init__(self, parent, variable: tk.BooleanVar, command, label: str):
        super().__init__(parent, width=self.W, height=self.H, bg=parent["bg"],
                         highlightthickness=0, cursor="hand2", takefocus=1)
        self.var, self.command, self.label = variable, command, label
        self.bind("<Button-1>", lambda e: self.toggle())
        self.bind("<space>", lambda e: self.toggle())
        variable.trace_add("write", lambda *a: self.draw())
        self.draw()

    def toggle(self) -> None:
        self.var.set(not self.var.get())
        self.command()

    def draw(self) -> None:
        on = bool(self.var.get())
        self.delete("all")
        w, h, r = self.W - 1, self.H - 1, (self.H - 1) / 2
        fill, line = (ACCENT, ACCENT) if on else (CARD, OFF)
        self.create_oval(0, 0, h, h, fill=fill, outline=line)
        self.create_oval(w - h, 0, w, h, fill=fill, outline=line)
        self.create_rectangle(r, 0, w - r, h, fill=fill, outline="")
        self.create_line(r, 0, w - r, 0, fill=line)
        self.create_line(r, h, w - r, h, fill=line)
        x = w - r if on else r
        self.create_oval(x - 7, r - 7, x + 7, r + 7, fill=CARD if on else "#5d6762", outline="")


class SettingsWindow:
    def __init__(self, root: tk.Tk, app):
        self.app = app
        self.win = tk.Toplevel(root, bg=BG)
        self.win.title(texts.APP_TITLE)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.hide)
        self.win.withdraw()
        self._visible = False
        self._shown_status: EngineStatus | None = None

        st = ttk.Style(self.win)
        st.configure("Bg.TCheckbutton", background=BG, foreground=TEXT, font=FONT)
        st.configure("Card.Horizontal.TScale", background=CARD)

        body = tk.Frame(self.win, bg=BG, padx=16, pady=16)
        body.pack(fill="both", expand=True)

        self._build_status(body)
        self._build_speaker_warning(body)
        self._build_mic(body)
        self._build_filter(body)
        self._build_echo(body)
        self._build_monitor(body)
        self._build_call(body)

        self.autostart = tk.BooleanVar()
        ttk.Checkbutton(body, text=texts.LABEL_AUTOSTART, variable=self.autostart,
                        style="Bg.TCheckbutton", command=self._changed).pack(anchor="w", padx=2)

    # ---- building blocks ---------------------------------------------------
    @staticmethod
    def _card(parent) -> tk.Frame:
        c = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightcolor=BORDER,
                     highlightthickness=1, padx=14, pady=12)
        c.pack(fill="x", pady=(0, 12))
        return c

    @staticmethod
    def _label(parent, text="", font=FONT, fg=TEXT, **kw) -> tk.Label:
        return tk.Label(parent, text=text, font=font, fg=fg, bg=parent["bg"], **kw)

    def _build_status(self, body) -> None:
        c = self._card(body)
        try:
            from PIL import ImageTk

            from noise_filter.ui import icon
            self._logo = ImageTk.PhotoImage(icon.logo(40), master=self.win)
            self._label(c, image=self._logo).pack(side="left", padx=(0, 12))
        except Exception:
            pass   # a missing logo must never stop the window
        col = tk.Frame(c, bg=CARD)
        col.pack(side="left", fill="x", expand=True)
        self._label(col, texts.LABEL_STATUS, font=SMALL, fg=MUTED).pack(anchor="w")
        row = tk.Frame(col, bg=CARD)
        row.pack(anchor="w")
        self.status_dot = tk.Canvas(row, width=10, height=10, bg=CARD, highlightthickness=0)
        self.status_dot.pack(side="left", padx=(0, 6))
        self.status = self._label(row, font=("Segoe UI Semibold", 11))
        self.status.pack(side="left")
        self.retry_btn = ttk.Button(c, text=texts.MENU_RETRY, command=self.app.retry)

    def _build_speaker_warning(self, body) -> None:
        """Not packed here: sync() shows it above the mic card only while it applies."""
        self.speaker_box = tk.Frame(body, bg="#fff4e5", highlightbackground="#f3d3a6",
                                    highlightthickness=1, padx=14, pady=10)
        self._label(self.speaker_box, "⚠ " + texts.SPEAKER_IS_CABLE_WARNING, font=SMALL, fg="#8a4300",
                    wraplength=WRAP, justify="left").pack(anchor="w")
        link = tk.Label(self.speaker_box, text=texts.SOUND_SETTINGS_LINK, fg="#0b5cad", bg="#fff4e5",
                        cursor="hand2", font=("Segoe UI Semibold", 10, "underline"))
        link.pack(anchor="w", pady=(4, 0))
        link.bind("<Button-1>", lambda e: os.startfile("ms-settings:sound"))

    def _build_mic(self, body) -> None:
        c = self.mic_card = self._card(body)
        self._label(c, texts.SECTION_MIC, font=TITLE).pack(anchor="w")
        self._label(c, texts.LABEL_MIC, font=SMALL, fg=MUTED).pack(anchor="w", pady=(8, 2))
        self.mic = tk.StringVar()
        self.mic_box = ttk.Combobox(c, textvariable=self.mic, state="readonly", width=48, font=FONT,
                                    postcommand=lambda: self._fill_mics(refresh=True))
        self.mic_box.pack(fill="x")
        self.mic_box.bind("<<ComboboxSelected>>", lambda e: self._mic_changed())
        meters = tk.Frame(c, bg=CARD)
        meters.pack(fill="x", pady=(10, 0))
        meters.columnconfigure(1, weight=1)
        self.level_in = self._meter(meters, 0, texts.LABEL_LEVEL_IN)
        self.level_out = self._meter(meters, 1, texts.LABEL_LEVEL_OUT)

    def _meter(self, parent, row, label) -> ttk.Progressbar:
        self._label(parent, label, font=SMALL, fg=MUTED).grid(row=row, column=0, sticky="w", padx=(0, 10))
        bar = ttk.Progressbar(parent, maximum=90)
        bar.grid(row=row, column=1, sticky="ew", pady=3)
        return bar

    def _build_filter(self, body) -> None:
        c = self._card(body)
        head = tk.Frame(c, bg=CARD)
        head.pack(fill="x")
        self._label(head, texts.SECTION_FILTER, font=TITLE).pack(side="left")
        self.enabled = tk.BooleanVar()
        Switch(head, self.enabled, self._changed, texts.LABEL_FILTER).pack(side="right")

        top = tk.Frame(c, bg=CARD)
        top.pack(fill="x", pady=(10, 2))
        self.atten_title = self._label(top, texts.LABEL_ATTEN)
        self.atten_title.pack(side="left", anchor="s")
        self.pct_text = self._label(top, font=("Segoe UI Semibold", 16), fg=ACCENT)
        self.pct_text.pack(side="right")

        self.pct = tk.DoubleVar()
        # While dragging only the engine follows; the setting is saved once, on release.
        self.scale = ttk.Scale(c, from_=0, to=100, variable=self.pct, style="Card.Horizontal.TScale",
                               command=lambda v: self._slid(float(v)))
        self.scale.pack(fill="x")
        self.scale.bind("<ButtonRelease-1>", lambda e: self._changed())
        self.scale.bind("<KeyRelease>", lambda e: self._changed())

        hints = tk.Frame(c, bg=CARD)
        hints.pack(fill="x", pady=(2, 0))
        self._label(hints, texts.LABEL_ATTEN_LOW, font=SMALL, fg=MUTED).pack(side="left")
        self._label(hints, texts.LABEL_ATTEN_HIGH, font=SMALL, fg=MUTED).pack(side="right")

    def _switch_card(self, body, title: str, hint: str, label: str) -> tuple[tk.Frame, tk.BooleanVar, Switch]:
        """A card with a title, a one-line hint and a switch on the right."""
        c = self._card(body)
        head = tk.Frame(c, bg=CARD)
        head.pack(fill="x")
        col = tk.Frame(head, bg=CARD)
        col.pack(side="left", fill="x", expand=True)
        self._label(col, title, font=TITLE).pack(anchor="w")
        self._label(col, hint, font=SMALL, fg=MUTED).pack(anchor="w")
        var = tk.BooleanVar()
        switch = Switch(head, var, self._changed, label)
        switch.pack(side="right")
        return c, var, switch

    def _warning_box(self, parent) -> tuple[tk.Frame, tk.Label]:
        """An orange box for a warning; the caller packs it when there is one."""
        box = tk.Frame(parent, bg="#fff4e5", highlightbackground="#f3d3a6",
                       highlightthickness=1, padx=10, pady=8)
        text = self._label(box, font=SMALL, fg="#8a4300", wraplength=WRAP - 30, justify="left")
        self._label(box, "⚠", font=SMALL, fg="#8a4300").pack(side="left", anchor="n", padx=(0, 6))
        text.pack(side="left")
        return box, text

    def _build_echo(self, body) -> None:
        c, self.echo, self.echo_switch = self._switch_card(
            body, texts.SECTION_ECHO, texts.ECHO_HINT, texts.LABEL_ECHO)
        self.echo_warn_box, text = self._warning_box(c)
        text.configure(text=texts.ECHO_WARNING)

    def _build_monitor(self, body) -> None:
        c, self.monitor, _ = self._switch_card(
            body, texts.SECTION_MONITOR, texts.MONITOR_HINT, texts.LABEL_MONITOR)
        self.warn_box, self.warn_text = self._warning_box(c)

    def _build_call(self, body) -> None:
        c = self._card(body)
        self._label(c, texts.SECTION_CALL, font=TITLE).pack(anchor="w", pady=(0, 6))
        self.call_hint = tk.Frame(c, bg=CARD)
        self._label(self.call_hint, texts.CALL_APP_HINT).pack(side="left")
        tk.Label(self.call_hint, text=texts.CABLE_OUTPUT_NAME, font=TITLE, fg="#17663a",
                 bg="#e8f5ec", padx=6).pack(side="left", padx=(6, 0))

        self.cable_box = tk.Frame(c, bg="#fdecec", highlightbackground="#f2c4c4",
                                  highlightthickness=1, padx=10, pady=8)
        self._label(self.cable_box, texts.CABLE_GUIDE, font=SMALL, fg="#8f1d1d",
                    wraplength=WRAP - 20, justify="left").pack(anchor="w")
        link = tk.Label(self.cable_box, text=texts.CABLE_LINK, fg="#0b5cad", bg="#fdecec",
                        cursor="hand2", font=("Segoe UI Semibold", 10, "underline"))
        link.pack(anchor="w", pady=(4, 0))
        link.bind("<Button-1>", lambda e: webbrowser.open(devices.CABLE_DOWNLOAD_URL))
        self._show_call(has_cable=True)

    def _show_call(self, has_cable: bool) -> None:
        if has_cable:
            self.cable_box.pack_forget()
            self.call_hint.pack(anchor="w")
        else:
            self.call_hint.pack_forget()
            self.cable_box.pack(fill="x")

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
        self.pct.set(db_to_pct(s.atten_db))
        self.echo.set(s.echo_cancel)
        self.monitor.set(s.monitor)
        self.autostart.set(s.autostart)
        warning = self.app.warning or ""
        self.warn_text.configure(text=warning)
        if warning:
            self.warn_box.pack(fill="x", pady=(10, 0))
        else:
            self.warn_box.pack_forget()
        if self.app.cable_is_speaker:
            self.speaker_box.pack(fill="x", pady=(0, 12), before=self.mic_card)
        else:
            self.speaker_box.pack_forget()
        self._show_level()

    def _show_level(self) -> None:
        on = bool(self.enabled.get())
        self.pct_text.configure(text=pct_label(pct_to_db(self.pct.get())), fg=ACCENT if on else OFF)
        self.atten_title.configure(fg=TEXT if on else OFF)
        self.scale.state(["!disabled"] if on else ["disabled"])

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

    def _slid(self, pct: float) -> None:
        db = round(pct_to_db(pct), 1)
        self.pct_text.configure(text=pct_label(db))
        self.app.engine.set_atten_db(db)

    def _changed(self) -> None:
        s = replace(self.app.settings,
                    filter_enabled=bool(self.enabled.get()),
                    atten_db=round(pct_to_db(float(self.pct.get())), 1),
                    echo_cancel=bool(self.echo.get()),
                    monitor=bool(self.monitor.get()),
                    autostart=bool(self.autostart.get()))
        self._show_level()
        if s != self.app.settings:
            self.app.on_change(s)

    def _tick(self) -> None:
        if not self._visible:
            return
        i, o = self.app.engine.levels()
        self.level_in["value"] = i + 90
        self.level_out["value"] = o + 90
        if self.app.engine.echo_failed():
            self.echo_warn_box.pack(fill="x", pady=(10, 0))
        else:
            self.echo_warn_box.pack_forget()
        st = self.app.engine.status()
        if st is not self._shown_status:
            self._shown_status = st
            rgb = texts.STATUS_COLOUR[st]
            self.status.configure(text=texts.STATUS_TEXT[st], fg=_hex(rgb, 0.75))
            self.status_dot.delete("all")
            self.status_dot.create_oval(0, 0, 9, 9, fill=_hex(rgb), outline="")
            if st in FAULTS:
                self.retry_btn.pack(side="right")
            else:
                self.retry_btn.pack_forget()
            self._show_call(has_cable=st is not EngineStatus.NO_CABLE)
        self.win.after(100, self._tick)
