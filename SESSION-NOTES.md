# Sora Desk Tool — Session Notes & Handoff

Project: turn a **Waveshare RP2350-Touch-LCD-3.49** (640×172 AMOLED bar, RP2350B)
into a multi-app "desk tool" running MicroPython. This file is the running
record so work can continue in a new session.

Repo root: `C:\Users\gopin\Desktop\IMPORTANT\Waveshare-firmware\Waveshare-master`
(moved here from `Downloads`, and is now its OWN dedicated git repo — the first
commit is "Baseline", fixes follow. It used to sit untracked inside the giant
`C:\Users\gopin` home-dir repo.)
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
  "/mnt/c/Users/gopin/Desktop/IMPORTANT/Waveshare-firmware/Waveshare-master/flash/SoraDeskTool-RP2350-3.49.uf2"'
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
   needs PICO_STACK_SIZE>=0x4000 (now 0x8000, patched in WSL `ports/rp2/CMakeLists.txt`).
10. **Power button only worked at the launcher** — holding it while an app
    (e.g. Settings) was open did nothing; only `main`'s loop polled it. Added a
    global `machine.Timer` watchdog in `power.py` (`start_watchdog`, kicked off
    from `boot.py`) that powers off on a ~1.7 s hold from ANY app. It also
    re-asserts the latch on release so a USB power-off attempt can't leave the
    latch low (which would have killed the board on a later unplug).
11. **Settings text overlapped** — old `ui.pick` list rows were too short for a
    size-2 label + sub line. Settings AND the recorder tape list now use the new
    `ui.box_pick` (launcher-style box grid: label strip + big value + sub).
12. **Music volume didn't persist** — `musicapp` never read `config 'vol'`. It
    now applies the saved volume on start and writes it back on each +/- tap.
    (Brightness + mic already persisted via `/config.txt`; they only reset if you
    re-drag `flash_nuke.uf2`, which wipes the filesystem.)
13. **Mic too sensitive** — `es8311.mic_setup` re-tuned: gentler analog PGA (0..6)
    + ADC analog scale (0..4) and a sub-0 dB ADC digital volume `0xA0 + gain*3`.
    Default `mic` gain lowered 8 -> 4.
14. **Recorder** — added an on-screen keyboard (`ui.text_input`) so tapes can be
    RENAMEd (PLAY | RENAME | DELETE), tape list is box-style, landing redrawn.

**Round 2 (2026-06-15, after the first on-hardware test):**
15. **Auto-rotate never fired** — `orient.current` read a single hard-coded accel
    axis (`rotaxis`, default 0) that was the wrong one. Now it auto-picks the
    in-plane axis (X or Y) that actually has gravity, so it works without manual
    Calibrate. (Accel C module returns m/s^2 — the `/9.807` was correct.)
16. **Reboot after using the shade then tapping** — strongly suspected the global
    power Timer callback overflowing the 0x4000 C stack when it fired on top of
    deep code. Mitigations: bumped PICO_STACK_SIZE to 0x8000, and made `_watch`
    fully try/except-guarded with NO continuous latch writes (only acts on a
    confirmed long-press). ALSO: stale `.py` on the lfs would shadow the frozen
    fixes and mix old/new code — so a CLEAN two-step flash (nuke + firmware) is
    required; "don't re-nuke" from round 1 was wrong advice.
17. **Charging not shown / 100% on USB** — `power.status` now treats vv>4.20 as
    external power (was 4.23), and `ui._batt_icon` ANIMATES a charge sweep while
    charging; `main.home` refreshes the bar ~5x/s while charging so it's smooth.
18. **Time wrong / unsettable** — added Settings -> SET TIME (`_set_time`): a
    5-field YEAR/MON/DAY/HOUR/MIN setter that writes the PCF85063A RTC.
