@echo off
rem Launch WhisperKey with no console window (tray only).
cd /d "%~dp0"
start "" "%~dp0.venv\Scripts\pythonw.exe" -m whisperkey
