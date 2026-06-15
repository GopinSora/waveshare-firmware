# player.py — WAV music player: SD card -> ES8311 codec -> speaker.
#
# Touch zones (landscape):
#   top-left corner          -> exit to menu
#   top strip, left of mid   -> volume down
#   top strip, right of mid  -> volume up
#   main area, left third    -> previous track
#   main area, middle third  -> play / pause
#   main area, right third   -> next track
#
# Plays 16-bit PCM WAV files at 22050/32000/44100/48000 Hz, mono or stereo,
# from the SD card root or a /music folder.
import os
from machine import I2S, Pin, SPI
from time import ticks_ms, ticks_diff, sleep_ms
import waveshare_lcd as wl
import gfx
from gfx import prect, pframe, text, text_width, touch_phys, PW, PH

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
GREY = wl.COLOR_DARKGREY
YELLOW = wl.COLOR_YELLOW
GREEN = wl.COLOR_GREEN
RED = wl.COLOR_RED

CHUNK = 4096

_sd_mounted = False


def mount_sd():
    global _sd_mounted
    if _sd_mounted:
        return
    import sdcard

    spi = SPI(1, baudrate=1_000_000, sck=Pin(26), mosi=Pin(27), miso=Pin(28))
    sd = sdcard.SDCard(spi, Pin(31), baudrate=12_000_000)
    os.mount(sd, "/sd")
    _sd_mounted = True


def find_tracks():
    tracks = []
    for d in ("/sd", "/sd/music", "/sd/Music", "/sd/MUSIC"):
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            if n.lower().endswith(".wav"):
                tracks.append(d + "/" + n)
    return sorted(tracks)


def parse_wav(f):
    """Returns (rate, bits, channels, data_offset, data_size)."""
    if f.read(4) != b"RIFF":
        raise ValueError("not RIFF")
    f.read(4)
    if f.read(4) != b"WAVE":
        raise ValueError("not WAVE")
    rate = bits = ch = None
    while True:
        hdr = f.read(8)
        if len(hdr) < 8:
            raise ValueError("no data chunk")
        cid = hdr[:4]
        size = int.from_bytes(hdr[4:8], "little")
        if cid == b"fmt ":
            fmt = f.read(size)
            if int.from_bytes(fmt[0:2], "little") != 1:
                raise ValueError("not PCM")
            ch = int.from_bytes(fmt[2:4], "little")
            rate = int.from_bytes(fmt[4:8], "little")
            bits = int.from_bytes(fmt[14:16], "little")
        elif cid == b"data":
            return rate, bits, ch, f.tell(), size
        else:
            f.seek(size + (size & 1), 1)


def _zone(px, py):
    if py < 45:
        if px < 70:
            return "exit"
        return "vol-" if px < PW // 2 else "vol+"
    if px < PW // 3:
        return "prev"
    if px < 2 * PW // 3:
        return "pause"
    return "next"


