# Sora Desk Tool — Session Notes & Handoff

Project: turn a **Waveshare RP2350-Touch-LCD-3.49** (640×172 AMOLED bar, RP2350B)
into a multi-app "desk tool" running MicroPython. This file is the running
record so work can continue in a new session.

Repo root: `C:\Users\gopin\Downloads\Waveshare-master\Waveshare-master`
Board on USB: **COM20** (VID 0x2E8A). COM3/COM4 are the PC's Bluetooth, ignore.

---

## 1. How to flash (CURRENT, reliable method — drag & drop)

The serial file-copy kept wedging the USB, so the whole app is now **frozen into
the firmware UF2**. Flashing is two BOOTSEL drag-drops:

1. Hold **BOOT**, plug USB (or press RESET while holding BOOT) → a drive `RP2350` appears.
2. Drag **`flash/flash_nuke.uf2`** onto it. Board erases its filesystem and
   re-enters BOOTSEL. *(Needed because filesystem .py files override frozen ones.)*
3. Drag **`flash/SoraDeskTool-RP2350-3.49.uf2`** onto it. Board reboots into the app.

That's it — no serial, no Thonny. Everything (all apps + fixes) is inside that UF2.

### Rebuilding the firmware (after editing any `flash/board-files/*.py`)
```
wsl -d Ubuntu -e bash -c 'cd ~/waveshare-build/micropython/ports/rp2 && \
  export PATH=$HOME/waveshare-build/arm-toolchain/bin:$PATH && \
  make BOARD=WAVESHARE_RP2350_TOUCH_LCD_349 \
  USER_C_MODULES=$HOME/waveshare-build/modules/waveshare_modules.cmake -j12 && \
  cp build-WAVESHARE_RP2350_TOUCH_LCD_349/firmware.uf2 \
  "/mnt/c/Users/gopin/Downloads/Waveshare-master/Waveshare-master/flash/SoraDeskTool-RP2350-3.49.uf2"'
```
The frozen file list is `board-def/manifest.py` (also copied into the WSL board dir).
After a rebuild the user only needs to re-drag the new firmware UF2 (no re-nuke
needed unless they put files on the filesystem again).

### Serial copy (fallback for quick single-file tweaks — FRAGILE)
`cd flash/board-files && python -m mpremote connect COM20 cp <file.py> : + reset`
- Works best right after a fresh replug. Runs ONE command, no probe after.
- If it times out it WEDGES the USB → needs physical replug. `flash/test/push.py`
  (base64 chunks) and `flash/test/flash_one.py` are alternate uploaders but also
  wedge-prone. **Prefer the frozen UF2.**

---

## 2. Hardware pin map (VERIFIED from the schematic PDF)

Schematic: https://www.waveshare.net/w/upload/1/1e/RP2350-Touch-LCD-3.49.pdf

| Function | Pins |
|---|---|
| LCD (QSPI via PIO0) | CS 25, SCLK 20, D0–3 = 21–24, RST 34, TE 35, BL_EN 37, LCD_BL 36 |
| Touch (AXS15231B, i2c0 0x3B) | SDA 32, SCL 33, INT 11 |
| IMU QMI8658 (i2c1 0x6A) | SDA 6, SCL 7, INT1 8, INT2 9 |
| RTC PCF85063A (i2c1 0x51) | shared 6/7 |
| Audio ES8311 (i2c1 0x18) | I2S: DOUT/DSDIN 1, DIN/DSOUT 2, MCLK 3, BCLK 4, LRCK 5; amp NS4150B enable (NS_MODE) = GPIO 0 |
| SD (spi1) | SCK 26, MOSI 27, MISO 28, CS 31, D1 29, D2 30 |
| **Battery ADC** | **GPIO40 (ADC0), divider R3 200K / R15 100K = ÷3** |
| **Power latch SYS_EN** | **GPIO39, drive HIGH to stay on (battery)** |
| **Power button SYS_OUT** | **GPIO38, low = pressed** |
| **Charge status BAT_STAT** | **GPIO47 (open-drain, low = charging)** |
| Free expansion pads | GPIO 12–19 (J6), 41–46 + 6/7 (J3) |

---

## 3. Bugs fixed (root causes)

1. **Board died when power button released (on battery)** — soft power latch:
   firmware must hold SYS_EN (GPIO39) high. Fixed in `boot.py` (runs first).
   Hold power button ~1.5 s → `power.power_off()` drops the latch.
2. **Battery read 0%** — C driver `battery.c` multiplies ADC by 2, but the real
   divider is ÷3. `power.py` reads RAW adc and scales ×3. Verified: 4.25 V/100%.
3. **Touch opened the wrong option / nothing clicked** — two causes:
   (a) polled touch returned a stale first sample → reverted everything to the
   IRQ touch (`Touch.point`); (b) the touch chip pulses its IRQ several times per
   press → added a global 320 ms debounce in `ui.get_tap`.
