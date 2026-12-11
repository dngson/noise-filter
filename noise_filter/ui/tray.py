"""System tray icon (pystray, detached thread)."""
from __future__ import annotations

from typing import Callable

import pystray
from PIL import Image, ImageDraw

from noise_filter.engine.engine import EngineStatus
from noise_filter.ui import icon, texts

FAULTS = (EngineStatus.DEGRADED, EngineStatus.NO_CABLE, EngineStatus.NO_MIC)


def make_icon(colour: tuple[int, int, int]) -> Image.Image:
    """App logo with a status dot in the bottom-right corner."""
    img = icon.logo(64).copy()
    d = ImageDraw.Draw(img)
    d.ellipse((42, 42, 63, 63), fill=colour + (255,), outline=(255, 255, 255, 255), width=3)
    return img


class Tray:
    def __init__(self, app, post: Callable[[Callable[[], None]], None],
                 open_settings: Callable[[], None], quit: Callable[[], None]):
        self._app = app
        self._post = post
        self._status: EngineStatus | None = None
        self._speaker_warned = False
        menu = pystray.Menu(
            pystray.MenuItem(lambda _: texts.MENU_DISABLE if app.settings.filter_enabled else texts.MENU_ENABLE,
                             lambda: post(app.toggle_filter)),
            pystray.MenuItem(texts.MENU_SETTINGS, lambda: post(open_settings), default=True),
            pystray.MenuItem(texts.MENU_RETRY, lambda: post(app.retry),
                             visible=lambda _: self._status in FAULTS),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(texts.MENU_QUIT, lambda: post(quit)),
        )
        self._icon = pystray.Icon("noise-filter", make_icon(texts.STATUS_COLOUR[EngineStatus.STOPPED]),
                                  texts.APP_TITLE, menu)

    def start(self) -> None:
        self._icon.run_detached()

    def stop(self) -> None:
        self._icon.stop()

    def speaker_warning(self, active: bool) -> None:
        """Windows notification when sound starts going into the cable (the window may be closed)."""
        if active == self._speaker_warned:
            return
        self._speaker_warned = active
        if active:
            try:
                self._icon.notify(texts.SPEAKER_IS_CABLE_WARNING, texts.APP_NAME)
            except Exception:
                pass   # notifications are optional; the window still shows the warning

    def refresh(self, status: EngineStatus) -> None:
        if status is self._status:
            return
        self._status = status
        self._icon.icon = make_icon(texts.STATUS_COLOUR[status])
        self._icon.title = f"{texts.APP_TITLE} – {texts.STATUS_TEXT[status]}"
        self._icon.update_menu()
