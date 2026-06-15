# Sora Desk Tool — Waveshare RP2350‑Touch‑LCD‑3.49 firmware

Custom **MicroPython** firmware that turns the
[Waveshare RP2350‑Touch‑LCD‑3.49](https://www.waveshare.com/wiki/RP2350-Touch-LCD-3.49)
(a 640×172 AMOLED "bar" touch display on an RP2350B) into a multi‑app **desk
tool** — music player, games, voice recorder, clock/alarm, live PC monitor, USB
macro pad, spirit level and more.

The whole app is **frozen into the firmware UF2**, so flashing is a single
drag‑and‑drop — no Thonny, no serial file copy.

---

## ✨ Features

| Tile | What it does |
|---|---|
| **MUSIC** | Plays **MP3** (minimp3) and 16‑bit **WAV** from the SD card. Big, separated transport — `VOL‑ / bar / VOL+` row and `PREV / PAUSE / NEXT` row. |
| **GAMES** | Sub‑menu: **Breakout** and a tilt **Maze** (more are one line to add in `games.py`). |
| **RECORDER** | Records the onboard mic to 16 kHz mono WAV on the SD. Level meter, big STOP, and a recordings list with **play / rename (on‑screen keyboard) / delete**. |
| **CLOCK** | 7‑segment clock (12 or 24 h), **alarm** and **pomodoro** timer. |
| **PC MON** | Live CPU / RAM / GPU / network / disk from your PC (needs the tiny [PC agent](#-pc-monitor-agent)). Also **auto‑sets the device clock** from the PC. |
| **MACRO** | The board becomes a real **USB HID keyboard** — 8 touch buttons send Copy/Paste/Undo/Snip/media keys to the PC. |
| **LEVEL** | Spirit level using the onboard IMU. |
| **SETTINGS** | Brightness, rotation, **set time**, **12/24 h**, mic gain, music volume, tilt calibration, charge‑polarity fix, SD info, about. |

Plus a system shell: robot splash, optional **SD‑card wallpaper** on start, a
3‑tile paged launcher, idle standby clock, charge animation, low‑battery warning,
auto‑rotate (gyro), a soft power button, and a **global alarm** that rings from
any screen.

---

## 🚀 Quick start — flash the prebuilt firmware

Everything you need is in [`flash/`](flash). No toolchain required.

1. **Enter the bootloader:** hold the **BOOT** button while plugging in USB (or
   hold BOOT and tap RESET). A USB drive named **`RP2350`** appears.
2. **First time / clean install — wipe the filesystem:** drag
   [`flash/flash_nuke.uf2`](flash/flash_nuke.uf2) onto the `RP2350` drive. The
   board erases its internal filesystem and returns to the bootloader.
3. **Flash the app:** drag
   [`flash/SoraDeskTool-RP2350-3.49.uf2`](flash/SoraDeskTool-RP2350-3.49.uf2)
   onto the drive. The board reboots into the launcher.

> **Why the nuke step?** Files on the board's internal filesystem *shadow* the
> frozen firmware. A clean install guarantees you run the frozen code. After
> that, re‑flashing the app alone is enough (your `config.txt` / `alarm.cfg`
> are preserved).

> **Tip:** put MP3/WAV files in the SD root or `/sd/music`. Recordings go to
> `/sd/rec`.

---

## 🧰 Hardware pin map

Verified from the [schematic](https://www.waveshare.net/w/upload/1/1e/RP2350-Touch-LCD-3.49.pdf).

| Function | Pins |
|---|---|
| LCD (AXS15231B, QSPI via PIO0) | CS 25, SCLK 20, D0–3 = 21–24, RST 34, TE 35, BL_EN 37, LCD_BL 36 |
| Touch (i2c0, addr 0x3B) | SDA 32, SCL 33, INT 11 |
| IMU QMI8658 (i2c1, 0x6A) | SDA 6, SCL 7, INT1 8, INT2 9 |
| RTC PCF85063A (i2c1, 0x51) | shared 6/7 |
| Audio ES8311 (i2c1, 0x18) | I2S: DOUT 1, DIN 2, MCLK 3, BCLK 4, LRCK 5; amp enable = GPIO 0 |
| SD (spi1) | SCK 26, MOSI 27, MISO 28, CS 31 |
| Battery ADC | GPIO40 (ADC0), divider ÷3 |
| Power latch `SYS_EN` | GPIO39, drive **high** to stay on (battery) |
| Power button `SYS_OUT` | GPIO38, low = pressed (hold ~1.5 s = power off) |
| Charge status `BAT_STAT` | GPIO47 (open‑drain, low = charging) |

---

## 🖥️ PC Monitor agent

The **PC MON** tile shows live stats streamed from your PC, and uses the same
connection to **set the device clock**.

```bash
pip install pyserial psutil
python flash/pc-agent/pc_agent.py
```

Then open **PC MON** on the device. The agent auto‑finds the board (USB VID
`0x2E8A`), streams CPU/RAM/GPU/net/disk twice a second, and sends the PC's
date/time on connect so the RTC is set automatically. (NVIDIA GPU load needs
`nvidia-smi` on `PATH`; otherwise it shows the GPU name only.)

---

## 🖼️ Wallpaper (optional)

Show a photo as the boot splash background. Convert any image to the panel's
native format and copy it to the SD card root as `wallpaper.raw`:

```bash
pip install pillow
python tools/make_wallpaper.py myphoto.jpg wallpaper.raw
# add --flip if it comes out upside down
```

`make_wallpaper.py` cover‑fits the image to 640×172, rotates it into the panel's
native 172×640 orientation and reduces it to 8‑bit RGB332 (110,080 bytes).

---

## 🔨 Build from source

The firmware is built with MicroPython on Linux / WSL.

**One‑time setup** (`~/waveshare-build/`):

- a standalone ARM GCC toolchain in `arm-toolchain/`,
- a MicroPython clone (pinned to `v1.27.0‑preview`, commit `27544a2d81`),
- the custom board definition from [`board-def/`](board-def) copied to
  `micropython/ports/rp2/boards/WAVESHARE_RP2350_TOUCH_LCD_349/`,
- the C user‑modules from
  [`RP2350-Touch-LCD-3.49/src/MicroPython/`](RP2350-Touch-LCD-3.49/src/MicroPython)
  copied to `~/waveshare-build/modules/`,
- a patch raising `PICO_STACK_SIZE` to `0x8000` in
  `ports/rp2/CMakeLists.txt` (headroom for the MP3 decoder + the alarm timer).

> The board definition **must** `include("$(PORT_DIR)/boards/manifest.py")` so
> the port's `_boot.py` (mounts the lfs2 filesystem) and `rp2.py` are frozen —
> without them the internal filesystem never mounts and no settings persist.

**Build:**

```bash
cd ~/waveshare-build/micropython/ports/rp2
export PATH=$HOME/waveshare-build/arm-toolchain/bin:$PATH
make BOARD=WAVESHARE_RP2350_TOUCH_LCD_349 \
     USER_C_MODULES=$HOME/waveshare-build/modules/waveshare_modules.cmake -j12

cp build-WAVESHARE_RP2350_TOUCH_LCD_349/firmware.uf2 \
   <repo>/flash/SoraDeskTool-RP2350-3.49.uf2
```

> Changing the **manifest** (adding/removing frozen files) does not re‑freeze on
> an incremental build — `rm -rf build-WAVESHARE_RP2350_TOUCH_LCD_349` first.

---

## 📁 Repository layout

```
flash/
  SoraDeskTool-RP2350-3.49.uf2   ← the firmware (drag‑and‑drop)
  flash_nuke.uf2                 ← filesystem eraser
  board-files/                   ← all the MicroPython app sources (frozen)
    main.py        gfx.py  ui.py  config.py  power.py  orient.py
    musicapp.py    games.py  recorder.py  clockapp.py  alarm.py
    pcmon.py       macropad.py  level.py  settings.py  wallpaper.py
    lcd.py touch.py qmi.py es8311.py pcf85063a.py sd.py beeper.py ...
  pc-agent/pc_agent.py           ← PC‑side stats + clock agent
  test/                          ← serial diagnostics (diag.py, music_diag.py, ...)
board-def/                       ← custom RP2350B board definition + manifest
tools/make_wallpaper.py          ← image → wallpaper.raw converter
RP2350-Touch-LCD-3.49/src/       ← C user‑modules (lcd, touch, qmi, sd, mp3, ...)
SESSION-NOTES.md                 ← detailed build/flash notes and bug history
```

---

## ⚠️ Notes & known limitations

- **Brightness** maps 1–100 → panel `0x08..0xFF`, applied to every screen.
- **Charging** is read from the `BAT_STAT` line only; if the icon looks
  inverted, flip it in **Settings → Charge Fix**.
- **Auto‑rotate** picks the in‑plane accel axis automatically; **Calibrate Tilt**
  flips the direction if needed.
- **RTC persistence:** the clock keeps time while powered; surviving a full
  battery‑off depends on the board's RTC backup. Opening **PC MON** re‑syncs it
  from your PC automatically.
- **Alarm + music:** if the alarm fires *during* a song it's visual‑only (the
  audio codec can't be shared); everywhere else it beeps.

---

## License

The Waveshare driver sources under `RP2350-Touch-LCD-3.49/` retain their
original licensing. The Sora Desk Tool application code is provided as‑is for
personal use.
