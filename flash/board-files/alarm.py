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
    # Runs in the foreground (scheduled). Blocks the current app until the STOP
    # button is tapped (or 2 min). Sets up its own beep tone; if the audio is
    # busy (mid-song) the I2S init fails and it stays visual-only, leaving the
    # music untouched. Touch is polled all through the beeps so STOP is instant.
    global _ringing
    if _ringing or _lcd is None:
        return
    _ringing = True
    i2s = None
    codec = None
    try:
        import gfx
        from time import sleep_ms, ticks_ms, ticks_diff
        import config

        if config.get("h12"):
            _h = _ah % 12
            tstr = "%d:%02d %s" % (12 if _h == 0 else _h, _am, "PM" if _ah >= 12 else "AM")
        else:
            tstr = "%02d:%02d" % (_ah, _am)

        tone = silence = None
        try:
            import struct
            import math
            from machine import I2S, Pin

            i2s = I2S(0, sck=Pin(4), ws=Pin(5), sd=Pin(1), mode=I2S.TX,
                      bits=16, format=I2S.MONO, rate=22050, ibuf=8192)
            from es8311 import ES8311

            codec = ES8311()
            codec.start(22050)
            codec.set_volume(95)
            codec.mute(False)
            codec.amp_on()
            ncyc = 25  # ~880 Hz
            b = bytearray()
            for i in range(ncyc):
                b += struct.pack("<h", int(14000 * math.sin(2 * math.pi * i / ncyc)))
            tone = bytes(b) * (4000 // (ncyc * 2))
            silence = bytes(len(tone))
        except Exception:
            i2s = None

        _inp.reset()
        t0 = ticks_ms()
        frame = 0
        while True:
            on = (frame & 1) == 0
            _lcd.fill_screen(RED if on else 0x5800)
            gfx.text_c(gfx.PW // 2, 14, "ALARM", WHITE, 4)
            gfx.text_c(gfx.PW // 2, 58, tstr, WHITE, 5)
            gfx.prect(gfx.PW // 2 - 130, 126, 260, 40, WHITE)
            gfx.text_c(gfx.PW // 2, 136, "TAP TO STOP", RED, 3)
            _lcd.swap()
            frame += 1
            for k in range(8):  # one beep-beep cycle while polling touch
                if i2s:
                    try:
                        i2s.write(tone if (k % 4) < 2 else silence)
                    except Exception:
                        pass
                else:
                    sleep_ms(45)
                tx, ty = _inp.point
                if tx or ty:
                    _inp.reset()
                    return
            if ticks_diff(ticks_ms(), t0) > 120000:
                return
    finally:
        try:
            if i2s:
                i2s.deinit()
        except Exception:
            pass
        try:
            if codec:
                codec.mute(True)
                codec.amp_off()
        except Exception:
            pass
        _ringing = False
