# Generates a 3-second 441 Hz test tone WAV on the SD card (run via mpremote).
import math
import struct
import os
import player

player.mount_sd()

rate = 22050
secs = 3
n = rate * secs

cyc = bytearray()
for i in range(50):  # one exact cycle of 441 Hz at 22050 Hz
    cyc += struct.pack("<h", int(12000 * math.sin(2 * math.pi * i / 50)))

data_size = n * 2
hdr = b"RIFF" + struct.pack("<I", 36 + data_size) + b"WAVE"
hdr += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
hdr += b"data" + struct.pack("<I", data_size)

f = open("/sd/test_tone.wav", "wb")
f.write(hdr)
block = bytes(cyc) * 50  # 2500 samples
reps = n // 50
for _ in range(reps // 50):
    f.write(block)
f.write(bytes(cyc) * (reps % 50))
f.close()
print("test_tone.wav:", os.stat("/sd/test_tone.wav")[6], "bytes")
