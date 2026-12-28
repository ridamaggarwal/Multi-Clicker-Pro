"""
Multi-Clicker Pro — Clicker Engine
High-performance, thread-safe mouse & keyboard autoclicker engines.
Uses Win32 API (ctypes) for sub-millisecond mouse clicks on Windows,
and pynput for keyboard simulation and global hotkey listening.
"""

import ctypes
import ctypes.wintypes
import threading
import time
from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Callable, Optional

from pynput.keyboard import Controller as KBController, Key, KeyCode, Listener as KBListener
from pynput.mouse import Controller as MouseController, Button


# ─── Win32 Constants ────────────────────────────────────────────────────────────

MOUSEEVENTF_LEFTDOWN   = 0x0002
MOUSEEVENTF_LEFTUP     = 0x0004
MOUSEEVENTF_RIGHTDOWN  = 0x0008
MOUSEEVENTF_RIGHTUP    = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP   = 0x0040
MOUSEEVENTF_ABSOLUTE   = 0x8000
MOUSEEVENTF_MOVE       = 0x0001

KEYEVENTF_KEYUP        = 0x0002
KEYEVENTF_EXTENDEDKEY  = 0x0001

INPUT_MOUSE    = 0
INPUT_KEYBOARD = 1

user32 = ctypes.windll.user32

# ─── Win32 Structures ───────────────────────────────────────────────────────────

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.wintypes.LONG),
        ("dy", ctypes.wintypes.LONG),
        ("mouseData", ctypes.wintypes.DWORD),
        ("dwFlags", ctypes.wintypes.DWORD),
        ("time", ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.wintypes.WORD),
        ("wScan", ctypes.wintypes.WORD),
        ("dwFlags", ctypes.wintypes.DWORD),
        ("time", ctypes.wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.wintypes.DWORD),
        ("union", INPUT_UNION),
    ]