19. **Brightness "not saved"** — `config.set` writes `/config.txt` correctly; the
    likely cause was old shadowing `.py` (see #16). Verify after a clean flash.

**Round 3 (2026-06-15, debugged live over serial — THE big one):**
20. **REAL root cause of "nothing persists": the internal filesystem was never
    mounted.** Our custom `manifest.py` REPLACED the port's default manifest
    instead of extending it, dropping the frozen `_boot.py` (mounts lfs2 via
    `rp2.Flash()`) and `rp2.py`. So `import rp2` failed and EVERY write to `/`
    returned `OSError(19) ENODEV` — `config.set`/alarm/level all silently failed.
    FIX: add `include("$(PORT_DIR)/boards/manifest.py")` to manifest.py (top).
    Verified live: `rp2` imports, `/` mounts, `/config.txt` write+readback works.
21. **Build gotcha:** changing a board's `manifest.py` does NOT trigger a
    re-freeze on an incremental `make` (cmake caches it; .mpy stayed stale-dated).
    Must `rm -rf build-WAVESHARE_RP2350_TOUCH_LCD_349` then rebuild. After the
    clean build firmware.elf text grew +14 KB and the UF2 went 852 KB -> 880 KB.
22. **Flash gotcha (soft power latch):** doing the two-step nuke+firmware flash
    via `mpremote bootloader` (software BOOTSEL) POWERED THE BOARD OFF mid-way —
    BOOTSEL/flash_nuke don't hold SYS_EN, so the latch collapsed across the
    reset cycle. Do SINGLE-cycle flashes; if it dies, user holds BOOT + replug
    (physical BOOTSEL) and we copy ONE uf2. flash_nuke here also does NOT
    re-enter BOOTSEL (it resets into the existing app) and did NOT actually clear
    the lfs — the stale .py were still there once the FS finally mounted.
23. **Stale .py on the lfs were shadowing the frozen fixes** (and were the likely
    reboot cause). Once the FS mounted, `os.listdir('/')` showed old main.py,
    ui.py, etc. Wiped with `flash/test/wipe_fs.py`; verified the frozen new code
    runs (`ui.box_pick`/`ui.text_input` present, no `.py` left on `/`).
24. **RTC** was unset (`lost_power`, year 2000). Set live to the PC clock; the
    new Settings -> SET TIME keeps it adjustable. `flash/test/diag.py` dumps
    FS/config/RTC/accel/charge state in one shot — handy for the next session.

**Round 4 (2026-06-15, live-debugged the MP3 hang):**
25. **"MP3 hangs the whole system after ~10 s" = RAM exhaustion.** Reproduced
    over serial (`flash/test/music_diag*.py`): with the display loop, free RAM
    fell ~35 KB/s and hung at ~10 s; without display only ~4 KB/s. Root cause:
    `lcd.py` did `from waveshare_lcd import <fn>` INSIDE every method, so the
    ~900 `fill_rect`/s during the visualizer re-ran the import machinery and
    generated the garbage. FIX: import the C funcs ONCE at module top in
    `lcd.py` (also `touch.py` — was importing inside the IRQ! — and `qmi.py`).
    After the fix RAM falls only ~5 KB/s and plays 18 s with NO hang. Also added
    `gc.collect()` every 1 s in `musicapp._play` as a safety net for long songs.
26. **Music volume glitched** — was `config.set('vol')` on every +/- tap (a flash
    write mid-playback). Now saved once on exit of the music app.
27. **Charging showed with no USB** — the `vv>4.20` heuristic falsely flagged a
    full battery. Reverted to the BAT_STAT charger line only (GPIO47 low=charging).
28. **Removed the notification shade** (user asked; was buggy) — dropped the
    status-bar tap handler in `main.home` and the pull-tab hint in `ui.status_bar`.
29. **Brightness didn't apply everywhere** — `main.launch` now sets the backlight
    from config BEFORE `app.run` (not just after); `clockapp` no longer manages
    its own brightness (it used `get_backlight_level` + tap-to-dim) and respects
    `config 'bright'`.
30. **Clock UI redesigned** — shrunk the 7-seg block, added framed ALARM /
    POMODORO buttons, centered date + back "<", removed tap-to-dim. Battery now
    via `power.status()` (the C `bat.percentage` uses the wrong /2 divider).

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

- [ ] **MIC LEVEL — re-tuned, unverified.** Was "too sensitive" (clips / picks up
  the whole room). `es8311.mic_setup` now: analog PGA `0x14=0x10|(g*6//10)`,
  analog scale `0x16=g*4//10`, ADC digital vol `0x17=0xA0+g*3` (~-15.5 dB at g=0
  .. ~-0.5 dB at g=10); default gain 8 -> 4. NEEDS a record + playback check. If
  now too QUIET, raise MIC GAIN in Settings or bump the `0x17` base. HPF is still
  off (REG1B=0) so lows are kept; if thin again revisit I2S RX alignment.
- [ ] **Verify the new shell bits on hardware:** global power-off hold from inside
  an app (battery), Settings box menu + value persistence, recorder RENAME
  keyboard + box tape list. All written but not yet run on the board.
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
  - `ports/rp2/CMakeLists.txt` — PICO_STACK_SIZE patched to **0x8000** (was 0x4000
    for MP3; bumped 2026-06-15 to give headroom so the always-on power-button
    Timer callback can't overflow the C stack on top of deep code). Re-patch if
    micropython updated.
- `modules/` — waveshare C user modules (lcd, touch, qmi, sd, battery, mp3).
  Source in repo `RP2350-Touch-LCD-3.49/src/MicroPython/`.
- `flash_nuke/` — flash_nuke build (source in repo `flash/flash_nuke_src/`).

Outputs land in repo `flash/`:
- `SoraDeskTool-RP2350-3.49.uf2` — the app firmware (frozen).
- `flash_nuke.uf2` — filesystem eraser.
- `Waveshare-RP2350-Touch-LCD-3.49.uf2` — original stock firmware (untouched).

Tools on the PC: Python 3.12 + `mpremote`, `pdfplumber` (read the schematic),
`pyserial`+`psutil` (for the PC monitor agent).
