# main.py — Sora Desk Tool shell: robot splash, optional wallpaper on start, a
# 3-big-tile launcher that PAGES through the apps (big PREV/NEXT, no tiny
# arrows), idle standby clock, charge animation, global alarm, power button.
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

# Games are grouped into one tile (its own sub-menu); everything else is a
# direct tile and you page through 3 at a time.
APPS = (
    ("MUSIC", "songs and player", ui.SKY, "musicapp"),
    ("GAMES", "play and have fun", ui.VIOLET, "games"),
    ("RECORDER", "voice memos", ui.RED, "recorder"),
    ("CLOCK", "alarm and pomodoro", ui.GREEN, "clockapp"),
    ("PC MON", "live CPU RAM GPU", ui.CYAN, "pcmon"),
    ("MACRO", "USB shortcuts", ui.ORANGE, "macropad"),
    ("LEVEL", "spirit level", ui.YELLOW, "level"),
    ("SETTINGS", "all options", ui.GREY, "settings"),
)
PER_PAGE = 3
NPAGES = (len(APPS) + PER_PAGE - 1) // PER_PAGE
IDLE_MS = 30000
PWR_HOLD_MS = 1500

TILE_GAP = 10
TILE_W = (ui.PW - TILE_GAP * 4) // 3
TILE_Y = ui.STATUS_H + 6
TILE_H = ui.PH - ui.STATUS_H - 46
NAV_Y = ui.PH - 38

_rtc = None
_page = 0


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
    if TILE_Y <= py <= TILE_Y + TILE_H:
        for i in range(PER_PAGE):
            x = _tile_x(i)
            if x <= px < x + TILE_W:
                return i
    return None


def redraw(page=None):
    global _page
    if page is not None:
        _page = page
    page = _page
    lcd.fill_screen(ui.BLACK)
    start = page * PER_PAGE
    for i in range(PER_PAGE):
        idx = start + i
        if idx >= len(APPS):
            break
        a = APPS[idx]
        x = _tile_x(i)
        gfx.pframe(x, TILE_Y, TILE_W, TILE_H, 3, a[2])
        gfx.prect(x + 4, TILE_Y + 4, TILE_W - 8, 30, a[2])
        gfx.text_c(x + TILE_W // 2, TILE_Y + 11, a[0], ui.BLACK, 3)
        gfx.text_c(x + TILE_W // 2, TILE_Y + TILE_H // 2 + 12, a[1][:18], ui.WHITE, 1)
    if NPAGES > 1:
        if page > 0:
            gfx.prect(8, NAV_Y, 150, 34, ui.DK)
            gfx.text(28, NAV_Y + 9, "< PREV", ui.WHITE, 2)
        for p in range(NPAGES):
            gfx.prect(ui.PW // 2 - NPAGES * 9 + p * 18, NAV_Y + 14, 12, 7,
                      ui.CYAN if p == page else ui.GREY)
        if page < NPAGES - 1:
            gfx.prect(ui.PW - 158, NAV_Y, 150, 34, ui.DK)
            gfx.text(ui.PW - 130, NAV_Y + 9, "NEXT >", ui.WHITE, 2)
    pct, v, chg, low = power.status()
    ui.status_bar(lcd, pct, chg, time_str())
    lcd.swap()


def launch(mod):
    wl.set_backlight_level(config.get("bright"))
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
    while power.button_pressed():
        sleep_ms(50)
    wl.set_backlight_level(config.get("bright"))


def home():
    global _page
    redraw(0)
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
            px, py = t
            if NPAGES > 1 and py >= NAV_Y:
                if px < ui.PW // 3 and _page > 0:
                    redraw(_page - 1)
                elif px > ui.PW * 2 // 3 and _page < NPAGES - 1:
                    redraw(_page + 1)
            else:
                i = _tile_hit(px, py)
                if i is not None:
                    idx = _page * PER_PAGE + i
                    if idx < len(APPS):
                        launch(APPS[idx][3])
                        alarm = _load_alarm()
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
    if wallpaper.draw(lcd):
        lcd.swap()
        sleep_ms(1500)
        wallpaper.free()
    home()


main()
