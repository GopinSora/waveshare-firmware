# Touch wrapper. C functions imported ONCE at module load (the old version
# imported inside the IRQ callback, which allocates in interrupt context).
from waveshare_touch import (
    init as _init,
    reset as _reset,
    get_touch_point as _get_touch_point,
    reset_state as _reset_state,
)
from machine import Pin


class Touch:
    """RP2350 Touch controller in gesture mode with interrupt handling"""

    def __init__(self):
        _init()
        self.pin = Pin(11, Pin.IN, Pin.PULL_UP)
        self.pin.irq(handler=self.__touch_callback, trigger=Pin.IRQ_FALLING)
        self._last_point = (0, 0)

    def __del__(self):
        self.pin = None
        _reset()
        self.reset()

    @property
    def point(self):
        """Get the last pressed point"""
        return self._last_point

    def __touch_callback(self, pin):
        self._last_point = _get_touch_point()

    def reset(self):
        """Reset saved touch state"""
        _reset_state()
        self._last_point = (0, 0)
