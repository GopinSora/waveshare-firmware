# Flash the Sora Desk Tool — drag & drop (no serial, no Thonny)

Two files, two drags. This replaces the whole app + firmware in one go and
never touches the serial port (which kept wedging).

## Steps

1. **Enter BOOTSEL:** unplug the board. Hold the **BOOT** button, plug in USB,
   release BOOT. A USB drive named **`RP2350`** appears in File Explorer.

2. **Erase old files:** drag **`flash_nuke.uf2`** onto the `RP2350` drive.
   The board wipes its filesystem and pops back into BOOTSEL (the `RP2350`
   drive reappears after a second). *This step is required once — it removes the
   old `.py` files that would otherwise override the new built-in app.*

3. **Install the app:** drag **`SoraDeskTool-RP2350-3.49.uf2`** onto the
   `RP2350` drive. The board reboots into the robot splash and the menu.

Done. The entire app is baked into that second UF2, so there's nothing else to
copy.

## Files here

| File | What it is |
|---|---|
| `flash_nuke.uf2` | Erases the board's filesystem (run first, once) |
| `SoraDeskTool-RP2350-3.49.uf2` | The firmware + all apps frozen in (run second) |
| `Waveshare-RP2350-Touch-LCD-3.49.uf2` | Original stock MicroPython (if you ever want to revert) |
| `board-files/` | The app source `.py` (what got frozen into the UF2) |
| `pc-agent/pc_agent.py` | Run on your PC for the PC MONITOR app (`pip install pyserial psutil`) |

## After flashing — first things to check
- Tap a box → opens that app. NEXT/PREV page through the menu.
- Top bar shows time + battery %. Tap it for the system panel.
- Run on battery: tap the power button, it should **stay on**. Hold it ~1.5 s to power off.
- **Record a voice memo and play it back** — tell me if it sounds full or thin.
- If the screen is upside down or rotates wrong: Settings → Calibrate Tilt.
- If the charge icon is backwards: Settings → Charge Fix.

## To change the app later
Edit files in `board-files/`, rebuild the firmware (see `../SESSION-NOTES.md`
section 1), and re-drag just `SoraDeskTool-RP2350-3.49.uf2` (no need to re-nuke
unless you copied files onto the filesystem again).
