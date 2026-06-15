# boot.py — runs automatically before main.py, as early as possible.
#
# CRITICAL: this board has a soft power latch. Pressing the power button
# momentarily powers VSYS; the firmware must immediately drive SYS_EN
# (GPIO39, active-high) high to hold the VBAT->VSYS MOSFET on. Without this,
# the board powers off the instant you release the button on battery.
from machine import Pin

# Keep a module-global reference so the pin object is never garbage collected.
sys_en = Pin(39, Pin.OUT, value=1)
