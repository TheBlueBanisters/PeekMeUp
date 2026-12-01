from __future__ import annotations

import ctypes
import time
import uuid
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

from PyQt5.QtCore import QAbstractNativeEventFilter, QObject, QThread, pyqtSignal

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Window styles & SetWindowPos flags
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

# Hotkey modifiers & messages
WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

# Low-level mouse & keyboard hooks
WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_MOUSEWHEEL = 0x020A
WM_QUIT = 0x0012

VK_SPACE = 0x20
VK_CONTROL = 0x11
VK_MENU = 0x12  # Alt
VK_UP = 0x26
VK_DOWN = 0x28
VK_C = 0x43
VK_W = 0x57
VK_S = 0x53
LLKHF_INJECTED = 0x00000010
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002

user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short

# Fix ctypes argtypes/restypes for 64-bit Windows safety
ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32
LRESULT = ctypes.c_ssize_t

user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND

user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowExW.restype = wintypes.HWND

user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL

user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_uint,
]
user32.SetWindowPos.restype = wintypes.BOOL

user32.RegisterHotKey.argtypes = [
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_uint,
    ctypes.c_uint,
]
user32.RegisterHotKey.restype = wintypes.BOOL

user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL

user32.CallNextHookEx.argtypes = [
    wintypes.HHOOK,
    ctypes.c_int,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
user32.CallNextHookEx.restype = LRESULT

user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.UnhookWindowsHookEx.restype = wintypes.BOOL

user32.PostThreadMessageW.argtypes = [
    wintypes.DWORD,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
user32.PostThreadMessageW.restype = wintypes.BOOL

kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

kernel32.AllocConsole.argtypes = []
kernel32.AllocConsole.restype = wintypes.BOOL
kernel32.GetConsoleWindow.argtypes = []
kernel32.GetConsoleWindow.restype = wintypes.HWND
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL

SW_HIDE = 0


def attach_hidden_console() -> bool:
    """
    Ensure this GUI process owns a permanently hidden console window.
    Any child or grandchild CLI process (e.g. agy.exe -> language_server) will inherit
    this hidden console instead of spawning a flashing visible conhost.exe black box.
    """
    hwnd = kernel32.GetConsoleWindow()
    if not hwnd:
        if not kernel32.AllocConsole():
            return False
        hwnd = kernel32.GetConsoleWindow()
    if hwnd:
        user32.ShowWindow(hwnd, SW_HIDE)
        style = _get_window_long(hwnd, GWL_EXSTYLE)
        _set_window_long(hwnd, GWL_EXSTYLE, style | WS_EX_TOOLWINDOW)
        return True
    return False

kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.GetLastError.argtypes = []
kernel32.GetLastError.restype = wintypes.DWORD
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

ERROR_ALREADY_EXISTS = 183


class SingleInstanceGuard:
    """Prevent launching duplicate PeekMeUp instances via a named Windows Mutex."""

    def __init__(self, name: str = "Local\\PeekMeUp_SingleInstance_Mutex") -> None:
        self._handle = kernel32.CreateMutexW(None, False, name)
        self.already_running = bool(
            self._handle and kernel32.GetLastError() == ERROR_ALREADY_EXISTS
        )

    def release(self) -> None:
        if self._handle:
            kernel32.CloseHandle(self._handle)
            self._handle = None

if ctypes.sizeof(ctypes.c_void_p) == 8:
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    _get_window_long = user32.GetWindowLongPtrW
    _set_window_long = user32.SetWindowLongPtrW
else:
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = ctypes.c_long
    user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
    user32.SetWindowLongW.restype = ctypes.c_long
    _get_window_long = user32.GetWindowLongW
    _set_window_long = user32.SetWindowLongW


@dataclass(frozen=True)
class TaskbarRect:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return max(0, self.right - self.left)

    @property
    def height(self) -> int:
        return max(0, self.bottom - self.top)

    def contains(self, x: int, y: int) -> bool:
        return self.left <= x <= self.right and self.top <= y <= self.bottom


def get_visible_taskbar_window_signature() -> Tuple[int, ...]:
    """
    Return a lightweight sorted tuple of visible top-level non-tool window HWNDs.
    Changes whenever an app is opened or closed on the Windows taskbar.
    """
    hwnds: list[int] = []
    enum_proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd: int, _lparam: int) -> bool:
        if user32.IsWindowVisible(hwnd):
            ex_style = _get_window_long(hwnd, GWL_EXSTYLE)
            if not (ex_style & WS_EX_TOOLWINDOW):
                hwnds.append(int(hwnd))
        return True

    user32.EnumWindows(enum_proc_type(_cb), 0)
    hwnds.sort()
    return tuple(hwnds)


def get_taskbar_rect() -> Optional[TaskbarRect]:
    """Return physical pixel rect of the primary Windows taskbar (Shell_TrayWnd)."""
    hwnd = user32.FindWindowW("Shell_TrayWnd", None)
    if not hwnd:
        return None
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return TaskbarRect(rect.left, rect.top, rect.right, rect.bottom)


# --- Windows UI Automation Taskbar Icon Avoidance (Zero-Flicker) ---

class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _make_guid(s: str) -> _GUID:
    return _GUID.from_buffer_copy(uuid.UUID(s).bytes_le)


_CLSID_CUIAUTOMATION = _make_guid("{ff48dba4-60ef-4201-aa87-54103eef594e}")
_IID_IUIAUTOMATION = _make_guid("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")
# Container control types that span large empty portions of the taskbar and should NOT mark space occupied
_UIA_CONTAINER_TYPES = {
    50008,  # List
    50021,  # ToolBar
    50026,  # Group
    50032,  # Window
    50033,  # Pane
}
_UIA_OBJ = None
_UIA_TRUE_COND = None


def _release_com(ptr: ctypes.c_void_p) -> None:
    if ptr and ptr.value:
        vt = ctypes.cast(
            ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p)).contents.value,
            ctypes.POINTER(ctypes.c_void_p),
        )
        release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vt[2])
        release(ptr)


