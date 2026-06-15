#!/usr/bin/env python3
"""Convert an image into a wallpaper for the Waveshare RP2350-Touch-LCD-3.49.

Output: a raw file (172*640 = 110080 bytes, native 8-bit RGB332) that the board
blits as the launcher background. Copy it onto the SD card as `wallpaper.raw`
(it appears to the board as /sd/wallpaper.raw).

Usage:
    pip install pillow
    python make_wallpaper.py photo.jpg wallpaper.raw
    python make_wallpaper.py photo.jpg wallpaper.raw --flip   # if it's upside down

The image is resized/cropped to the 640x172 landscape screen, then rotated into
the panel's native 172x640 portrait orientation and reduced to RGB332.
"""
import sys

try:
    from PIL import Image
except ImportError:
    print("Pillow is required:  pip install pillow")
    sys.exit(1)

LW, LH = 640, 172  # landscape display
NW, NH = 172, 640  # native framebuffer (portrait)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flip = "--flip" in sys.argv[1:]
    if len(args) < 2:
        print("usage: make_wallpaper.py <input image> <output .raw> [--flip]")
        sys.exit(1)
    src, dst = args[0], args[1]

    img = Image.open(src).convert("RGB")
    # cover-fit to 640x172 (fill, center-crop)
    sw, sh = img.size
    scale = max(LW / sw, LH / sh)
    img = img.resize((max(LW, int(sw * scale)), max(LH, int(sh * scale))))
    w, h = img.size
    img = img.crop(((w - LW) // 2, (h - LH) // 2, (w - LW) // 2 + LW, (h - LH) // 2 + LH))
    px = img.load()

    out = bytearray(NW * NH)
    for j in range(NH):        # native row (0..639)
        for i in range(NW):    # native col (0..171)
            if flip:
                lx, ly = j, NW - 1 - i
            else:
                lx, ly = LW - 1 - j, i
            r, g, b = px[lx, ly]
            out[j * NW + i] = ((r >> 5) << 5) | ((g >> 5) << 2) | (b >> 6)

    with open(dst, "wb") as f:
        f.write(out)
    print("wrote %s (%d bytes)" % (dst, len(out)))
    print("copy it to the SD card root as 'wallpaper.raw', then reinsert the card")


if __name__ == "__main__":
    main()
