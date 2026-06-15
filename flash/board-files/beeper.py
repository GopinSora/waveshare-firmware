# beeper.py — simple tone generator through the codec + speaker.
import math
import struct
from time import sleep_ms
from machine import I2S, Pin


def beep(codec, freq=880, ms=180, times=1, gap_ms=140, vol=75):
    """Blocking beep(s). Safe to call with codec=None (silently does nothing)."""
    if codec is None:
        return
    rate = 22050
    n_cyc = max(2, rate // freq)
    one = bytearray()
    for i in range(n_cyc):
        one += struct.pack("<h", int(13000 * math.sin(2 * math.pi * i / n_cyc)))
    chunk = bytes(one) * max(1, 1024 // n_cyc)
    total = (rate * ms // 1000) * 2

    i2s = I2S(
        0, sck=Pin(4), ws=Pin(5), sd=Pin(1),
        mode=I2S.TX, bits=16, format=I2S.MONO, rate=rate, ibuf=8192,
    )
    try:
        codec.start(rate)
        codec.set_volume(vol)
        codec.mute(False)
        codec.amp_on()
        for t in range(times):
            sent = 0
            while sent < total:
                i2s.write(chunk)
                sent += len(chunk)
            if t < times - 1:
                sleep_ms(gap_ms)
        sleep_ms(60)
        codec.mute(True)
    finally:
        codec.amp_off()
        i2s.deinit()
