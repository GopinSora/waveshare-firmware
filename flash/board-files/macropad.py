# macropad.py — USB macro pad: the board becomes a real keyboard + media keys.
# 8 touch buttons send shortcuts to the PC. Exit reboots the board (restores
# plain USB mode). REPL/serial stays available alongside HID.
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
import gfx
from gfx import prect, pframe, text, text_width, touch_phys, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
GREY = wl.COLOR_DARKGREY
GREEN = wl.COLOR_GREEN
YELLOW = wl.COLOR_YELLOW
SKY = wl.COLOR_SKYBLUE
VIOLET = wl.COLOR_VIOLET
ORANGE = wl.COLOR_ORANGE

# HID keyboard usage IDs and modifier bits
MOD_CTRL = 0x01
MOD_SHIFT = 0x02
MOD_WIN = 0x08
K_C, K_V, K_Z, K_S, K_D, K_TAB = 0x06, 0x19, 0x1D, 0x16, 0x07, 0x2B
# consumer page usages
C_PLAY = 0xCD
C_VOLUP = 0xE9
C_VOLDN = 0xEA

KEYBOARD_DESC = bytes(
    (
        0x05, 0x01, 0x09, 0x06, 0xA1, 0x01,
        0x05, 0x07, 0x19, 0xE0, 0x29, 0xE7, 0x15, 0x00, 0x25, 0x01,
        0x75, 0x01, 0x95, 0x08, 0x81, 0x02,
        0x95, 0x01, 0x75, 0x08, 0x81, 0x01,
        0x05, 0x07, 0x19, 0x00, 0x29, 0x65, 0x15, 0x00, 0x25, 0x65,
        0x75, 0x08, 0x95, 0x06, 0x81, 0x00,
        0xC0,
    )
)
CONSUMER_DESC = bytes(
    (
        0x05, 0x0C, 0x09, 0x01, 0xA1, 0x01,
        0x15, 0x00, 0x26, 0x3C, 0x02, 0x19, 0x00, 0x2A, 0x3C, 0x02,
        0x75, 0x10, 0x95, 0x01, 0x81, 0x00,
        0xC0,
    )
)

# label, sub, (mods, key) or ('consumer', usage), color
BUTTONS = (
    ("COPY", "CTRL+C", (MOD_CTRL, K_C), SKY),
    ("PASTE", "CTRL+V", (MOD_CTRL, K_V), SKY),
    ("UNDO", "CTRL+Z", (MOD_CTRL, K_Z), VIOLET),
    ("SNIP", "WIN+SHIFT+S", (MOD_WIN | MOD_SHIFT, K_S), VIOLET),
    ("DESKTOP", "WIN+D", (MOD_WIN, K_D), ORANGE),
    ("PLAY", "MEDIA", ("c", C_PLAY), GREEN),
    ("VOL-", "MEDIA", ("c", C_VOLDN), CYAN),
    ("VOL+", "MEDIA", ("c", C_VOLUP), CYAN),
)

COLS = 4
BTN_W = 150
BTN_H = 60
BTN_GAP = 8
GRID_X = (PW - COLS * BTN_W - (COLS - 1) * BTN_GAP) // 2
GRID_Y = 32

_hid = None  # (keyboard_interface, consumer_interface), survives re-entry


def _hid_up():
    global _hid
    if _hid:
        return _hid
    import struct
    import usb.device
    from usb.device.hid import HIDInterface

    class KB(HIDInterface):
        def __init__(self):
            super().__init__(KEYBOARD_DESC, protocol=1, interface_str="MacroPad KB")

        def keys(self, mods, key):
            self.send_report(struct.pack("8B", mods, 0, key, 0, 0, 0, 0, 0))
            sleep_ms(24)
            self.send_report(b"\x00" * 8)

    class CC(HIDInterface):
        def __init__(self):
            super().__init__(CONSUMER_DESC, interface_str="MacroPad Media")

        def tap(self, usage):
            self.send_report(struct.pack("<H", usage))
            sleep_ms(24)
            self.send_report(b"\x00\x00")

    kb = KB()
    cc = CC()
    usb.device.get().init(kb, cc, builtin_driver=True)
    _hid = (kb, cc)
    return _hid


def _draw(lcd, flash=-1, status=""):
    lcd.fill_screen(BLACK)
    text(8, 6, "X", GREY, 2)
    text(40, 8, "MACRO PAD", CYAN, 2)
    if status:
        text(PW - 10 - text_width(status, 1), 12, status, YELLOW, 1)
    for i, (label, sub, _, color) in enumerate(BUTTONS):
        x = GRID_X + (i % COLS) * (BTN_W + BTN_GAP)
        y = GRID_Y + (i // COLS) * (BTN_H + BTN_GAP)
        if i == flash:
            prect(x, y, BTN_W, BTN_H, color)
            tc = BLACK
        else:
            pframe(x, y, BTN_W, BTN_H, 2, color)
            tc = WHITE
        text(x + (BTN_W - text_width(label, 2)) // 2, y + 12, label, tc, 2)
        text(x + (BTN_W - text_width(sub, 1)) // 2, y + 38, sub, GREY if i != flash else BLACK, 1)
    lcd.swap()


def run(lcd, inp, bat=None):
    import orient

    gfx.init(lcd, orient.current())
    _draw(lcd, status="USB STARTING...")
    try:
        kb, cc = _hid_up()
    except Exception as e:
        lcd.fill_screen(BLACK)
        text(10, 60, "USB HID FAILED:", wl.COLOR_RED, 2)
        text(10, 90, str(e)[:50], WHITE, 1)
        lcd.swap()
        sleep_ms(2500)
        return
    sleep_ms(1800)  # let the host enumerate
    _draw(lcd, status="READY")

    import ui

    inp.reset()
    while True:
        t = ui.get_tap(inp)
        if t:
            px, py = t
            if px < 60 and py < GRID_Y:
                # exit: reboot restores plain USB identity
                lcd.fill_screen(BLACK)
                text((PW - text_width("REBOOTING...", 2)) // 2, 76, "REBOOTING...", WHITE, 2)
                lcd.swap()
                sleep_ms(300)
                import machine

                machine.reset()
            if py >= GRID_Y:
                col = (px - GRID_X) // (BTN_W + BTN_GAP)
                row = (py - GRID_Y) // (BTN_H + BTN_GAP)
                if 0 <= col < COLS and 0 <= row < 2:
                    i = row * COLS + col
                    label, sub, action, color = BUTTONS[i]
                    _draw(lcd, flash=i, status="READY")
                    if action[0] == "c":
                        cc.tap(action[1])
                    else:
                        kb.keys(action[0], action[1])
                    sleep_ms(60)
                    _draw(lcd, status="READY")
        sleep_ms(12)
