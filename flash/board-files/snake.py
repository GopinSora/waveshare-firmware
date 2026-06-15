# snake.py — SNAKE for the 640x172 bar. Tap the direction you want to turn.
# Top-left X = exit.
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
import gfx
from gfx import prect, text, text_width, touch_phys, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
GREEN = wl.COLOR_GREEN
RED = wl.COLOR_RED
GREY = wl.COLOR_DARKGREY
CYAN = wl.COLOR_CYAN

CELL = 12
TOP = 16
COLS = PW // CELL
ROWS = (PH - TOP) // CELL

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
    """True = exit, False = play again."""
    sleep_ms(350)
    inp.reset()
    while True:
        tx, ty = inp.point
        if tx or ty:
            px, py = touch_phys(tx, ty)
            inp.reset()
            return px < 50 and py < 36
        sleep_ms(40)


def _food(snake):
    while True:
        f = (_rand(COLS), _rand(ROWS))
        if f not in snake:
            return f


def _draw(lcd, snake, food, score):
    lcd.fill_screen(BLACK)
    text(4, 2, "X", GREY, 1)
    s = "SCORE %d" % score
    text(PW - text_width(s, 1) - 6, 2, s, WHITE, 1)
    prect(food[0] * CELL + 1, TOP + food[1] * CELL + 1, CELL - 2, CELL - 2, RED)
    for i in range(len(snake)):
        cx, cy = snake[i]
        prect(cx * CELL + 1, TOP + cy * CELL + 1, CELL - 2, CELL - 2, CYAN if i == 0 else GREEN)
    lcd.swap()


def run(lcd, inp, bat=None):
    global _seed
    gfx.init(lcd, gfx.FLIP)
    _seed = ticks_ms() | 1

    def start():
        return [(COLS // 2, ROWS // 2), (COLS // 2 - 1, ROWS // 2)], (1, 0)

    snake, d = start()
    food = _food(snake)
    score = 0
    speed = 140
    last = ticks_ms()
    inp.reset()
    _draw(lcd, snake, food, score)

    while True:
        now = ticks_ms()
        tx, ty = inp.point
        if tx or ty:
            inp.reset()
            px, py = touch_phys(tx, ty)
            if px < 50 and py < 36:
                return
            dx, dy = px - PW // 2, py - PH // 2
            nd = ((1, 0) if dx > 0 else (-1, 0)) if abs(dx) >= abs(dy) else ((0, 1) if dy > 0 else (0, -1))
            if nd[0] != -d[0] or nd[1] != -d[1]:  # no 180 reversal
                d = nd

        if ticks_diff(now, last) >= speed:
            last = now
            hx, hy = snake[0]
            nx, ny = hx + d[0], hy + d[1]
            if nx < 0 or nx >= COLS or ny < 0 or ny >= ROWS or (nx, ny) in snake:
                _overlay(lcd, "GAME OVER", "SCORE %d    TAP TO RETRY" % score, RED)
                if _wait_retry(lcd, inp):
                    return
                snake, d = start()
                food = _food(snake)
                score = 0
                speed = 140
                last = ticks_ms()
                _draw(lcd, snake, food, score)
                continue
            snake.insert(0, (nx, ny))
            if (nx, ny) == food:
                score += 1
                food = _food(snake)
                if speed > 70:
                    speed -= 4
            else:
                snake.pop()
            _draw(lcd, snake, food, score)
        sleep_ms(6)
