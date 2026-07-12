"""Global hotkey via a low-level keyboard hook (the `keyboard` library).

RegisterHotKey can't report key-up, which push-to-talk needs, so we use
WH_KEYBOARD_LL through `keyboard` instead. Works system-wide without admin
(but cannot observe keys while an elevated window has focus — see README).
"""
import logging
import threading

import keyboard

log = logging.getLogger(__name__)


class HotkeyListener:
    def __init__(self, key: str, mode: str, on_start, on_stop):
        """mode: 'push_to_talk' (hold) or 'toggle' (tap on/off)."""
        self.on_start = on_start
        self.on_stop = on_stop
        self._hooks = []
        self._active = False          # currently recording
        self._down = False            # physical key currently held (debounce autorepeat)
        self._lock = threading.Lock()
        self.rebind(key, mode)

    def rebind(self, key: str, mode: str):
        with self._lock:
            for h in self._hooks:
                keyboard.unhook(h)
            self._hooks = []
            self.key = key
            self.mode = mode
            self._hooks.append(keyboard.on_press_key(key, self._pressed, suppress=False))
            self._hooks.append(keyboard.on_release_key(key, self._released, suppress=False))
            log.info("hotkey bound: %s (%s)", key, mode)

    def _pressed(self, event):
        if self._down:
            return  # autorepeat while held
        self._down = True
        if self.mode == "push_to_talk":
            self._active = True
            self.on_start()
        else:  # toggle
            if self._active:
                self._active = False
                self.on_stop()
            else:
                self._active = True
                self.on_start()

    def _released(self, event):
        self._down = False
        if self.mode == "push_to_talk" and self._active:
            self._active = False
            self.on_stop()

    def stop(self):
        with self._lock:
            for h in self._hooks:
                keyboard.unhook(h)
            self._hooks = []
