# dino.py — the Chrome "no internet" T-Rex runner, for the 640x172 bar.
# Tap anywhere to JUMP the cacti; it speeds up as you go. Top-left X = exit.
# Has chiptune background music (best-effort; silent if the codec is busy).
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
import gfx
from gfx import prect, text, text_c, text_width, touch_phys, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
GREY = wl.COLOR_DARKGREY
GREEN = wl.COLOR_GREEN
CYAN = wl.COLOR_CYAN
RED = wl.COLOR_RED
DINOCOL = 0xCE59  # light grey

GROUND = PH - 14
DINO_X = 56
DINO_W = 24
DINO_H = 26

_seed = 1


def _rand(n):
    global _seed
    _seed = (_seed * 1103515245 + 12345) & 0x7FFFFFFF
    return _seed % n


class _Music:
    """Looping chiptune fed one chunk per frame (which also paces the game)."""
    RATE = 16000

    def __init__(self):
        self.ok = False
        try:
            import struct
            import math
            from machine import I2S, Pin
            from es8311 import ES8311

            self.i2s = I2S(0, sck=Pin(4), ws=Pin(5), sd=Pin(1), mode=I2S.TX,
                           bits=16, format=I2S.MONO, rate=self.RATE, ibuf=6400)
            self.codec = ES8311()
            self.codec.start(self.RATE)
            self.codec.set_volume(78)
            self.codec.mute(False)
            self.codec.amp_on()
            # build a short looping melody. Build ONE period per note (each
            # starts/ends at zero) and repeat it -> fast to build and click-free.
            melody = (330, 392, 523, 392, 440, 392, 330, 294)
            note_samples = int(self.RATE * 0.135)
            parts = []
            for f in melody:
                period = max(2, self.RATE // f)
                one = bytearray(2 * period)
                for i in range(period):
                    struct.pack_into("<h", one, i * 2, int(7000 * math.sin(2 * math.pi * i / period)))
                parts.append(bytes(one) * (note_samples // period))
            self.buf = bytearray(b"".join(parts))
            self.mv = memoryview(self.buf)
            self.pos = 0
            self.chunk = 640  # bytes/frame (~20 ms -> ~50 fps, paced by I2S)
            # a quick high "blip" for jumps
            self.blip = bytearray(640)
            ph = 0.0
            bs = 2 * math.pi * 1320 / self.RATE
            for i in range(320):
                struct.pack_into("<h", self.blip, i * 2, int(9000 * math.sin(ph)))
                ph += bs
            self.blip_cnt = 0
            self.ok = True
        except Exception:
            self.ok = False

    def jump(self):
        self.blip_cnt = 2

    def feed(self):
        if not self.ok:
            return False
        try:
            if self.blip_cnt > 0:
                self.blip_cnt -= 1
                self.i2s.write(self.blip)
                return True
            end = self.pos + self.chunk
            if end <= len(self.buf):
                self.i2s.write(self.mv[self.pos:end])
                self.pos = end
            else:
                self.i2s.write(self.mv[self.pos:])
                rem = self.chunk - (len(self.buf) - self.pos)
                self.i2s.write(self.mv[:rem])
                self.pos = rem
        except Exception:
            self.ok = False
        return self.ok

    def gameover(self):
        if not self.ok:
            return
        try:
            import struct
            import math

            b = bytearray(640)
            for f in (392, 311, 247, 196):
                ph = 0.0
                step = 2 * math.pi * f / self.RATE
                for i in range(320):
                    struct.pack_into("<h", b, i * 2, int(9000 * math.sin(ph)))
                    ph += step
                for _ in range(5):
                    self.i2s.write(b)
        except Exception:
            pass

    def stop(self):
        try:
            self.codec.mute(True)
            self.codec.amp_off()
            self.i2s.deinit()
        except Exception:
            pass


def _draw_dino(x, y, frame, airborne):
    c = DINOCOL
    prect(x, y + 13, 6, 5, c)            # tail
    prect(x + 5, y + 8, 11, 13, c)       # body
    prect(x + 13, y + 2, 11, 9, c)       # head
    prect(x + 22, y + 7, 4, 4, c)        # snout
    prect(x + 19, y + 4, 2, 2, BLACK)    # eye
    prect(x + 15, y + 15, 4, 3, c)       # arm
    if airborne:
        prect(x + 6, y + 21, 4, 5, c)
        prect(x + 12, y + 21, 4, 5, c)
    elif frame & 1:
        prect(x + 6, y + 21, 4, 5, c)
        prect(x + 12, y + 23, 4, 3, c)
    else:
        prect(x + 6, y + 23, 4, 3, c)
        prect(x + 12, y + 21, 4, 5, c)


def _draw_cactus(ox, w, h):
    n = max(1, w // 12)
    for i in range(n):
        sx = ox + i * 12
        sh = h if i % 2 == 0 else max(14, h - 8)
        prect(sx + 2, GROUND - sh, 6, sh, GREEN)
        prect(sx - 2, GROUND - sh + 9, 4, 3, GREEN)   # left arm
        prect(sx - 2, GROUND - sh + 3, 3, 9, GREEN)
        prect(sx + 8, GROUND - sh + 13, 4, 3, GREEN)  # right arm
        prect(sx + 9, GROUND - sh + 7, 3, 9, GREEN)


def _overlay(lcd, title, sub, color):
    prect(PW // 2 - 200, PH // 2 - 32, 400, 64, BLACK)
    text((PW - text_width(title, 3)) // 2, PH // 2 - 24, title, color, 3)
    text((PW - text_width(sub, 1)) // 2, PH // 2 + 8, sub, WHITE, 1)
    lcd.swap()


def _wait_tap(lcd, inp):
    """True = exit (top-left), False = continue."""
    sleep_ms(300)
    inp.reset()
    while True:
        tx, ty = inp.point
        if tx or ty:
            px, py = touch_phys(tx, ty)
            inp.reset()
            return px < 50 and py < 36
        sleep_ms(40)


def run(lcd, inp, bat=None):
    global _seed
    gfx.init(lcd, gfx.FLIP)
    _seed = ticks_ms() | 1

    # start screen first — the music build below takes ~1 s, hide it behind this
    lcd.fill_screen(BLACK)
    prect(0, GROUND, PW, 2, GREY)
    _draw_dino(DINO_X, GROUND - DINO_H, 0, False)
    text_c(PW // 2, 36, "DINO RUN", WHITE, 4)
    text_c(PW // 2, 86, "TAP TO JUMP THE CACTI", GREY, 1)
    text_c(PW // 2, 112, "TAP TO START", CYAN, 2)
    lcd.swap()

    music = _Music()  # builds the looping melody while the start screen shows

    if _wait_tap(lcd, inp):
        music.stop()
        return

    best = 0
    try:
        while True:
            dy = float(GROUND - DINO_H)
            vy = 0.0
            obs = []        # [x, w, h]
            dist = 0
            speed = 6.0
            spawn = 40
            frame = 0
            armed = True
            seen = ticks_ms()
            gx = 0          # ground scroll offset
            music.pos = 0

            while True:
                now = ticks_ms()
                tx, ty = inp.point
                if tx or ty:
                    inp.reset()
                    seen = now
                    tpx, tpy = touch_phys(tx, ty)
                    if tpx < 50 and tpy < 36:
                        music.stop()
                        return
                    if armed:
                        armed = False
                        if dy >= GROUND - DINO_H - 1:
                            vy = -8.2
                            music.jump()
                elif not armed and ticks_diff(now, seen) > 110:
                    armed = True

                vy += 0.55
                dy += vy
                if dy > GROUND - DINO_H:
                    dy = float(GROUND - DINO_H)
                    vy = 0.0

                for o in obs:
                    o[0] -= speed
                obs = [o for o in obs if o[0] + o[1] > -2]
                spawn -= 1
                if spawn <= 0:
                    pick = _rand(4)
                    w, h = ((12, 18), (12, 30), (24, 26), (34, 22))[pick]
                    obs.append([float(PW + 8), w, h])
                    spawn = int(48 + _rand(46) - speed)

                pb = dy + DINO_H
                hit = False
                for o in obs:
                    if o[0] < DINO_X + DINO_W - 4 and o[0] + o[1] > DINO_X + 4 and pb > GROUND - o[2] + 2:
                        hit = True
                        break
                if hit:
                    best = max(best, dist // 8)
                    music.gameover()
                    _overlay(lcd, "GAME OVER", "SCORE %d    TAP TO RETRY" % (dist // 8), RED)
                    if _wait_tap(lcd, inp):
                        music.stop()
                        return
                    break  # restart outer loop

                dist += 1
                if speed < 14:
                    speed += 0.0045
                frame = (dist // 6)
                gx = (gx - int(speed)) % 24

                # draw
                lcd.fill_screen(BLACK)
                text(4, 2, "X", GREY, 1)
                sc = "HI %05d   %05d" % (best, dist // 8)
                text(PW - text_width(sc, 1) - 6, 2, sc, WHITE, 1)
                prect(0, GROUND, PW, 2, GREY)
                for bx in range(gx, PW, 24):  # dashed scrolling ground
                    prect(bx, GROUND + 4, 10, 2, GREY)
                _draw_dino(DINO_X, int(dy), frame, vy < 0 or dy < GROUND - DINO_H - 1)
                for o in obs:
                    _draw_cactus(int(o[0]), o[1], o[2])
                lcd.swap()

                if not music.feed():   # music paces the loop; fall back to a sleep
                    sleep_ms(18)
    finally:
        music.stop()
