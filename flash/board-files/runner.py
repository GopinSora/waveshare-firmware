# runner.py — endless runner. Tap anywhere to JUMP the red blocks; it speeds up
# as you go. Top-left X = exit.
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
import gfx
from gfx import prect, text, text_width, touch_phys, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
RED = wl.COLOR_RED
GREY = wl.COLOR_DARKGREY
CYAN = wl.COLOR_CYAN

GROUND = PH - 16   # ground surface y
PX = 70            # player x
PSZ = 18           # player size
OW = 16            # obstacle width

_seed = 1


def _rand(n):
    global _seed
    _seed = (_seed * 1103515245 + 12345) & 0x7FFFFFFF
    return _seed % n


def _overlay(lcd, title, sub, color):
    prect(PW // 2 - 190, PH // 2 - 32, 380, 64, BLACK)
    text((PW - text_width(title, 3)) // 2, PH // 2 - 24, title, color, 3)
    text((PW - text_width(sub, 1)) // 2, PH // 2 + 8, sub, WHITE, 1)
    lcd.swap()


def _wait_retry(lcd, inp):
    sleep_ms(350)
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

    py = float(GROUND - PSZ)
    vy = 0.0
    obs = []          # [x, height]
    dist = 0
    speed = 6.0
    spawn = 30
    armed = True
    seen = ticks_ms()
    inp.reset()

    while True:
        now = ticks_ms()
        tx, ty = inp.point
        if tx or ty:
            inp.reset()
            seen = now
            tpx, tpy = touch_phys(tx, ty)
            if tpx < 50 and tpy < 36:
                return
            if armed:
                armed = False
                if py >= GROUND - PSZ - 1:  # only jump from the ground
                    vy = -8.0
        elif not armed and ticks_diff(now, seen) > 120:
            armed = True

        # physics
        vy += 0.5
        py += vy
        if py > GROUND - PSZ:
            py = float(GROUND - PSZ)
            vy = 0.0

        for o in obs:
            o[0] -= speed
        obs = [o for o in obs if o[0] > -OW]
        spawn -= 1
        if spawn <= 0:
            obs.append([float(PW + 10), 14 + _rand(22)])
            spawn = int(46 + _rand(40))

        pb = py + PSZ
        hit = False
        for o in obs:
            if o[0] < PX + PSZ and o[0] + OW > PX and pb > GROUND - o[1]:
                hit = True
                break
        if hit:
            _overlay(lcd, "GAME OVER", "SCORE %d    TAP TO RETRY" % (dist // 10), RED)
            if _wait_retry(lcd, inp):
                return
            py = float(GROUND - PSZ)
            vy = 0.0
            obs = []
            dist = 0
            speed = 6.0
            spawn = 30
            armed = True
            inp.reset()
            continue

        dist += 1
        if speed < 13:
            speed += 0.004

        lcd.fill_screen(BLACK)
        text(4, 2, "X", GREY, 1)
        s = "SCORE %d" % (dist // 10)
        text(PW - text_width(s, 1) - 6, 2, s, WHITE, 1)
        prect(0, GROUND, PW, 3, GREY)
        prect(PX, int(py), PSZ, PSZ, CYAN)
        for o in obs:
            prect(int(o[0]), GROUND - o[1], OW, o[1], RED)
        lcd.swap()
        sleep_ms(16)
