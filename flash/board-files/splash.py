# splash.py — boot animation: a little robot + circuit motif, then the
# "SORA TECH / DESK TOOL" wordmark.
from time import sleep_ms
import waveshare_lcd as wl
import gfx
from gfx import prect, pframe, text, text_c, text_width, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
SKY = wl.COLOR_SKYBLUE
GREY = wl.COLOR_DARKGREY
VIOLET = wl.COLOR_VIOLET
GREEN = wl.COLOR_GREEN
ORANGE = wl.COLOR_ORANGE


def _robot(cx, cy, eye=CYAN, wave=0, antenna=True):
    # antenna
    if antenna:
        prect(cx - 1, cy - 34, 3, 12, GREY)
        prect(cx - 4, cy - 38, 9, 6, ORANGE)
    # head
    pframe(cx - 22, cy - 24, 44, 32, 3, WHITE)
    prect(cx - 14, cy - 14, 10, 10, eye)  # eyes
    prect(cx + 4, cy - 14, 10, 10, eye)
    prect(cx - 8, cy - 1, 16, 3, GREY)    # mouth
    # body
    pframe(cx - 26, cy + 12, 52, 34, 3, SKY)
    prect(cx - 16, cy + 20, 32, 6, GREY)  # chest panel
    prect(cx - 14, cy + 30, 6, 6, GREEN)
    prect(cx - 4, cy + 30, 6, 6, ORANGE)
    prect(cx + 6, cy + 30, 6, 6, CYAN)
    # arms
    prect(cx - 34, cy + 16, 6, 20, WHITE)
    if wave:
        prect(cx + 28, cy + 4, 6, 18, WHITE)   # raised (waving)
    else:
        prect(cx + 28, cy + 16, 6, 20, WHITE)
    # legs
    prect(cx - 16, cy + 46, 8, 12, GREY)
    prect(cx + 8, cy + 46, 8, 12, GREY)


def _circuit(t):
    # animated nodes/traces across the screen
    for i in range(8):
        x = 40 + i * 74
        on = (t + i) % 3 == 0
        c = CYAN if on else DK if False else GREY
        prect(x, 150, 6, 6, CYAN if on else GREY)
        if i < 7:
            prect(x + 6, 152, 68, 2, GREY)


DK = 0x18C3


def show(lcd, skip_check=None):
    gfx.init(lcd)
    cx = PW // 2

    # 1) robot powers up: eyes blink, antenna pulse
    for f in range(10):
        lcd.fill_screen(BLACK)
        eye = CYAN if f % 2 == 0 else GREY
        _robot(120, 78, eye=eye, wave=0)
        text(200, 50, "SORA TECH", CYAN, 4)
        text(202, 96, "ROBOTICS", GREY, 2)
        _circuit(f)
        lcd.swap()
        if skip_check and skip_check():
            return
        sleep_ms(90)

    # 2) robot waves, wordmark grows
    for f in range(8):
        lcd.fill_screen(BLACK)
        _robot(120, 78, eye=CYAN, wave=f % 2)
        text(200, 46, "SORA TECH", CYAN, 5)
        text(202, 100, "DESK TOOL", SKY, 3)
        w = min(360, f * 50)
        prect(202, 134, w, 4, VIOLET)
        _circuit(f)
        lcd.swap()
        if skip_check and skip_check():
            return
        sleep_ms(80)

    # 3) tagline
    for f in range(10):
        lcd.fill_screen(BLACK)
        _robot(120, 78, eye=GREEN, wave=1)
        text(200, 46, "SORA TECH", CYAN, 5)
        text(202, 100, "DESK TOOL", SKY, 3)
        prect(202, 134, 360, 4, VIOLET)
        text(202, 144, "BOOTING" + "." * (f % 4), GREY, 1)
        lcd.swap()
        if skip_check and skip_check():
            return
        sleep_ms(70)
    sleep_ms(250)

    # 4) wipe to UI
    for step in range(0, PH // 2 + 8, 14):
        prect(0, 0, PW, step, BLACK)
        prect(0, PH - step, PW, step, BLACK)
        lcd.swap()
        sleep_ms(14)


def usb_connect(lcd, edge="left"):
    """Quick 'connected to computer' animation pulsing from the USB edge."""
    gfx.init(lcd)
    for f in range(12):
        lcd.fill_screen(BLACK)
        # pulse rings from the chosen edge (USB is on one short end)
        x0 = 0 if edge == "left" else PW
        for r in range(3):
            rad = (f * 10 + r * 30) % 120
            col = CYAN if r == 0 else (SKY if r == 1 else GREY)
            if edge == "left":
                prect(rad, PH // 2 - rad // 3, 3, max(2, rad * 2 // 3), col)
            else:
                prect(PW - rad, PH // 2 - rad // 3, 3, max(2, rad * 2 // 3), col)
        text_c(PW // 2, 70, "USB CONNECTED", GREEN, 3)
        text_c(PW // 2, 104, "PC LINK READY", GREY, 1)
        lcd.swap()
        sleep_ms(60)
    sleep_ms(300)
