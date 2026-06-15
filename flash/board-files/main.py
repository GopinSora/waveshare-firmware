# main.py — Sora Desk Tool shell: robot splash, status bar, box launcher,
# tap-down notification shade, idle standby, charge animation, power button.
import gc
import os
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

APPS = (
    ("MUSIC", "MP3 WAV visualizer", ui.SKY, "musicapp"),
    ("PC MON", "live CPU RAM GPU", ui.GREEN, "pcmon"),
    ("MACRO", "USB shortcuts", ui.ORANGE, "macropad"),
    ("RECORD", "voice memos", ui.RED, "recorder"),
    ("GAME", "breakout", ui.VIOLET, "game"),
    ("MAZE", "tilt marble", ui.YELLOW, "tiltgame"),
    ("LEVEL", "spirit level", ui.CYAN, "level"),
    ("CLOCK", "alarm pomodoro", ui.SKY, "clockapp"),
    ("SETTINGS", "all options", ui.GREY, "settings"),
)
ITEMS = [(a[0], a[1], a[2]) for a in APPS]
NPAGES = (len(APPS) + ui.PER_PAGE - 1) // ui.PER_PAGE
IDLE_MS = 30000
PWR_HOLD_MS = 1500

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


def specs():
    gc.collect()
    free = gc.mem_free()
    try:
        s = os.statvfs("/")
        flash = "%dK free" % (s[0] * s[3] // 1024)
    except OSError:
        flash = "n/a"
    pct, v, chg, low = power.status()
    up = ticks_ms() // 1000
    temp = "n/a"
    try:
        from qmi import QMI

        temp = "%.1f C" % QMI().temperature
    except Exception:
        pass
    return [
        ("BATTERY", "%d%% %.2fV%s" % (pct, v, " CHG" if chg else ""),
         ui.GREEN if not low else ui.RED),
        ("RAM", "%dK free" % (free // 1024), ui.CYAN),
        ("FLASH", flash, ui.SKY),
        ("UPTIME", "%dm%02ds" % (up // 60, up % 60), ui.WHITE),
        ("MCU", "RP2350B 150M", ui.WHITE),
        ("TEMP", temp, ui.ORANGE),
    ]


def redraw(page):
    if not wallpaper.draw(lcd):
        lcd.fill_screen(ui.BLACK)
    ui.boxes(lcd, page, ITEMS, NPAGES, wallpaper.available())
    pct, v, chg, low = power.status()
    ui.status_bar(lcd, pct, chg, time_str())
    lcd.swap()


def launch(mod):
    wl.set_backlight_level(config.get("bright"))  # every app starts at the set brightness
    wallpaper.free()  # release the 110 KB background buffer for the app
    try:
        gfx.set_flip(orient.current())
        app = __import__(mod)
        app.run(lcd, inp, bat)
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


def standby():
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
        if ui.get_tap(inp) is not None or orient.motion():
            break
        sleep_ms(120)
    wl.set_backlight_level(config.get("bright"))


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
    page = 0
    redraw(page)
    inp.reset()
    now = ticks_ms()
    last_status = now
    last_active = now
    last_motion = now
    last_warn = -999999
    # baseline charge state (no animation on first boot)
    last_charge = power.status()[2]
    pwr_since = None
    alarm = _load_alarm()   # checked globally so the alarm fires from any screen
    fired_min = -1
    while True:
        now = ticks_ms()

        f = orient.current()
        if f != gfx.FLIP:
            gfx.set_flip(f)
            redraw(page)

        # power button: hold to shut down
        if power.button_pressed():
            if pwr_since is None:
                pwr_since = now
            elif ticks_diff(now, pwr_since) > PWR_HOLD_MS:
                confirm_power_off()
                pwr_since = None
                redraw(page)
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
            if chg and not last_charge:  # just plugged in
                splash.usb_connect(lcd, "left" if config.get("usbedge") == 0 else "right")
                redraw(page)
                last_active = now
            last_charge = chg
            if low and ticks_diff(now, last_warn) > 60000:
                last_warn = now
                ui.low_battery_warn(lcd, pct)
                redraw(page)
            # global alarm: fire from any screen, not just the clock app
            hh, mi = _hhmm()
            if alarm[2] and hh == alarm[0] and mi == alarm[1] and fired_min != mi:
                fired_min = mi
                try:
                    import clockapp

                    clockapp._alarm_ring(lcd, inp, alarm)
                except Exception as e:
                    sys.print_exception(e)
                redraw(page)
                last_active = now
            elif mi != alarm[1]:
                fired_min = -1

        t = ui.get_tap(inp)
        if t:
            last_active = now
            px, py = t
            hit = ui.box_hit(px, py)
            if hit == "prev" and page > 0:
                page -= 1
                redraw(page)
            elif hit == "next" and page < NPAGES - 1:
                page += 1
                redraw(page)
            elif isinstance(hit, tuple):
                idx = page * ui.PER_PAGE + hit[1]
                if idx < len(APPS):
                    launch(APPS[idx][3])
                    alarm = _load_alarm()  # pick up any change made in the clock app
                    ui.flush(inp)
                    redraw(page)
                    last_active = ticks_ms()

        if ticks_diff(now, last_active) > IDLE_MS:
            standby()
            redraw(page)
            last_active = ticks_ms()

        sleep_ms(20)


def main():
    splash.show(lcd)
    home()


main()
