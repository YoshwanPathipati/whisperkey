"""Start-with-Windows via a shortcut in the user's Startup folder."""
import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)

STARTUP_DIR = (Path(os.environ.get("APPDATA", ""))
               / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup")
SHORTCUT = STARTUP_DIR / "WhisperKey.lnk"


def enabled() -> bool:
    return SHORTCUT.exists()


def enable():
    pythonw = Path(sys.prefix) / "Scripts" / "pythonw.exe"
    if not pythonw.exists():  # not running from a venv
        pythonw = Path(sys.executable).with_name("pythonw.exe")
    workdir = Path(__file__).resolve().parents[1]
    ps = (
        f'$s = (New-Object -ComObject WScript.Shell).CreateShortcut("{SHORTCUT}"); '
        f'$s.TargetPath = "{pythonw}"; '
        f'$s.Arguments = "-m whisperkey"; '
        f'$s.WorkingDirectory = "{workdir}"; '
        f'$s.Description = "WhisperKey voice dictation"; '
        f'$s.Save()'
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        check=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    log.info("autostart enabled: %s", SHORTCUT)


def disable():
    try:
        SHORTCUT.unlink(missing_ok=True)
        log.info("autostart disabled")
    except OSError:
        log.exception("could not remove startup shortcut")


def toggle():
    if enabled():
        disable()
    else:
        enable()
