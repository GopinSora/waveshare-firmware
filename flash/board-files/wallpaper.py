# wallpaper.py — optional launcher background image from the SD card.
#
# File: /sd/wallpaper.raw = the NATIVE 172x640 framebuffer as 8-bit RGB332
# (1 byte/pixel, 110080 bytes), produced on the PC by tools/make_wallpaper.py.
# Loaded lazily and freed while an app runs (it's 110 KB of RAM).
import waveshare_lcd as wl

PATH = "/sd/wallpaper.raw"
NW, NH = 172, 640          # native framebuffer (portrait)
_SIZE = NW * NH            # 110080
_buf = None
_checked = False
_have = False


def _load():
    global _buf, _have, _checked
    if _buf is not None:
        return True
    try:
        import player

        player.mount_sd()
        import os

        if os.stat(PATH)[6] >= _SIZE:
            with open(PATH, "rb") as f:
                _buf = f.read(_SIZE)
            _have = True
    except Exception:
        _buf = None
    _checked = True
    return _buf is not None


def available():
    """True if a wallpaper is present (SD checked once, result cached)."""
    if not _checked:
        _load()
    return _have


def draw(lcd):
    """Blit the wallpaper as the background. Returns False if none."""
    if _load():
        wl.blit(0, 0, NW, NH, _buf)
        return True
    return False


def free():
    """Release the 110 KB buffer (call before launching an app)."""
    global _buf
    if _buf is not None:
        _buf = None
        import gc

        gc.collect()
