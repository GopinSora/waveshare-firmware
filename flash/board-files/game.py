# game.py — BREAKOUT for the 640x172 bar display.
# Drag finger along the screen to move the paddle. Top-left corner = exit.
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
import gfx
from gfx import prect, text, text_width, touch_phys, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
GREY = wl.COLOR_DARKGREY
YELLOW = wl.COLOR_YELLOW
GREEN = wl.COLOR_GREEN
RED = wl.COLOR_RED
ORANGE = wl.COLOR_ORANGE
VIOLET = wl.COLOR_VIOLET

ROWS = 3
COLS = 10
BRICK_W = 56
BRICK_H = 12
BRICK_GAP = 6
BRICKS_X = (PW - COLS * (BRICK_W + BRICK_GAP) + BRICK_GAP) // 2
BRICKS_Y = 22
ROW_COLORS = (RED, ORANGE, YELLOW)
ROW_SCORE = (30, 20, 10)

PADDLE_W = 96
PADDLE_H = 8
PADDLE_Y = PH - 12
BALL = 8


def _overlay(lcd, title, sub, color):
    prect(PW // 2 - 170, PH // 2 - 34, 340, 68, BLACK)
    text((PW - text_width(title, 3)) // 2, PH // 2 - 26, title, color, 3)
    text((PW - text_width(sub, 1)) // 2, PH // 2 + 6, sub, WHITE, 1)
    lcd.swap()


def run(lcd, inp, bat=None):
    gfx.init(lcd, gfx.FLIP)
    score = 0
    lives = 3

    def new_field():
        return [[True] * COLS for _ in range(ROWS)]

    bricks = new_field()
    bricks_left = ROWS * COLS

    def reset_ball():
        return [PW // 2, PH - 40, 4, -4]  # x, y, dx, dy

    ball = reset_ball()
    paddle_x = (PW - PADDLE_W) // 2
    last_exit_tap = ticks_ms()
    inp.reset()

    while True:
        # --- input ---
        tx, ty = inp.point
        if tx or ty:
            px, py = touch_phys(tx, ty)
            if px < 60 and py < 40:
                if ticks_diff(ticks_ms(), last_exit_tap) > 400:
                    return  # exit to menu
            else:
                paddle_x = min(max(px - PADDLE_W // 2, 0), PW - PADDLE_W)

        # --- physics ---
        ball[0] += ball[2]
        ball[1] += ball[3]
        if ball[0] <= 0 or ball[0] >= PW - BALL:
            ball[2] = -ball[2]
            ball[0] = min(max(ball[0], 0), PW - BALL)
        if ball[1] <= 14:
            ball[3] = -ball[3]
            ball[1] = 14

        # paddle bounce
        if (
            ball[3] > 0
            and PADDLE_Y - BALL <= ball[1] <= PADDLE_Y
            and paddle_x - BALL < ball[0] < paddle_x + PADDLE_W
        ):
            ball[3] = -ball[3]
            # steer by hit position
            hit = (ball[0] + BALL // 2 - paddle_x) / PADDLE_W  # 0..1
            ball[2] = int((hit - 0.5) * 12)
            if ball[2] == 0:
                ball[2] = 1

        # brick collision
        bx = (ball[0] + BALL // 2 - BRICKS_X) // (BRICK_W + BRICK_GAP)
        by = (ball[1] + BALL // 2 - BRICKS_Y) // (BRICK_H + BRICK_GAP)
        if 0 <= by < ROWS and 0 <= bx < COLS and bricks[by][bx]:
            bricks[by][bx] = False
            bricks_left -= 1
            score += ROW_SCORE[by]
            ball[3] = -ball[3]

        # death
        if ball[1] > PH:
            lives -= 1
            if lives <= 0:
                _overlay(lcd, "GAME OVER", "SCORE %d - TAP TO RETRY" % score, RED)
                inp.reset()
                while True:
                    tx, ty = inp.point
                    if tx or ty:
                        px, py = touch_phys(tx, ty)
                        inp.reset()
                        if px < 60 and py < 40:
                            return
                        break
                    sleep_ms(40)
                score = 0
                lives = 3
                bricks = new_field()
                bricks_left = ROWS * COLS
            ball = reset_ball()

        # win
        if bricks_left == 0:
            _overlay(lcd, "YOU WIN!", "SCORE %d - TAP FOR MORE" % score, GREEN)
            inp.reset()
            while True:
                tx, ty = inp.point
                if tx or ty:
                    px, py = touch_phys(tx, ty)
                    inp.reset()
                    if px < 60 and py < 40:
                        return
                    break
                sleep_ms(40)
            bricks = new_field()
            bricks_left = ROWS * COLS
            ball = reset_ball()
            ball[2] += 1 if ball[2] > 0 else -1  # slightly faster each board

        # --- draw ---
        lcd.fill_screen(BLACK)
        text(4, 2, "X", GREY, 1)  # exit hint
        for i in range(lives):
            prect(24 + i * 14, 4, 8, 8, VIOLET)
        s = "SCORE %d" % score
        text(PW - text_width(s, 1) - 6, 2, s, WHITE, 1)

        for r in range(ROWS):
            for c in range(COLS):
                if bricks[r][c]:
                    prect(
                        BRICKS_X + c * (BRICK_W + BRICK_GAP),
                        BRICKS_Y + r * (BRICK_H + BRICK_GAP),
                        BRICK_W,
                        BRICK_H,
                        ROW_COLORS[r],
                    )

        prect(paddle_x, PADDLE_Y, PADDLE_W, PADDLE_H, CYAN)
        prect(ball[0], ball[1], BALL, BALL, WHITE)
        lcd.swap()
        sleep_ms(8)
