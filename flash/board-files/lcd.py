# LCD wrapper for the Waveshare RP2350 Touch LCD.
#
# IMPORTANT: the C functions are imported ONCE here at module load. The old
# version did `from waveshare_lcd import fill_rect` INSIDE every method, so each
# of the ~900 fill_rect calls/sec during music re-ran the import machinery and
# generated garbage (~30 KB/s) -> RAM exhausted -> the whole system hung after
# ~10 s. Importing once removes that and speeds up all drawing.
from waveshare_lcd import (
    init as _init,
    blit as _blit,
    draw_pixel as _draw_pixel,
    fill_screen as _fill_screen,
    set_font as _set_font,
    swap as _swap,
    draw_text as _draw_text,
    fill_rect as _fill_rect,
    draw_rect as _draw_rect,
    fill_circle as _fill_circle,
    draw_circle as _draw_circle,
    draw_line as _draw_line,
    fill_triangle as _fill_triangle,
)


class LCD:
    """LCD class for Waveshare RP2350 Touch LCD"""

    def __init__(self):
        _init()

    def blit(self, x, y, w, h, data):
        _blit(x, y, w, h, data)

    def draw_pixel(self, x, y, color):
        _draw_pixel(x, y, color)

    def fill_screen(self, color):
        _fill_screen(color)

    def set_font(self, font):
        _set_font(font)

    def swap(self):
        _swap()

    def draw_text(self, x, y, text, color):
        _draw_text(x, y, text, color)

    def fill_rect(self, x, y, w, h, color):
        _fill_rect(x, y, w, h, color)

    def draw_rect(self, x, y, w, h, color):
        _draw_rect(x, y, w, h, color)

    def fill_circle(self, x, y, r, color):
        _fill_circle(x, y, r, color)

    def draw_circle(self, x, y, r, color):
        _draw_circle(x, y, r, color)

    def draw_line(self, x1, y1, x2, y2, color):
        _draw_line(x1, y1, x2, y2, color)

    def fill_triangle(self, x1, y1, x2, y2, x3, y3, color):
        _fill_triangle(x1, y1, x2, y2, x3, y3, color)
