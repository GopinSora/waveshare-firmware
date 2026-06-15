# config.py — tiny persistent key/value store (/config.txt).
_DEFAULTS = {
    "bright": 60,     # backlight 10..100
    "rot": 0,         # 0 auto, 1 lock-normal, 2 lock-flipped
    "rotaxis": 0,     # which accel axis drives auto-rotate (0 or 1)
    "rotinv": 0,      # invert auto-rotate direction
    "mic": 4,         # mic gain 0..10 (lowered: mic was too sensitive)
    "vol": 75,        # music volume 0..100
    "chginv": 0,      # invert charge-status polarity if it reads backwards
    "usbedge": 0,     # which screen edge the USB animation pulses from
    "h12": 1,         # 0 = 24-hour clock, 1 = 12-hour (AM/PM) -- default 12h
}
_d = dict(_DEFAULTS)
_loaded = False


def load():
    global _loaded
    if _loaded:
        return
    try:
        with open("/config.txt") as f:
            for line in f:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    try:
                        _d[k] = int(v)
                    except ValueError:
                        _d[k] = v
    except OSError:
        pass
    _loaded = True


def get(k):
    load()
    return _d.get(k, _DEFAULTS.get(k))


def set(k, v):
    load()
    _d[k] = v
    try:
        with open("/config.txt", "w") as f:
            for key, val in _d.items():
                f.write("%s=%s\n" % (key, val))
    except OSError:
        pass