def _ensure_uia():
    global _UIA_OBJ, _UIA_TRUE_COND
    if _UIA_OBJ is not None and _UIA_TRUE_COND is not None:
        return _UIA_OBJ, _UIA_TRUE_COND

    ole32 = ctypes.windll.ole32
    ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED

    uia = ctypes.c_void_p()
    hr = ole32.CoCreateInstance(
        ctypes.byref(_CLSID_CUIAUTOMATION),
        None,
        1,
        ctypes.byref(_IID_IUIAUTOMATION),
        ctypes.byref(uia),
    )
    if hr != 0 or not uia.value:
        return None, None

    vt = ctypes.cast(
        ctypes.cast(uia, ctypes.POINTER(ctypes.c_void_p)).contents.value,
        ctypes.POINTER(ctypes.c_void_p),
    )
    create_true = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
    )(vt[21])
    cond = ctypes.c_void_p()
    if create_true(uia, ctypes.byref(cond)) != 0 or not cond.value:
        _release_com(uia)
        return None, None

    _UIA_OBJ = uia
    _UIA_TRUE_COND = cond
    return _UIA_OBJ, _UIA_TRUE_COND


def get_taskbar_free_span_uia(
    target_tb_width: int, pad: int = 14
) -> Optional[Tuple[int, int]]:
    """
    Query Windows UI Automation on Shell_TrayWnd to get exact bounding rectangles
    of every taskbar icon & system tray item (zero flicker, immune to our own overlay).
    Returns (free_left, free_right) in [0 .. target_tb_width], or None if unavailable.
    """
    hwnd = user32.FindWindowW("Shell_TrayWnd", None)
    if not hwnd or target_tb_width <= 0:
        return None

    uia, cond = _ensure_uia()
    if not uia or not cond:
        return None

    vt = ctypes.cast(
        ctypes.cast(uia, ctypes.POINTER(ctypes.c_void_p)).contents.value,
        ctypes.POINTER(ctypes.c_void_p),
    )
    elem_from_hwnd = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, wintypes.HWND, ctypes.POINTER(ctypes.c_void_p)
    )(vt[6])

    tb_elem = ctypes.c_void_p()
    if elem_from_hwnd(uia, hwnd, ctypes.byref(tb_elem)) != 0 or not tb_elem.value:
        return None

    arr = ctypes.c_void_p()
    try:
        evt = ctypes.cast(
            ctypes.cast(tb_elem, ctypes.POINTER(ctypes.c_void_p)).contents.value,
            ctypes.POINTER(ctypes.c_void_p),
        )
        get_rect = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(wintypes.RECT)
        )(evt[43])
        find_all = ctypes.WINFUNCTYPE(
            ctypes.c_long,
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
        )(evt[6])

        tb_rc = wintypes.RECT()
        if get_rect(tb_elem, ctypes.byref(tb_rc)) != 0:
            return None
        tb_w_uia = tb_rc.right - tb_rc.left
        if tb_w_uia <= 100:
            return None

        # TreeScope_Descendants = 4
        if find_all(tb_elem, 4, cond, ctypes.byref(arr)) != 0 or not arr.value:
            return None

        avt = ctypes.cast(
            ctypes.cast(arr, ctypes.POINTER(ctypes.c_void_p)).contents.value,
            ctypes.POINTER(ctypes.c_void_p),
        )
        get_len = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)
        )(avt[3])
        get_elem = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)
        )(avt[4])

        count = ctypes.c_int(0)
        if get_len(arr, ctypes.byref(count)) != 0 or count.value <= 0:
            return None

        occupied: list[Tuple[int, int]] = []
        max_item_w = int(tb_w_uia * 0.35)

        # Hard-reserve TrayNotifyWnd (chevron, IME, tray icons, clock) so we NEVER overlap it
        tray_hwnd = user32.FindWindowExW(hwnd, None, "TrayNotifyWnd", None)
        if tray_hwnd:
            tr = wintypes.RECT()
            if user32.GetWindowRect(tray_hwnd, ctypes.byref(tr)):
                tb_phys = get_taskbar_rect()
                if tb_phys and tb_phys.width > 0:
                    phys_to_uia = tb_w_uia / float(tb_phys.width)
                    tl = max(0, int((tr.left - tb_phys.left) * phys_to_uia))
                    occupied.append((tl, tb_w_uia))

        for i in range(count.value):
            child = ctypes.c_void_p()
            if get_elem(arr, i, ctypes.byref(child)) != 0 or not child.value:
                continue
            try:
                cvt = ctypes.cast(
                    ctypes.cast(child, ctypes.POINTER(ctypes.c_void_p)).contents.value,
                    ctypes.POINTER(ctypes.c_void_p),
                )
                c_get_type = ctypes.WINFUNCTYPE(
                    ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)
                )(cvt[21])
                c_get_rect = ctypes.WINFUNCTYPE(
                    ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(wintypes.RECT)
                )(cvt[43])

                ct = ctypes.c_int(0)
                if c_get_type(child, ctypes.byref(ct)) != 0:
                    continue
                # Skip broad container panes; count every leaf/interactive control
                # (Button, ListItem, Custom, Image, Text, Edit, CheckBox, SplitButton, etc.)
                if ct.value in _UIA_CONTAINER_TYPES:
                    continue

                rc = wintypes.RECT()
                if c_get_rect(child, ctypes.byref(rc)) != 0:
                    continue
                iw = rc.right - rc.left
                ih = rc.bottom - rc.top
                if iw < 6 or ih < 6 or iw > max_item_w:
                    continue
                rel_l = max(0, rc.left - tb_rc.left)
                rel_r = min(tb_w_uia, rc.right - tb_rc.left)
                if rel_r > rel_l:
                    occupied.append((rel_l, rel_r))
            finally:
                _release_com(child)

        if not occupied:
            return None

        # Merge overlapping or nearly adjacent occupied intervals
        occupied.sort()
        merged: list[Tuple[int, int]] = [occupied[0]]
        for l, r in occupied[1:]:
            prev_l, prev_r = merged[-1]
            if l <= prev_r + 10:
                merged[-1] = (prev_l, max(prev_r, r))
            else:
                merged.append((l, r))

        # Extract free gaps
        gaps: list[Tuple[int, int]] = []
        cursor = 0
        for l, r in merged:
            if l > cursor:
                gaps.append((cursor, l))
            cursor = max(cursor, r)
        if cursor < tb_w_uia:
            gaps.append((cursor, tb_w_uia))

        if not gaps:
            return None

        scale = target_tb_width / float(tb_w_uia)
        min_gap = max(100, int(tb_w_uia * 0.08))
        valid_gaps = [g for g in gaps if (g[1] - g[0]) >= min_gap]
        if not valid_gaps:
            # Even on an extremely crowded taskbar, pick the single widest gap instead of overlapping icons
            best = max(gaps, key=lambda g: g[1] - g[0])
        else:
            widest = max(valid_gaps, key=lambda g: g[1] - g[0])
            widest_w = widest[1] - widest[0]
            # Prefer right-side gap ONLY when it is genuinely roomy (>= 22% of taskbar or >= 75% of widest)
            right_gaps = [g for g in valid_gaps if g[0] >= tb_w_uia * 0.40]
            if right_gaps:
                best_right = max(right_gaps, key=lambda g: g[1] - g[0])
                best_right_w = best_right[1] - best_right[0]
                if best_right_w >= tb_w_uia * 0.22 or best_right_w >= widest_w * 0.75:
                    best = best_right
                else:
                    best = widest
            else:
                best = widest

        left_log = int(round(best[0] * scale)) + pad
        right_log = int(round(best[1] * scale)) - pad
        if right_log - left_log < 80:
            return None
        return (left_log, right_log)
    finally:
        _release_com(arr)
        _release_com(tb_elem)


