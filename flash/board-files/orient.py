# orient.py — gyro/accel screen rotation, made STICKY so it never jitters.
# A flip only happens after a clear, sustained tilt; otherwise the last
# orientation is held. The IMU is sampled at most ~5x/sec to keep the UI
# responsive (rapid re-sampling was the cause of the laggy/ghost-touch feel).
import config
from time import ticks_ms, ticks_diff

_qmi = None
_flip = False
_cand = None
_cand_since = 0
_last_sample = 0
_pm = None

_FLIP_G = 0.45      # need a clear tilt (g) to consider flipping
_DWELL_MS = 700     # ...sustained this long before it actually flips
_SAMPLE_MS = 200    # don't read the IMU more often than this


def _imu():
    global _qmi
    if _qmi is None:
        try:
            from qmi import QMI

            _qmi = QMI()
        except Exception:
            _qmi = False
    return _qmi or None


def current():
    """Sticky flip state. Cheap to call in tight loops (self-throttled)."""
    global _flip, _cand, _cand_since, _last_sample
    mode = config.get("rot")
    if mode == 1:
        _flip = False
        return False
    if mode == 2:
        _flip = True
        return True
    now = ticks_ms()
    if ticks_diff(now, _last_sample) < _SAMPLE_MS:
        return _flip
    _last_sample = now
    q = _imu()
    if not q:
        return _flip
    try:
        a = q.read_acc_xyz()
    except Exception:
        return _flip
    # Auto-pick the in-plane axis that actually has gravity on it, instead of a
    # hard-coded axis (the old default axis was just wrong for this board, so
    # auto-rotate never fired). a[] is m/s^2 -> /9.807 = g. X=a[0], Y=a[1].
    ax = a[0] / 9.807
    ay = a[1] / 9.807
    val = ax if abs(ax) >= abs(ay) else ay
    if config.get("rotinv"):
        val = -val
    want = None
    if val > _FLIP_G:
        want = False
    elif val < -_FLIP_G:
        want = True
    if want is None or want == _flip:
        _cand = None          # not enough tilt, or already there
        return _flip
    if _cand != want:         # new candidate -> start the dwell timer
        _cand = want
        _cand_since = now
    elif ticks_diff(now, _cand_since) > _DWELL_MS:
        _flip = want          # sustained long enough -> commit the flip
        _cand = None
    return _flip


def motion():
    """True if the board was physically moved since the last call."""
    global _pm
    q = _imu()
    if not q:
        return False
    try:
        a = q.read_acc_xyz()
    except Exception:
        return False
    if _pm is None:
        _pm = a
        return False
    d = abs(a[0] - _pm[0]) + abs(a[1] - _pm[1]) + abs(a[2] - _pm[2])
    _pm = a
    return d > 1.5
