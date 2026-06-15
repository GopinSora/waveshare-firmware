# tools.py — the TOOLS menu (everything that isn't music or a game).
import ui

TOOLS = (
    ("SETTINGS", "all options", ui.GREY, "settings"),
    ("CLOCK", "alarm and pomodoro", ui.SKY, "clockapp"),
    ("RECORDER", "voice memos", ui.RED, "recorder"),
    ("PC MONITOR", "live CPU / RAM / GPU", ui.GREEN, "pcmon"),
    ("MACRO PAD", "USB keyboard shortcuts", ui.ORANGE, "macropad"),
    ("LEVEL", "spirit level", ui.CYAN, "level"),
)


def run(lcd, inp, bat=None):
    ui.submenu(lcd, inp, bat, "TOOLS", ui.SKY, TOOLS)
