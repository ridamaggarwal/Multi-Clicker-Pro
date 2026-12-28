"""
Multi-Clicker Pro — GUI  (Complete Redesign)
Ultra-premium single-page dashboard with intuitive controls.
No raw tkinter widgets — fully CustomTkinter with sliders, cards, and animations.
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
import threading
import time
import math
import sys
import os

from clicker_engine import (
    MouseClicker, KeyboardClicker, HotkeyManager,
    MouseButton, ClickType, LocationMode, MouseConfig, KeyboardConfig,
)

# ─── Design Tokens  (Professional Glassmorphism) ────────────────────────────────

# Background layers — deep slate with subtle blue undertone
BG_BASE       = "#0F1219"
BG_SURFACE    = "#151A23"
BG_CARD       = "#1A2030"
BG_ELEVATED   = "#212838"
BG_INPUT      = "#262D3D"

# Borders — very subtle, frosted-glass feel
BORDER        = "#2E3648"
BORDER_FOCUS  = "#6B8ABF"

# Accent — soft sky blue (primary interactive)
ACCENT        = "#7BA4D4"
ACCENT_DIM    = "#6490C0"
ACCENT_BRIGHT = "#9BBDE8"

# Start / Active — muted sage green
GO            = "#5A9E7C"
GO_DIM        = "#4A8A6A"

# Stop / Idle — gentle warm coral
STOP          = "#C97065"
STOP_DIM      = "#B35E54"

# Secondary — warm stone / sand
WARM          = "#B8A07A"
WARM_DIM      = "#A08C68"

# Key badge — soft lavender
LAVENDER      = "#9B8EC4"
LAVENDER_DIM  = "#8478AE"

# Text — warm whites and cool silvers
TEXT_0        = "#E4E8F0"      # primary — warm white
TEXT_1        = "#B0B8C8"      # secondary — silver
TEXT_2        = "#7A8494"      # muted — cool gray
TEXT_3        = "#4A5264"      # faint — slate

# Fonts
FONT          = "Segoe UI"
MONO          = "Cascadia Code"


# ─── Helpers ─────────────────────────────────────────────────────────────────────

def format_count(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def ms_to_display(ms: float) -> str:
    """Convert ms to a human-readable speed string."""
    if ms <= 0:
        return "MAX SPEED"
    if ms < 1:
        return f"{ms:.2f} ms"
    if ms < 1000:
        return f"{ms:.0f} ms"
    s = ms / 1000
    if s < 60:
        return f"{s:.1f} s"
    m = s / 60
    return f"{m:.1f} min"


def cps_from_ms(ms: float) -> str:
    """Clicks-per-second string from interval ms."""
    if ms <= 0:
        return "∞"
    cps = 1000.0 / ms
    if cps >= 1000:
        return f"{cps:.0f}"
    if cps >= 100:
        return f"{cps:.0f}"
    if cps >= 10:
        return f"{cps:.1f}"
    return f"{cps:.2f}"


# Logarithmic slider mapping  (1 ms → 60 000 ms over 0..1)
SPEED_MIN_MS = 1.0
SPEED_MAX_MS = 60000.0

def slider_to_ms(v: float) -> float:
    """Map slider 0..1 → ms on a log scale (left = slow, right = fast)."""
    # v=0 → max ms (slow),  v=1 → min ms (fast)
    log_min = math.log10(SPEED_MIN_MS)
    log_max = math.log10(SPEED_MAX_MS)
    log_val = log_max - v * (log_max - log_min)
    return 10 ** log_val

def ms_to_slider(ms: float) -> float:
    """Inverse of slider_to_ms."""
    if ms <= SPEED_MIN_MS:
        return 1.0
    if ms >= SPEED_MAX_MS:
        return 0.0
    log_min = math.log10(SPEED_MIN_MS)
    log_max = math.log10(SPEED_MAX_MS)
    log_val = math.log10(ms)
    return (log_max - log_val) / (log_max - log_min)


# ─── Pulsing Dot Canvas ─────────────────────────────────────────────────────────

class PulsingDot(tk.Canvas):
    """A small canvas that shows a pulsing/glowing dot when active."""

    def __init__(self, parent, size=16, **kw):
        super().__init__(parent, width=size, height=size,
                         bg=BG_CARD, highlightthickness=0, **kw)
        self._size = size
        self._active = False
        self._phase = 0.0
        self._dot = self.create_oval(3, 3, size - 3, size - 3,
                                      fill=STOP_DIM, outline="")
        self._glow = self.create_oval(1, 1, size - 1, size - 1,
                                       fill="", outline=STOP_DIM, width=1)

    def set_active(self, active: bool):
        self._active = active
        if active:
            self.itemconfig(self._dot, fill=GO)
            self.itemconfig(self._glow, outline=GO)
            self._animate()
        else:
            self.itemconfig(self._dot, fill=STOP_DIM)
            self.itemconfig(self._glow, outline=STOP_DIM)

    def _animate(self):
        if not self._active:
            return
        self._phase += 0.12
        alpha_frac = (math.sin(self._phase) + 1) / 2   # 0..1
        # Simulate glow by toggling outline color
        if alpha_frac > 0.5:
            self.itemconfig(self._glow, outline=GO)
        else:
            self.itemconfig(self._glow, outline=BG_CARD)
        try:
            self.after(70, self._animate)
        except Exception:
            pass


# ─── Coordinate Picker ──────────────────────────────────────────────────────────

class CoordinatePicker(tk.Toplevel):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.attributes("-fullscreen", True)
        self.attributes("-alpha", 0.3)
        self.attributes("-topmost", True)
        self.configure(bg="black")
        self.config(cursor="crosshair")
        self.bind("<Button-1>", self._on_click)
        self.bind("<Escape>", lambda e: self.destroy())
        lbl = tk.Label(self, text="🎯  Click anywhere to pick coordinates   ·   Esc to cancel",
                       font=(FONT, 20, "bold"), fg="#B0B8C8", bg="black")
        lbl.place(relx=0.5, rely=0.5, anchor="center")

    def _on_click(self, event):
        self.callback(event.x_root, event.y_root)
        self.destroy()


# ─── GlassCard — reusable container ─────────────────────────────────────────────

class GlassCard(ctk.CTkFrame):
    """Rounded card with subtle border — the main visual container."""

    def __init__(self, parent, **kw):
        kw.setdefault("fg_color", BG_CARD)
        kw.setdefault("corner_radius", 16)
        kw.setdefault("border_width", 1)
        kw.setdefault("border_color", BORDER)
        super().__init__(parent, **kw)


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN APP
# ═══════════════════════════════════════════════════════════════════════════════

class AutoClickerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # ── Window ───────────────────────────────────────────────────────────
        self.title("Multi-Clicker Pro")
        self.geometry("520x860")
        self.minsize(480, 780)
        self.configure(fg_color=BG_BASE)
        self.resizable(True, True)

        icon_path = os.path.join(os.path.dirname(__file__), "icon.ico")
        if os.path.exists(icon_path):
            self.iconbitmap(icon_path)

        # ── Engines ──────────────────────────────────────────────────────────
        self.mouse_clicker = MouseClicker()
        self.kb_clicker = KeyboardClicker()
        self.hotkey_mgr = HotkeyManager()
        self.mouse_clicker.on_count_update = lambda c: self._safe_update("mouse", c)
        self.kb_clicker.on_count_update = lambda c: self._safe_update("kb", c)

        # ── Hotkeys ──────────────────────────────────────────────────────────
        self.mouse_hotkey = "f6"
        self.kb_hotkey = "f7"
        self.both_hotkey = "f8"

        # ── Build ────────────────────────────────────────────────────────────
        self._build_ui()
        self._register_hotkeys()
        self.hotkey_mgr.start()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ─────────────────────────────────────────────────────────────────────────
    #  BUILD UI
    # ─────────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Scrollable main area so it works on smaller screens
        self._scroll = ctk.CTkScrollableFrame(
            self, fg_color="transparent",
            scrollbar_button_color=BG_ELEVATED,
            scrollbar_button_hover_color=BORDER,
        )
        self._scroll.pack(fill="both", expand=True, padx=0, pady=0)
        main = self._scroll

        # ── Header ───────────────────────────────────────────────────────────
        header = ctk.CTkFrame(main, fg_color="transparent", height=56)
        header.pack(fill="x", padx=24, pady=(20, 2))

        ctk.CTkLabel(header, text="⚡", font=(FONT, 26)).pack(side="left")
        ctk.CTkLabel(
            header, text="Multi-Clicker Pro",
            font=(FONT, 22, "bold"), text_color=TEXT_0,
        ).pack(side="left", padx=(6, 0))

        # Hotkey hints (top-right)
        hints = ctk.CTkFrame(header, fg_color="transparent")
        hints.pack(side="right")
        for txt in ["F6 Mouse", "F7 Keys", "F8 Both"]:
            ctk.CTkLabel(
                hints, text=txt, font=(MONO, 9), text_color=TEXT_3,
                fg_color=BG_ELEVATED, corner_radius=6, width=72, height=22,
            ).pack(side="left", padx=2)

        # Thin divider
        ctk.CTkFrame(main, fg_color=BORDER, height=1).pack(fill="x", padx=24, pady=(10, 16))

        # ── Mouse Clicker Card ───────────────────────────────────────────────
        self._build_mouse_card(main)

        # ── Keyboard Clicker Card ────────────────────────────────────────────
        self._build_keyboard_card(main)

        # ── Bottom Controls ──────────────────────────────────────────────────
        self._build_bottom_bar(main)

    # ═════════════════════════════════════════════════════════════════════════
    #  MOUSE CARD
    # ═════════════════════════════════════════════════════════════════════════

    def _build_mouse_card(self, parent):
        card = GlassCard(parent)
        card.pack(fill="x", padx=24, pady=(0, 14))

        # — Card header row —
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(18, 0))

        self._m_dot = PulsingDot(top, size=14)
        self._m_dot.pack(side="left")

        ctk.CTkLabel(top, text="Mouse Clicker", font=(FONT, 16, "bold"), text_color=TEXT_0).pack(side="left", padx=(8, 0))

        self._m_status_lbl = ctk.CTkLabel(top, text="IDLE", font=(MONO, 10, "bold"), text_color=STOP,
                                           fg_color=BG_ELEVATED, corner_radius=6, width=52, height=22)
        self._m_status_lbl.pack(side="right")

        self._m_count_lbl = ctk.CTkLabel(top, text="0 clicks", font=(MONO, 10), text_color=TEXT_3)
        self._m_count_lbl.pack(side="right", padx=(0, 10))

        # — Speed slider —
        speed_row = ctk.CTkFrame(card, fg_color="transparent")
        speed_row.pack(fill="x", padx=20, pady=(16, 0))

        ctk.CTkLabel(speed_row, text="Speed", font=(FONT, 12), text_color=TEXT_2).pack(side="left")
        self._m_speed_label = ctk.CTkLabel(speed_row, text="100 ms  ·  10.00 /s",
                                            font=(MONO, 11), text_color=ACCENT_BRIGHT)
        self._m_speed_label.pack(side="right")

        self._m_slider = ctk.CTkSlider(
            card, from_=0, to=1, number_of_steps=500,
            fg_color=BG_INPUT, progress_color=ACCENT, button_color=ACCENT,
            button_hover_color=ACCENT_DIM, height=18, corner_radius=9,
            command=self._on_mouse_slider,
        )
        self._m_slider.set(ms_to_slider(100))
        self._m_slider.pack(fill="x", padx=20, pady=(6, 0))

        # Slow / Fast labels
        sf = ctk.CTkFrame(card, fg_color="transparent")
        sf.pack(fill="x", padx=22, pady=(2, 0))
        ctk.CTkLabel(sf, text="Slow", font=(FONT, 9), text_color=TEXT_3).pack(side="left")
        ctk.CTkLabel(sf, text="Fast", font=(FONT, 9), text_color=TEXT_3).pack(side="right")

        # — Custom ms input —
        custom_row = ctk.CTkFrame(card, fg_color="transparent")
        custom_row.pack(fill="x", padx=20, pady=(10, 0))

        ctk.CTkLabel(custom_row, text="Custom interval (ms):", font=(FONT, 11), text_color=TEXT_2).pack(side="left")
        self._m_custom_var = tk.StringVar(value="")
        ctk.CTkEntry(
            custom_row, textvariable=self._m_custom_var, width=80, height=30,
            fg_color=BG_INPUT, border_color=BORDER, text_color=TEXT_0,
            font=(MONO, 11), placeholder_text="e.g. 50",
        ).pack(side="left", padx=(8, 0))
        ctk.CTkButton(
            custom_row, text="Set", width=44, height=30, corner_radius=8,
            fg_color=ACCENT, hover_color=ACCENT_DIM, text_color=BG_BASE,
            font=(FONT, 11, "bold"), command=self._apply_custom_ms_mouse,
        ).pack(side="left", padx=(6, 0))

        # — Options row —
        opts = ctk.CTkFrame(card, fg_color=BG_ELEVATED, corner_radius=12)
        opts.pack(fill="x", padx=20, pady=(14, 0))

        # Button
        r1 = ctk.CTkFrame(opts, fg_color="transparent")
        r1.pack(fill="x", padx=16, pady=(12, 6))
        ctk.CTkLabel(r1, text="Button", font=(FONT, 12), text_color=TEXT_1).pack(side="left")
        self.m_button_var = tk.StringVar(value="Left")
        ctk.CTkSegmentedButton(
            r1, values=["Left", "Right", "Middle"], variable=self.m_button_var,
            font=(FONT, 11, "bold"),
            fg_color=BG_INPUT, selected_color=ACCENT, selected_hover_color=ACCENT_DIM,
            unselected_color=BG_INPUT, unselected_hover_color=BORDER,
            text_color=TEXT_0, corner_radius=8,
        ).pack(side="right")

        # Click type
        r2 = ctk.CTkFrame(opts, fg_color="transparent")
        r2.pack(fill="x", padx=16, pady=(0, 6))
        ctk.CTkLabel(r2, text="Type", font=(FONT, 12), text_color=TEXT_1).pack(side="left")
        self.m_clicktype_var = tk.StringVar(value="Single")
        ctk.CTkSegmentedButton(
            r2, values=["Single", "Double"], variable=self.m_clicktype_var,
            font=(FONT, 11, "bold"),
            fg_color=BG_INPUT, selected_color=ACCENT, selected_hover_color=ACCENT_DIM,
            unselected_color=BG_INPUT, unselected_hover_color=BORDER,
            text_color=TEXT_0, corner_radius=8,
        ).pack(side="right")

        # Location
        r3 = ctk.CTkFrame(opts, fg_color="transparent")
        r3.pack(fill="x", padx=16, pady=(0, 6))
        ctk.CTkLabel(r3, text="Location", font=(FONT, 12), text_color=TEXT_1).pack(side="left")
        self.m_loc_var = tk.StringVar(value="Cursor")
        ctk.CTkSegmentedButton(
            r3, values=["Cursor", "Fixed XY"], variable=self.m_loc_var,
            font=(FONT, 11, "bold"),
            fg_color=BG_INPUT, selected_color=ACCENT, selected_hover_color=ACCENT_DIM,
            unselected_color=BG_INPUT, unselected_hover_color=BORDER,
            text_color=TEXT_0, corner_radius=8,
            command=self._on_loc_change,
        ).pack(side="right")

        # Fixed coords (hidden by default)
        self._m_coord_frame = ctk.CTkFrame(opts, fg_color="transparent")
        coord_inner = self._m_coord_frame
        ctk.CTkLabel(coord_inner, text="X", font=(MONO, 11), text_color=TEXT_2).pack(side="left", padx=(16, 4))
        self.m_x_var = tk.StringVar(value="0")
        ctk.CTkEntry(coord_inner, textvariable=self.m_x_var, width=64, height=28,
                      fg_color=BG_INPUT, border_color=BORDER, text_color=TEXT_0, font=(MONO, 11)).pack(side="left")
        ctk.CTkLabel(coord_inner, text="Y", font=(MONO, 11), text_color=TEXT_2).pack(side="left", padx=(10, 4))
        self.m_y_var = tk.StringVar(value="0")
        ctk.CTkEntry(coord_inner, textvariable=self.m_y_var, width=64, height=28,
                      fg_color=BG_INPUT, border_color=BORDER, text_color=TEXT_0, font=(MONO, 11)).pack(side="left")
        ctk.CTkButton(
            coord_inner, text="📍 Pick", width=64, height=28, corner_radius=8,
            fg_color=WARM, hover_color=WARM_DIM, text_color=BG_BASE,
            font=(FONT, 10, "bold"), command=self._pick_coords,
        ).pack(side="left", padx=(10, 16))

        # End of opts padding
        ctk.CTkFrame(opts, fg_color="transparent", height=6).pack()

        # — Big toggle button —
        self._m_toggle = ctk.CTkButton(
            card, text="▶   START MOUSE CLICKER", height=48, corner_radius=12,
            fg_color=GO, hover_color=GO_DIM, text_color="#FFFFFF",
            font=(FONT, 14, "bold"), command=self._toggle_mouse,
        )
        self._m_toggle.pack(fill="x", padx=20, pady=(14, 18))

    # ═════════════════════════════════════════════════════════════════════════
    #  KEYBOARD CARD
    # ═════════════════════════════════════════════════════════════════════════

    def _build_keyboard_card(self, parent):
        card = GlassCard(parent)
        card.pack(fill="x", padx=24, pady=(0, 14))

        # — Header —
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(18, 0))

        self._kb_dot = PulsingDot(top, size=14)
        self._kb_dot.pack(side="left")

        ctk.CTkLabel(top, text="Keyboard Clicker", font=(FONT, 16, "bold"), text_color=TEXT_0).pack(side="left", padx=(8, 0))

        self._kb_status_lbl = ctk.CTkLabel(top, text="IDLE", font=(MONO, 10, "bold"), text_color=STOP,
                                            fg_color=BG_ELEVATED, corner_radius=6, width=52, height=22)
        self._kb_status_lbl.pack(side="right")

        self._kb_count_lbl = ctk.CTkLabel(top, text="0 presses", font=(MONO, 10), text_color=TEXT_3)
        self._kb_count_lbl.pack(side="right", padx=(0, 10))

        # — Key selection —
        key_row = ctk.CTkFrame(card, fg_color=BG_ELEVATED, corner_radius=12)
        key_row.pack(fill="x", padx=20, pady=(14, 0))
        key_inner = ctk.CTkFrame(key_row, fg_color="transparent")
        key_inner.pack(fill="x", padx=16, pady=14)

        ctk.CTkLabel(key_inner, text="Key to press:", font=(FONT, 12), text_color=TEXT_1).pack(side="left")

        # Display the selected key in a prominent badge
        self.kb_key_var = tk.StringVar(value="A")
        self._kb_key_badge = ctk.CTkLabel(
            key_inner, text="A", font=(MONO, 20, "bold"), text_color=LAVENDER,
            fg_color=BG_INPUT, corner_radius=10, width=52, height=44,
        )
        self._kb_key_badge.pack(side="left", padx=(14, 0))

        btns = ctk.CTkFrame(key_inner, fg_color="transparent")
        btns.pack(side="right")

        ctk.CTkButton(
            btns, text="🎯 Record", width=88, height=34, corner_radius=8,
            fg_color=WARM, hover_color=WARM_DIM, text_color=BG_BASE,
            font=(FONT, 11, "bold"), command=self._record_key,
        ).pack(side="left", padx=(0, 6))

        self._kb_manual_var = tk.StringVar(value="")
        ctk.CTkEntry(
            btns, textvariable=self._kb_manual_var, width=68, height=34,
            fg_color=BG_INPUT, border_color=BORDER, text_color=TEXT_0,
            font=(MONO, 11), placeholder_text="type",
        ).pack(side="left")
        ctk.CTkButton(
            btns, text="Set", width=42, height=34, corner_radius=8,
            fg_color=LAVENDER, hover_color=LAVENDER_DIM, text_color="#FFFFFF",
            font=(FONT, 11, "bold"), command=self._apply_manual_key,
        ).pack(side="left", padx=(4, 0))

        # — Speed slider —
        speed_row = ctk.CTkFrame(card, fg_color="transparent")
        speed_row.pack(fill="x", padx=20, pady=(14, 0))

        ctk.CTkLabel(speed_row, text="Speed", font=(FONT, 12), text_color=TEXT_2).pack(side="left")
        self._kb_speed_label = ctk.CTkLabel(speed_row, text="100 ms  ·  10.00 /s",
                                             font=(MONO, 11), text_color=LAVENDER)
        self._kb_speed_label.pack(side="right")

        self._kb_slider = ctk.CTkSlider(
            card, from_=0, to=1, number_of_steps=500,
            fg_color=BG_INPUT, progress_color=LAVENDER, button_color=LAVENDER,
            button_hover_color=LAVENDER_DIM, height=18, corner_radius=9,
            command=self._on_kb_slider,
        )
        self._kb_slider.set(ms_to_slider(100))
        self._kb_slider.pack(fill="x", padx=20, pady=(6, 0))

        sf = ctk.CTkFrame(card, fg_color="transparent")
        sf.pack(fill="x", padx=22, pady=(2, 0))
        ctk.CTkLabel(sf, text="Slow", font=(FONT, 9), text_color=TEXT_3).pack(side="left")
        ctk.CTkLabel(sf, text="Fast", font=(FONT, 9), text_color=TEXT_3).pack(side="right")

        # — Custom ms —
        custom_row = ctk.CTkFrame(card, fg_color="transparent")
        custom_row.pack(fill="x", padx=20, pady=(10, 0))
        ctk.CTkLabel(custom_row, text="Custom interval (ms):", font=(FONT, 11), text_color=TEXT_2).pack(side="left")
        self._kb_custom_var = tk.StringVar(value="")
        ctk.CTkEntry(
            custom_row, textvariable=self._kb_custom_var, width=80, height=30,
            fg_color=BG_INPUT, border_color=BORDER, text_color=TEXT_0,
            font=(MONO, 11), placeholder_text="e.g. 50",
        ).pack(side="left", padx=(8, 0))
        ctk.CTkButton(
            custom_row, text="Set", width=44, height=30, corner_radius=8,
            fg_color=LAVENDER, hover_color=LAVENDER_DIM, text_color="#FFFFFF",
            font=(FONT, 11, "bold"), command=self._apply_custom_ms_kb,
        ).pack(side="left", padx=(6, 0))

        # — Toggle —
        self._kb_toggle = ctk.CTkButton(
            card, text="▶   START KEY CLICKER", height=48, corner_radius=12,
            fg_color=GO, hover_color=GO_DIM, text_color="#FFFFFF",
            font=(FONT, 14, "bold"), command=self._toggle_keyboard,
        )
        self._kb_toggle.pack(fill="x", padx=20, pady=(14, 18))

    # ═════════════════════════════════════════════════════════════════════════
    #  BOTTOM BAR
    # ═════════════════════════════════════════════════════════════════════════

    def _build_bottom_bar(self, parent):
        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.pack(fill="x", padx=24, pady=(0, 20))

        # Start Both / Stop All buttons side by side
        ctk.CTkButton(
            bar, text="⚡  Start Both", height=40, corner_radius=10,
            fg_color=GO, hover_color=GO_DIM, text_color="#FFFFFF",
            font=(FONT, 12, "bold"), command=self._start_both,
        ).pack(side="left", expand=True, fill="x", padx=(0, 6))

        ctk.CTkButton(
            bar, text="⏹  Stop All", height=40, corner_radius=10,
            fg_color=STOP, hover_color=STOP_DIM, text_color="#FFFFFF",
            font=(FONT, 12, "bold"), command=self._stop_all,
        ).pack(side="left", expand=True, fill="x", padx=(6, 0))

        # Hotkey change row
        hk_frame = ctk.CTkFrame(parent, fg_color="transparent")
        hk_frame.pack(fill="x", padx=24, pady=(0, 20))
        hk_frame.columnconfigure((0, 1, 2), weight=1)

        self._hk_vars = {}
        for i, (label, attr, default) in enumerate([
            ("Mouse", "mouse_hotkey", "F6"),
            ("Keyboard", "kb_hotkey", "F7"),
            ("Both", "both_hotkey", "F8"),
        ]):
            f = ctk.CTkFrame(hk_frame, fg_color=BG_CARD, corner_radius=10, border_width=1, border_color=BORDER)
            f.grid(row=0, column=i, sticky="ew", padx=3)

            inner = ctk.CTkFrame(f, fg_color="transparent")
            inner.pack(padx=10, pady=8)

            ctk.CTkLabel(inner, text=label, font=(FONT, 10), text_color=TEXT_2).pack()
            var = tk.StringVar(value=default)
            self._hk_vars[attr] = var
            ctk.CTkLabel(inner, textvariable=var, font=(MONO, 13, "bold"), text_color=ACCENT_BRIGHT).pack(pady=(2, 4))
            ctk.CTkButton(
                inner, text="Change", width=60, height=24, corner_radius=6,
                fg_color=BG_ELEVATED, hover_color=BORDER, text_color=TEXT_1,
                font=(FONT, 9), command=lambda a=attr, v=var: self._change_hotkey(a, v),
            ).pack()

    # ─────────────────────────────────────────────────────────────────────────
    #  SLIDER CALLBACKS
    # ─────────────────────────────────────────────────────────────────────────

    def _on_mouse_slider(self, v):
        ms = slider_to_ms(v)
        self._m_speed_label.configure(text=f"{ms_to_display(ms)}  ·  {cps_from_ms(ms)} /s")

    def _on_kb_slider(self, v):
        ms = slider_to_ms(v)
        self._kb_speed_label.configure(text=f"{ms_to_display(ms)}  ·  {cps_from_ms(ms)} /s")

    def _get_mouse_ms(self) -> float:
        return slider_to_ms(self._m_slider.get())

    def _get_kb_ms(self) -> float:
        return slider_to_ms(self._kb_slider.get())

    # ─────────────────────────────────────────────────────────────────────────
    #  CUSTOM MS INPUT
    # ─────────────────────────────────────────────────────────────────────────

    def _apply_custom_ms_mouse(self):
        try:
            ms = float(self._m_custom_var.get())
            if ms < 0:
                raise ValueError
            self._m_slider.set(ms_to_slider(ms))
            self._on_mouse_slider(self._m_slider.get())
        except ValueError:
            messagebox.showwarning("Invalid", "Enter a positive number (milliseconds).")

    def _apply_custom_ms_kb(self):
        try:
            ms = float(self._kb_custom_var.get())
            if ms < 0:
                raise ValueError
            self._kb_slider.set(ms_to_slider(ms))
            self._on_kb_slider(self._kb_slider.get())
        except ValueError:
            messagebox.showwarning("Invalid", "Enter a positive number (milliseconds).")

    # ─────────────────────────────────────────────────────────────────────────
    #  LOCATION
    # ─────────────────────────────────────────────────────────────────────────

    def _on_loc_change(self, value):
        if value == "Fixed XY":
            self._m_coord_frame.pack(fill="x", pady=(0, 6))
        else:
            self._m_coord_frame.pack_forget()

    def _pick_coords(self):
        self.withdraw()
        self.after(300, self._open_picker)

    def _open_picker(self):
        def on_pick(x, y):
            self.m_x_var.set(str(x))
            self.m_y_var.set(str(y))
            self.after(100, self.deiconify)
        CoordinatePicker(on_pick)

    # ─────────────────────────────────────────────────────────────────────────
    #  KEY RECORD
    # ─────────────────────────────────────────────────────────────────────────

    def _record_key(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Record Key")
        dialog.geometry("340x160")
        dialog.configure(fg_color=BG_BASE)
        dialog.attributes("-topmost", True)
        dialog.resizable(False, False)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="Press any key…", font=(FONT, 18, "bold"), text_color=LAVENDER).pack(pady=(30, 6))
        ctk.CTkLabel(dialog, text="The next key you press will be recorded", font=(FONT, 11), text_color=TEXT_2).pack()

        def on_key(event):
            # Punctuation keysyms are words ("comma"), so prefer the typed character
            typed = event.char.strip()
            name = typed if len(typed) == 1 and typed.isprintable() else event.keysym
            self.kb_key_var.set(name)
            self._kb_key_badge.configure(text=name.upper()[:6])
            dialog.destroy()

        dialog.bind("<Key>", on_key)
        dialog.focus_force()

    def _apply_manual_key(self):
        val = self._kb_manual_var.get().strip()
        if val:
            self.kb_key_var.set(val)
            self._kb_key_badge.configure(text=val.upper()[:6])
            self._kb_manual_var.set("")

    # ─────────────────────────────────────────────────────────────────────────
    #  MOUSE TOGGLE
    # ─────────────────────────────────────────────────────────────────────────

    def _toggle_mouse(self):
        if self.mouse_clicker.is_running:
            self._stop_mouse()
        else:
            self._start_mouse()

    def _start_mouse(self):
        if self.mouse_clicker.is_running:
            return
        btn_map = {"Left": MouseButton.LEFT, "Right": MouseButton.RIGHT, "Middle": MouseButton.MIDDLE}
        self.mouse_clicker.config.button = btn_map.get(self.m_button_var.get(), MouseButton.LEFT)
        self.mouse_clicker.config.click_type = ClickType.DOUBLE if self.m_clicktype_var.get() == "Double" else ClickType.SINGLE
        self.mouse_clicker.config.interval_ms = self._get_mouse_ms()

        if self.m_loc_var.get() == "Fixed XY":
            self.mouse_clicker.config.location_mode = LocationMode.FIXED
            try:
                self.mouse_clicker.config.fixed_x = int(self.m_x_var.get())
                self.mouse_clicker.config.fixed_y = int(self.m_y_var.get())
            except ValueError:
                messagebox.showwarning("Invalid", "Enter valid X and Y coordinates.")
                return
        else:
            self.mouse_clicker.config.location_mode = LocationMode.CURRENT

        self.mouse_clicker.start()
        self._set_mouse_ui(True)

    def _stop_mouse(self):
        self.mouse_clicker.stop()
        self._set_mouse_ui(False)

    def _set_mouse_ui(self, running: bool):
        if running:
            self._m_toggle.configure(text="⏹   STOP MOUSE CLICKER", fg_color=STOP, hover_color=STOP_DIM)
            self._m_status_lbl.configure(text="LIVE", text_color=GO)
            self._m_dot.set_active(True)
        else:
            self._m_toggle.configure(text="▶   START MOUSE CLICKER", fg_color=GO, hover_color=GO_DIM)
            self._m_status_lbl.configure(text="IDLE", text_color=STOP)
            self._m_dot.set_active(False)

    # ─────────────────────────────────────────────────────────────────────────
    #  KEYBOARD TOGGLE
    # ─────────────────────────────────────────────────────────────────────────

    def _toggle_keyboard(self):
        if self.kb_clicker.is_running:
            self._stop_keyboard()
        else:
            self._start_keyboard()

    def _start_keyboard(self):
        if self.kb_clicker.is_running:
            return
        key = self.kb_key_var.get().strip()
        if not key:
            messagebox.showwarning("No Key", "Record or type a key first.")
            return
        self.kb_clicker.config.key_char = key
        self.kb_clicker.config.interval_ms = self._get_kb_ms()
        try:
            self.kb_clicker.start()
        except ValueError as e:
            messagebox.showwarning("Invalid Key", str(e))
            return
        self._set_kb_ui(True)

    def _stop_keyboard(self):
        self.kb_clicker.stop()
        self._set_kb_ui(False)

    def _set_kb_ui(self, running: bool):
        if running:
            self._kb_toggle.configure(text="⏹   STOP KEY CLICKER", fg_color=STOP, hover_color=STOP_DIM)
            self._kb_status_lbl.configure(text="LIVE", text_color=GO)
            self._kb_dot.set_active(True)
        else:
            self._kb_toggle.configure(text="▶   START KEY CLICKER", fg_color=GO, hover_color=GO_DIM)
            self._kb_status_lbl.configure(text="IDLE", text_color=STOP)
            self._kb_dot.set_active(False)

    # ─────────────────────────────────────────────────────────────────────────
    #  BOTH / STOP ALL
    # ─────────────────────────────────────────────────────────────────────────

    def _start_both(self):
        self._start_mouse()
        self._start_keyboard()

    def _stop_all(self):
        self._stop_mouse()
        self._stop_keyboard()

    def _toggle_both(self):
        if self.mouse_clicker.is_running or self.kb_clicker.is_running:
            self._stop_all()
        else:
            self._start_both()

    # ─────────────────────────────────────────────────────────────────────────
    #  LIVE COUNTS (thread-safe)
    # ─────────────────────────────────────────────────────────────────────────

    def _safe_update(self, which: str, count: int):
        try:
            if which == "mouse":
                self.after(0, lambda: self._m_count_lbl.configure(text=f"{format_count(count)} clicks"))
            else:
                self.after(0, lambda: self._kb_count_lbl.configure(text=f"{format_count(count)} presses"))
        except Exception:
            pass

    # ─────────────────────────────────────────────────────────────────────────
    #  HOTKEYS
    # ─────────────────────────────────────────────────────────────────────────

    def _register_hotkeys(self):
        self.hotkey_mgr.unbind_all()
        self.hotkey_mgr.bind(self.mouse_hotkey, lambda: self.after(0, self._toggle_mouse))
        self.hotkey_mgr.bind(self.kb_hotkey,    lambda: self.after(0, self._toggle_keyboard))
        self.hotkey_mgr.bind(self.both_hotkey,  lambda: self.after(0, self._toggle_both))

    def _change_hotkey(self, attr: str, var: tk.StringVar):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Set Hotkey")
        dialog.geometry("340x160")
        dialog.configure(fg_color=BG_BASE)
        dialog.attributes("-topmost", True)
        dialog.resizable(False, False)
        dialog.grab_set()

        ctk.CTkLabel(dialog, text="Press a key…", font=(FONT, 18, "bold"), text_color=ACCENT).pack(pady=(30, 6))
        ctk.CTkLabel(dialog, text="This key will become the new hotkey", font=(FONT, 11), text_color=TEXT_2).pack()

        def on_key(event):
            key_name = event.keysym.lower()
            var.set(event.keysym.upper())
            setattr(self, attr, key_name)
            self._register_hotkeys()
            dialog.destroy()

        dialog.bind("<Key>", on_key)
        dialog.focus_force()

    # ─────────────────────────────────────────────────────────────────────────
    #  CLEANUP
    # ─────────────────────────────────────────────────────────────────────────

    def _on_close(self):
        self.mouse_clicker.stop()
        self.kb_clicker.stop()
        self.hotkey_mgr.stop()
        self.destroy()


# ─── Entry ───────────────────────────────────────────────────────────────────────

def run():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    app = AutoClickerApp()
    app.mainloop()


if __name__ == "__main__":
    run()
