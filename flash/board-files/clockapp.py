# clockapp.py — 7-segment clock + alarm + pomodoro, PCF85063A-backed.
# Touch: top-left corner = menu | left/right half = dim/brighten
#        bottom-left = alarm setup | bottom-right = pomodoro
from time import sleep_ms, ticks_ms, ticks_diff, ticks_add
import waveshare_lcd as wl
import gfx
from gfx import prect, text, text_width, touch_phys, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
GREEN = wl.COLOR_GREEN
YELLOW = wl.COLOR_YELLOW
RED = wl.COLOR_RED
GREY = wl.COLOR_DARKGREY
SKY = wl.COLOR_SKYBLUE

SEGMAP = (63, 6, 91, 79, 102, 109, 125, 7, 127, 111)


def draw_digit(n, px, py, w, h, t, color):
    m = SEGMAP[n]
    half = (h - 3 * t) // 2
    if m & 1:
        prect(px + t, py, w - 2 * t, t, color)
    if m & 2:
        prect(px + w - t, py + t, t, half, color)
    if m & 4:
        prect(px + w - t, py + 2 * t + half, t, half, color)
    if m & 8:
        prect(px + t, py + h - t, w - 2 * t, t, color)
    if m & 16:
        prect(px, py + 2 * t + half, t, half, color)
    if m & 32:
        prect(px, py + t, t, half, color)
    if m & 64:
        prect(px + t, py + t + half, w - 2 * t, t, color)


DW, DH, DT = 66, 96, 11
GAP = 12
COLON = 15
SW, SH, ST = 22, 44, 6
MW, MH, MT = 16, 30, 4
Y0 = 28
BTN_Y, BTN_H = 132, 36

_total = 4 * DW + 3 * GAP + COLON + GAP + 16 + 2 * SW + 6
X0 = (PW - _total) // 2
X_H1 = X0
X_H2 = X0 + DW + GAP
X_COL = X_H2 + DW + GAP
X_M1 = X_COL + COLON + GAP
X_M2 = X_M1 + DW + GAP
X_S1 = X_M2 + DW + 16
X_S2 = X_S1 + SW + 6

_codec = None


def _get_codec():
    global _codec
    if _codec is None:
        try:
            from es8311 import ES8311

            _codec = ES8311()
        except Exception:
            _codec = False
    return _codec or None


def _chime(times=1, freq=1000):
    try:
        from beeper import beep

        beep(_get_codec(), freq=freq, times=times)
    except Exception:
        pass


def _load_alarm():
    try:
        with open("/alarm.cfg") as f:
            h, m, en = f.read().strip().split(",")
            return [int(h), int(m), en == "1"]
    except (OSError, ValueError):
        return [7, 0, False]


def _save_alarm(al):
    try:
        with open("/alarm.cfg", "w") as f:
            f.write("%d,%d,%d" % (al[0], al[1], 1 if al[2] else 0))
    except OSError:
        pass
    try:
        import alarm

        alarm.reload()  # let the global alarm timer pick up the change
    except Exception:
        pass


def draw_battery(pct):
    px, py = 560, 6
    c = GREEN if pct >= 40 else (YELLOW if pct >= 15 else RED)
    prect(px, py, 56, 2, WHITE)
    prect(px, py + 14, 56, 2, WHITE)
    prect(px, py, 2, 16, WHITE)
    prect(px + 54, py, 2, 16, WHITE)
    prect(px + 56, py + 4, 4, 8, WHITE)
    fill = (48 * pct) // 100
    if fill > 0:
        prect(px + 4, py + 4, fill, 8, c)


