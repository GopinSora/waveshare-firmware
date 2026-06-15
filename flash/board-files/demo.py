# main.py — auto-runs on boot (Waveshare RP2350-Touch-LCD-3.49)
# Based on examples/MicroPython/test/test.py, but keeps running even if
# the SD card or IMU is missing.

from time import sleep_ms
from waveshare_lcd import (
    COLOR_BLACK,
    COLOR_RED,
    COLOR_GREEN,
    COLOR_BLUE,
    COLOR_YELLOW,
    COLOR_CYAN,
    COLOR_VIOLET,
    COLOR_WHITE,
    LCD_WIDTH,
    LCD_HEIGHT,
)
from lcd import LCD
from touch import Touch
from battery import Battery


def main():
    lcd = LCD()
    bat = Battery()
    inp = Touch()

    # IMU is optional — demo continues without it
    qmi = None
    try:
        from qmi import QMI

        qmi = QMI()
    except Exception as e:
        print("QMI8658 not available:", e)

    # SD card is optional — demo continues without it
    sd_status = "SD: not found"
    try:
        from sd import SD

        sd = SD()
        if sd.active:
            sd.write("/hello.txt", "Hello from RP2350 Touch LCD!\n")
            sd_status = "SD: OK"
    except Exception as e:
        print("SD card not available:", e)

    unit_y = int(LCD_HEIGHT * 0.04292)  # ~27 px
    unit_x = int(LCD_WIDTH * 0.04292)  # ~7 px

    # Demo 1: static shapes + status
    lcd.fill_screen(COLOR_BLACK)
    lcd.fill_rect(unit_x * 3, unit_y * 7, unit_x * 5, unit_y * 3, COLOR_RED)
    lcd.draw_rect(unit_x * 10, unit_y, unit_x * 4, unit_y * 3, COLOR_GREEN)
    lcd.fill_circle(unit_x * 18, unit_y * 8, unit_x, COLOR_BLUE)
    lcd.draw_circle(unit_x * 12, unit_y * 8, unit_x, COLOR_YELLOW)
    lcd.draw_line(unit_x, unit_y * 12, unit_x * 23, unit_y * 12, COLOR_CYAN)
    lcd.fill_triangle(
        unit_x * 12, unit_y * 15, unit_x * 10, unit_y * 19, unit_x * 14, unit_y * 19,
        COLOR_VIOLET,
    )
    lcd.draw_text(unit_x * 5, unit_y * 13, "RP2350 Touch LCD Demo", COLOR_WHITE)
    lcd.draw_text(unit_x * 5, unit_y * 16, sd_status, COLOR_WHITE)
    lcd.draw_text(
        unit_x * 5,
        unit_y * 17,
        "IMU: OK" if qmi else "IMU: not found",
        COLOR_WHITE,
    )
    lcd.swap()
    sleep_ms(4000)

    # Demo 2: sprite animation
    try:
        from frames import FRAME_1, FRAME_2, FRAME_3

        frames = (FRAME_1, FRAME_2, FRAME_3)
        for _ in range(3):
            for f in frames:
                lcd.fill_screen(COLOR_BLACK)
                lcd.blit(LCD_WIDTH // 2, LCD_HEIGHT // 2, 16, 15, f)
                lcd.swap()
                sleep_ms(200)
    except Exception as e:
        print("Sprite demo skipped:", e)

    # Demo 3: live readout loop (touch / battery / IMU)
    angle = 0
    while True:
        lcd.fill_screen(COLOR_BLACK)

        x, y = inp.point
        if x != 0 or y != 0:
            lcd.draw_text(unit_x * 6, unit_y * 3, "Touch: X=%d Y=%d" % (x, y), COLOR_WHITE)
            lcd.draw_text(
                unit_x * 6,
                unit_y * 5,
                "Bat: %d%% %dmV" % (bat.percentage, bat.voltage),
                COLOR_WHITE,
            )
            inp.reset()

        if qmi:
            ax, ay, az, gx, gy, gz, _ = qmi.read_xyz()
            lcd.draw_text(
                int(unit_x * 4.5), unit_y * 6,
                "Acc: X=%4.1f Y=%4.1f Z=%4.1f" % (ax, ay, az), COLOR_WHITE,
            )
            lcd.draw_text(
                int(unit_x * 4.5), unit_y * 18,
                "Gyro: X=%4.1f Y=%4.1f Z=%4.1f" % (gx, gy, gz), COLOR_WHITE,
            )

        lcd.draw_circle(unit_x * 12, unit_y * 12, 30 + (angle % 10), COLOR_CYAN)
        lcd.draw_line(
            unit_x * 12, unit_y * 12,
            unit_x * 12 + (angle % 40) - 20, unit_y * 12 + (angle % 30) - 15,
            COLOR_YELLOW,
        )

        lcd.swap()
        angle += 1


main()
