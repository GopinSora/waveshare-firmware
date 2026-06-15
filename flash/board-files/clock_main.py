# Big 7-segment clock for the Waveshare RP2350-Touch-LCD-3.49 (landscape).
# Upload as main.py to auto-run on boot.
#
# Touch: tap LEFT half = dim, tap RIGHT half = brighten (needs bugfixed firmware).
# Time comes from the onboard PCF85063A RTC — it survives resets and firmware
# swaps while the board stays powered (USB or LiPo).
from time import sleep_ms, ticks_ms, ticks_diff, ticks_add
import waveshare_lcd as wl
from lcd import LCD
from touch import Touch
from battery import Battery

FLIP = False  # set True if everything appears upside down
PW, PH = 640, 172  # physical landscape size (long axis x short axis)

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
GREEN = wl.COLOR_GREEN
YELLOW = wl.COLOR_YELLOW
RED = wl.COLOR_RED
GREY = wl.COLOR_DARKGREY

lcd = LCD()
inp = Touch()
bat = Battery()

rtc = None
try:
    from pcf85063a import PCF85063A

    rtc = PCF85063A()
except Exception as e:
    print("PCF85063A RTC not available, falling back to system time:", e)


def prect(px, py, w, h, color):
    """Rect in physical landscape coords -> rotated into the portrait framebuffer."""
    if FLIP:
        lcd.fill_rect(PH - py - h, PW - px - w, h, w, color)
    else:
        lcd.fill_rect(py, px, h, w, color)


# segment bits: A=1 B=2 C=4 D=8 E=16 F=32 G=64
SEGMAP = (63, 6, 91, 79, 102, 109, 125, 7, 127, 111)


def draw_digit(n, px, py, w, h, t, color):
    m = SEGMAP[n]
    half = (h - 3 * t) // 2
    if m & 1:
        prect(px + t, py, w - 2 * t, t, color)  # A top
    if m & 2:
        prect(px + w - t, py + t, t, half, color)  # B top right
    if m & 4:
        prect(px + w - t, py + 2 * t + half, t, half, color)  # C bottom right
    if m & 8:
        prect(px + t, py + h - t, w - 2 * t, t, color)  # D bottom
    if m & 16:
        prect(px, py + 2 * t + half, t, half, color)  # E bottom left
    if m & 32:
        prect(px, py + t, t, half, color)  # F top left
    if m & 64:
        prect(px + t, py + t + half, w - 2 * t, t, color)  # G middle


# layout: [HH][HH] : [MM][MM] [ss]  with date strip on top
DW, DH, DT = 72, 110, 12  # big digit size
GAP = 12
COLON = 16
SW, SH, ST = 24, 48, 6  # seconds digit size
MW, MH, MT = 16, 30, 4  # mini digits for the date
Y0 = 46  # top of big digits

_total = 4 * DW + 3 * GAP + COLON + GAP + 16 + 2 * SW + 6
X0 = (PW - _total) // 2
X_H1 = X0
X_H2 = X0 + DW + GAP
X_COL = X_H2 + DW + GAP
X_M1 = X_COL + COLON + GAP
X_M2 = X_M1 + DW + GAP
X_S1 = X_M2 + DW + 16
X_S2 = X_S1 + SW + 6


def draw_battery(pct):
    px, py = 560, 6
    c = GREEN if pct >= 40 else (YELLOW if pct >= 15 else RED)
    prect(px, py, 56, 2, WHITE)
    prect(px, py + 14, 56, 2, WHITE)
    prect(px, py, 2, 16, WHITE)
    prect(px + 54, py, 2, 16, WHITE)
    prect(px + 56, py + 4, 4, 8, WHITE)  # tip
    fill = (48 * pct) // 100
    if fill > 0:
        prect(px + 4, py + 4, fill, 8, c)


def draw_date(day, month):
    px, py = 10, 3
    draw_digit(day // 10, px, py, MW, MH, MT, GREY)
    draw_digit(day % 10, px + 22, py, MW, MH, MT, GREY)
    prect(px + 44, py + MH - 4, 4, 4, GREY)  # dot
    draw_digit(month // 10, px + 54, py, MW, MH, MT, GREY)
    draw_digit(month % 10, px + 76, py, MW, MH, MT, GREY)


def render(hh, mi, ss, day, month, pct, bright, show_overlay):
    lcd.fill_screen(BLACK)
    draw_date(day, month)
    draw_battery(pct)

    draw_digit(hh // 10, X_H1, Y0, DW, DH, DT, WHITE)
    draw_digit(hh % 10, X_H2, Y0, DW, DH, DT, WHITE)
    if ss % 2 == 0:  # blinking colon
        prect(X_COL, Y0 + 28, COLON, COLON, WHITE)
        prect(X_COL, Y0 + 66, COLON, COLON, WHITE)
    draw_digit(mi // 10, X_M1, Y0, DW, DH, DT, WHITE)
    draw_digit(mi % 10, X_M2, Y0, DW, DH, DT, WHITE)
    draw_digit(ss // 10, X_S1, Y0 + DH - SH, SW, SH, ST, CYAN)
    draw_digit(ss % 10, X_S2, Y0 + DH - SH, SW, SH, ST, CYAN)

    if show_overlay:  # brightness bar after a tap
        prect(20, 162, 600, 6, GREY)
        prect(20, 162, (600 * bright) // 100, 6, CYAN)

    lcd.swap()


def get_time():
    if rtc:
        y, mo, d, _, hh, mi, ss = rtc.datetime()
        return hh, mi, ss, d, mo
    from time import localtime

    t = localtime()
    return t[3], t[4], t[5], t[2], t[1]


def main():
    bright = 60
    wl.set_backlight_level(bright)
    last_state = None
    overlay_until = ticks_ms()
    last_tap = ticks_ms()

    while True:
        now = ticks_ms()
        hh, mi, ss, day, month = get_time()

        tx, ty = inp.point
        if (tx or ty) and ticks_diff(now, last_tap) > 250:
            last_tap = now
            pos = (PW - ty) if FLIP else ty
            if pos < PW // 2:
                bright = max(10, bright - 25)
            else:
                bright = min(100, bright + 25)
            wl.set_backlight_level(bright)
            overlay_until = ticks_add(now, 1500)
            inp.reset()

        show_overlay = ticks_diff(overlay_until, now) > 0
        state = (hh, mi, ss, day, month, bat.percentage // 5, bright, show_overlay)
        if state != last_state:
            last_state = state
            render(hh, mi, ss, day, month, bat.percentage, bright, show_overlay)

        sleep_ms(40)


main()