def make_taskbar_overlay_window(hwnd: int) -> None:
    """Apply WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE to an HWND."""
    if not hwnd:
        return
    style = _get_window_long(hwnd, GWL_EXSTYLE)
    new_style = style | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
    _set_window_long(hwnd, GWL_EXSTYLE, new_style)
    raise_above_taskbar(hwnd)


def raise_above_taskbar(hwnd: int) -> None:
    """Ensure the window stays pinned above the Windows taskbar without stealing focus."""
    if not hwnd:
        return
    user32.SetWindowPos(
        hwnd,
        HWND_TOPMOST,
        0,
        0,
        0,
        0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
    )


def set_window_physical_rect(hwnd: int, x: int, y: int, w: int, h: int) -> None:
    """Move & resize window in physical screen pixels and pin above taskbar."""
    if not hwnd:
        return
    user32.SetWindowPos(
        hwnd,
        HWND_TOPMOST,
        int(x),
        int(y),
        int(w),
        int(h),
        SWP_NOACTIVATE,
    )


# --- Global Hotkey Parsing & Registration ---

_SPECIAL_VK = {
    "SPACE": 0x20,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "UP": 0x26,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PGUP": 0x21,
    "PGDN": 0x22,
    "`": 0xC0,
    "-": 0xBD,
    "=": 0xBB,
    "[": 0xDB,
    "]": 0xDD,
    ";": 0xBA,
    "'": 0xDE,
    ",": 0xBC,
    ".": 0xBE,
    "/": 0xBF,
}
for _i in range(1, 13):
    _SPECIAL_VK[f"F{_i}"] = 0x6F + _i


