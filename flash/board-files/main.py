# main.py — Sora Desk Tool shell: robot splash, optional wallpaper on start,
# a 3-tile launcher (MUSIC / GAMES / TOOLS), idle standby clock, charge
# animation, global alarm and the power button.
import sys
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
from lcd import LCD
from touch import Touch
from battery import Battery
import gfx
import ui
import config
import orient
import power
import splash
import wallpaper

lcd = LCD()
inp = Touch()
bat = Battery()
config.load()
wl.set_backlight_level(config.get("bright"))
gfx.init(lcd, orient.current())

# Three big top-level tiles. Games and tools live in their own sub-menus so the
# main screen never needs paging (the small prev/next arrows caused mis-taps).
APPS = (
    ("MUSIC", "songs and player", ui.SKY, "musicapp"),
    ("GAMES", "play and have fun", ui.VIOLET, "games"),
    ("TOOLS", "clock record settings", ui.GREEN, "tools"),
)
IDLE_MS = 30000
PWR_HOLD_MS = 1500

TILE_GAP = 10
TILE_W = (ui.PW - TILE_GAP * 4) // 3
TILE_Y = ui.STATUS_H + 8
TILE_H = ui.PH - ui.STATUS_H - 16

_rtc = None


def _get_rtc():
    global _rtc
    if _rtc is None:
        try:
            from pcf85063a import PCF85063A

            _rtc = PCF85063A()
        except Exception:
            _rtc = False
    return _rtc or None


def time_str():
    r = _get_rtc()
    if r:
        try:
            y, mo, d, _, hh, mi, ss = r.datetime()
            return "%02d:%02d" % (hh, mi)
        except Exception:
            pass
    from time import localtime

    t = localtime()
    return "%02d:%02d" % (t[3], t[4])


def _hhmm():
    r = _get_rtc()
    if r:
        try:
            _, _, _, _, hh, mi, _ = r.datetime()
            return hh, mi
        except Exception:
            pass
    from time import localtime

    t = localtime()
    return t[3], t[4]


def _load_alarm():
    try:
        with open("/alarm.cfg") as f:
            h, m, en = f.read().strip().split(",")
            return [int(h), int(m), en == "1"]
    except (OSError, ValueError):
        return [7, 0, False]


def _tile_x(i):
    return TILE_GAP + i * (TILE_W + TILE_GAP)


def _tile_hit(px, py):
    if py < TILE_Y or py > TILE_Y + TILE_H:
        return None
    for i in range(len(APPS)):
        x = _tile_x(i)
        if x <= px < x + TILE_W:
            return i
    return None


