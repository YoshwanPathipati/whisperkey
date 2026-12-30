"""Behaviour that only matters in the installed (PyInstaller) build."""
import sys

import pytest

from whisperkey import autostart, stt_devices


def test_autostart_from_source_runs_the_module():
    target, args, _ = autostart.launch_command()
    assert target.name == "pythonw.exe"
    assert args == "-m whisperkey"


def test_autostart_when_installed_runs_the_exe(monkeypatch, tmp_path):
    exe = tmp_path / "WhisperKey.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    assert autostart.launch_command() == (exe, "", tmp_path)


@pytest.mark.parametrize("device, frozen, has_cuda, expected", [
    ("auto", False, False, ["cuda", "cpu"]),
    ("auto", True, True, ["cuda", "cpu"]),
    # The installer ships no CUDA DLLs: the model would load on an NVIDIA card
    # and then fail on the first dictation.
    ("auto", True, False, ["cpu"]),
    ("cuda", True, False, ["cuda"]),
    ("cpu", False, True, ["cpu"]),
])
def test_devices_to_try(device, frozen, has_cuda, expected):
    assert stt_devices.to_try(device, frozen, has_cuda) == expected
