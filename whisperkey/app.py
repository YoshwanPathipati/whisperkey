"""Pipeline orchestrator: hotkey -> record -> transcribe -> clean -> inject."""
import logging
import threading
import time
import winsound

import keyboard

from . import audio, cleanup, elevation, inject
from .audio import SAMPLE_RATE
from .config import Config
from .hotkey import HotkeyListener
from .stt import Transcriber

log = logging.getLogger(__name__)

IDLE, LISTENING, TRANSCRIBING = "idle", "listening", "transcribing"


class WhisperKeyApp:
    def __init__(self):
        self.cfg = Config()
        self.recorder = audio.Recorder()
        self.transcriber = Transcriber(self.cfg["whisper_model"], self.cfg["stt_device"])
        self.state = IDLE
        self._target_exe = None
        self._esc_hook = None
        self._status_listeners = []   # callables(state)
        self._notify = lambda title, msg: log.info("NOTIFY %s: %s", title, msg)
        self.hotkey = HotkeyListener(
            self.cfg["hotkey"], self.cfg["hotkey_mode"],
            on_start=self.start_recording, on_stop=self.stop_recording,
        )
        self.transcriber.preload()

    # --- wiring for the tray ---------------------------------------------
    def on_status_change(self, fn):
        self._status_listeners.append(fn)

    def set_notifier(self, fn):
        self._notify = fn

    def _set_state(self, state):
        self.state = state
        for fn in self._status_listeners:
            try:
                fn(state)
            except Exception:
                log.exception("status listener failed")

    # --- pipeline ---------------------------------------------------------
    def _beep(self, freq, dur):
        if self.cfg.get("sound_feedback", True):
            threading.Thread(target=winsound.Beep, args=(freq, dur), daemon=True).start()

    def _unhook_esc(self):
        if self._esc_hook is not None:
            try:
                keyboard.unhook(self._esc_hook)
            except Exception:
                pass
            self._esc_hook = None

    def start_recording(self):
        if self.state != IDLE:
            return
        # Remember which app has focus now — that's where text will land and
        # what the tone hint is based on.
        _, self._target_exe = elevation.foreground_window_info()
        try:
            self.recorder.start()
        except Exception as e:
            log.exception("could not open microphone")
            self._notify("WhisperKey", f"Microphone error: {e}")
            return
        self._esc_hook = keyboard.on_press_key(
            "esc", lambda e: self.cancel_recording(), suppress=False)
        self._set_state(LISTENING)
        self._beep(880, 60)  # mic is live — speak after the beep

    def cancel_recording(self):
        """Esc while recording: discard the clip, insert nothing."""
        if self.state != LISTENING:
            return
        self._unhook_esc()
        self.recorder.stop()
        self._set_state(IDLE)
        self._beep(330, 120)
        log.info("recording cancelled")

    def stop_recording(self):
        if self.state != LISTENING:
            return
        self._unhook_esc()
        clip = self.recorder.stop()
        self._set_state(TRANSCRIBING)
        self._beep(660, 50)
        threading.Thread(target=self._process, args=(clip,), daemon=True).start()

    def _process(self, clip):
        try:
            duration = len(clip) / SAMPLE_RATE
            if duration < self.cfg["min_record_seconds"]:
                log.info("clip too short (%.2fs), ignoring", duration)
                return

            t0 = time.monotonic()
            text = self.transcriber.transcribe(clip, language=self.cfg["language"])
            if not text:
                self._notify("WhisperKey", "Didn't catch that — no speech detected.")
                return

            tone = None
            if self._target_exe:
                tone = self.cfg["tone_map"].get(self._target_exe)
            try:
                text = cleanup.clean(text, self.cfg, tone=tone)
            except cleanup.CleanupError as e:
                log.warning("cleanup failed, inserting raw transcript: %s", e)
                self._notify("WhisperKey", f"LLM cleanup failed ({e}); inserted raw transcript.")

            if elevation.foreground_blocked_by_uipi():
                self._notify(
                    "WhisperKey",
                    "Can't dictate into this elevated window (admin app). "
                    "Text copied to clipboard instead — paste it manually.",
                )
                inject._set_clipboard_text(text)
                return

            inject.insert_text(text, self.cfg)
            log.info("inserted %d chars in %.1fs total", len(text), time.monotonic() - t0)
        except Exception as e:
            log.exception("pipeline failed")
            self._notify("WhisperKey", f"Dictation failed: {e}")
        finally:
            self._set_state(IDLE)

    # --- settings apply ----------------------------------------------------
    def apply_settings(self):
        """Called after the settings window saves the config."""
        self.cfg.save()
        self.hotkey.rebind(self.cfg["hotkey"], self.cfg["hotkey_mode"])
        self.transcriber.reconfigure(self.cfg["whisper_model"], self.cfg["stt_device"])

    def shutdown(self):
        self.hotkey.stop()
        self._unhook_esc()
        if self.recorder.recording:
            self.recorder.stop()
