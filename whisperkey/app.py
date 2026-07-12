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
from .overlay import Overlay
from .stt import Transcriber

log = logging.getLogger(__name__)

IDLE, LISTENING, TRANSCRIBING = "idle", "listening", "transcribing"


class WhisperKeyApp:
    def __init__(self):
        self.cfg = Config()
        self.recorder = audio.Recorder()
        self.transcriber = Transcriber(self.cfg["whisper_model"], self.cfg["stt_device"])
        self.overlay = Overlay()
        self.state = IDLE
        self._target_exe = None
        self._esc_hook = None
        self._preview_thread = None
        self._status_listeners = []   # callables(state)
        self._notify = lambda title, msg: log.info("NOTIFY %s: %s", title, msg)
        self.hotkey = HotkeyListener(
            self.cfg["hotkey"], self.cfg["hotkey_mode"],
            on_start=self.start_recording, on_stop=self.stop_recording,
        )
        self.transcriber.preload()
        if self.cfg.get("live_preview", True):
            self.overlay.warm()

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
        if self.cfg.get("live_preview", True):
            self.overlay.show(None)
            self._preview_thread = threading.Thread(
                target=self._preview_loop, daemon=True, name="preview")
            self._preview_thread.start()

    def _preview_loop(self):
        """Re-transcribe the growing buffer with fast greedy passes and show
        the words in the overlay while the user is still speaking."""
        last_len = 0
        while self.state == LISTENING:
            clip = self.recorder.snapshot()
            # wait until there's meaningfully new audio (≥0.7s total, ≥0.4s new)
            enough = len(clip) >= int(0.7 * SAMPLE_RATE)
            fresh = len(clip) - last_len >= int(0.4 * SAMPLE_RATE)
            if enough and fresh:
                last_len = len(clip)
                try:
                    text = self.transcriber.transcribe(
                        clip, language=self.cfg["language"], fast=True)
                except Exception:
                    log.exception("preview transcription failed; preview stopped")
                    return
                if self.state == LISTENING:
                    self.overlay.update(text or None)
            time.sleep(0.15)

    def cancel_recording(self):
        """Esc while recording: discard the clip, insert nothing."""
        if self.state != LISTENING:
            return
        self._unhook_esc()
        self._set_state(IDLE)
        self.recorder.stop()
        self.overlay.hide()
        self._beep(330, 120)
        log.info("recording cancelled")

    def stop_recording(self):
        if self.state != LISTENING:
            return
        self._unhook_esc()
        self._set_state(TRANSCRIBING)  # ends the preview loop
        clip = self.recorder.stop()
        self._beep(660, 50)
        threading.Thread(target=self._process, args=(clip,), daemon=True).start()

    def _process(self, clip):
        try:
            # let a still-running preview pass finish before the final pass
            if self._preview_thread is not None:
                self._preview_thread.join(timeout=5)
                self._preview_thread = None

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
            if self.cfg["cleanup_enabled"]:
                self.overlay.update("✨ Cleaning up…")
            try:
                text = cleanup.clean(text, self.cfg, tone=tone)
            except cleanup.CleanupError as e:
                log.warning("cleanup failed, inserting raw transcript: %s", e)
                self._notify("WhisperKey", f"LLM cleanup failed ({e}); inserted raw transcript.")

            self.overlay.hide()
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
            self.overlay.hide()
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
