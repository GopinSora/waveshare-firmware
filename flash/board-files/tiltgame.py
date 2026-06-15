# tiltgame.py — MARBLE MAZE: tilt the board to roll the ball to the green
# goal, avoid the holes. 3 levels.
# Top-left X = exit. Top-right AXIS = cycle tilt mapping if controls feel
# wrong (saved to /tilt.cfg).
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
import gfx
from gfx import prect, pframe, text, text_width, touch_phys, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
GREY = wl.COLOR_DARKGREY
GREEN = wl.COLOR_GREEN
YELLOW = wl.COLOR_YELLOW
RED = wl.COLOR_RED
VIOLET = wl.COLOR_VIOLET

BALL_R = 7
HOLE_R = 11
K = 0.004  # accel (mg) -> px/frame^2
FRICTION = 0.94

# levels: walls (px,py,w,h), holes (cx,cy), goal (px,py,w,h), start (x,y)
LEVELS = (
    {
        "walls": ((200, 0, 12, 110), (420, 62, 12, 110)),
        "holes": ((320, 40), (320, 130), (520, 40)),
        "goal": (586, 60, 40, 50),
        "start": (60, 86),
    },
    {
        "walls": ((140, 62, 12, 110), (280, 0, 12, 110), (420, 62, 12, 110), (540, 0, 12, 110)),
        "holes": ((210, 30), (350, 140), (480, 30), (600, 140)),
        "goal": (594, 14, 34, 40),
        "start": (50, 30),
    },
    {
        "walls": (
            (110, 0, 12, 130), (220, 42, 12, 130), (330, 0, 12, 130),
            (440, 42, 12, 130), (550, 0, 12, 130),
        ),
        "holes": ((165, 140), (275, 30), (385, 140), (495, 30), (605, 100)),
        "goal": (596, 130, 32, 36),
        "start": (40, 86),
    },
)

MAPPINGS = ((1, 1, False), (-1, -1, False), (1, -1, True), (-1, 1, True))


def _load_map():
    try:
        with open("/tilt.cfg") as f:
            return int(f.read().strip()) % len(MAPPINGS)
    except (OSError, ValueError):
        return 0


def _save_map(i):
    try:
        with open("/tilt.cfg", "w") as f:
            f.write(str(i))
    except OSError:
        pass


def run(lcd, inp, bat=None):
    gfx.init(lcd, gfx.FLIP)
    try:
        from qmi import QMI

        q = QMI()
    except Exception:
        lcd.fill_screen(BLACK)
        text(120, 70, "IMU NOT AVAILABLE", RED, 2)
        lcd.swap()
        sleep_ms(2000)
        return

    mapping = _load_map()
    level = 0
    lives = 3
    last_tap = ticks_ms()

    lv = LEVELS[level]
    x, y = lv["start"]
    vx = vy = 0.0
    inp.reset()

    while True:
        # input
        tx, ty = inp.point
        if (tx or ty) and ticks_diff(ticks_ms(), last_tap) > 350:
            last_tap = ticks_ms()
            inp.reset()
            px, py = touch_phys(tx, ty)
            if px < 60 and py < 36:
                return
            if px > PW - 110 and py < 36:
                mapping = (mapping + 1) % len(MAPPINGS)
                _save_map(mapping)

        # tilt physics
        acc = q.read_xyz()  # ax, ay, az in mg
        sx, sy, swap = MAPPINGS[mapping]
        a_long = acc[1] * sx
        a_short = acc[0] * sy
        if swap:
            a_long, a_short = a_short, a_long
        vx = (vx + a_long * K) * FRICTION
        vy = (vy + a_short * K) * FRICTION
        nx = x + vx
        ny = y + vy

        # border collisions
        if nx < BALL_R or nx > PW - BALL_R:
            vx = 0
            nx = min(max(nx, BALL_R), PW - BALL_R)
        if ny < BALL_R or ny > PH - BALL_R:
            vy = 0
            ny = min(max(ny, BALL_R), PH - BALL_R)

        # wall collisions (axis-separated)
        for wx, wy, ww, wh in lv["walls"]:
            if wy - BALL_R < y < wy + wh + BALL_R and wx - BALL_R < nx < wx + ww + BALL_R:
                vx = 0
                nx = x
            if wx - BALL_R < nx < wx + ww + BALL_R and wy - BALL_R < ny < wy + wh + BALL_R:
                vy = 0
                ny = y
        x, y = nx, ny

        # holes
        dead = False
        for hx, hy in lv["holes"]:
            dx = x - hx
            dy = y - hy
            if dx * dx + dy * dy < (HOLE_R - 2) * (HOLE_R - 2):
                dead = True
                break
        if dead:
            lives -= 1
            if lives <= 0:
                prect(PW // 2 - 160, PH // 2 - 30, 320, 60, BLACK)
                text((PW - text_width("GAME OVER", 3)) // 2, PH // 2 - 22, "GAME OVER", RED, 3)
                lcd.swap()
                sleep_ms(1500)
                lives = 3
                level = 0
                lv = LEVELS[level]
            x, y = lv["start"]
            vx = vy = 0.0

        # goal
        gx, gy, gw, gh = lv["goal"]
        if gx < x < gx + gw and gy < y < gy + gh:
            won = level == len(LEVELS) - 1
            msg = "ALL LEVELS DONE!" if won else "LEVEL %d DONE!" % (level + 1)
            prect(PW // 2 - 180, PH // 2 - 30, 360, 60, BLACK)
            text((PW - text_width(msg, 3)) // 2, PH // 2 - 22, msg, GREEN, 3)
            lcd.swap()
            sleep_ms(1300)
            level = 0 if won else level + 1
            lv = LEVELS[level]
            x, y = lv["start"]
            vx = vy = 0.0

        # draw
        lcd.fill_screen(BLACK)
        text(4, 2, "X", GREY, 1)
        for i in range(lives):
            prect(22 + i * 12, 4, 7, 7, VIOLET)
        s = "LV %d" % (level + 1)
        text(PW // 2 - text_width(s, 1) // 2, 2, s, WHITE, 1)
        text(PW - 64, 2, "AXIS", GREY, 1)
        for wx, wy, ww, wh in lv["walls"]:
            prect(wx, wy, ww, wh, GREY)
        for hx, hy in lv["holes"]:
            prect(hx - HOLE_R, hy - HOLE_R, HOLE_R * 2, HOLE_R * 2, RED)
            prect(hx - HOLE_R + 3, hy - HOLE_R + 3, HOLE_R * 2 - 6, HOLE_R * 2 - 6, BLACK)
        prect(gx, gy, gw, gh, GREEN)
        prect(int(x) - BALL_R, int(y) - BALL_R, BALL_R * 2, BALL_R * 2, CYAN)
        lcd.swap()
        sleep_ms(8)
