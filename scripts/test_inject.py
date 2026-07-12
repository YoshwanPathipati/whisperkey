"""Build step 4: inject text into a test window we own.

The tkinter window keeps its message pump running on the main thread while a
worker thread performs the injection (mirroring the real app, where the
pipeline thread injects into a separate foreground process). A focus guard
aborts before sending anything if our window isn't foreground, so keystrokes
can never leak into another app.
"""
import ctypes
import sys
import threading
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from whisperkey import inject  # noqa: E402

user32 = ctypes.windll.user32
user32.GetForegroundWindow.restype = ctypes.c_void_p
user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]

TYPED = "Hello from SendInput! Unicode: café, 変換, emoji 🎤.\nSecond line."
PASTED = "Pasted via clipboard fallback — line 1.\nLine 2."

root = tk.Tk()
root.title("WhisperKey inject test")
root.attributes("-topmost", True)
text = tk.Text(root, width=70, height=12)
text.pack()
root.update()

our_hwnd = int(root.frame(), 16)
user32.SetForegroundWindow(our_hwnd)
root.focus_force()
text.focus_set()
root.update()

results = {}
typed_done = threading.Event()
start_paste = threading.Event()
paste_done = threading.Event()


def focused():
    return user32.GetForegroundWindow() == our_hwnd


def worker():
    try:
        inject.type_text(TYPED)
        typed_done.set()
        start_paste.wait(timeout=10)
        inject.paste_text(PASTED)
        paste_done.set()
    except Exception as e:
        results["error"] = f"{type(e).__name__}: {e}"
        typed_done.set()
        paste_done.set()


def begin():
    if not focused():
        results["error"] = "test window is not foreground; aborting without injecting"
        root.destroy()
        return
    threading.Thread(target=worker, daemon=True).start()
    poll_typed()


def poll_typed():
    if "error" in results:
        root.destroy()
        return
    if typed_done.is_set():
        root.after(400, read_typed)  # let queued key messages drain
    else:
        root.after(50, poll_typed)


def read_typed():
    results["typed"] = text.get("1.0", "end-1c")
    text.delete("1.0", "end")
    start_paste.set()
    poll_pasted()


def poll_pasted():
    if "error" in results:
        root.destroy()
        return
    if paste_done.is_set():
        root.after(400, read_pasted)
    else:
        root.after(50, poll_pasted)


def read_pasted():
    results["pasted"] = text.get("1.0", "end-1c")
    root.destroy()


root.after(500, begin)
root.mainloop()

if "error" in results:
    print(f"FAIL: {results['error']}")
    sys.exit(1)

ok = True
typed = results.get("typed", "")
if typed == TYPED:
    print("PASS typed : exact match (incl. unicode + newline)")
else:
    ok = False
    print(f"FAIL typed :\n  expected {TYPED!r}\n  got      {typed!r}")

pasted = results.get("pasted", "")
if pasted == PASTED:
    print("PASS pasted: exact match")
else:
    ok = False
    print(f"FAIL pasted:\n  expected {PASTED!r}\n  got      {pasted!r}")

sys.exit(0 if ok else 2)
