"""Settings window (tkinter). Runs in its own thread, one instance at a time."""
import logging
import threading
import tkinter as tk
from tkinter import ttk

log = logging.getLogger(__name__)

HOTKEY_CHOICES = ["right ctrl", "right alt", "right shift", "f8", "f9", "pause", "scroll lock"]
MODEL_CHOICES = ["tiny", "base", "small", "medium"]
DEVICE_CHOICES = ["auto", "cuda", "cpu"]
BACKEND_CHOICES = ["ollama", "anthropic", "openai"]
INJECTION_CHOICES = ["type", "paste"]
MODE_CHOICES = ["push_to_talk", "toggle"]

_open_lock = threading.Lock()
_is_open = False


def open_settings(app):
    """Spawn the settings window on a dedicated thread (tkinter lifecycle
    stays entirely inside that thread)."""
    global _is_open
    with _open_lock:
        if _is_open:
            return
        _is_open = True
    threading.Thread(target=_run, args=(app,), daemon=True).start()


def _run(app):
    global _is_open
    try:
        cfg = app.cfg
        root = tk.Tk()
        root.title("WhisperKey Settings")
        root.resizable(False, False)
        root.attributes("-topmost", True)

        pad = {"padx": 10, "pady": 4}
        frm = ttk.Frame(root, padding=12)
        frm.grid(sticky="nsew")

        def row(label, widget, r):
            ttk.Label(frm, text=label).grid(row=r, column=0, sticky="w", **pad)
            widget.grid(row=r, column=1, sticky="ew", **pad)

        hotkey_var = tk.StringVar(value=cfg["hotkey"])
        row("Hotkey", ttk.Combobox(frm, textvariable=hotkey_var, values=HOTKEY_CHOICES), 0)

        mode_var = tk.StringVar(value=cfg["hotkey_mode"])
        row("Hotkey mode", ttk.Combobox(frm, textvariable=mode_var, values=MODE_CHOICES, state="readonly"), 1)

        model_var = tk.StringVar(value=cfg["whisper_model"])
        row("Whisper model", ttk.Combobox(frm, textvariable=model_var, values=MODEL_CHOICES, state="readonly"), 2)

        device_var = tk.StringVar(value=cfg["stt_device"])
        row("STT device", ttk.Combobox(frm, textvariable=device_var, values=DEVICE_CHOICES, state="readonly"), 3)

        cleanup_var = tk.BooleanVar(value=cfg["cleanup_enabled"])
        ttk.Checkbutton(frm, text="LLM cleanup pass", variable=cleanup_var).grid(
            row=4, column=0, columnspan=2, sticky="w", **pad)

        backend_var = tk.StringVar(value=cfg["llm_backend"])
        row("LLM backend", ttk.Combobox(frm, textvariable=backend_var, values=BACKEND_CHOICES, state="readonly"), 5)

        ollama_var = tk.StringVar(value=cfg["ollama_model"])
        row("Ollama model", ttk.Entry(frm, textvariable=ollama_var), 6)

        anthropic_var = tk.StringVar(value=cfg["anthropic_model"])
        row("Claude model", ttk.Entry(frm, textvariable=anthropic_var), 7)

        tone_var = tk.BooleanVar(value=cfg["tone_by_app"])
        ttk.Checkbutton(frm, text="Adapt tone to focused app", variable=tone_var).grid(
            row=8, column=0, columnspan=2, sticky="w", **pad)

        preview_var = tk.BooleanVar(value=cfg.get("live_preview", True))
        ttk.Checkbutton(frm, text="Live preview while speaking", variable=preview_var).grid(
            row=9, column=0, columnspan=2, sticky="w", **pad)

        inject_var = tk.StringVar(value=cfg["injection_mode"])
        row("Insert method", ttk.Combobox(frm, textvariable=inject_var, values=INJECTION_CHOICES, state="readonly"), 10)

        ttk.Label(
            frm, foreground="#666",
            text="API keys are read from ANTHROPIC_API_KEY / OPENAI_API_KEY\nenvironment variables — nothing is stored on disk.",
        ).grid(row=11, column=0, columnspan=2, sticky="w", **pad)

        def save():
            cfg["hotkey"] = hotkey_var.get().strip() or "right ctrl"
            cfg["hotkey_mode"] = mode_var.get()
            cfg["whisper_model"] = model_var.get()
            cfg["stt_device"] = device_var.get()
            cfg["cleanup_enabled"] = cleanup_var.get()
            cfg["llm_backend"] = backend_var.get()
            cfg["ollama_model"] = ollama_var.get().strip()
            cfg["anthropic_model"] = anthropic_var.get().strip()
            cfg["tone_by_app"] = tone_var.get()
            cfg["live_preview"] = preview_var.get()
            cfg["injection_mode"] = inject_var.get()
            app.apply_settings()
            root.destroy()

        btns = ttk.Frame(frm)
        btns.grid(row=12, column=0, columnspan=2, sticky="e", **pad)
        ttk.Button(btns, text="Cancel", command=root.destroy).pack(side="right", padx=4)
        ttk.Button(btns, text="Save", command=save).pack(side="right")

        root.mainloop()
    except Exception:
        log.exception("settings window crashed")
    finally:
        _is_open = False
