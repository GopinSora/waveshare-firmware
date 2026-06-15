# ui.py — shell widgets using the IRQ touch (Touch.point), which fires
# reliably on every finger-down. Box grid + Next/Prev paging, no flick-scroll.
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
import gfx
from gfx import prect, pframe, text, text_c, text_width, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
GREY = wl.COLOR_DARKGREY
DK = 0x18C3
GREEN = wl.COLOR_GREEN
YELLOW = wl.COLOR_YELLOW
RED = wl.COLOR_RED
SKY = wl.COLOR_SKYBLUE
VIOLET = wl.COLOR_VIOLET
ORANGE = wl.COLOR_ORANGE

STATUS_H = 24
NAV_H = 24
HDR_H = 28
PER_PAGE = 4
PICK_ROWS = 4
BOX_MX = 8
BOX_GAP = 8
BOX_W = (PW - BOX_MX * 2 - BOX_GAP * (PER_PAGE - 1)) // PER_PAGE
BOX_Y = STATUS_H + 4
BOX_H = PH - STATUS_H - NAV_H - 8


_tap_armed = False
_tap_seen = 0


def get_tap(inp, debounce=200):
    """Release-based single tap: returns landscape (px,py) ONCE per finger
    press, then nothing until the finger lifts for `debounce` ms. The touch
    controller fires several IRQ pulses per press, so a plain read counted one
    press as many taps (volume jumps, NEXT skipping pages, stray mis-taps).
    This makes one press = exactly one tap, immune to the bursts and to a held
    finger."""
    global _tap_armed, _tap_seen
    now = ticks_ms()
    tx, ty = inp.point
    if tx or ty:
        inp.reset()
        _tap_seen = now
        if _tap_armed:
            _tap_armed = False
            return gfx.touch_phys(tx, ty)
    elif not _tap_armed and ticks_diff(now, _tap_seen) > debounce:
        _tap_armed = True
    return None


def flush(inp, ms=220):
    """Swallow any pending/bouncing touch so it can't trigger the next screen
    (prevents 'opening the wrong option' right after returning from one)."""
    inp.reset()
    t0 = ticks_ms()
    while ticks_diff(ticks_ms(), t0) < ms:
        tx, ty = inp.point
        if tx or ty:
            inp.reset()
            t0 = ticks_ms()
        sleep_ms(20)


def box_x(i):
    return BOX_MX + i * (BOX_W + BOX_GAP)


# ---------- status bar ----------

