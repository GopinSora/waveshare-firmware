# inputs.py — polled touch with reliable tap detection + drag tracking.
#
# The touch controller's get_touch_point() lags one call (returns the previous
# sample, then refreshes). We DEFER capturing the gesture start until the second
# valid sample, so a quick tap is not mistaken for a big drag. This was the bug
# that made "everything scroll, nothing clicks".
from waveshare_touch import get_touch_point
import gfx

_TAP_SLOP = 16  # total px of motion still counted as a tap


class Pointer:
    def __init__(self):
        self.down = False
        self.x = 0
        self.y = 0
        self.start_x = 0
        self.start_y = 0
        self.moved = 0
        self.dx = 0
        self.dy = 0
        self._pending = False

    def update(self):
        rx, ry = get_touch_point()
        touching = not (rx == 0 and ry == 0)
        if touching:
            px, py = gfx.touch_phys(rx, ry)
            if not self.down:
                if not self._pending:
                    # first contact: driver value is stale, wait one sample
                    self._pending = True
                    return "idle"
                # second sample -> trustworthy start position
                self.down = True
                self._pending = False
                self.start_x, self.start_y = px, py
                self.x, self.y = px, py
                self.moved = 0
                self.dx = self.dy = 0
                return "down"
            self.dx = px - self.x
            self.dy = py - self.y
            self.moved += abs(self.dx) + abs(self.dy)
            self.x, self.y = px, py
            return "down"
        else:
            self._pending = False
            if self.down:
                self.down = False
                return "tap" if self.moved <= _TAP_SLOP else "release"
            return "idle"

    @property
    def is_tap_pos(self):
        return self.start_x, self.start_y

    def swipe(self):
        """Return 'down','up','left','right' or None for the last gesture."""
        adx = abs(self.x - self.start_x)
        ady = abs(self.y - self.start_y)
        if max(adx, ady) < 40:
            return None
        if ady > adx:
            return "down" if self.y > self.start_y else "up"
        return "right" if self.x > self.start_x else "left"