def is_space_chord(shortcut: str) -> bool:
    parts = [p.strip().upper() for p in shortcut.split("+") if p.strip()]
    return len(parts) == 2 and parts[0] == "SPACE"


def parse_space_chord(shortcut: str) -> int:
    """Parse 'Space+Q' into the virtual key code of the secondary key."""
    parts = [p.strip().upper() for p in shortcut.split("+") if p.strip()]
    if len(parts) != 2 or parts[0] != "SPACE":
        raise ValueError(f"无效的空格组合键: {shortcut}")
    key = parts[1]
    if len(key) == 1 and ("A" <= key <= "Z" or "0" <= key <= "9"):
        return ord(key)
    if key in _SPECIAL_VK:
        return _SPECIAL_VK[key]
    raise ValueError(f"不支持的空格组合键主键: {key} (来自 {shortcut})")


def validate_shortcut(shortcut: str) -> None:
    """Validate either a Space+<key> chord or a standard RegisterHotKey shortcut."""
    if is_space_chord(shortcut):
        parse_space_chord(shortcut)
    else:
        parse_hotkey(shortcut)


def parse_hotkey(shortcut: str) -> Tuple[int, int]:
    """Parse a shortcut string like 'Ctrl+Alt+S' into (modifiers, vk)."""
    parts = [p.strip().upper() for p in shortcut.split("+") if p.strip()]
    if not parts:
        raise ValueError(f"无效的快捷键: {shortcut}")

    mods = MOD_NOREPEAT
    vk = 0
    for part in parts:
        if part in ("CTRL", "CONTROL"):
            mods |= MOD_CONTROL
        elif part == "ALT":
            mods |= MOD_ALT
        elif part == "SHIFT":
            mods |= MOD_SHIFT
        elif part in ("WIN", "META", "SUPER"):
            mods |= MOD_WIN
        else:
            if len(part) == 1 and ("A" <= part <= "Z" or "0" <= part <= "9"):
                vk = ord(part)
            elif part in _SPECIAL_VK:
                vk = _SPECIAL_VK[part]
            else:
                raise ValueError(f"不支持的按键: {part} (来自 {shortcut})")

    if vk == 0:
        raise ValueError(f"快捷键缺少主键: {shortcut}")
    return mods, vk


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]


