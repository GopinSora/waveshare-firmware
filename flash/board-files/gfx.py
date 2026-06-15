# gfx.py — landscape drawing on the portrait bar framebuffer (true 90 rotation).
# FLIP=True is a clean 180 rotation (used by auto-rotate / settings).
from fontdata import FONT8

PW, PH = 640, 172
FLIP = False

_lcd = None


def init(lcd, flip=None):
    """Bind the LCD. flip=None keeps the current orientation."""
    global _lcd, FLIP
    _lcd = lcd
    if flip is not None:
        FLIP = flip


def set_flip(f):
    global FLIP
    FLIP = f


def prect(px, py, w, h, color):
    if w <= 0 or h <= 0:
        return
    if FLIP:
        _lcd.fill_rect(PH - py - h, px, h, w, color)
    else:
        _lcd.fill_rect(py, PW - px - w, h, w, color)


def pframe(px, py, w, h, t, color):
    prect(px, py, w, t, color)
    prect(px, py + h - t, w, t, color)
    prect(px, py, t, h, color)
    prect(px + w - t, py, t, h, color)


def text(px, py, s, color, scale=2):
    """5x8 bitmap text; horizontal run-length to cut draw calls (less lag)."""
    for ch in s:
        o = ord(ch)
        if o < 32 or o > 126:
            o = 63
        base = (o - 32) * 8
        for row in range(8):
            b = FONT8[base + row]
            if not b:
                continue
            col = 0
            while col < 5:
                if b & (0x80 >> col):
                    run = 1
                    while col + run < 5 and (b & (0x80 >> (col + run))):
                        run += 1
                    prect(px + col * scale, py + row * scale, run * scale, scale, color)
                    col += run
                else:
                    col += 1
        px += 6 * scale
    return px


def text_c(cx, py, s, color, scale=2):
    """Centered text around landscape x=cx."""
    return text(cx - len(s) * 3 * scale, py, s, color, scale)


def text_width(s, scale=2):
    return len(s) * 6 * scale


def pcircle(px, py, r, color):
    """Filled circle at landscape center (px,py). Radius <= 100."""
    if FLIP:
        _lcd.fill_circle(PH - py, px, r, color)
    else:
        _lcd.fill_circle(py, PW - px, r, color)


def pcircle_o(px, py, r, color):
    """Circle outline at landscape center (px,py)."""
    if FLIP:
        _lcd.draw_circle(PH - py, px, r, color)
    else:
        _lcd.draw_circle(py, PW - px, r, color)


def pline(x1, y1, x2, y2, color):
    if FLIP:
        _lcd.draw_line(PH - y1, x1, PH - y2, x2, color)
    else:
        _lcd.draw_line(y1, PW - x1, y2, PW - x2, color)


def touch_phys(tx, ty):
    if FLIP:
        return ty, PH - tx
    return PW - ty, tx
