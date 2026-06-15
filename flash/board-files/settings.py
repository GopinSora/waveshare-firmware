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


def _human(size):
    if size >= 1048576:
        return "%.1fM" % (size / 1048576)
    if size >= 1024:
        return "%dK" % (size // 1024)
    return "%dB" % size


def _list_dir(path):
    """Directory entries as (name, is_dir, size) — folders first, then files."""
    try:
        names = os.listdir(path)
    except OSError:
        return []
    dirs = []
    files = []
    for n in names:
        try:
            st = os.stat(path + "/" + n)
            if st[0] & 0x4000:
                dirs.append((n, True, 0))
            else:
                files.append((n, False, st[6]))
        except OSError:
            files.append((n, False, 0))
    return sorted(dirs) + sorted(files)


def _file_info(lcd, inp, full, size):
    name = full.rsplit("/", 1)[-1]
    ext = name.rsplit(".", 1)[-1].upper() if "." in name else "FILE"
    prect(0, 0, PW, PH, ui.BLACK)
    text_c(PW // 2, 46, name[:40], ui.WHITE, 2)
    text_c(PW // 2, 82, "%s    %s" % (ext, _human(size)), ui.SKY, 2)
    text_c(PW // 2, 130, "TAP TO RETURN", ui.GREY, 1)
    ui.header("FILE", ui.SKY)
    lcd.swap()
    inp.reset()
    while ui.get_tap(inp) is None:
        sleep_ms(30)


def _sd_browser(lcd, inp):
    """PC-style file browser for the SD card: tap a folder to open it, a file to
    see its details, the back arrow to go up (or out at the root)."""
    try:
        import player

        player.mount_sd()
    except Exception:
        ui.toast(lcd, "NO SD CARD", ui.RED, 1500)
        return
    path = "/sd"
    while True:
        rows = _list_dir(path)
        items = []
        for name, is_dir, size in rows:
            if is_dir:
                items.append((name + "/", "", ui.YELLOW, "DIR"))
            else:
                items.append((name, "", ui.WHITE, _human(size)))
        if not items:
            items = [("(empty folder)", "", ui.GREY, "")]
            rows = []
        title = ("SD:" + (path[3:] or "/"))[:30]
        sel = ui.pick(lcd, inp, title, items, ui.SKY)
        if sel == -1:
            if path == "/sd":
                return
            path = path.rsplit("/", 1)[0] or "/sd"
        elif sel < len(rows):
            name, is_dir, size = rows[sel]
            if is_dir:
                path = path + "/" + name
            else:
                _file_info(lcd, inp, path + "/" + name, size)


def _rtc():
    from pcf85063a import PCF85063A

    return PCF85063A()


def _rtc_hhmm():
    try:
        _, _, _, _, hh, mi, _ = _rtc().datetime()
        return "%02d:%02d" % (hh, mi)
    except Exception:
        return "--:--"


def _set_time(lcd, inp):
    try:
        rtc = _rtc()
        y, mo, d, _wd, hh, mi, _ss = rtc.datetime()
    except Exception:
        ui.toast(lcd, "RTC NOT AVAILABLE", ui.RED, 1500)
        return
    # sane fallbacks if the clock lost power / never set
    if not 2020 <= y <= 2099:
        y = 2026
    if not 1 <= mo <= 12:
        mo = 1
    if not 1 <= d <= 31:
        d = 1
    if not 0 <= hh <= 23:
        hh = 0
    if not 0 <= mi <= 59:
        mi = 0
    fields = [y, mo, d, hh, mi]
    labels = ("YEAR", "MON", "DAY", "HOUR", "MIN")
    lo = (2020, 1, 1, 0, 0)
    hi = (2099, 12, 31, 23, 59)
    colw = PW // 5
    inp.reset()

    def draw():
        prect(0, ui.HDR_H + 2, PW, PH - ui.HDR_H - 2, ui.BLACK)
        for i in range(5):
            cx = i * colw + colw // 2
            text_c(cx, 40, labels[i], ui.GREY, 1)
            text_c(cx, 56, "+", ui.WHITE, 3)
            text_c(cx, 92, ("%04d" if i == 0 else "%02d") % fields[i], ui.CYAN, 3)
            text_c(cx, 128, "-", ui.WHITE, 3)
        ui.header("SET TIME", ui.GREEN, right="BACK = SAVE")
        lcd.swap()

    draw()
    while True:
        t = ui.get_tap(inp)
        if t:
            px, py = t
            if ui.in_back(px, py):
                try:
                    rtc.set_datetime(fields[0], fields[1], fields[2], 0, fields[3], fields[4], 0)
                    ui.toast(lcd, "TIME SAVED", ui.GREEN, 1100)
                except Exception:
                    ui.toast(lcd, "SAVE FAILED", ui.RED, 1300)
                return
            i = px // colw
            if 0 <= i < 5 and (py < 88 or py > 100):
                fields[i] += 1 if py < 88 else -1
                if fields[i] < lo[i]:
                    fields[i] = hi[i]
                elif fields[i] > hi[i]:
                    fields[i] = lo[i]
                draw()
        sleep_ms(20)


def run(lcd, inp, bat=None):
    import orient

    gfx.init(lcd, orient.current())
    config.load()

    while True:
        rot = config.get("rot")
        items = [
            ("BRIGHTNESS", "screen backlight", ui.YELLOW, "%d%%" % config.get("bright")),
            ("ROTATION", "auto gyro / lock", ui.SKY, ROT_NAMES[rot]),
            ("SET TIME", "clock and date", ui.GREEN, _rtc_hhmm()),
            ("TIME FORMAT", "12 or 24 hour", ui.SKY, "12H" if config.get("h12") else "24H"),
            ("MIC GAIN", "recorder input level", ui.ORANGE, str(config.get("mic"))),
            ("MUSIC VOL", "default volume", ui.GREEN, "%d%%" % config.get("vol")),
            ("CALIBRATE TILT", "fix auto-rotate", ui.CYAN, ""),
            ("CHARGE FIX", "if charge icon wrong", ui.RED, "INV" if config.get("chginv") else "OK"),
            ("SD CARD", "browse files", ui.WHITE, ""),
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
            _set_time(lcd, inp)
        elif sel == 3:
            config.set("h12", 0 if config.get("h12") else 1)
        elif sel == 4:
            v = ui.slider_row(lcd, inp, "MIC GAIN", config.get("mic"), 0, 10, 1, ui.ORANGE)
            config.set("mic", v)
        elif sel == 5:
            v = ui.slider_row(lcd, inp, "MUSIC VOLUME", config.get("vol"), 0, 100, 5, ui.GREEN)
            config.set("vol", v)
        elif sel == 6:
            _calibrate(lcd, inp)
        elif sel == 7:
            config.set("chginv", 0 if config.get("chginv") else 1)
            ui.toast(lcd, "CHARGE POLARITY FLIPPED", ui.RED, 1200)
        elif sel == 8:
            _sd_browser(lcd, inp)
        elif sel == 9:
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
