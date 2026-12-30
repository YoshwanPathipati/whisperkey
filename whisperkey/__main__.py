"""Entry point: python -m whisperkey"""
import ctypes
import logging
import logging.handlers
import os
import sys
import traceback

from .config import APP_DIR, LOG_PATH

ERROR_ALREADY_EXISTS = 183


def _acquire_single_instance():
    """Named mutex so a second launch exits instead of duplicating hooks.
    The handle is held (leaked deliberately) for the process lifetime."""
    ctypes.windll.kernel32.CreateMutexW(None, False, "WhisperKey_SingleInstance")
    if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        ctypes.windll.user32.MessageBoxW(
            None,
            "WhisperKey is already running.\n\n"
            "Look for the microphone icon in the system tray "
            "(bottom-right, near the clock — click ^ if icons are hidden).",
            "WhisperKey",
            0x40,  # MB_ICONINFORMATION
        )
        sys.exit(0)


def _setup_logging():
    APP_DIR.mkdir(parents=True, exist_ok=True)
    fmt = "%(asctime)s %(levelname)s %(name)s: %(message)s"
    handlers = [
        logging.StreamHandler(),
        logging.handlers.RotatingFileHandler(
            LOG_PATH, maxBytes=1_000_000, backupCount=2, encoding="utf-8"
        ),
    ]
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def _selftest(wav, out) -> int:
    """Release check for the packaged app: load every module, transcribe a
    file with the smallest model, write the text (or the error) to `out`."""
    try:
        from . import app, settings_ui, tray  # noqa: F401
        from .stt import Transcriber

        result, code = Transcriber("tiny", "cpu").transcribe(wav, language="en"), 0
    except Exception:  # a windowed exe would show a dialog and wait forever
        result, code = traceback.format_exc(), 1
    with open(out, "w", encoding="utf-8") as f:
        f.write(result)
    return code


def main():
    if sys.stderr is None:  # windowed exe has no console; libraries still write to it
        sys.stdout = sys.stderr = open(os.devnull, "w")
    if sys.argv[1:2] == ["--selftest"]:
        sys.exit(_selftest(*sys.argv[2:4]))
    _acquire_single_instance()
    _setup_logging()
    log = logging.getLogger("whisperkey")
    log.info("starting WhisperKey")

    from .app import WhisperKeyApp
    from .settings_ui import open_settings
    from .tray import Tray

    app = WhisperKeyApp()
    tray = Tray(app, open_settings=lambda: open_settings(app))
    tray.run()  # blocks until Quit
    log.info("WhisperKey exited")


if __name__ == "__main__":
    main()
