"""Insert text at the cursor: SendInput unicode typing, clipboard-paste fallback."""
import ctypes
import ctypes.wintypes as w
import logging
import time

log = logging.getLogger(__name__)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
VK_RETURN = 0x0D
VK_CONTROL = 0x11
VK_V = 0x56
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

ULONG_PTR = ctypes.c_size_t

# ctypes defaults every return type to 32-bit int, which truncates pointers
# and handles on x64 — declare the prototypes we rely on.
user32.OpenClipboard.argtypes = [w.HWND]
user32.OpenClipboard.restype = w.BOOL
user32.CloseClipboard.restype = w.BOOL
user32.EmptyClipboard.restype = w.BOOL
user32.IsClipboardFormatAvailable.argtypes = [w.UINT]
user32.GetClipboardData.argtypes = [w.UINT]
user32.GetClipboardData.restype = w.HANDLE
user32.SetClipboardData.argtypes = [w.UINT, w.HANDLE]
user32.SetClipboardData.restype = w.HANDLE
kernel32.GlobalAlloc.argtypes = [w.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = w.HGLOBAL
kernel32.GlobalLock.argtypes = [w.HGLOBAL]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [w.HGLOBAL]
kernel32.GlobalUnlock.restype = w.BOOL
kernel32.GlobalFree.argtypes = [w.HGLOBAL]
kernel32.GlobalFree.restype = w.HGLOBAL


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", w.WORD),
        ("wScan", w.WORD),
        ("dwFlags", w.DWORD),
        ("time", w.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("padding", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("union", _INPUT_UNION)]


def _key_event(vk=0, scan=0, flags=0):
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.union.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    return inp


def _send(events):
    n = len(events)
    arr = (INPUT * n)(*events)
    sent = user32.SendInput(n, arr, ctypes.sizeof(INPUT))
    if sent != n:
        raise OSError(f"SendInput injected {sent}/{n} events "
                      f"(GetLastError={kernel32.GetLastError()})")


def type_text(text: str, batch_size: int = 32, batch_delay: float = 0.005):
    """Type text via KEYEVENTF_UNICODE. Newlines are sent as Enter presses.
    Handles characters outside the BMP via UTF-16 surrogate pairs."""
    events = []
    for ch in text.replace("\r\n", "\n"):
        if ch == "\n":
            events.append(_key_event(vk=VK_RETURN))
            events.append(_key_event(vk=VK_RETURN, flags=KEYEVENTF_KEYUP))
            continue
        encoded = ch.encode("utf-16-le")
        units = [int.from_bytes(encoded[i:i + 2], "little")
                 for i in range(0, len(encoded), 2)]
        for unit in units:
            events.append(_key_event(scan=unit, flags=KEYEVENTF_UNICODE))
            events.append(_key_event(scan=unit, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))
    # Send in small batches with a breather so target apps keep up.
    for i in range(0, len(events), batch_size):
        _send(events[i:i + batch_size])
        time.sleep(batch_delay)


def _get_clipboard_text():
    if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
        return None
    if not user32.OpenClipboard(None):
        return None
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return None
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def _set_clipboard_text(text: str):
    for _ in range(5):  # clipboard can be transiently locked by another app
        if user32.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        raise OSError("could not open clipboard")
    try:
        user32.EmptyClipboard()
        data = text.encode("utf-16-le") + b"\x00\x00"
        handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        ptr = kernel32.GlobalLock(handle)
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(handle)
        if not user32.SetClipboardData(CF_UNICODETEXT, handle):
            kernel32.GlobalFree(handle)
            raise OSError("SetClipboardData failed")
    finally:
        user32.CloseClipboard()


def paste_text(text: str, restore_after: float = 0.3):
    """Put text on the clipboard, send Ctrl+V, then restore the old clipboard.
    Only text clipboard contents are restored; other formats are lost."""
    previous = _get_clipboard_text()
    _set_clipboard_text(text)
    time.sleep(0.05)
    _send([
        _key_event(vk=VK_CONTROL),
        _key_event(vk=VK_V),
        _key_event(vk=VK_V, flags=KEYEVENTF_KEYUP),
        _key_event(vk=VK_CONTROL, flags=KEYEVENTF_KEYUP),
    ])
    if previous is not None:
        time.sleep(restore_after)  # let the target app read the clipboard first
        try:
            _set_clipboard_text(previous)
        except OSError:
            log.warning("could not restore previous clipboard contents")


def insert_text(text: str, cfg):
    mode = cfg["injection_mode"]
    if mode == "paste" or (mode == "type" and len(text) > cfg["paste_threshold_chars"]):
        paste_text(text)
    else:
        type_text(text)