4. **NEXT skipped straight to the last page** — same multi-IRQ issue; debounce fixed it.
5. **Settings crashed `int has no len()`** — missing `inp` arg in `ui.pick(...)`.
6. **Mirrored text** — the landscape→framebuffer transform was a transpose
   (a reflection). `gfx.py` now does a true 90° rotation; `touch_phys` matches.
7. **Laggy notification / jittery rotation** — auto-rotate flickered near the
   tilt threshold. `orient.py` now needs a clear tilt held 0.7 s and samples the
   IMU ≤5×/s (sticky). Stray touches flushed via `ui.flush`.
8. **draw_rect double color-convert, touch wrong-bus, brightness no-op, PIO SM
   claim for I2S** — fixed in the C drivers earlier (see `RP2350-Touch-LCD-3.49/src`).
9. **MP3 playback** — added `waveshare_mp3` C module (minimp3) to firmware;
   needs PICO_STACK_SIZE=0x4000 (patched in WSL `ports/rp2/CMakeLists.txt`).

---

## 4. The apps (`flash/board-files/`)

Shell: `boot.py` (power latch) → `main.py` (robot splash → status bar + box-grid
launcher, 2 pages × 4 boxes + Next/Prev, pull-down system shade on the top bar,
idle standby clock that wakes on touch/motion, charge animation, low-batt warn).

Apps: **musicapp** (MP3+WAV, visualizer), **pcmon** (device-manager PC monitor,
needs `flash/pc-agent/pc_agent.py` running on PC), **macropad** (USB HID keyboard),
**recorder** (retro tape UI: big REC button, spinning reels, VU meter, TAPES library),
**game** (breakout), **tiltgame** (marble maze), **level** (spirit level),
**clockapp** (7-seg + alarm + pomodoro), **settings** (brightness, rotation,
mic gain, music vol, calibrate tilt, charge-fix, SD, about).

Support: `gfx` (rotated draw + 5×8 font + circles), `ui` (status bar, boxes,
pick list, slider, shade, toast — all IRQ-tap), `orient` (sticky gyro rotation),
`power` (battery/charge/button), `config` (/config.txt), `inputs` (Pointer — now
mostly unused), plus the C-module Python wrappers (lcd, touch, battery, qmi, sd,
es8311, pcf85063a, beeper, player, fontdata, frames) and `usb/device/*` (HID).

---

## 5. OPEN ISSUES / TODO for next session

- [ ] **MIC QUALITY — unverified.** User reported "only high notes / thin". Latest
  `es8311.mic_setup` moves gain to the analog PGA and removes the ADC high-pass
  (REG1B=0, digital vol 0xC0 to avoid clipping). NEEDS the user to record + play
  back and report. If still thin, suspect I2S RX sample alignment (try 32-bit RX
  → take high 16 bits) or codec ADC channel slot.
- [ ] **Charge polarity guess.** BAT_STAT (GPIO47) assumed low=charging. If the
  charge icon shows backwards, Settings → Charge Fix toggles `config 'chginv'`.
- [ ] **Rotation axis guess.** Auto-rotate default `rotaxis=0`. If it flips the
  wrong way / not at all, Settings → Calibrate Tilt cycles axis+invert. Could be
  made smarter (pick the in-plane gravity axis automatically).
- [ ] **USB-connect animation edge.** `splash.usb_connect` pulses from "left";
  may be the wrong physical edge (USB-C location vs landscape). `config 'usbedge'`.
- [ ] Verify all apps end-to-end on the frozen build (music visualizer, pcmon
  with the PC agent, macropad HID, game/tilt/level).
- [ ] Possibly freeze fixes the serial-wedge pain entirely; if more serial work is
  needed, add a "safe mode" (hold power button at boot → skip main → stay at REPL).

---

## 6. Build environment (WSL Ubuntu)

`~/waveshare-build/`:
- `arm-toolchain/` — standalone ARM GCC (no sudo).
- `micropython/` — pinned to commit `27544a2d81` (v1.27.0-preview.388).
  - `ports/rp2/boards/WAVESHARE_RP2350_TOUCH_LCD_349/` — custom RP2350B board def
    (48 GPIOs, 16MB flash, manifest.py for frozen apps). Source of truth in repo
    `board-def/` (copy into WSL after edits).
  - `ports/rp2/CMakeLists.txt` — PICO_STACK_SIZE patched to 0x4000 (re-patch if
    micropython updated).
- `modules/` — waveshare C user modules (lcd, touch, qmi, sd, battery, mp3).
  Source in repo `RP2350-Touch-LCD-3.49/src/MicroPython/`.
- `flash_nuke/` — flash_nuke build (source in repo `flash/flash_nuke_src/`).

Outputs land in repo `flash/`:
- `SoraDeskTool-RP2350-3.49.uf2` — the app firmware (frozen).
- `flash_nuke.uf2` — filesystem eraser.
- `Waveshare-RP2350-Touch-LCD-3.49.uf2` — original stock firmware (untouched).

Tools on the PC: Python 3.12 + `mpremote`, `pdfplumber` (read the schematic),
`pyserial`+`psutil` (for the PC monitor agent).
