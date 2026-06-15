# Flashing the Waveshare RP2350-Touch-LCD-3.49

This folder contains everything needed:

| Item | Purpose |
|---|---|
| `Waveshare-RP2350-Touch-LCD-3.49.uf2` | ORIGINAL prebuilt firmware (unmodified, as shipped in the repo) |
| `Waveshare-RP2350-Touch-LCD-3.49-bugfixed.uf2` | Rebuilt firmware: driver bug fixes + proper RP2350B board support (see below) |
| `board-files/` | Python files to copy onto the board — `main.py` is a launcher (clock + music player) |
| `test/` | Host-side helper scripts run via `mpremote run` (test tone generator, playback test) |

### What the bugfixed firmware changes

1. `set_backlight_level()` now actually changes panel brightness at runtime
   (before, it set a flag nothing ever read). `set_backlight_level(0)` turns
   the panel emission fully off.
2. `draw_rect()` outlines now render in the requested color (a double
   RGB565→RGB332 conversion previously corrupted the color, e.g. green → dark blue).
3. `Touch.reset()` no longer shuts down the IMU's I2C bus (it deinitialized
   the wrong bus, killing the QMI8658 until reboot).
4. The QMI8658 driver now initializes its own I2C bus, so `QMI()` works even
   if you never create `Touch()` first.
5. `battery.read()` returns 0 instead of 65535 when uninitialized.
6. The LCD driver claims its PIO state machines, so `machine.I2S` (audio)
   can coexist with the display.
7. Built as a proper **RP2350B** board (`WAVESHARE_RP2350_TOUCH_LCD_349`, see
   `board-def/` in the repo root): all 48 GPIOs usable from Python
   (`Pin(31)` SD CS, `Pin(40)` battery ADC...), 16MB flash (~14MB filesystem),
   and `sys.implementation` identifies the board by name. The original UF2 is
   an RP2350A `RPI_PICO2` build — Python code there cannot touch GPIO 30-47.

### Apps on the board

`main.py` shows a touch menu with two apps:
- **CLOCK** — big 7-segment clock backed by the onboard PCF85063A RTC chip.
  Tap left/right = dim/brighten, top-left corner = back to menu.
- **MUSIC** — WAV player: ES8311 codec + NS4150B amp, speaker on the MX1.25
  header. Plays 16-bit PCM WAV (22.05/32/44.1/48 kHz, mono or stereo) from
  the SD card root or `/music`. Touch: thirds = prev / play-pause / next,
  top strip = volume, top-left corner = exit. MP3 is not supported — convert
  with e.g. `ffmpeg -i song.mp3 -ar 44100 -sample_fmt s16 song.wav`.

## Step 1 — Flash the firmware (drag & drop)

1. Unplug the board from USB.
2. **Hold the BOOT button** on the board, plug in the USB cable, then release the button.
3. A USB drive named **`RP2350`** appears in File Explorer.
4. Copy `Waveshare-RP2350-Touch-LCD-3.49.uf2` onto that drive.
5. The board reboots automatically — it is now running MicroPython.

## Step 2 — Copy the demo files to the board

### Option A: Thonny (easiest, GUI)

1. Install [Thonny](https://thonny.org), open it.
2. Bottom-right corner → select interpreter: **MicroPython (RP2040/RP2350)** on its COM port (likely COM3 or COM4).
3. View → Files. In the top pane navigate to this `board-files` folder.
4. Select all 7 `.py` files → right-click → **Upload to /**.
5. Press the board's RESET button (or unplug/replug). The demo starts on its own.

### Option B: mpremote (command line)

```powershell
pip install mpremote
cd board-files
mpremote cp battery.py frames.py lcd.py main.py qmi.py sd.py touch.py :
mpremote reset
```

## What the demo does

- Static shapes + status screen (shows whether SD card and IMU were detected)
- Short sprite animation
- Live loop: touch coordinates, battery %, accelerometer/gyro readings

An SD card is **optional** — `main.py` keeps running without one (the original
Waveshare example exits if no card is inserted; this one doesn't).

## Going back / changing code

- Edit `main.py` on the board straight from Thonny — save and reset, that's the whole loop.
- To wipe MicroPython entirely: enter BOOT mode again and drop in any other UF2
  (e.g. `flash_nuke.uf2` or an Arduino build). Nothing here is permanent.
