# CMake file for Waveshare RP2350-Touch-LCD-3.49

# RP2350B package: 48 GPIOs (SD CS on 31, touch I2C on 32/33, battery ADC on 40)
set(PICO_NUM_GPIOS 48)

# No official pico-sdk board header; use the vendor header in this directory
list(APPEND PICO_BOARD_HEADER_DIRS ${MICROPY_BOARD_DIR})
set(PICO_BOARD "waveshare_rp2350_touch_lcd_349")

# Freeze the Sora Desk Tool app into the firmware (drag-and-drop deploy)
set(MICROPY_FROZEN_MANIFEST ${MICROPY_BOARD_DIR}/manifest.py)
