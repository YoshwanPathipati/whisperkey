"""System tray icon showing idle / listening / transcribing, with a menu."""
import logging
import os
import webbrowser

import pystray
from PIL import Image, ImageDraw

from . import autostart
from .config import CONFIG_PATH, LOG_PATH

log = logging.getLogger(__name__)

FEEDBACK_URL = "https://github.com/YoshwanPathipati/whisperkey/issues/new"

STATE_COLORS = {
    "idle": (110, 110, 110),
    "listening": (220, 60, 60),
    "transcribing": (240, 180, 40),
}


def _make_icon(color, size=64):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # microphone-ish glyph: capsule + stand
    d.rounded_rectangle([22, 8, 42, 38], radius=10, fill=color)
    d.arc([14, 22, 50, 50], start=0, end=180, fill=color, width=4)
    d.line([32, 50, 32, 58], fill=color, width=4)
    d.line([22, 58, 42, 58], fill=color, width=4)
    return img


class Tray:
    def __init__(self, app, open_settings):
        self.app = app
        self._icons = {s: _make_icon(c) for s, c in STATE_COLORS.items()}
        self.icon = pystray.Icon(
            "WhisperKey", self._icons["idle"], "WhisperKey — idle",
            menu=pystray.Menu(
                pystray.MenuItem(lambda item: f"Status: {app.state}", None, enabled=False),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "LLM cleanup",
                    self._toggle_cleanup,
                    checked=lambda item: app.cfg["cleanup_enabled"],
                ),
                pystray.MenuItem(
                    "Start with Windows",
                    lambda icon, item: autostart.toggle(),
                    checked=lambda item: autostart.enabled(),
                ),
                pystray.MenuItem("Settings…", lambda: open_settings()),
                pystray.MenuItem("Open log", lambda: os.startfile(LOG_PATH)),
                pystray.MenuItem("Send feedback", lambda: webbrowser.open(FEEDBACK_URL)),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit", self._quit),
            ),
        )
        app.on_status_change(self._update_state)
        app.set_notifier(self.notify)

    def _update_state(self, state):
        self.icon.icon = self._icons.get(state, self._icons["idle"])
        self.icon.title = f"WhisperKey — {state}"

    def _toggle_cleanup(self, icon, item):
        self.app.cfg["cleanup_enabled"] = not self.app.cfg["cleanup_enabled"]
        self.app.cfg.save()

    def notify(self, title, message):
        try:
            self.icon.notify(message, title)
        except Exception:
            log.exception("tray notification failed")

    def _quit(self, icon, item):
        self.app.shutdown()
        self.icon.stop()

    def run(self):
        """Blocks; call from the main thread."""
        self.icon.run(setup=self._on_ready)

    def _on_ready(self, icon):
        icon.visible = True
        if not CONFIG_PATH.exists():
            self.app.cfg.save()
            hotkey = self.app.cfg["hotkey"].title()
            self.notify(
                "WhisperKey is running",
                f"Hold {hotkey}, speak, release. The speech model downloads once "
                "(about 460 MB), so the first dictation takes a few minutes.",
            )
