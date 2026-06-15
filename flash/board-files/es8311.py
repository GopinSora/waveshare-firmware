# es8311.py — ES8311 audio codec driver for the RP2350-Touch-LCD-3.49.
#
# Runs the codec as I2S slave with its clock derived from BCLK (no MCLK wire
# needed), which matches what machine.I2S can generate: BCLK = 32 x sample
# rate at 16-bit. Register recipe ported from the Espressif/Waveshare driver.
# The NS4150B speaker amplifier enable is GPIO 0 (active high).
from machine import I2C, Pin
from time import sleep_ms


class ES8311:
    ADDR = 0x18
    RATES = (16000, 22050, 32000, 44100, 48000)  # rates valid with BCLK-derived clock

    def __init__(self, i2c=None, amp_pin=0):
        self.i2c = i2c or I2C(1, scl=Pin(7), sda=Pin(6), freq=400000)
        self.amp = Pin(amp_pin, Pin.OUT, value=0)
        self._vol = 70
        chip = (self._r(0xFD), self._r(0xFE))
        if chip != (0x83, 0x11):
            raise OSError("ES8311 not found (id=%02x%02x)" % chip)

    def _w(self, reg, val):
        self.i2c.writeto_mem(self.ADDR, reg, bytes([val]))

    def _r(self, reg):
        return self.i2c.readfrom_mem(self.ADDR, reg, 1)[0]

    def start(self, rate):
        if rate not in self.RATES:
            raise ValueError("unsupported rate %d (use 22050/32000/44100/48000)" % rate)
        self._w(0x00, 0x1F)  # reset
        sleep_ms(20)
        self._w(0x00, 0x00)
        self._w(0x00, 0x80)  # power on, I2S slave
        self._w(0x01, 0xBF)  # all clocks on, internal MCLK taken from BCLK pin
        self._w(0x02, (0 << 5) | (3 << 3))  # pre_div=1, pre_multi=8x (BCLK=32fs -> 256fs)
        self._w(0x03, 0x10)  # ADC osr
        self._w(0x04, 0x10)  # DAC osr
        self._w(0x05, 0x00)  # adc_div=1, dac_div=1
        self._w(0x06, 0x03)
        self._w(0x07, 0x00)  # lrck_h
        self._w(0x08, 0xFF)  # lrck_l
        self._w(0x09, 0x0C)  # DAC serial port: I2S, 16-bit
        self._w(0x0A, 0x0C)  # ADC serial port: I2S, 16-bit
        self._w(0x0D, 0x01)  # power up analog
        self._w(0x0E, 0x02)  # enable PGA/ADC modulator
        self._w(0x12, 0x00)  # power up DAC
        self._w(0x13, 0x10)  # enable output drive
        self._w(0x1C, 0x6A)
        self._w(0x37, 0x08)  # bypass DAC equalizer
        self.set_volume(self._vol)

    def mic_setup(self, gain=4):
        """Enable the onboard analog microphone (call after start()).
        gain 0..10. Tuned to be LESS sensitive than before (it was clipping and
        picking up the whole room): the analog PGA is mapped gently and the ADC
        DIGITAL volume sits BELOW 0 dB and scales with the slider, so even at max
        gain there is headroom. Low end is kept (HPF off) so it isn't thin."""
        g = 0 if gain < 0 else (10 if gain > 10 else gain)
        self._w(0x17, 0x00)              # mute ADC while reconfiguring
        self._w(0x14, 0x10 | ((g * 6) // 10))  # analog mic + gentle PGA stage 0..6
        self._w(0x16, (g * 4) // 10)     # ADC analog gain scale 0..4 (was 0..7)
        self._w(0x18, 0x00)              # ALC off (no pumping / breathing)
        self._w(0x1A, 0x00)
        self._w(0x1B, 0x00)              # ADC HPF off -> keep low frequencies
        self._w(0x1C, 0x66)              # gentle DC cancel only
        # ADC digital volume: 0xBF = 0 dB. Stay under it: ~-15.5 dB (g=0) up to
        # ~-0.5 dB (g=10). This is the main "less sensitive" knob (clean digital).
        self._w(0x17, 0xA0 + g * 3)

    def set_volume(self, vol):
        """0..100; ~75 is a sensible default."""
        vol = max(0, min(100, vol))
        self._vol = vol
        self._w(0x32, 0 if vol == 0 else (vol * 256 // 100) - 1)

    @property
    def volume(self):
        return self._vol

    def mute(self, m):
        r = self._r(0x31)
        self._w(0x31, (r | 0x60) if m else (r & 0x9F))

    def amp_on(self):
        self.amp.value(1)

    def amp_off(self):
        self.amp.value(0)

    def stop(self):
        self.amp_off()
        self._w(0x32, 0)
