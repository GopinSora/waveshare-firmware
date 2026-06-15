# power.py — battery %, charge state, and the soft power button/latch.
#
# Pins (verified from the schematic):
#   GPIO40  BAT_ADC   battery sense, divider R3 200K / R15 100K = /3
#   GPIO47  BAT_STAT  charge status from ETA6098 (open-drain, low = charging)
#   GPIO38  SYS_OUT   power button (low = pressed)
#   GPIO39  SYS_EN    power latch (high = stay on) -- held by boot.py
#
# NOTE: the C battery driver multiplies the ADC by 2, but the real divider is
# /3, which is why it read ~0%. We read the RAW ADC and scale by 3 ourselves.
from machine import Pin
from time import ticks_ms, ticks_diff
import config

_b = None
_stat = Pin(47, Pin.IN, Pin.PULL_UP)
_btn = Pin(38, Pin.IN, Pin.PULL_UP)
_sys_en = Pin(39, Pin.OUT, value=1)
_ema = None

# --- global power-button watchdog ---
# A machine.Timer polls the button no matter what app loop is running, so a
# long-press always powers the board off (the old code only checked the button
# in main's launcher loop, so holding it while e.g. Settings was open did
# nothing). The callback only touches pins (allocation-free, ISR-safe).
PWR_HOLD_MS = 1700      # a touch longer than main's 1500 so the launcher keeps
                        # its "POWERING OFF" animation; this is the catch-all.
_hold_start = None
_timer = None


def _batt():
    global _b
    if _b is None:
        from battery import Battery

        _b = Battery()
    return _b


def voltage():
    raw = _batt().read()  # 0..4095 raw ADC (firmware sets up GPIO40/ADC0)
    if raw < 0:
        raw = 0
    return raw / 4096.0 * 3.3 * 3.0  # /3 divider -> x3


def _pct_from_v(v):
    # piecewise LiPo curve (approx), 3.30V=0% .. 4.20V=100%
    pts = ((3.30, 0), (3.60, 15), (3.70, 30), (3.80, 55), (3.95, 80), (4.20, 100))
    if v <= pts[0][0]:
        return 0
    if v >= pts[-1][0]:
        return 100
    for i in range(1, len(pts)):
        v1, p1 = pts[i]
        v0, p0 = pts[i - 1]
        if v <= v1:
            return int(p0 + (p1 - p0) * (v - v0) / (v1 - v0))
    return 100


def status():
    """Return (pct, voltage, charging, low)."""
    global _ema
    v = voltage()
    if _ema is None:
        _ema = v
    _ema = _ema * 0.8 + v * 0.2
    vv = _ema
    # Charging is the charger's STAT line ONLY (GPIO47, open-drain, low=charging).
    # Do NOT infer it from voltage: a full battery on battery power also sits at
    # ~4.2 V, which made it falsely show "charging" with no USB connected.
    chg = _stat.value() == 0
    if config.get("chginv"):
        chg = not chg
    charging = chg
    pct = _pct_from_v(vv)
    low = pct < 15 and not charging
    return pct, vv, charging, low


def button_pressed():
    return _btn.value() == 0


def power_off():
    """Drop the latch — board powers down (battery only; USB keeps it alive)."""
    _sys_en.value(0)


def _watch(_t):
    # Runs from the Timer every ~150 ms. Kept minimal and fully guarded so it can
    # NEVER destabilise whatever app is running: it only writes a pin on a
    # genuine long-press (no continuous latch toggling).
    global _hold_start
    try:
        if _btn.value() == 0:                  # button held (active low)
            if _hold_start is None:
                _hold_start = ticks_ms()
            elif _hold_start != -1 and ticks_diff(ticks_ms(), _hold_start) >= PWR_HOLD_MS:
                _hold_start = -1               # latch the attempt (don't repeat)
                _sys_en.value(0)               # power off (no-op while on USB)
        else:
            if _hold_start == -1:
                # held long enough but we're still alive -> USB powered. Re-arm
                # the latch ONCE so a later unplug doesn't kill the board.
                _sys_en.value(1)
            _hold_start = None
    except Exception:
        pass


def start_watchdog():
    """Start the global long-press power-off watchdog (call once from boot)."""
    global _timer
    if _timer is None:
        from machine import Timer

        _timer = Timer(period=150, mode=Timer.PERIODIC, callback=_watch)
