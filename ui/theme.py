"""Colours, state labels and the look of the window."""
import os

import dearpygui.dearpygui as dpg

BG = (23, 24, 33)
PANEL = (31, 33, 48)
PANEL_2 = (42, 44, 62)
LINE = (51, 54, 75)
TEXT = (228, 229, 240)
MUTED = (139, 143, 168)
ACCENT = (139, 124, 255)
GREEN = (95, 220, 154)
BLUE = (92, 184, 255)
YELLOW = (255, 200, 87)
RED = (255, 107, 125)
GREY = (154, 160, 184)
DIM = (109, 113, 137)

STATES = {
    "pending": ("...", DIM),
    "running": ("RUN", BLUE),
    "waiting": ("WAIT", YELLOW),
    "ok": ("OK", GREEN),
    "skipped": ("SKIP", GREY),
    "failed": ("FAIL", RED),
    "blocked": ("BLOCKED", DIM),
    "cancelled": ("STOPPED", GREY),
}

FONTS = [
    "C:/Windows/Fonts/segoeui.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def state_label(state, now):
    """(text, colour) for a state. Running spins and waiting blinks, driven by `now`."""
    label, colour = STATES.get(state, (state, TEXT))
    if state == "running":
        label = "RUN " + "|/-\\"[int(now * 8) % 4]
    elif state == "waiting" and int(now * 2) % 2:
        colour = (150, 120, 50)
    return label, colour


def clock_text(seconds):
    seconds = int(seconds)
    return f"{seconds // 60:02d}:{seconds % 60:02d}" if seconds else ""


def apply():
    with dpg.theme() as theme:
        with dpg.theme_component(dpg.mvAll):
            for name, colour in [
                (dpg.mvThemeCol_WindowBg, BG), (dpg.mvThemeCol_ChildBg, PANEL),
                (dpg.mvThemeCol_PopupBg, PANEL), (dpg.mvThemeCol_Border, LINE),
                (dpg.mvThemeCol_Text, TEXT), (dpg.mvThemeCol_TextDisabled, MUTED),
                (dpg.mvThemeCol_FrameBg, (18, 19, 27)), (dpg.mvThemeCol_FrameBgHovered, PANEL_2),
                (dpg.mvThemeCol_FrameBgActive, PANEL_2),
                (dpg.mvThemeCol_Button, PANEL_2), (dpg.mvThemeCol_ButtonHovered, LINE),
                (dpg.mvThemeCol_ButtonActive, ACCENT),
                (dpg.mvThemeCol_Header, PANEL_2), (dpg.mvThemeCol_HeaderHovered, LINE),
                (dpg.mvThemeCol_HeaderActive, ACCENT), (dpg.mvThemeCol_CheckMark, ACCENT),
                (dpg.mvThemeCol_TableHeaderBg, PANEL), (dpg.mvThemeCol_TableBorderLight, LINE),
                (dpg.mvThemeCol_TableBorderStrong, LINE), (dpg.mvThemeCol_TitleBgActive, PANEL_2),
            ]:
                dpg.add_theme_color(name, colour)
            dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 6)
            dpg.add_theme_style(dpg.mvStyleVar_ChildRounding, 8)
            dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 9, 5)
            dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 9, 7)
            dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 14, 12)
    dpg.bind_theme(theme)


def button_theme(colour, dark_text=False):
    with dpg.theme() as theme:
        with dpg.theme_component(dpg.mvButton):
            dpg.add_theme_color(dpg.mvThemeCol_Button, colour)
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, tuple(min(255, c + 25) for c in colour))
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, colour)
            dpg.add_theme_color(dpg.mvThemeCol_Text, BG if dark_text else (255, 255, 255))
    return theme


def node_theme(state):
    colour = STATES.get(state, ("", DIM))[1]
    dark = tuple(int(c * 0.45) for c in colour)
    with dpg.theme() as theme:
        with dpg.theme_component(dpg.mvNode):
            for name in (dpg.mvNodeCol_TitleBar, dpg.mvNodeCol_TitleBarHovered,
                         dpg.mvNodeCol_TitleBarSelected):
                dpg.add_theme_color(name, dark, category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_color(dpg.mvNodeCol_NodeOutline, colour, category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_color(dpg.mvNodeCol_NodeBackground, PANEL, category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_color(dpg.mvNodeCol_NodeBackgroundHovered, PANEL, category=dpg.mvThemeCat_Nodes)
            dpg.add_theme_color(dpg.mvNodeCol_NodeBackgroundSelected, PANEL_2, category=dpg.mvThemeCat_Nodes)
    return theme


def load_font(size=17):
    for path in FONTS:
        if os.path.exists(path):
            with dpg.font_registry():
                dpg.bind_font(dpg.add_font(path, size))
            return