def _batt_icon(px, py, pct, charging):
    col = GREEN if pct >= 40 else (YELLOW if pct >= 15 else RED)
    pframe(px, py, 26, 13, 1, GREY)
    prect(px + 26, py + 3, 2, 7, GREY)
    if charging:
        # animated charging sweep: the fill repeatedly rises (needs the status
        # bar to be redrawn often while charging -> see main.home()).
        ph = (ticks_ms() // 180) % 9        # 0..8
        prect(px + 2, py + 2, 22, 9, BLACK)
        prect(px + 2, py + 2, max(2, 22 * ph // 8), 9, CYAN)
        prect(px + 11, py + 1, 3, 6, BLACK)  # lightning bolt notch
        prect(px + 12, py + 6, 3, 6, BLACK)
    else:
        prect(px + 2, py + 2, max(1, 22 * pct // 100), 9, col)


def status_bar(lcd, pct, charging, tstr, title="SORA DESK"):
    prect(0, 0, PW, STATUS_H, DK)
    prect(0, STATUS_H, PW, 1, GREY)
    text(8, 8, tstr, WHITE, 1)
    text_c(PW // 2, 8, title, CYAN, 1)
    text(PW - 84, 8, "%d%%" % pct, WHITE, 1)
    _batt_icon(PW - 38, 6, pct, charging)


# ---------- box grid ----------

def boxes(lcd, page, items, npages, bg=False):
    """Launcher tile grid. bg=True keeps a wallpaper visible (no black fill,
    tiles are framed with a readable label strip)."""
    if not bg:
        prect(0, STATUS_H + 1, PW, PH - STATUS_H - 1, BLACK)
    start = page * PER_PAGE
    for i in range(PER_PAGE):
        idx = start + i
        if idx >= len(items):
            break
        label, sub, color = items[idx][0], items[idx][1], items[idx][2]
        x = box_x(i)
        pframe(x, BOX_Y, BOX_W, BOX_H, 3, color)
        prect(x + 3, BOX_Y + 3, BOX_W - 6, 24, color)
        text_c(x + BOX_W // 2, BOX_Y + 8, label, BLACK, 2)
        if bg:
            prect(x + 3, BOX_Y + BOX_H - 21, BOX_W - 6, 18, BLACK)
            text_c(x + BOX_W // 2, BOX_Y + BOX_H - 16, sub[:16], WHITE, 1)
        else:
            text_c(x + BOX_W // 2, BOX_Y + 48, sub[:16], WHITE, 1)
            if len(sub) > 16:
                text_c(x + BOX_W // 2, BOX_Y + 62, sub[16:30], GREY, 1)
    if bg:
        prect(0, PH - NAV_H, PW, NAV_H, BLACK)  # readable strip behind the nav row
    ny = PH - NAV_H + 5
    if page > 0:
        text(10, ny, "< PREV", WHITE, 2)
    for p in range(npages):
        prect(PW // 2 - npages * 7 + p * 14, ny + 6, 9, 5, CYAN if p == page else GREY)
    if page < npages - 1:
        text(PW - text_width("NEXT >", 2) - 10, ny, "NEXT >", WHITE, 2)


def box_hit(px, py):
    if py < STATUS_H + 2:
        return "status"
    ny = PH - NAV_H
    if py >= ny:
        if px < PW // 3:
            return "prev"
        if px > PW * 2 // 3:
            return "next"
        return None
    if BOX_Y <= py < ny:
        for i in range(PER_PAGE):
            x = box_x(i)
            if x <= px < x + BOX_W:
                return ("box", i)
    return None


# ---------- sub-screens ----------

def header(title, accent=CYAN, right=None):
    prect(0, 0, PW, HDR_H, DK)
    prect(0, HDR_H, PW, 2, accent)
    text(10, 7, "<", WHITE, 2)
    text(34, 8, title, accent, 2)
    if right:
        text(PW - text_width(right, 1) - 8, 11, right, GREY, 1)


def in_back(px, py):
    return px < 64 and py < HDR_H + 8


def pick(lcd, inp, title, items, accent=CYAN, orient_fn=None):
    """Clean tappable list: LABEL on the left, value on the right, one big row
    each (no overlapping sub-text). items: (label, sub_ignored, color[, value]).
    Returns selected index or -1."""
    rows = 5
    npages = max(1, (len(items) + rows - 1) // rows)
    page = 0
    rh = (PH - HDR_H - NAV_H) // rows

    def draw(pressed=-1):
        prect(0, HDR_H + 2, PW, PH - HDR_H - 2, BLACK)  # clear the WHOLE body incl.
        start = page * rows                             # nav row (else the launcher
        #                                                 bled through underneath)
        for r in range(rows):
            idx = start + r
            if idx >= len(items):
                break
            it = items[idx]
            color = it[2] if len(it) > 2 else WHITE
            val = it[3] if len(it) > 3 else ""
            y = HDR_H + 4 + r * rh
            ty = y + (rh - 4 - 16) // 2
            if idx == pressed:
                prect(8, y, PW - 16, rh - 4, DK)
            prect(8, y, 7, rh - 4, color)
            text(26, ty, it[0], WHITE, 2)
            if val:
                text(PW - 18 - text_width(str(val), 2), ty, str(val), color, 2)
        if npages > 1:
            ny = PH - NAV_H + 4
            if page > 0:
                text(14, ny, "< PREV", accent, 2)
            for p in range(npages):
                prect(PW // 2 - npages * 7 + p * 14, ny + 7, 9, 5, accent if p == page else GREY)
            if page < npages - 1:
                text(PW - text_width("NEXT >", 2) - 14, ny, "NEXT >", accent, 2)
        header(title, accent)
        lcd.swap()

    draw()
    flip = gfx.FLIP
    inp.reset()
    while True:
        if orient_fn is not None:
            f = orient_fn()
            if f != flip:
                flip = f
                gfx.set_flip(f)
                draw()
        t = get_tap(inp)
        if t:
            px, py = t
            if in_back(px, py):
                return -1
            ny = PH - NAV_H
            if py >= ny and npages > 1:
                if px < PW // 3 and page > 0:
                    page -= 1
                    draw()
                elif px > PW * 2 // 3 and page < npages - 1:
                    page += 1
                    draw()
            elif HDR_H < py < ny:
                r = (py - (HDR_H + 4)) // rh
                idx = page * rows + r
                if 0 <= r < rows and idx < len(items):
                    draw(pressed=idx)
                    sleep_ms(80)
                    return idx
        sleep_ms(20)


def submenu(lcd, inp, bat, title, accent, entries):
    """A list menu that launches a chosen sub-app and returns to the list.
    entries: (label, sub, color, module_name)."""
    import gfx
    import orient
    import sys

    gfx.init(lcd, orient.current())
    while True:
        items = [(e[0], e[1], e[2]) for e in entries]
        sel = box_pick(lcd, inp, title, items, accent, orient_fn=orient.current)
        if sel == -1:
            return
        mod = entries[sel][3]
        try:
            __import__(mod).run(lcd, inp, bat)
        except Exception as e:
            sys.print_exception(e)
            gfx.init(lcd, orient.current())
            lcd.fill_screen(BLACK)
            text(10, 40, "ERROR: " + mod.upper(), RED, 2)
            text(10, 70, str(e)[:54], WHITE, 1)
            text(10, 96, "TAP TO RETURN", GREY, 1)
            lcd.swap()
            inp.reset()
            while get_tap(inp) is None:
                sleep_ms(40)
        gfx.init(lcd, orient.current())
        flush(inp)


def box_pick(lcd, inp, title, items, accent=CYAN, orient_fn=None):
    """Box-grid tappable menu (same look as the launcher) — fixes the text
    overlap of the old list rows. items: (label, sub, color[, value]).
    Returns selected index, or -1 for the back arrow."""
    per = PER_PAGE
    npages = max(1, (len(items) + per - 1) // per)
    page = 0
    bx_y = HDR_H + 8
    bx_h = PH - HDR_H - NAV_H - 12   # tall box -> room for value + sub, no overlap

    def draw(pressed=-1):
        prect(0, HDR_H + 2, PW, PH - HDR_H - 2, BLACK)
        start = page * per
        for i in range(per):
            idx = start + i
            if idx >= len(items):
                break
            it = items[idx]
            label, sub, color = it[0], it[1], it[2]
            val = it[3] if len(it) > 3 else ""
            x = box_x(i)
            if idx == pressed:
                prect(x, bx_y, BOX_W, bx_h, DK)
            pframe(x, bx_y, BOX_W, bx_h, 3, color)
            prect(x + 3, bx_y + 3, BOX_W - 6, 22, color)
            lsz = 2 if text_width(label, 2) <= BOX_W - 10 else 1  # shrink long labels
            text_c(x + BOX_W // 2, bx_y + (7 if lsz == 2 else 9), label[:20], BLACK, lsz)
            if val:
                text_c(x + BOX_W // 2, bx_y + bx_h // 2 - 4, str(val)[:12], WHITE, 2)
            if sub:
                text_c(x + BOX_W // 2, bx_y + bx_h - 18, sub[:18], GREY, 1)
        ny = PH - NAV_H + 5
        if page > 0:
            text(10, ny, "< PREV", WHITE, 2)
        for p in range(npages):
            prect(PW // 2 - npages * 7 + p * 14, ny + 6, 9, 5, accent if p == page else GREY)
        if page < npages - 1:
            text(PW - text_width("NEXT >", 2) - 10, ny, "NEXT >", WHITE, 2)
        header(title, accent)
        lcd.swap()

    draw()
    flip = gfx.FLIP
    inp.reset()
    while True:
        if orient_fn is not None:
            f = orient_fn()
            if f != flip:
                flip = f
                gfx.set_flip(f)
                draw()
        t = get_tap(inp)
        if t:
            px, py = t
            if in_back(px, py):
                return -1
            ny = PH - NAV_H
            if py >= ny:
                if px < PW // 3 and page > 0:
                    page -= 1
                    draw()
                elif px > PW * 2 // 3 and page < npages - 1:
                    page += 1
                    draw()
            elif py >= bx_y:
                for i in range(per):
                    x = box_x(i)
                    if x <= px < x + BOX_W:
                        idx = page * per + i
                        if idx < len(items):
                            draw(pressed=idx)
                            sleep_ms(90)
                            return idx
        sleep_ms(20)


_KB_ROWS = ("1234567890", "QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM")
_KB_CHARS = "1234567890QWERTYUIOPASDFGHJKLZXCVBNM_"  # valid filename chars
_KB_Y = 58
_KB_RH = 22


def text_input(lcd, inp, title, initial="", maxlen=12):
    """On-screen keyboard. Returns the typed string (A-Z 0-9, space->_), or
    None if the back arrow is tapped. Used for renaming recordings."""
    text_buf = [c for c in str(initial).upper() if c in _KB_CHARS][:maxlen]

    def draw():
        prect(0, HDR_H + 1, PW, PH - HDR_H - 1, BLACK)
        s = "".join(text_buf)
        sz = 3 if text_width(s + "_", 3) < PW - 24 else 2
        text(14, 34, s + "_", WHITE, sz)
        for r, row in enumerate(_KB_ROWS):
            n = len(row)
            kw = (PW - 8) // 10
            x0 = (PW - n * kw) // 2
            y = _KB_Y + r * _KB_RH
            for c, ch in enumerate(row):
                kx = x0 + c * kw
                pframe(kx, y, kw - 3, _KB_RH - 3, 1, GREY)
                text_c(kx + (kw - 3) // 2, y + 3, ch, WHITE, 2)
        y = _KB_Y + 4 * _KB_RH
        third = PW // 3
        for lbl, col, c in (("DEL", RED, 0), ("SPACE", GREY, 1), ("OK", GREEN, 2)):
            kx = c * third + 6
            kw = third - 12
            pframe(kx, y, kw, _KB_RH - 3, 1, col)
            text_c(kx + kw // 2, y + 3, lbl, col, 2)
        header(title, CYAN)
        lcd.swap()

    draw()
    inp.reset()
    while True:
        t = get_tap(inp, 150)
        if t:
            px, py = t
            if in_back(px, py):
                return None
            if py >= _KB_Y:
                r = (py - _KB_Y) // _KB_RH
                if r < 4:
                    row = _KB_ROWS[r]
                    n = len(row)
                    kw = (PW - 8) // 10
                    x0 = (PW - n * kw) // 2
                    c = (px - x0) // kw
                    if 0 <= c < n and len(text_buf) < maxlen:
                        text_buf.append(row[c])
                        draw()
                elif r == 4:
                    third = PW // 3
                    if px < third:          # DEL
                        if text_buf:
                            text_buf.pop()
                        draw()
                    elif px < 2 * third:    # SPACE -> underscore (filename safe)
                        if len(text_buf) < maxlen:
                            text_buf.append("_")
                        draw()
                    else:                   # OK
                        return "".join(text_buf)
        sleep_ms(20)


def slider_row(lcd, inp, label, value, vmin, vmax, step, accent=CYAN):
    v = value

    def draw():
        prect(0, HDR_H + 2, PW, PH - HDR_H, BLACK)
        text_c(PW // 2, 48, label, WHITE, 2)
        bx, bw = 60, PW - 120
        prect(bx, 92, bw, 12, DK)
        prect(bx, 92, bw * (v - vmin) // (vmax - vmin), 12, accent)
        text_c(PW // 2, 116, str(v), accent, 3)
        text_c(PW // 4, 150, "TAP  -", GREY, 1)
        text_c(PW * 3 // 4, 150, "+  TAP", GREY, 1)
        header(label, accent)
        lcd.swap()

    draw()
    while True:
        t = get_tap(inp)
        if t:
            px, py = t
            if in_back(px, py):
                return v
            v = max(vmin, v - step) if px < PW // 2 else min(vmax, v + step)
            draw()
        sleep_ms(20)


def shade(lcd, inp, specs):
    """Drop-down system panel. specs: list of (label, value, color)."""
    for s in range(0, PH + 1, 48):
        prect(0, 0, PW, s, DK)
        prect(0, s, PW, 2, CYAN)
        lcd.swap()
        sleep_ms(4)

    import config

    bright = config.get("bright")

    def draw():
        prect(0, 0, PW, PH, DK)
        text(12, 8, "SYSTEM", CYAN, 2)
        text(PW - text_width("TAP TO CLOSE", 1) - 10, 12, "TAP TO CLOSE", GREY, 1)
        prect(0, 30, PW, 1, GREY)
        cols = (12, 224, 436)
        for i, (k, v, c) in enumerate(specs):
            cx = cols[i % 3]
            cy = 40 + (i // 3) * 30
            text(cx, cy, k, GREY, 1)
            text(cx, cy + 11, v, c, 2)
        text(12, PH - 40, "BRIGHTNESS  (tap bar)", GREY, 1)
        bw = PW - 24
        prect(12, PH - 26, bw, 12, BLACK)
        pframe(12, PH - 26, bw, 12, 1, GREY)
        prect(12, PH - 26, bw * bright // 100, 12, CYAN)
        lcd.swap()

    draw()
    while True:
        t = get_tap(inp)
        if t:
            px, py = t
            if py > PH - 34:
                bright = max(10, min(100, (px - 12) * 100 // (PW - 24)))
                config.set("bright", bright)
                wl.set_backlight_level(bright)
                draw()
            else:
                break
        sleep_ms(20)
    for s in range(PH, -1, -48):
        prect(0, s, PW, PH - s, BLACK)
        lcd.swap()
        sleep_ms(3)


def charging_anim(lcd, pct):
    for f in range(0, 16):
        lcd.fill_screen(BLACK)
        bx, by, bw, bh = PW // 2 - 70, 48, 140, 64
        pframe(bx, by, bw, bh, 4, WHITE)
        prect(bx + bw, by + 20, 8, 24, WHITE)
        fill = min(bw - 12, (bw - 12) * min(100, pct + f * 3) // 100)
        prect(bx + 6, by + 6, fill, bh - 12, GREEN)
        prect(PW // 2 - 4, by + 12, 8, 22, BLACK)
        prect(PW // 2 - 2, by + 30, 10, 22, BLACK)
        text_c(PW // 2, 124, "CHARGING  %d%%" % pct, CYAN, 2)
        lcd.swap()
        sleep_ms(45)
    sleep_ms(350)


def low_battery_warn(lcd, pct):
    for _ in range(3):
        lcd.fill_screen(RED)
        text_c(PW // 2, 48, "LOW BATTERY", WHITE, 3)
        text_c(PW // 2, 96, "%d%% - PLEASE CHARGE" % pct, WHITE, 2)
        lcd.swap()
        sleep_ms(320)
        lcd.fill_screen(BLACK)
        text_c(PW // 2, 48, "LOW BATTERY", RED, 3)
        text_c(PW // 2, 96, "%d%% - PLEASE CHARGE" % pct, WHITE, 2)
        lcd.swap()
        sleep_ms(320)


def toast(lcd, msg, color=WHITE, ms=1200):
    w = text_width(msg, 2) + 40
    x = (PW - w) // 2
    prect(x, PH // 2 - 22, w, 44, DK)
    pframe(x, PH // 2 - 22, w, 44, 2, color)
    text_c(PW // 2, PH // 2 - 8, msg, color, 2)
    lcd.swap()
    sleep_ms(ms)
