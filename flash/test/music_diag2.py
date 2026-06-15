# Reproduce with the FULL real loop: decode + I2S + visualizer + lcd.swap +
# touch poll, like musicapp._play. Logs seconds + free RAM.
import gc
import time
from machine import I2S, Pin
from lcd import LCD
from touch import Touch
from es8311 import ES8311
import gfx
import musicapp
import player

player.mount_sd()
lcd = LCD(); inp = Touch()
gfx.init(lcd, gfx.FLIP)
tracks = musicapp.find_tracks()
mp3 = [t for t in tracks if t.lower().endswith(".mp3")]
st = musicapp._Stream(mp3[0])
codec = ES8311(); codec.start(st.rate); codec.set_volume(70); codec.mute(False); codec.amp_on()
i2s = I2S(0, sck=Pin(4), ws=Pin(5), sd=Pin(1), mode=I2S.TX, bits=16,
          format=I2S.STEREO if st.ch == 2 else I2S.MONO, rate=st.rate, ibuf=20480)
viz = musicapp._Viz()
br = st.rate * st.ch * 2
t0 = time.ticks_ms(); last = t0; lastv = t0; played = 0
try:
    while True:
        tx, ty = inp.point
        n = st.read_pcm()
        if n == 0:
            print("end"); break
        i2s.write(st.pcmmv[:n])
        played += n
        viz.feed(st.pcmmv, n)
        now = time.ticks_ms()
        if time.ticks_diff(now, lastv) > 90:
            lastv = now
            musicapp._draw_viz(viz.bars)
            musicapp._draw_progress(lcd, played // br, st.frac(), False)
            lcd.swap()
        if time.ticks_diff(now, last) >= 1000:
            last = now
            print("t=%2ds  mem=%6d (NO gc)  played=%d" % (time.ticks_diff(now, t0) // 1000, gc.mem_free(), played))
            if time.ticks_diff(now, t0) > 18000:
                print(">18s NO HANG"); break
finally:
    codec.stop(); i2s.deinit(); st.close()
print("DONE")