class GlobalHotkeyManager(QAbstractNativeEventFilter):
    """Registers Windows global hotkeys via RegisterHotKey and dispatches callbacks."""

    def __init__(self) -> None:
        super().__init__()
        self._callbacks: dict[int, Callable[[], None]] = {}
        self._registered_ids: set[int] = set()

    def register(self, hotkey_id: int, shortcut: str, callback: Callable[[], None]) -> Tuple[bool, str]:
        self.unregister(hotkey_id)
        try:
            mods, vk = parse_hotkey(shortcut)
        except ValueError as exc:
            return False, str(exc)

        ok = bool(user32.RegisterHotKey(None, hotkey_id, mods, vk))
        if not ok:
            return False, f"快捷键 {shortcut} 注册失败（可能已被其他程序占用）"
        self._callbacks[hotkey_id] = callback
        self._registered_ids.add(hotkey_id)
        return True, ""

    def unregister(self, hotkey_id: int) -> None:
        if hotkey_id in self._registered_ids:
            user32.UnregisterHotKey(None, hotkey_id)
            self._registered_ids.discard(hotkey_id)
            self._callbacks.pop(hotkey_id, None)

    def unregister_all(self) -> None:
        for hid in list(self._registered_ids):
            self.unregister(hid)

    def nativeEventFilter(self, eventType, message):
        if eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                hotkey_id = int(msg.wParam)
                cb = self._callbacks.get(hotkey_id)
                if cb is not None:
                    cb()
                    return True, 0
        return False, 0


# --- Low-Level Mouse Wheel Hook for Taskbar Scrolling ---

class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", wintypes.POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK


