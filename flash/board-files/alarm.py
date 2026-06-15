# alarm.py — global alarm that rings from ANY screen/app.
#
# A machine.Timer checks the RTC every 10 s. When it matches the saved alarm it
# uses micropython.schedule() to run the (blocking) ring in the foreground, so
# it interrupts whatever app is running — not just the launcher or clock.
import micropython

RED = 0xF800
BLACK = 0x0000
WHITE = 0xFFFF
GREY = 0x7BEF

_lcd = None
_inp = None
_rtc = None
_ah, _am, _on = 7, 0, False
_fired_min = -1
_ringing = False
_timer = None
_ring_ref = None


def reload():
    """Re-read /alarm.cfg (call after the clock app changes the alarm)."""
    global _ah, _am, _on
    try:
        with open("/alarm.cfg") as f:
            h, m, en = f.read().strip().split(",")
            _ah, _am, _on = int(h), int(m), en == "1"
    except (OSError, ValueError):
        _ah, _am, _on = 7, 0, False


def setup(lcd, inp):
    """Start the global alarm watcher (call once from main, after boot)."""
    global _lcd, _inp, _rtc, _timer, _ring_ref
    _lcd = lcd
    _inp = inp
    try:
        from pcf85063a import PCF85063A

        _rtc = PCF85063A()
    except Exception:
        _rtc = None
    reload()
    _ring_ref = _ring
    if _timer is None:
        from machine import Timer

        _timer = Timer(period=10000, mode=Timer.PERIODIC, callback=_check)


def _check(_t):
    # Runs from the Timer. Only reads the RTC (cached I2C object) — no file I/O.
    global _fired_min
    try:
        if _ringing or _rtc is None or not _on:
            return
        _, _, _, _, hh, mi, _ = _rtc.datetime()
        if hh == _ah and mi == _am and _fired_min != mi:
            _fired_min = mi
            micropython.schedule(_ring_ref, 0)
        elif mi != _am:
            _fired_min = -1
    except Exception:
        pass


def _ring(_a):
    # Runs in the foreground (scheduled). Blocks the current app until dismissed
    # or 60 s pass. Self-contained visual flash; chime is best-effort (skipped if
    # the audio codec is busy, e.g. mid-song).
    global _ringing
    if _ringing or _lcd is None:
        return
    _ringing = True
    try:
        import gfx
        from time import sleep_ms, ticks_ms, ticks_diff

        try:
            from clockapp import _chime
        except Exception:
            _chime = None
        _inp.reset()
        on = True
        t0 = ticks_ms()
        while True:
            _lcd.fill_screen(RED if on else BLACK)
            gfx.text_c(gfx.PW // 2, 48, "ALARM  %02d:%02d" % (_ah, _am), WHITE if on else RED, 4)
            gfx.text_c(gfx.PW // 2, 118, "TAP TO DISMISS", WHITE if on else GREY, 2)
            _lcd.swap()
            if _chime:
                try:
                    _chime(times=2, freq=1400)
                except Exception:
                    pass
            on = not on
            for _ in range(8):
                tx, ty = _inp.point
                if tx or ty:
                    _inp.reset()
                    return
                sleep_ms(60)
            if ticks_diff(ticks_ms(), t0) > 60000:
                return
    finally:
        _ringing = False
