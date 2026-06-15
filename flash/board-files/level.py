# level.py — digital spirit level using the IMU.
# Long bubble = tilt along the bar; readout in degrees.
# Tap the CENTER to zero-calibrate on the current surface (saved to /level.cfg).
# Top-right AXIS = swap axes if readings track the wrong direction.
import math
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
RED = wl.COLOR_RED


def _load_cfg():
    try:
        with open("/level.cfg") as f:
            a, b, s = f.read().strip().split(",")
            return float(a), float(b), int(s)
    except (OSError, ValueError):
        return 0.0, 0.0, 0


def _save_cfg(ox, oy, swap):
    try:
        with open("/level.cfg", "w") as f:
            f.write("%.3f,%.3f,%d" % (ox, oy, swap))
    except OSError:
        pass


def run(lcd, inp, bat=None):
    gfx.init(lcd, gfx.FLIP)
    try:
        from qmi import QMI

        q = QMI()
    except Exception:
        lcd.fill_screen(BLACK)
        text(120, 70, "IMU NOT AVAILABLE", RED, 2)
        lcd.swap()
        sleep_ms(2000)
        return

    off_l, off_s, swap = _load_cfg()
    fl = fs = 0.0  # filtered angles
    last_tap = ticks_ms()
    inp.reset()

    while True:
        tx, ty = inp.point
        if (tx or ty) and ticks_diff(ticks_ms(), last_tap) > 350:
            last_tap = ticks_ms()
            inp.reset()
            px, py = touch_phys(tx, ty)
            if px < 60 and py < 36:
                return
            if px > PW - 110 and py < 36:
                swap ^= 1
                _save_cfg(off_l, off_s, swap)
            elif PW // 3 < px < 2 * PW // 3:
                off_l = fl
                off_s = fs
                _save_cfg(off_l, off_s, swap)

        a = q.read_xyz()
        ax, ay, az = a[0], a[1], a[2]
        if swap:
            ax, ay = ay, ax
        if az == 0:
            az = 0.001
        fl_raw = math.degrees(math.atan2(ay, az))
        fs_raw = math.degrees(math.atan2(ax, az))
        # low-pass
        fl = fl * 0.8 + fl_raw * 0.2
        fs = fs * 0.8 + fs_raw * 0.2
        al = fl - off_l
        ash = fs - off_s

        lcd.fill_screen(BLACK)
        text(8, 6, "X", GREY, 2)
        text(40, 8, "SPIRIT LEVEL", CYAN, 2)
        text(PW - 64, 8, "AXIS", GREY, 1)

        # long-axis vial
        vy = 56
        pframe(20, vy, 600, 36, 2, GREY)
        prect(316, vy - 6, 2, 48, GREY)
        prect(318, vy - 6, 2, 48, WHITE)
        prect(286, vy + 2, 2, 32, GREY)
        prect(350, vy + 2, 2, 32, GREY)
        bx = int(310 + max(-280, min(280, al * 14)))
        ok = abs(al) < 0.5
        prect(bx, vy + 4, 20, 28, GREEN if ok else YELLOW)

        # degrees readout
        s = "%+.1f" % al
        text((PW - text_width(s, 4)) // 2 - 30, 108, s, GREEN if ok else WHITE, 4)
        text((PW + text_width(s, 4)) // 2 - 20, 122, "DEG", GREY, 2)

        # short-axis mini gauge, right side
        text(560, 104, "Y %+0.1f" % ash, GREY, 1)
        pframe(560, 118, 16, 48, 1, GREY)
        byp = int(138 + max(-20, min(20, ash * 2)))
        prect(562, byp, 12, 8, GREEN if abs(ash) < 0.5 else YELLOW)

        hint = "TAP CENTER TO ZERO"
        text((PW - text_width(hint, 1)) // 2, PH - 12, hint, GREY, 1)
        lcd.swap()
        sleep_ms(40)
