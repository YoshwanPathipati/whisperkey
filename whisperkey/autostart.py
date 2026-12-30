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


def launch_command() -> tuple[Path, str, Path]:
    """(target, arguments, working directory) that start this copy of the app."""
    if getattr(sys, "frozen", False):  # installed build: the exe is the app
        exe = Path(sys.executable)
        return exe, "", exe.parent
    pythonw = Path(sys.prefix) / "Scripts" / "pythonw.exe"
    if not pythonw.exists():  # not running from a venv
        pythonw = Path(sys.executable).with_name("pythonw.exe")
    return pythonw, "-m whisperkey", Path(__file__).resolve().parents[1]


def enable():
    target, args, workdir = launch_command()
    ps = (
        f'$s = (New-Object -ComObject WScript.Shell).CreateShortcut("{SHORTCUT}"); '
        f'$s.TargetPath = "{target}"; '
        f'$s.Arguments = "{args}"; '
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