# Explicitly define argtypes/restype for ctypes calls to prevent side-effects from other modules
user32.SendInput.argtypes = [ctypes.wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = ctypes.wintypes.UINT

user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = ctypes.wintypes.BOOL

user32.VkKeyScanW.argtypes = [ctypes.wintypes.WCHAR]
user32.VkKeyScanW.restype = ctypes.wintypes.SHORT

user32.MapVirtualKeyW.argtypes = [ctypes.wintypes.UINT, ctypes.wintypes.UINT]
user32.MapVirtualKeyW.restype = ctypes.wintypes.UINT


def _send_input(*inputs):
    """Send an array of INPUT structs via SendInput."""
    n = len(inputs)
    arr = (INPUT * n)(*inputs)
    user32.SendInput(n, arr, ctypes.sizeof(INPUT))


# ─── Enums ───────────────────────────────────────────────────────────────────────

class MouseButton(Enum):
    LEFT = auto()
    RIGHT = auto()
    MIDDLE = auto()


class ClickType(Enum):
    SINGLE = auto()
    DOUBLE = auto()


class LocationMode(Enum):
    CURRENT = auto()    # Click at wherever the cursor currently is
    FIXED = auto()      # Click at a fixed screen coordinate


# ─── Data Classes ────────────────────────────────────────────────────────────────

@dataclass
class MouseConfig:
    button: MouseButton = MouseButton.LEFT
    click_type: ClickType = ClickType.SINGLE
    interval_ms: float = 100.0          # milliseconds between clicks
    location_mode: LocationMode = LocationMode.CURRENT
    fixed_x: int = 0
    fixed_y: int = 0


@dataclass
class KeyboardConfig:
    key_char: str = "a"                 # the character / key name to press
    interval_ms: float = 100.0          # milliseconds between presses


# ─── Mouse Clicker ───────────────────────────────────────────────────────────────

class MouseClicker:
    """High-performance mouse autoclicker using Win32 SendInput."""

    def __init__(self):
        self.config = MouseConfig()
        self._running = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._click_count = 0
        self._lock = threading.Lock()
        self.on_count_update: Optional[Callable[[int], None]] = None

    @property
    def is_running(self) -> bool:
        return self._running.is_set()

    @property
    def click_count(self) -> int:
        return self._click_count

    def start(self):
        if self.is_running:
            return
        self._click_count = 0
        self._running.set()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running.clear()
        if self._thread:
            self._thread.join(timeout=1.0)
            self._thread = None

    def _get_flags(self):
        """Return (down_flags, up_flags) for the configured button."""
        mapping = {
            MouseButton.LEFT:   (MOUSEEVENTF_LEFTDOWN,   MOUSEEVENTF_LEFTUP),
            MouseButton.RIGHT:  (MOUSEEVENTF_RIGHTDOWN,  MOUSEEVENTF_RIGHTUP),
            MouseButton.MIDDLE: (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
        }
        return mapping[self.config.button]

    def _do_click(self):
        down_f, up_f = self._get_flags()

        if self.config.location_mode == LocationMode.FIXED:
            # Move cursor to fixed position first
            user32.SetCursorPos(self.config.fixed_x, self.config.fixed_y)

        # Build input events
        inp_down = INPUT()
        inp_down.type = INPUT_MOUSE
        inp_down.union.mi.dwFlags = down_f

        inp_up = INPUT()
        inp_up.type = INPUT_MOUSE
        inp_up.union.mi.dwFlags = up_f

        reps = 2 if self.config.click_type == ClickType.DOUBLE else 1
        for _ in range(reps):
            _send_input(inp_down, inp_up)

    def _loop(self):
        interval = self.config.interval_ms / 1000.0
        last_report = time.perf_counter()
        while self._running.is_set():
            self._do_click()
            self._click_count += 1
            # Throttle UI callback to ~20 fps to avoid flooding the GUI
            now = time.perf_counter()
            if self.on_count_update and (now - last_report >= 0.05):
                try:
                    self.on_count_update(self._click_count)
                except Exception:
                    pass
                last_report = now
            if interval > 0:
                # Use perf_counter for sub-ms precision
                target = time.perf_counter() + interval
                while time.perf_counter() < target and self._running.is_set():
                    remaining = target - time.perf_counter()
                    if remaining > 0.001:
                        time.sleep(0.0005)
                    # else: busy-wait for sub-ms accuracy
            else:
                # Yield minimally to avoid total CPU lock
                pass


# ─── Keyboard Clicker ────────────────────────────────────────────────────────────

# Map friendly names → virtual key codes (a subset; extend as needed)
SPECIAL_KEY_MAP = {
    "space":     0x20,
    "enter":     0x0D,
    "tab":       0x09,
    "backspace": 0x08,
    "escape":    0x1B,
    "esc":       0x1B,
    "shift":     0x10,
    "ctrl":      0x11,
    "alt":       0x12,
    "capslock":  0x14,
    "delete":    0x2E,
    "insert":    0x2D,
    "home":      0x24,
    "end":       0x23,
    "pageup":    0x21,
    "pagedown":  0x22,
    "up":        0x26,
    "down":      0x28,
    "left":      0x25,
    "right":     0x27,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73,
    "f5": 0x74, "f6": 0x75, "f7": 0x76, "f8": 0x77,
    "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
    "numpad0": 0x60, "numpad1": 0x61, "numpad2": 0x62,
    "numpad3": 0x63, "numpad4": 0x64, "numpad5": 0x65,
    "numpad6": 0x66, "numpad7": 0x67, "numpad8": 0x68,
    "numpad9": 0x69,
    # Names Tk reports when a key is recorded in the GUI
    "return":    0x0D,
    "prior":     0x21,
    "next":      0x22,
    "caps_lock": 0x14,
    "num_lock":  0x90,
    "scroll_lock": 0x91,
    "pause":     0x13,
    "shift_l":   0xA0,
    "shift_r":   0xA1,
    "control_l": 0xA2,
    "control_r": 0xA3,
    "alt_l":     0xA4,
    "alt_r":     0xA5,
    "win_l":     0x5B,
    "win_r":     0x5C,
}


def _vk_for_char(ch: str) -> int:
    """Get the virtual key code for a printable character."""
    result = user32.VkKeyScanW(ch)
    if result == -1:
        raise ValueError(f"Cannot map character '{ch}' to a virtual key code")
    return result & 0xFF  # low byte is the VK code


class KeyboardClicker:
    """High-performance keyboard autoclicker using Win32 SendInput."""

    def __init__(self):
        self.config = KeyboardConfig()
        self._running = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._press_count = 0
        self._lock = threading.Lock()
        self.on_count_update: Optional[Callable[[int], None]] = None

    @property
    def is_running(self) -> bool:
        return self._running.is_set()

    @property
    def press_count(self) -> int:
        return self._press_count

    def _resolve_vk(self) -> int:
        key = self.config.key_char.lower().strip()
        if key in SPECIAL_KEY_MAP:
            return SPECIAL_KEY_MAP[key]
        if len(key) == 1:
            return _vk_for_char(key)
        raise ValueError(f"Unknown key: {self.config.key_char}")

    def start(self):
        if self.is_running:
            return
        # Resolve first so an unknown key raises here, not silently in the thread
        vk = self._resolve_vk()
        self._press_count = 0
        self._running.set()
        self._thread = threading.Thread(target=self._loop, args=(vk,), daemon=True)
        self._thread.start()

    def stop(self):
        self._running.clear()
        if self._thread:
            self._thread.join(timeout=1.0)
            self._thread = None

    def _do_press(self, vk: int):
        scan = user32.MapVirtualKeyW(vk, 0)

        inp_down = INPUT()
        inp_down.type = INPUT_KEYBOARD
        inp_down.union.ki.wVk = vk
        inp_down.union.ki.wScan = scan

        inp_up = INPUT()
        inp_up.type = INPUT_KEYBOARD
        inp_up.union.ki.wVk = vk
        inp_up.union.ki.wScan = scan
        inp_up.union.ki.dwFlags = KEYEVENTF_KEYUP

        _send_input(inp_down, inp_up)

    def _loop(self, vk: int):
        interval = self.config.interval_ms / 1000.0
        last_report = time.perf_counter()
        while self._running.is_set():
            self._do_press(vk)
            self._press_count += 1
            now = time.perf_counter()
            if self.on_count_update and (now - last_report >= 0.05):
                try:
                    self.on_count_update(self._press_count)
                except Exception:
                    pass
                last_report = now
            if interval > 0:
                target = time.perf_counter() + interval
                while time.perf_counter() < target and self._running.is_set():
                    remaining = target - time.perf_counter()
                    if remaining > 0.001:
                        time.sleep(0.0005)
            else:
                pass


# ─── Global Hotkey Manager ───────────────────────────────────────────────────────

class HotkeyManager:
    """
    Listens for global key presses using pynput and fires callbacks.
    Callbacks are identified by a canonical key string.
    """

    def __init__(self):
        self._bindings: dict[str, Callable] = {}
        self._listener: Optional[KBListener] = None
        self._lock = threading.Lock()

    @staticmethod
    def key_to_str(key) -> str:
        """Convert a pynput key object to a canonical string."""
        if isinstance(key, Key):
            return key.name          # e.g. "f6", "shift", "ctrl_l"
        if isinstance(key, KeyCode):
            if key.char:
                return key.char
            if key.vk is not None:
                return f"vk_{key.vk}"
        return str(key)

    def bind(self, key_str: str, callback: Callable):
        with self._lock:
            self._bindings[key_str.lower()] = callback

    def unbind(self, key_str: str):
        with self._lock:
            self._bindings.pop(key_str.lower(), None)

    def unbind_all(self):
        with self._lock:
            self._bindings.clear()

    def start(self):
        if self._listener is not None:
            return
        self._listener = KBListener(on_press=self._on_press)
        self._listener.daemon = True
        self._listener.start()

    def stop(self):
        if self._listener:
            self._listener.stop()
            self._listener = None

    def _on_press(self, key):
        key_str = self.key_to_str(key).lower()
        with self._lock:
            cb = self._bindings.get(key_str)
        if cb:
            # Fire on a separate thread so we don't block the listener
            threading.Thread(target=cb, daemon=True).start()
