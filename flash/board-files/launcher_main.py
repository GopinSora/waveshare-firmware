# main.py — launcher: choose between the clock and the music player.
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
from lcd import LCD
from touch import Touch
from battery import Battery
import gfx
from gfx import prect, pframe, text, text_width, touch_phys, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
GREY = wl.COLOR_DARKGREY

lcd = LCD()
inp = Touch()
bat = Battery()
gfx.init(lcd)
wl.set_backlight_level(60)


def menu():
    lcd.fill_screen(BLACK)
    pframe(12, 16, 300, 140, 3, CYAN)
    pframe(328, 16, 300, 140, 3, CYAN)
    text((312 - text_width("CLOCK", 4)) // 2 + 12, 60, "CLOCK", WHITE, 4)
    text((300 - text_width("MUSIC", 4)) // 2 + 328, 60, "MUSIC", WHITE, 4)
    text((312 - text_width("7-SEG + RTC", 1)) // 2 + 12, 112, "7-SEG + RTC", GREY, 1)
    text((300 - text_width("WAV FROM SD", 1)) // 2 + 328, 112, "WAV FROM SD", GREY, 1)
    lcd.swap()


def main():
    last_tap = ticks_ms()
    menu()
    inp.reset()
    while True:
        tx, ty = inp.point
        if (tx or ty) and ticks_diff(ticks_ms(), last_tap) > 300:
            last_tap = ticks_ms()
            inp.reset()
            px, py = touch_phys(tx, ty)
            try:
                if px < PW // 2:
                    import clockapp

                    clockapp.run(lcd, inp, bat)
                else:
                    import player

                    player.run(lcd, inp)
            except Exception as e:
                # show the crash instead of dying silently
                lcd.fill_screen(BLACK)
                text(10, 60, "APP ERROR:", wl.COLOR_RED, 2)
                text(10, 90, str(e)[:50], WHITE, 1)
                lcd.swap()
                sleep_ms(4000)
            menu()
            inp.reset()
        sleep_ms(50)


main()
