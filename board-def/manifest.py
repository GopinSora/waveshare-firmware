# Frozen manifest for the Waveshare RP2350-Touch-LCD-3.49 build.
# Bakes the whole Sora Desk Tool app into the firmware so it ships inside the
# UF2 (drag-and-drop via BOOTSEL) instead of needing a serial file copy.
# CRITICAL: pull in the port's default frozen modules (_boot.py + rp2.py).
# Our original manifest REPLACED the default instead of extending it, which
# dropped _boot.py (mounts the internal flash filesystem via rp2.Flash) and the
# rp2.py wrapper. Result: `import rp2` failed, the lfs2 was never mounted, and
# every write to /config.txt failed with ENODEV -> NO settings ever persisted.
# This include restores them; our app files are frozen on top.
include("$(PORT_DIR)/boards/manifest.py")

SRC = "/mnt/c/Users/gopin/Desktop/IMPORTANT/Waveshare-firmware/Waveshare-master/flash/board-files"

freeze(SRC, (
    "boot.py",
    "main.py",
    "gfx.py",
    "ui.py",
    "inputs.py",
    "orient.py",
    "power.py",
    "config.py",
    "splash.py",
    "wallpaper.py",
    "games.py",
    "alarm.py",
    "settings.py",
    "recorder.py",
    "pcmon.py",
    "macropad.py",
    "musicapp.py",
    "player.py",
    "game.py",
    "tiltgame.py",
    "snake.py",
    "runner.py",
    "level.py",
    "clockapp.py",
    "beeper.py",
    "es8311.py",
    "pcf85063a.py",
    "fontdata.py",
    "frames.py",
    "lcd.py",
    "touch.py",
    "battery.py",
    "qmi.py",
    "sd.py",
    "sdcard.py",
    "usb/device/__init__.py",
    "usb/device/core.py",
    "usb/device/hid.py",
    "usb/device/keyboard.py",
))
