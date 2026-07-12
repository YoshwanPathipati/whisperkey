"""Settings persistence: %APPDATA%\\WhisperKey\\config.json."""
import json
import os
from pathlib import Path

APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "WhisperKey"
CONFIG_PATH = APP_DIR / "config.json"
LOG_PATH = APP_DIR / "whisperkey.log"

DEFAULTS = {
    # Hotkey — a key name understood by the `keyboard` library.
    "hotkey": "right ctrl",
    "hotkey_mode": "push_to_talk",        # push_to_talk | toggle
    # Speech-to-text
    "whisper_model": "small",             # tiny | base | small | medium
    "stt_device": "auto",                 # auto | cuda | cpu
    "language": None,                     # None = autodetect, or e.g. "en"
    # LLM cleanup
    "cleanup_enabled": True,
    "llm_backend": "ollama",              # ollama | anthropic | openai
    "ollama_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:3b",
    "anthropic_model": "claude-opus-4-8",
    "openai_model": "gpt-4o-mini",
    "llm_timeout_seconds": 30,
    # API keys are read from environment variables, never stored on disk.
    "anthropic_api_key_env": "ANTHROPIC_API_KEY",
    "openai_api_key_env": "OPENAI_API_KEY",
    # Tone adaptation based on the focused app's executable name.
    "tone_by_app": True,
    "tone_map": {
        "slack.exe": "casual",
        "ms-teams.exe": "casual",
        "discord.exe": "casual",
        "outlook.exe": "formal",
        "olk.exe": "formal",
        "winword.exe": "formal",
        "code.exe": "technical",
        "windowsterminal.exe": "technical",
        "powershell.exe": "technical",
        "cmd.exe": "technical",
        "pycharm64.exe": "technical",
    },
    # Text injection
    "injection_mode": "type",             # type | paste
    "paste_threshold_chars": 800,         # in "type" mode, fall back to paste above this
    # Recording
    "min_record_seconds": 0.4,
    "sound_feedback": True,        # short beeps: mic ready / processing / cancelled
    "live_preview": True,          # Wispr-style caption overlay while speaking
}


class Config:
    def __init__(self):
        self._data = dict(DEFAULTS)
        self.load()

    def load(self):
        try:
            if CONFIG_PATH.exists():
                on_disk = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                for k, v in on_disk.items():
                    if k in DEFAULTS:
                        self._data[k] = v
        except (json.JSONDecodeError, OSError):
            pass  # fall back to defaults; a corrupt file gets rewritten on save

    def save(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(
            json.dumps(self._data, indent=2), encoding="utf-8"
        )

    def __getitem__(self, key):
        return self._data[key]

    def __setitem__(self, key, value):
        self._data[key] = value

    def get(self, key, default=None):
        return self._data.get(key, default)