class TaskbarWheelWatcher(QThread):
    """
    Runs a dedicated Windows message loop with WH_MOUSE_LL.
    When the overlay is active and the mouse cursor is over the Windows taskbar,
    wheel events are intercepted and emitted as Qt signals for slow scrolling.
    """

    wheel_scrolled = pyqtSignal(int)  # signed wheel delta (e.g. +120 up, -120 down)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._active = False
        self._thread_id: int = 0
        self._hook: Optional[int] = None
        self._hook_proc_ref = None  # prevent GC of ctypes callback
        self._cached_rect: Optional[TaskbarRect] = None

    def set_active(self, active: bool) -> None:
        self._active = active
        if active and self._cached_rect is None:
            self._cached_rect = get_taskbar_rect()

    def set_taskbar_rect(self, rect: Optional[TaskbarRect]) -> None:
        if rect is not None:
            self._cached_rect = rect

    def refresh_taskbar_rect(self) -> None:
        tb = get_taskbar_rect()
        if tb is not None:
            self._cached_rect = tb

    def stop(self) -> None:
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        self.wait(1500)

    def run(self) -> None:
        self._thread_id = int(kernel32.GetCurrentThreadId())
        self._cached_rect = get_taskbar_rect()

        def _low_level_mouse_proc(nCode: int, wParam: int, lParam: int) -> int:
            if nCode >= 0 and wParam == WM_MOUSEWHEEL and self._active:
                info = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                rect = self._cached_rect or get_taskbar_rect()
                if rect and rect.contains(info.pt.x, info.pt.y):
                    raw_delta = (info.mouseData >> 16) & 0xFFFF
                    delta = ctypes.c_short(raw_delta).value
                    if delta != 0:
                        self.wheel_scrolled.emit(delta)
                        return 1  # consume wheel event so background apps don't scroll
            return user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

        self._hook_proc_ref = HOOKPROC(_low_level_mouse_proc)
        self._hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self._hook_proc_ref, None, 0)
        if not self._hook:
            return

        msg = MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None


# --- Low-Level Keyboard Hook for Space+Q/W/E Chords ---

class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("ki", KEYBDINPUT),
        ("pad", ctypes.c_byte * 32),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT


def _send_space_tap() -> None:
    """Inject a normal Space key press + release (marked LLKHF_INJECTED)."""
    inputs = (INPUT * 2)()
    inputs[0].type = INPUT_KEYBOARD
    inputs[0].union.ki = KEYBDINPUT(VK_SPACE, 0, 0, 0, 0)
    inputs[1].type = INPUT_KEYBOARD
    inputs[1].union.ki = KEYBDINPUT(VK_SPACE, 0, KEYEVENTF_KEYUP, 0, 0)
    user32.SendInput(2, inputs, ctypes.sizeof(INPUT))