MONTHS = ("", "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
          "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def draw_date(day, month):
    s = "%d %s" % (day, MONTHS[month] if 1 <= month <= 12 else "?")
    text((PW - text_width(s, 2)) // 2, 6, s, CYAN, 2)


def render(lcd, hh, mi, ss, day, month, pct, alarm):
    from gfx import pframe
    import config

    lcd.fill_screen(BLACK)
    text(8, 6, "<", GREY, 2)
    draw_date(day, month)
    draw_battery(pct)
    if config.get("h12"):
        text(486, 8, "PM" if hh >= 12 else "AM", SKY, 2)
        dh = hh % 12
        if dh == 0:
            dh = 12
    else:
        dh = hh
    if dh >= 10:  # 12-hour mode drops the leading zero
        draw_digit(dh // 10, X_H1, Y0, DW, DH, DT, WHITE)
    draw_digit(dh % 10, X_H2, Y0, DW, DH, DT, WHITE)
    if ss % 2 == 0:
        prect(X_COL, Y0 + 24, COLON, COLON, WHITE)
        prect(X_COL, Y0 + 54, COLON, COLON, WHITE)
    draw_digit(mi // 10, X_M1, Y0, DW, DH, DT, WHITE)
    draw_digit(mi % 10, X_M2, Y0, DW, DH, DT, WHITE)
    draw_digit(ss // 10, X_S1, Y0 + DH - SH, SW, SH, ST, CYAN)
    draw_digit(ss % 10, X_S2, Y0 + DH - SH, SW, SH, ST, CYAN)
    # bottom buttons: ALARM | POMODORO
    bw = PW // 2 - 12
    pframe(8, BTN_Y, bw, BTN_H, 2, YELLOW)
    text(22, BTN_Y + 5, "ALARM", YELLOW, 2)
    text(22, BTN_Y + BTN_H - 13, ("%02d:%02d" % (alarm[0], alarm[1])) if alarm[2] else "OFF", GREY, 1)
    pframe(PW // 2 + 4, BTN_Y, bw, BTN_H, 2, RED)
    text(PW // 2 + 18, BTN_Y + 5, "POMODORO", RED, 2)
    text(PW // 2 + 18, BTN_Y + BTN_H - 13, "25 / 5 FOCUS", GREY, 1)
    lcd.swap()


def _alarm_ring(lcd, inp, alarm):
    inp.reset()
    on = True
    while True:
        lcd.fill_screen(RED if on else BLACK)
        s = "ALARM %02d:%02d" % (alarm[0], alarm[1])
        text((PW - text_width(s, 4)) // 2, 50, s, WHITE if on else RED, 4)
        msg = "TAP TO DISMISS"
        text((PW - text_width(msg, 2)) // 2, 120, msg, WHITE if on else GREY, 2)
        lcd.swap()
        _chime(times=2, freq=1400)
        on = not on
        for _ in range(8):
            tx, ty = inp.point
            if tx or ty:
                inp.reset()
                return
            sleep_ms(60)


def _alarm_screen(lcd, inp, alarm):
    last_tap = ticks_ms()
    inp.reset()

    def draw():
        lcd.fill_screen(BLACK)
        text(8, 6, "X", GREY, 2)
        text(40, 8, "ALARM", CYAN, 2)
        x0 = 180
        text(x0 + 18, 30, "+", WHITE, 3)
        text(x0 + 118, 30, "+", WHITE, 3)
        draw_digit(alarm[0] // 10, x0, 60, 40, 64, 7, WHITE)
        draw_digit(alarm[0] % 10, x0 + 48, 60, 40, 64, 7, WHITE)
        prect(x0 + 96, 80, 8, 8, WHITE)
        prect(x0 + 96, 100, 8, 8, WHITE)
        draw_digit(alarm[1] // 10, x0 + 112, 60, 40, 64, 7, WHITE)
        draw_digit(alarm[1] % 10, x0 + 160, 60, 40, 64, 7, WHITE)
        text(x0 + 18, 134, "-", WHITE, 3)
        text(x0 + 118, 134, "-", WHITE, 3)
        # toggle
        state = "ON" if alarm[2] else "OFF"
        c = GREEN if alarm[2] else GREY
        px = 470
        from gfx import pframe

        pframe(px, 64, 120, 50, 3, c)
        text(px + (120 - text_width(state, 3)) // 2, 78, state, c, 3)
        lcd.swap()

    draw()
    while True:
        tx, ty = inp.point
        if (tx or ty) and ticks_diff(ticks_ms(), last_tap) > 280:
            last_tap = ticks_ms()
            inp.reset()
            px, py = touch_phys(tx, ty)
            if px < 60 and py < 36:
                _save_alarm(alarm)
                return
            if 160 < px < 290:  # hours column
                alarm[0] = (alarm[0] + (1 if py < 90 else -1)) % 24
                draw()
            elif 290 <= px < 410:  # minutes column
                alarm[1] = (alarm[1] + (5 if py < 90 else -5)) % 60
                draw()
            elif 450 < px < 610 and 50 < py < 130:
                alarm[2] = not alarm[2]
                draw()
        sleep_ms(40)


def _pomodoro(lcd, inp):
    WORK = 25 * 60
    BREAK = 5 * 60
    remaining = WORK
    working = True
    running = False
    cycles = 0
    last_tick = ticks_ms()
    last_tap = ticks_ms()
    inp.reset()

    def draw():
        lcd.fill_screen(BLACK)
        text(8, 6, "X", GREY, 2)
        text(40, 8, "POMODORO", CYAN, 2)
        phase = "WORK" if working else "BREAK"
        pc = RED if working else GREEN
        text(PW - 10 - text_width(phase, 2), 8, phase, pc, 2)
        mm = remaining // 60
        ss = remaining % 60
        x0 = (PW - 4 * 52 - 30) // 2
        draw_digit(mm // 10, x0, 44, 48, 84, 9, WHITE)
        draw_digit(mm % 10, x0 + 56, 44, 48, 84, 9, WHITE)
        prect(x0 + 112, 70, 9, 9, WHITE)
        prect(x0 + 112, 96, 9, 9, WHITE)
        draw_digit(ss // 10, x0 + 130, 44, 48, 84, 9, WHITE)
        draw_digit(ss % 10, x0 + 186, 44, 48, 84, 9, WHITE)
        s = "CYCLES %d" % cycles
        text(PW - 10 - text_width(s, 1), 44, s, GREY, 1)
        hint = "PAUSE" if running else "TAP CENTER TO START"
        text((PW - text_width(hint, 1)) // 2, 142, hint, GREY, 1)
        text(8, PH - 12, "RESET", GREY, 1)
        lcd.swap()

    draw()
    while True:
        now = ticks_ms()
        if running and ticks_diff(now, last_tick) >= 1000:
            last_tick = now
            remaining -= 1
            if remaining <= 0:
                if working:
                    cycles += 1
                working = not working
                remaining = WORK if working else BREAK
                _chime(times=3, freq=1200 if working else 800)
            draw()
        tx, ty = inp.point
        if (tx or ty) and ticks_diff(now, last_tap) > 300:
            last_tap = now
            inp.reset()
            px, py = touch_phys(tx, ty)
            if px < 60 and py < 36:
                return
            if px < 90 and py > PH - 30:
                working = True
                running = False
                remaining = WORK
                draw()
            else:
                running = not running
                last_tick = now
                draw()
        sleep_ms(40)


def run(lcd, inp, bat):
    import config
    import power

    gfx.init(lcd, gfx.FLIP)
    wl.set_backlight_level(config.get("bright"))  # respect the global brightness

    rtc = None
    try:
        from pcf85063a import PCF85063A

        rtc = PCF85063A()
    except Exception as e:
        print("PCF85063A RTC not available:", e)

    def get_time():
        if rtc:
            y, mo, d, _, hh, mi, ss = rtc.datetime()
            return hh, mi, ss, d, mo
        from time import localtime

        t = localtime()
        return t[3], t[4], t[5], t[2], t[1]

    alarm = _load_alarm()  # for display + the alarm setup screen (the global
    last_state = None      # alarm.py Timer does the actual ringing)
    last_tap = ticks_ms()

    while True:
        now = ticks_ms()
        hh, mi, ss, day, month = get_time()

        tx, ty = inp.point
        if (tx or ty) and ticks_diff(now, last_tap) > 250:
            last_tap = now
            inp.reset()
            px, py = touch_phys(tx, ty)
            if py < 40 and px < 70:          # back
                return
            elif py >= BTN_Y and px < PW // 2:   # ALARM button
                _alarm_screen(lcd, inp, alarm)
                last_state = None
            elif py >= BTN_Y and px >= PW // 2:  # POMODORO button
                _pomodoro(lcd, inp)
                last_state = None

        pct = power.status()[0]
        state = (hh, mi, ss, day, month, pct // 5, alarm[2], alarm[0], alarm[1])
        if state != last_state:
            last_state = state
            render(lcd, hh, mi, ss, day, month, pct, alarm)

        sleep_ms(40)