def _fmt_time(sec):
    return "%d:%02d" % (sec // 60, sec % 60)


def _draw_static(lcd, name, idx, total, rate, ch, vol):
    lcd.fill_screen(BLACK)
    # header
    text(8, 10, "<", WHITE, 3)
    text(40, 14, "VOL", GREY, 1)
    _draw_vol(vol)
    # track name (truncate to fit)
    if len(name) > 50:
        name = name[:49] + "~"
    text(12, 50, name, WHITE, 2)
    info = "TRACK %d/%d  %d.%dKHZ %s" % (
        idx + 1,
        total,
        rate // 1000,
        (rate % 1000) // 100,
        "STEREO" if ch == 2 else "MONO",
    )
    text(12, 76, info, GREY, 1)
    text(80, 152, "PREV", GREY, 1)
    text(300, 152, "PLAY/PAUSE", GREY, 1)
    text(530, 152, "NEXT", GREY, 1)


def _draw_vol(vol):
    prect(70, 12, 500, 12, BLACK)
    text(70, 14, "-", GREY, 1)
    prect(90, 16, 440, 4, GREY)
    prect(90, 14, (440 * vol) // 100, 8, CYAN)
    text(540, 14, "+", GREY, 1)


def _draw_progress(played, total_bytes, byte_rate, paused):
    sec = played // byte_rate
    tot = total_bytes // byte_rate
    prect(12, 96, 400, 18, BLACK)
    text(12, 98, "%s / %s" % (_fmt_time(sec), _fmt_time(tot)), CYAN, 2)
    if paused:
        text(280, 98, "PAUSED", YELLOW, 2)
    prect(12, 128, PW - 24, 10, GREY)
    if total_bytes:
        prect(12, 128, (PW - 24) * played // total_bytes, 10, CYAN)


def _msg_screen(lcd, lines, color=WHITE):
    lcd.fill_screen(BLACK)
    y = (PH - len(lines) * 26) // 2
    for s in lines:
        text((PW - text_width(s, 2)) // 2, y, s, color, 2)
        y += 26
    text((PW - text_width("TAP TO GO BACK", 1)) // 2, PH - 14, "TAP TO GO BACK", GREY, 1)
    lcd.swap()


def _wait_tap(lcd, inp):
    inp.reset()
    while True:
        tx, ty = inp.point
        if tx or ty:
            inp.reset()
            return
        sleep_ms(50)


def play_track(lcd, inp, codec, path, idx, total):
    """Returns 'next' | 'prev' | 'exit' | 'done'."""
    f = open(path, "rb")
    try:
        rate, bits, ch, data_off, data_size = parse_wav(f)
        if bits != 16:
            raise ValueError("%d-bit (need 16-bit)" % bits)
        if ch not in (1, 2):
            raise ValueError("%d channels" % ch)
        if rate not in codec.RATES:
            raise ValueError("%dHz unsupported" % rate)
    except ValueError as e:
        f.close()
        _msg_screen(lcd, [path.rsplit("/", 1)[-1], "SKIPPED: " + str(e)], YELLOW)
        sleep_ms(1500)
        return "next"

    name = path.rsplit("/", 1)[-1].rsplit(".", 1)[0].upper()
    _draw_static(lcd, name, idx, total, rate, ch, codec.volume)
    _draw_progress(0, data_size, rate * ch * 2, False)
    lcd.swap()

    i2s = I2S(
        0,
        sck=Pin(4),
        ws=Pin(5),
        sd=Pin(1),
        mode=I2S.TX,
        bits=16,
        format=I2S.STEREO if ch == 2 else I2S.MONO,
        rate=rate,
        ibuf=16384,
    )
    codec.start(rate)
    codec.mute(False)
    codec.amp_on()

    buf = bytearray(CHUNK)
    mv = memoryview(buf)
    byte_rate = rate * ch * 2
    played = 0
    paused = False
    last_tap = ticks_ms()
    last_ui = ticks_ms()
    result = "done"
    inp.reset()

    try:
        while True:
            now = ticks_ms()

            tx, ty = inp.point
            if (tx or ty) and ticks_diff(now, last_tap) > 300:
                last_tap = now
                inp.reset()
                z = _zone(*touch_phys(tx, ty))
                if z == "exit":
                    result = "exit"
                    break
                elif z == "prev":
                    result = "prev"
                    break
                elif z == "next":
                    result = "next"
                    break
                elif z == "pause":
                    paused = not paused
                    codec.mute(paused)
                    _draw_progress(played, data_size, byte_rate, paused)
                    lcd.swap()
                elif z == "vol-":
                    codec.set_volume(codec.volume - 10)
                    _draw_vol(codec.volume)
                    lcd.swap()
                elif z == "vol+":
                    codec.set_volume(codec.volume + 10)
                    _draw_vol(codec.volume)
                    lcd.swap()

            if paused:
                sleep_ms(40)
                continue

            remaining = data_size - played
            if remaining <= 0:
                break
            n = f.readinto(mv[: min(CHUNK, remaining)])
            if not n:
                break
            i2s.write(mv[:n])
            played += n

            if ticks_diff(now, last_ui) > 1000:
                last_ui = now
                _draw_progress(played, data_size, byte_rate, paused)
                lcd.swap()
    finally:
        codec.mute(True)
        i2s.deinit()
        f.close()
    return result


def run(lcd, inp):
    gfx.init(lcd, gfx.FLIP)

    try:
        from es8311 import ES8311

        codec = ES8311()
    except OSError as e:
        _msg_screen(lcd, ["AUDIO CODEC ERROR", str(e)], RED)
        _wait_tap(lcd, inp)
        return

    try:
        mount_sd()
    except OSError as e:
        _msg_screen(lcd, ["NO SD CARD", "INSERT CARD AND RETRY"], RED)
        _wait_tap(lcd, inp)
        return

    tracks = find_tracks()
    if not tracks:
        _msg_screen(
            lcd,
            ["NO .WAV FILES FOUND", "PUT 16-BIT WAV FILES ON THE SD CARD"],
            YELLOW,
        )
        _wait_tap(lcd, inp)
        return

    idx = 0
    while True:
        r = play_track(lcd, inp, codec, tracks[idx], idx, len(tracks))
        if r == "exit":
            break
        elif r == "prev":
            idx = (idx - 1) % len(tracks)
        else:  # next / done
            idx = (idx + 1) % len(tracks)

    codec.stop()
