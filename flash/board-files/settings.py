# settings.py — settings menu (box-paged list, IRQ taps).
import os
import sys
from time import sleep_ms
import waveshare_lcd as wl
import gfx
from gfx import prect, pframe, text, text_c, text_width, PW, PH
import ui
import config
import power

VERSION = "Sora Desk Tool v1.3"
ROT_NAMES = ("AUTO", "NORMAL", "FLIPPED")


def _storage_str(path):
    try:
        s = os.statvfs(path)
        return "%d/%d KB" % (s[0] * s[3] // 1024, s[0] * s[2] // 1024)
    except OSError:
        return "n/a"


def _about(lcd, inp):
    pct, v, chg, low = power.status()
    lines = [
        ("VERSION", VERSION, ui.CYAN),
        ("BOARD", "RP2350-Touch-LCD-3.49", ui.WHITE),
        ("MCU", "RP2350B @ 150MHz", ui.WHITE),
        ("PYTHON", sys.version.split(";")[0][:22], ui.WHITE),
        ("FLASH", _storage_str("/"), ui.GREEN),
        ("BATTERY", "%d%%  %.2fV  %s" % (pct, v, "CHARGING" if chg else "battery"), ui.SKY),
    ]
    prect(0, 0, PW, PH, ui.BLACK)
    y = ui.HDR_H + 12
    for k, vv, c in lines:
        text(20, y, k, ui.GREY, 1)
        text(200, y - 2, vv, c, 2)
        y += 22
    ui.header("ABOUT", ui.VIOLET)
    lcd.swap()
    inp.reset()
    while ui.get_tap(inp) is None:
        sleep_ms(30)


def _sd_info(lcd):
    try:
        import player

        player.mount_sd()
        ui.toast(lcd, "SD: " + _storage_str("/sd"), ui.GREEN, 1400)
    except Exception:
        ui.toast(lcd, "NO SD CARD", ui.RED, 1400)


def run(lcd, inp, bat=None):
    import orient

    gfx.init(lcd, orient.current())
    config.load()

    while True:
        rot = config.get("rot")
        items = [
            ("BRIGHTNESS", "screen backlight", ui.YELLOW, "%d%%" % config.get("bright")),
            ("ROTATION", "auto gyro / lock", ui.SKY, ROT_NAMES[rot]),
            ("MIC GAIN", "recorder input level", ui.ORANGE, str(config.get("mic"))),
            ("MUSIC VOL", "default volume", ui.GREEN, "%d%%" % config.get("vol")),
            ("CALIBRATE TILT", "fix auto-rotate", ui.CYAN, ""),
            ("CHARGE FIX", "if charge icon wrong", ui.RED, "INV" if config.get("chginv") else "OK"),
            ("SD CARD", "free space", ui.WHITE, ""),
            ("ABOUT", "version + system", ui.VIOLET, ""),
        ]
        sel = ui.box_pick(lcd, inp, "SETTINGS", items, ui.CYAN, orient_fn=orient.current)
        if sel == -1:
            return
        if sel == 0:
            v = ui.slider_row(lcd, inp, "BRIGHTNESS", config.get("bright"), 10, 100, 5, ui.YELLOW)
            config.set("bright", v)
            wl.set_backlight_level(v)
        elif sel == 1:
            config.set("rot", (rot + 1) % 3)
            gfx.set_flip(orient.current())
        elif sel == 2:
            v = ui.slider_row(lcd, inp, "MIC GAIN", config.get("mic"), 0, 10, 1, ui.ORANGE)
            config.set("mic", v)
        elif sel == 3:
            v = ui.slider_row(lcd, inp, "MUSIC VOLUME", config.get("vol"), 0, 100, 5, ui.GREEN)
            config.set("vol", v)
        elif sel == 4:
            _calibrate(lcd, inp)
        elif sel == 5:
            config.set("chginv", 0 if config.get("chginv") else 1)
            ui.toast(lcd, "CHARGE POLARITY FLIPPED", ui.RED, 1200)
        elif sel == 6:
            _sd_info(lcd)
        elif sel == 7:
            _about(lcd, inp)


def _calibrate(lcd, inp):
    import orient

    axis = config.get("rotaxis")
    inv = config.get("rotinv")
    inp.reset()
    while True:
        prect(0, 0, PW, PH, ui.BLACK)
        text_c(PW // 2, 44, "HOLD BOARD NORMALLY", ui.WHITE, 2)
        text_c(PW // 2, 72, "TILT IT - SCREEN SHOULD STAY", ui.GREY, 1)
        text_c(PW // 2, 84, "UPRIGHT. IF NOT, TAP TO CHANGE.", ui.GREY, 1)
        text_c(PW // 2, 110, "AXIS %d   INVERT %d" % (axis, inv), ui.CYAN, 2)
        ui.header("CALIBRATE TILT", ui.CYAN)
        lcd.swap()
        t = ui.get_tap(inp)
        if t:
            px, py = t
            if ui.in_back(px, py):
                config.set("rotaxis", axis)
                config.set("rotinv", inv)
                return
            combo = (axis * 2 + inv + 1) % 4
            axis = combo // 2
            inv = combo % 2
            config.set("rotaxis", axis)
            config.set("rotinv", inv)
            gfx.set_flip(orient.current())
        sleep_ms(30)
