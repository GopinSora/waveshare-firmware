# smoke-test the round-5 code + write a test wallpaper and show it
import gc
print("mem:", gc.mem_free())
import musicapp
print("music UI new:", hasattr(musicapp, "_draw_np_all"), hasattr(musicapp, "_zone_np"))
import clockapp
print("clock render:", hasattr(clockapp, "render"))
import wallpaper

import player
player.mount_sd()
NW, NH = 172, 640
RED, GREEN, BLUE, WHITE = 0xE0, 0x1C, 0x03, 0xFF
# landscape quadrants -> native, non-flip: native(i,j) <- landscape(639-j, i)
with open("/sd/wallpaper.raw", "wb") as f:
    for j in range(NH):
        left = (639 - j) < 320
        top_c = RED if left else GREEN
        bot_c = BLUE if left else WHITE
        f.write(bytes([top_c]) * 86 + bytes([bot_c]) * (NW - 86))
import os
print("wallpaper.raw bytes:", os.stat("/sd/wallpaper.raw")[6])

from lcd import LCD
import waveshare_lcd as wl
lcd = LCD()
wl.set_backlight_level(80)
wallpaper._buf = None
wallpaper._checked = False
wallpaper._have = False
print("wallpaper.draw:", wallpaper.draw(lcd))
lcd.swap()
print("DONE - screen now shows 4 colour quadrants (orientation test)")
