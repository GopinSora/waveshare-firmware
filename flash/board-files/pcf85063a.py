# PCF85063A RTC driver (onboard chip, I2C1 @ 0x51, shared bus with QMI8658)
from machine import I2C, Pin


class PCF85063A:
    ADDR = 0x51

    def __init__(self, i2c=None):
        self.i2c = i2c or I2C(1, scl=Pin(7), sda=Pin(6), freq=400000)
        ctrl1 = self.i2c.readfrom_mem(self.ADDR, 0x00, 1)[0]
        # Force 24-hour mode (bit1=0) and release STOP (bit5=0); keep other bits.
        new = ctrl1 & ~0x22
        if new != ctrl1:
            self.i2c.writeto_mem(self.ADDR, 0x00, bytes([new]))
        # The oscillator-stop flag (seconds bit7) is sticky after any brief power
        # dip. If the stored time is actually valid (year >= 2021) clear it, so
        # `lost_power` doesn't keep reporting a false alarm for a good clock.
        try:
            d = self.i2c.readfrom_mem(self.ADDR, 0x04, 7)
            if (d[0] & 0x80) and (2000 + self._bcd2dec(d[6])) >= 2021:
                self.i2c.writeto_mem(self.ADDR, 0x04, bytes([d[0] & 0x7F]))
        except Exception:
            pass

    @staticmethod
    def _bcd2dec(b):
        return (b >> 4) * 10 + (b & 0x0F)

    @staticmethod
    def _dec2bcd(d):
        return ((d // 10) << 4) | (d % 10)

    @property
    def lost_power(self):
        # Oscillator-stop flag in the seconds register: time is not trustworthy
        return bool(self.i2c.readfrom_mem(self.ADDR, 0x04, 1)[0] & 0x80)

    def datetime(self):
        """Returns (year, month, day, weekday, hour, minute, second), 24h."""
        d = self.i2c.readfrom_mem(self.ADDR, 0x04, 7)
        sec = self._bcd2dec(d[0] & 0x7F)
        minute = self._bcd2dec(d[1] & 0x7F)
        hour = self._bcd2dec(d[2] & 0x3F)
        day = self._bcd2dec(d[3] & 0x3F)
        weekday = d[4] & 0x07
        month = self._bcd2dec(d[5] & 0x1F)
        year = 2000 + self._bcd2dec(d[6])
        return (year, month, day, weekday, hour, minute, sec)

    def set_datetime(self, year, month, day, weekday, hour, minute, second):
        buf = bytes(
            [
                self._dec2bcd(second) & 0x7F,  # also clears the oscillator-stop flag
                self._dec2bcd(minute),
                self._dec2bcd(hour),
                self._dec2bcd(day),
                weekday & 0x07,
                self._dec2bcd(month),
                self._dec2bcd(year % 100),
            ]
        )
        self.i2c.writeto_mem(self.ADDR, 0x00, bytes([0x00]))  # ensure clock runs
        self.i2c.writeto_mem(self.ADDR, 0x04, buf)