def redraw():
    lcd.fill_screen(ui.BLACK)
    for i, a in enumerate(APPS):
        x = _tile_x(i)
        gfx.pframe(x, TILE_Y, TILE_W, TILE_H, 3, a[2])
        gfx.prect(x + 4, TILE_Y + 4, TILE_W - 8, 34, a[2])
        gfx.text_c(x + TILE_W // 2, TILE_Y + 13, a[0], ui.BLACK, 3)
        gfx.text_c(x + TILE_W // 2, TILE_Y + TILE_H // 2 + 14, a[1][:18], ui.WHITE, 1)
    pct, v, chg, low = power.status()
    ui.status_bar(lcd, pct, chg, time_str())
    lcd.swap()


def launch(mod):
    wl.set_backlight_level(config.get("bright"))  # every app starts at the set brightness
    wallpaper.free()
    try:
        gfx.set_flip(orient.current())
        __import__(mod).run(lcd, inp, bat)
    except Exception as e:
        sys.print_exception(e)
        gfx.init(lcd, orient.current())
        lcd.fill_screen(ui.BLACK)
        gfx.text(10, 40, "ERROR IN " + mod.upper(), ui.RED, 2)
        gfx.text(10, 70, str(e)[:54], ui.WHITE, 1)
        gfx.text(10, 96, "TAP TO RETURN", ui.GREY, 1)
        lcd.swap()
        inp.reset()
        while ui.get_tap(inp) is None:
            sleep_ms(40)
    wl.set_backlight_level(config.get("bright"))
    gfx.set_flip(orient.current())


def _check_alarm(alarm, fired_min):
    """Fire the alarm if the current time matches it. Returns updated fired_min."""
    if not alarm[2]:
        return -1
    hh, mi = _hhmm()
    if hh == alarm[0] and mi == alarm[1] and fired_min != mi:
        fired_min = mi
        try:
            import clockapp

            clockapp._alarm_ring(lcd, inp, alarm)
        except Exception as e:
            sys.print_exception(e)
        redraw()
    elif mi != alarm[1]:
        fired_min = -1
    return fired_min


def standby(alarm, fired_min):
    wl.set_backlight_level(12)
    inp.reset()
    last = None
    while True:
        gfx.set_flip(orient.current())
        ts = time_str()
        pct, v, chg, low = power.status()
        key = (ts, pct, gfx.FLIP, chg)
        if key != last:
            last = key
            lcd.fill_screen(ui.BLACK)
            gfx.text_c(ui.PW // 2, 52, ts, ui.WHITE, 8)
            gfx.text_c(ui.PW // 2, 130, "%d%%%s" % (pct, "  CHARGING" if chg else ""),
                       ui.CYAN if chg else ui.GREY, 2)
            lcd.swap()
        # the alarm must still ring while the device sits idle in standby
        if alarm[2]:
            hh, mi = _hhmm()
            if hh == alarm[0] and mi == alarm[1] and fired_min != mi:
                fired_min = mi
                wl.set_backlight_level(config.get("bright"))
                try:
                    import clockapp

                    clockapp._alarm_ring(lcd, inp, alarm)
                except Exception:
                    pass
                return fired_min
            elif mi != alarm[1]:
                fired_min = -1
        if ui.get_tap(inp) is not None or orient.motion():
            break
        sleep_ms(120)
    wl.set_backlight_level(config.get("bright"))
    return fired_min


def confirm_power_off():
    lcd.fill_screen(ui.BLACK)
    gfx.text_c(ui.PW // 2, 70, "POWERING OFF", ui.WHITE, 3)
    lcd.swap()
    sleep_ms(700)
    lcd.fill_screen(ui.BLACK)
    lcd.swap()
    wl.set_backlight_level(0)
    power.power_off()
    # if still alive (USB powered), wait for button release then resume
    while power.button_pressed():
        sleep_ms(50)
    wl.set_backlight_level(config.get("bright"))


def home():
    redraw()
    inp.reset()
    now = ticks_ms()
    last_status = now
    last_active = now
    last_motion = now
    last_warn = -999999
    last_charge = power.status()[2]
    pwr_since = None
    alarm = _load_alarm()
    fired_min = -1
    while True:
        now = ticks_ms()

        f = orient.current()
        if f != gfx.FLIP:
            gfx.set_flip(f)
            redraw()

        if power.button_pressed():
            if pwr_since is None:
                pwr_since = now
            elif ticks_diff(now, pwr_since) > PWR_HOLD_MS:
                confirm_power_off()
                pwr_since = None
                redraw()
                last_active = now
        else:
            pwr_since = None

        if ticks_diff(now, last_motion) > 250:
            last_motion = now
            if orient.motion():
                last_active = now

        # refresh the bar ~5x/s while charging (smooth charge animation), else 1/s
        if ticks_diff(now, last_status) > (200 if last_charge else 1000):
            last_status = now
            pct, v, chg, low = power.status()
            ui.status_bar(lcd, pct, chg, time_str())
            lcd.swap()
            if chg and not last_charge:
                splash.usb_connect(lcd, "left" if config.get("usbedge") == 0 else "right")
                redraw()
                last_active = now
            last_charge = chg
            if low and ticks_diff(now, last_warn) > 60000:
                last_warn = now
                ui.low_battery_warn(lcd, pct)
                redraw()
            fired_min = _check_alarm(alarm, fired_min)

        t = ui.get_tap(inp)
        if t:
            last_active = now
            i = _tile_hit(*t)
            if i is not None:
                launch(APPS[i][3])
                alarm = _load_alarm()  # pick up an alarm set in the clock
                ui.flush(inp)
                redraw()
                last_active = ticks_ms()

        if ticks_diff(now, last_active) > IDLE_MS:
            fired_min = standby(alarm, fired_min)
            redraw()
            last_active = ticks_ms()

        sleep_ms(20)


def main():
    splash.show(lcd)
    if wallpaper.draw(lcd):   # show the wallpaper briefly on start, if present
        lcd.swap()
        sleep_ms(1500)
        wallpaper.free()
    home()


main()
