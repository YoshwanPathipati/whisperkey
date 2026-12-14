# 🎤 WhisperKey

<p>
  <a href="https://github.com/YoshwanPathipati/whisperkey/actions/workflows/ci.yml"><img src="https://github.com/YoshwanPathipati/whisperkey/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4?logo=windows&logoColor=white" alt="Windows"/>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+"/>
  <img src="https://img.shields.io/badge/STT-faster--whisper-111827" alt="faster-whisper"/>
  <img src="https://img.shields.io/badge/LLM-Ollama%20(local)-000000?logo=ollama&logoColor=white" alt="Ollama"/>
  <img src="https://img.shields.io/badge/runs-100%25%20offline-16A34A" alt="Offline"/>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License"/></a>
</p>

**Free, open-source Wispr Flow alternative for Windows.** Hold a key, speak, release — clean, well-formatted text is typed at your cursor in whatever app you're using: Slack, VS Code, browsers, Word, terminals, anywhere.

Local, private, no subscription. Everything runs on your machine — no audio ever leaves your computer.

```
hold Right Ctrl ──▶ 🎙 mic ──▶ Whisper (local GPU/CPU) ──▶ LLM cleanup (local) ──▶ typed at your cursor
```

Say: *"um so hey team I think we should uh move the deploy to thursday also three things first update the docs second ping QA and third the changelog"*

Get:

> Hey team, we should probably move the deploy to Thursday. Three things to remember:
> - Update the docs
> - Ping the QA folks
> - Don't forget the changelog

## Features