class SpaceChordWatcher(QThread):
    """
    WH_KEYBOARD_LL hook supporting:
    1) Space+<key> global chords (e.g. Space+Q / Space+W / Space+E) with a 140ms hold
       threshold so normal typing is unaffected.
    2) Hover scrolling: when the mouse cursor is hovering over the visible answer overlay,
       pressing W / Up scrolls slowly up and S / Down scrolls slowly down (unless Ctrl/Alt is held).
    """

    chord_triggered = pyqtSignal(int)  # emits hotkey_id
    scroll_key_pressed = pyqtSignal(int)  # +120 up, -120 down
    copy_key_pressed = pyqtSignal()

    def __init__(self, hold_threshold_sec: float = 0.14, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._hold_threshold = hold_threshold_sec
        self._vk_to_id: dict[int, int] = {}
        self._hover_active: bool = False
        self._copy_available = False
        self._overlay_rect: Optional[TaskbarRect] = None
        self._thread_id: int = 0
        self._hook: Optional[int] = None
        self._hook_proc_ref = None

    def set_bindings(self, vk_to_id: dict[int, int]) -> None:
        self._vk_to_id = dict(vk_to_id)

    def set_copy_available(self, available: bool) -> None:
        self._copy_available = available

    def set_hover_scroll_target(self, active: bool, rect: Optional[TaskbarRect] = None) -> None:
        self._hover_active = active
        if rect is not None:
            self._overlay_rect = rect

    def stop(self) -> None:
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        self.wait(1500)

    def run(self) -> None:
        self._thread_id = int(kernel32.GetCurrentThreadId())
        space_down = False
        space_down_time = 0.0
        space_used_as_chord = False
        suppressed_vks: set[int] = set()
        cursor_pt = wintypes.POINT()

        def _is_cursor_over_overlay() -> bool:
            rect = self._overlay_rect
            if not self._hover_active or rect is None:
                return False
            if user32.GetCursorPos(ctypes.byref(cursor_pt)):
                return rect.contains(cursor_pt.x, cursor_pt.y)
            return False

        def _low_level_kbd_proc(nCode: int, wParam: int, lParam: int) -> int:
            nonlocal space_down, space_down_time, space_used_as_chord

            if nCode >= 0 and (self._vk_to_id or self._hover_active or VK_C in suppressed_vks):
                info = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                # Ignore our own injected Space taps
                if info.flags & LLKHF_INJECTED:
                    return user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

                vk = int(info.vkCode)
                is_down = wParam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_up = wParam in (WM_KEYUP, WM_SYSKEYUP)

                if vk == VK_C:
                    if vk in suppressed_vks:
                        if is_up:
                            suppressed_vks.discard(vk)
                        return 1
                    if is_down and self._copy_available and _is_cursor_over_overlay():
                        ctrl_down = user32.GetAsyncKeyState(VK_CONTROL) & 0x8000
                        alt_down = user32.GetAsyncKeyState(VK_MENU) & 0x8000
                        if ctrl_down and not alt_down:
                            suppressed_vks.add(vk)
                            self.copy_key_pressed.emit()
                            return 1

                if vk == VK_SPACE and self._vk_to_id:
                    if is_down:
                        if not space_down:
                            space_down = True
                            space_down_time = time.perf_counter()
                            space_used_as_chord = False
                        return 1
                    if is_up and space_down:
                        was_chord = space_used_as_chord
                        space_down = False
                        space_used_as_chord = False
                        if not was_chord:
                            _send_space_tap()
                        return 1

                elif space_down:
                    if is_down:
                        held_for = time.perf_counter() - space_down_time
                        hotkey_id = self._vk_to_id.get(vk)
                        if hotkey_id is not None and held_for >= self._hold_threshold:
                            space_used_as_chord = True
                            suppressed_vks.add(vk)
                            self.chord_triggered.emit(hotkey_id)
                            return 1
                        else:
                            # Fast typing overlap or non-chord key: flush Space immediately
                            space_down = False
                            space_used_as_chord = False
                            _send_space_tap()
                            return user32.CallNextHookEx(self._hook, nCode, wParam, lParam)
                    elif is_up and vk in suppressed_vks:
                        suppressed_vks.discard(vk)
                        return 1

                else:
                    # Hover scroll: W / Up -> scroll up, S / Down -> scroll down
                    # Only active when cursor is over the answer overlay and Ctrl/Alt are NOT held
                    if is_down and vk in (VK_W, VK_S, VK_UP, VK_DOWN):
                        ctrl_down = bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
                        alt_down = bool(user32.GetAsyncKeyState(VK_MENU) & 0x8000)
                        if not ctrl_down and not alt_down and _is_cursor_over_overlay():
                            delta = 120 if vk in (VK_W, VK_UP) else -120
                            suppressed_vks.add(vk)
                            self.scroll_key_pressed.emit(delta)
                            return 1
                    elif is_up and vk in suppressed_vks:
                        suppressed_vks.discard(vk)
                        return 1

            return user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

        self._hook_proc_ref = HOOKPROC(_low_level_kbd_proc)
        self._hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._hook_proc_ref, None, 0)
        if not self._hook:
            return

        msg = MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None
