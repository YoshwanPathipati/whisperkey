"""Live-caption overlay: shows words as you speak, Wispr-style.

A borderless topmost window at the bottom-center of the screen. It must never
steal focus from the app being dictated into, so the window gets
WS_EX_NOACTIVATE (and WS_EX_TOOLWINDOW to stay out of Alt-Tab). All tkinter
calls happen on one dedicated thread; other threads talk to it via a queue.
"""
import ctypes
import logging
import queue
import threading
import tkinter as tk

log = logging.getLogger(__name__)

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
GA_ROOT = 2
SW_HIDE = 0
SW_SHOWNOACTIVATE = 4

BG = "#1d1d27"
FG = "#f2f2f7"
ACCENT = "#8a8a96"


class Overlay:
    def __init__(self):
        self._q = queue.Queue()
        self._thread = None
        self._failed = False

    def _ensure_thread(self):
        if self._failed:
            return False
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._run, daemon=True, name="overlay")
            self._thread.start()
        return True

    def warm(self):
        """Start the overlay thread early (app launch) so its one-time
        window warm-up doesn't happen mid-dictation."""
        self._ensure_thread()

    def show(self, text):
        if self._ensure_thread():
            self._q.put(("show", text))

    def update(self, text):
        if self._ensure_thread():
            self._q.put(("update", text))

    def hide(self):
        if self._thread is not None and self._thread.is_alive():
            self._q.put(("hide", None))

    # --- overlay thread -----------------------------------------------------
    def _run(self):
        try:
            root = tk.Tk()
            root.withdraw()
            root.overrideredirect(True)
            root.attributes("-topmost", True)
            root.attributes("-alpha", 0.94)
            root.configure(bg=BG)

            label = tk.Label(
                root, text="", font=("Segoe UI", 12), fg=FG, bg=BG,
                wraplength=720, justify="left", padx=18, pady=12,
            )
            label.pack()
            root.update_idletasks()

            # Never take keyboard focus / activation from the target app.
            # Tk's own deiconify() force-activates the window even with
            # WS_EX_NOACTIVATE set, so visibility is driven at the Win32
            # level (ShowWindow) and Tk's map state is left alone.
            user32 = ctypes.windll.user32
            user32.GetAncestor.restype = ctypes.c_void_p
            hwnd = ctypes.c_void_p(user32.GetAncestor(root.winfo_id(), GA_ROOT))
            style = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
            user32.SetWindowLongPtrW(
                hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)

            def place(offscreen=False):
                root.update_idletasks()
                w, h = root.winfo_reqwidth(), root.winfo_reqheight()
                if offscreen:
                    x, y = -32000, -32000
                else:
                    x = (root.winfo_screenwidth() - w) // 2
                    y = root.winfo_screenheight() - h - 90
                root.geometry(f"{w}x{h}+{x}+{y}")

            # Warm-up: Tk activates a window once, on its very first map —
            # burn that activation now, off-screen and instantly hidden, so
            # no dictation ever loses focus to the overlay.
            place(offscreen=True)
            user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            for _ in range(5):
                root.update()
            user32.ShowWindow(hwnd, SW_HIDE)
            root.update()

            visible = False

            def poll():
                nonlocal visible
                try:
                    while True:
                        cmd, arg = self._q.get_nowait()
                        if cmd in ("show", "update"):
                            label.config(
                                text=arg or "Listening…",
                                fg=ACCENT if not arg or arg.endswith("…") else FG,
                            )
                            place()
                            if not visible:
                                user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
                                visible = True
                        elif cmd == "hide" and visible:
                            user32.ShowWindow(hwnd, SW_HIDE)
                            visible = False
                except queue.Empty:
                    pass
                root.after(40, poll)

            poll()
            root.mainloop()
        except Exception:
            self._failed = True  # never let a broken overlay break dictation
            log.exception("overlay thread crashed; live preview disabled")
