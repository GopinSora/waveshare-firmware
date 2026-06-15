# Streams ~2 seconds of the first WAV on the SD card through the codec
# (run via mpremote; audible if a speaker is plugged into the MX1.25 header).
from machine import I2S, Pin
from es8311 import ES8311
import player

player.mount_sd()
tracks = player.find_tracks()
print("tracks:", tracks)
if not tracks:
    raise SystemExit("no wav files")

f = open(tracks[0], "rb")
rate, bits, ch, off, size = player.parse_wav(f)
print("wav: %dHz %d-bit %dch, %d bytes" % (rate, bits, ch, size))

codec = ES8311()
i2s = I2S(
    0,
    sck=Pin(4),
    ws=Pin(5),
    sd=Pin(1),
    mode=I2S.TX,
    bits=16,
    format=I2S.STEREO if ch == 2 else I2S.MONO,
    rate=rate,
    ibuf=16384,
)
codec.start(rate)
codec.mute(False)
codec.amp_on()

buf = bytearray(4096)
mv = memoryview(buf)
played = 0
limit = min(size, rate * ch * 2 * 2)  # ~2 seconds
while played < limit:
    n = f.readinto(mv)
    if not n:
        break
    i2s.write(mv[:n])
    played += n

codec.mute(True)
codec.amp_off()
i2s.deinit()
f.close()
print("PLAYBACK OK, %d bytes streamed" % played)
