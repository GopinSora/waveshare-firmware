# Reproduce the "MP3 hangs after ~10s" live. Plays the first MP3 to I2S (no
# display) for up to 18s, logging seconds + free RAM each second.
import gc
import time
from machine import I2S, Pin
from es8311 import ES8311
import musicapp
import player

player.mount_sd()
tracks = musicapp.find_tracks()
mp3 = [t for t in tracks if t.lower().endswith(".mp3")]
print("MP3 files:", mp3)
if not mp3:
    print("NO MP3 ON SD"); raise SystemExit
st = musicapp._Stream(mp3[0])
print("rate", st.rate, "ch", st.ch, "mem", gc.mem_free())

codec = ES8311(); codec.start(st.rate); codec.set_volume(70); codec.mute(False); codec.amp_on()
i2s = I2S(0, sck=Pin(4), ws=Pin(5), sd=Pin(1), mode=I2S.TX, bits=16,
          format=I2S.STEREO if st.ch == 2 else I2S.MONO, rate=st.rate, ibuf=20480)

t0 = time.ticks_ms(); last = t0; played = 0; frames = 0
try:
    while True:
        n = st.read_pcm()
        if n == 0:
            print("track ended"); break
        i2s.write(st.pcmmv[:n])
        played += n; frames += 1
        now = time.ticks_ms()
        if time.ticks_diff(now, last) >= 1000:
            last = now
            print("t=%2ds  mem=%6d  frames=%d  played=%d" %
                  (time.ticks_diff(now, t0) // 1000, gc.mem_free(), frames, played))
            if time.ticks_diff(now, t0) > 18000:
                print(">18s, NO HANG, stopping"); break
finally:
    codec.stop(); i2s.deinit(); st.close()
print("DONE")