- **Push-to-talk** (hold Right Ctrl) or **toggle mode** (tap to start/stop) — configurable hotkey, works system-wide
- **Live preview** — a Wispr-style caption overlay shows your words *as you speak* (incremental greedy transcription, ~2 updates/sec), then the cleaned final text lands at your cursor on release; the overlay never steals focus from the app you're dictating into
- **Local speech-to-text** — [faster-whisper](https://github.com/SYSTRAN/faster-whisper) on your NVIDIA GPU (CUDA via pip, no CUDA Toolkit install) or CPU
- **LLM cleanup** — removes filler words and false starts, fixes punctuation, auto-formats lists and paragraphs; runs locally via [Ollama](https://ollama.com) (optional Claude/OpenAI API backends)
- **Tone adapts to the app in focus** — casual in Slack/Teams/Discord, formal in Outlook/Word, literal in editors and terminals
- **Types like a keyboard** — SendInput unicode typing (full emoji/CJK support), with clipboard-paste fallback for apps that mishandle synthetic typing
- **Plays nice with admin windows** — detects elevated windows (UIPI), notifies you, and puts the text on your clipboard instead of failing silently
- **Quality-of-life** — Esc cancels a dictation, audio cue when the mic is live, single-instance guard, tray icon status (gray idle / red recording / amber processing), start-with-Windows toggle
- **Private by design** — no telemetry, no cloud STT, no network calls except one-time model downloads (and the optional API cleanup backend if *you* enable it)

## Install

Requirements: **Windows 10/11**, **Python 3.10+** ([python.org](https://python.org), check "Add to PATH"). An NVIDIA GPU is optional but makes transcription ~5-10x faster. [Ollama](https://ollama.com) is optional but recommended for the cleanup pass.

```powershell
git clone https://github.com/YoshwanPathipati/whisperkey
cd whisperkey
.\install.ps1              # add -AutoStart to launch on every boot
```

The installer detects your GPU, sets up an isolated environment, and pulls the cleanup model if Ollama is running. Then start it:

```powershell
.\run.bat
```

A gray microphone appears in your system tray (behind the `^` arrow — drag it onto the taskbar to pin it). The first dictation downloads the Whisper model (~460 MB, one time).

## Use

1. Click into any text field.
2. **Hold Right Ctrl.** Beep = mic is live. Speak.
3. **Release.** Text types itself a couple of seconds later.
4. Press **Esc** while recording to cancel.

Keep focus in the target window until the text lands. Right-click the tray icon for settings, cleanup on/off, start-with-Windows, and quit.

## Settings

Tray icon → **Settings…**

| Setting | Options |
|---|---|
| Hotkey | any key name (`right ctrl`, `f8`, `pause`, …) |
| Mode | push-to-talk (hold) / toggle (tap) |
| Whisper model | `tiny` / `base` / `small` (default) / `medium` — speed vs accuracy |
| STT device | auto (CUDA → CPU fallback) / cuda / cpu |
| LLM backend | `ollama` (local, default) / `anthropic` / `openai` |
| Tone adaptation | on/off (per-app mapping editable in `config.json`) |
| Live preview | on/off — caption overlay showing words as you speak |
| Insert method | type (SendInput) / paste (clipboard) |

Config lives at `%APPDATA%\WhisperKey\config.json`; logs at `%APPDATA%\WhisperKey\whisperkey.log`.

**API backends:** set `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` as an environment variable (keys are never written to disk) and pick the backend in Settings. Note this sends transcript *text* (never audio) to the provider — it's the only thing that ever leaves your machine, and only if you opt in.

## Hardware guidance

| Setup | Recommendation |
|---|---|
| NVIDIA GPU, 6 GB+ VRAM | Whisper `small` + `qwen2.5:3b` (default) — ~2-4s end to end |
| NVIDIA GPU, 8 GB+ VRAM | Whisper `medium` + `qwen2.5:3b`, or `small` + a 7-8B cleanup model |
| No NVIDIA GPU | Whisper `base` or `small` on CPU; still fully functional, just slower |

## Troubleshooting

- **Hotkey does nothing** → an elevated (admin) window has focus — the keyboard hook can't see keys there by design — or the app isn't running (check the tray).
- **"Microphone error"** → Settings → Privacy & security → Microphone → allow desktop apps.
- **Garbled text in one specific app** → switch Insert method to `paste` in Settings.
- **Cleanup not happening** → Ollama isn't running or the model isn't pulled (`ollama pull qwen2.5:3b`). WhisperKey degrades gracefully: you get the raw transcript.
- **Antivirus complains** → a global hotkey + synthetic typing is what dictation software (and keyloggers) look like. The code is short and auditable — that's the point of open source. Add an exclusion for the folder if needed.
- **Word or two clipped at the start** → speak after the beep.

Known limitations: Windows-only; the clipboard-paste fallback restores text but not images; low-level hooks may trip game anticheat (quit WhisperKey before competitive games); voice activity is only captured while the hotkey is held.

## Architecture

How one dictation flows through the app (`app.py` state machine):

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> LISTENING: hotkey down<br/>remember focused app, open mic, beep
    LISTENING --> LISTENING: every ~0.4s of new audio<br/>fast greedy pass → live caption overlay
    LISTENING --> IDLE: Esc<br/>discard clip
    LISTENING --> TRANSCRIBING: hotkey up
    TRANSCRIBING --> IDLE: clip too short / no speech
    TRANSCRIBING --> IDLE: Whisper → LLM cleanup (tone from focused app)<br/>→ SendInput, or clipboard if window is elevated
```

If the LLM backend fails, the raw transcript is inserted instead of nothing, and the user gets a notification.

```
whisperkey/
├── hotkey.py       WH_KEYBOARD_LL hook — push-to-talk needs key-up events, which RegisterHotKey can't provide
├── audio.py        WASAPI capture via sounddevice; opens at the device's native rate, resamples to 16 kHz
├── overlay.py      live-caption window (WS_EX_NOACTIVATE, Win32-driven visibility — never steals focus)
├── stt.py          faster-whisper, CUDA (int8_float16) with CPU (int8) fallback; wires pip's CUDA DLLs
├── cleanup.py      LLM post-processing: prompt + one-shot example, per-app tone hints, preamble stripping
├── inject.py       SendInput KEYEVENTF_UNICODE typing (surrogate-pair aware) + clipboard paste w/ restore
├── elevation.py    UIPI detection: token elevation of the foreground window's process
├── tray.py         pystray status icon + menu
├── settings_ui.py  tkinter settings window
├── app.py          state machine: idle → listening → transcribing
└── config.py       JSON settings in %APPDATA%
```

Unit tests (`pytest`, run in CI on Windows on every push) cover transcript cleanup, config handling and Unicode/surrogate-pair key injection. Manual stage scripts (each stage is verifiable in isolation): `scripts/test_stt.py`, `scripts/test_cleanup.py`, `scripts/test_inject.py` (injects into a self-owned window with a focus guard).

## Contributing

Issues and PRs welcome. Keep it dependency-light and Windows-native. Run `ruff check whisperkey tests` and `pytest` before submitting.

## License

[MIT](LICENSE)

## Author

Built by **Yoshwan Pathipati**, software engineer focused on cloud security and AI.
[LinkedIn](https://www.linkedin.com/in/yoshwan-pathipati) · [GitHub](https://github.com/YoshwanPathipati) · [Portfolio](https://yoshwanpathipati.com)
