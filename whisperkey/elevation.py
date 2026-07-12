"""UIPI awareness: detect when the focused window belongs to an elevated process."""
import ctypes
import ctypes.wintypes as w
import logging
import os

log = logging.getLogger(__name__)

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
advapi32 = ctypes.windll.advapi32
shell32 = ctypes.windll.shell32

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TokenElevation = 20

# Explicit prototypes — ctypes' default int return type truncates
# handles/pointers on 64-bit Windows.
user32.GetForegroundWindow.restype = w.HWND
user32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
kernel32.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
kernel32.OpenProcess.restype = w.HANDLE
kernel32.CloseHandle.argtypes = [w.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [
    w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = w.BOOL
advapi32.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
advapi32.OpenProcessToken.restype = w.BOOL
advapi32.GetTokenInformation.argtypes = [
    w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
advapi32.GetTokenInformation.restype = w.BOOL


def foreground_window_info():
    """(pid, exe_basename_lower) of the foreground window's process, or (None, None)."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None, None
    pid = w.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return None, None
    exe = None
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if handle:
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = w.DWORD(len(buf))
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                exe = os.path.basename(buf.value).lower()
        finally:
            kernel32.CloseHandle(handle)
    return pid.value, exe


def _process_is_elevated(pid) -> bool | None:
    """True/False for the process's token elevation; None if unknowable.

    If OpenProcess fails with access denied, the target is very likely a
    higher-integrity (elevated or protected) process — treat as elevated.
    """
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return True
    try:
        token = w.HANDLE()
        if not advapi32.OpenProcessToken(handle, TOKEN_QUERY, ctypes.byref(token)):
            return None
        try:
            elevation = w.DWORD(0)
            returned = w.DWORD(0)
            ok = advapi32.GetTokenInformation(
                token, TokenElevation,
                ctypes.byref(elevation), ctypes.sizeof(elevation),
                ctypes.byref(returned),
            )
            if not ok:
                return None
            return bool(elevation.value)
        finally:
            kernel32.CloseHandle(token)
    finally:
        kernel32.CloseHandle(handle)


def i_am_elevated() -> bool:
    try:
        return bool(shell32.IsUserAnAdmin())
    except Exception:
        return False


def foreground_blocked_by_uipi() -> bool:
    """True when the focused window is elevated and we are not — SendInput
    into it would be silently discarded by UIPI."""
    if i_am_elevated():
        return False
    pid, exe = foreground_window_info()
    if pid is None:
        return False
    elevated = _process_is_elevated(pid)
    if elevated:
        log.info("foreground window (pid=%s exe=%s) is elevated; injection blocked", pid, exe)
    return bool(elevated)
