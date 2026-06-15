# recorder.py — old-school tape recorder: onboard mic -> WAV on SD.
# Big record button, spinning cassette reels, VU meter. 16 kHz mono /sd/rec/.
import os
import math
import struct
from time import sleep_ms, ticks_ms, ticks_diff
from machine import I2S, Pin
import waveshare_lcd as wl
import gfx
from gfx import prect, pframe, text, text_c, text_width, pcircle, pcircle_o, pline, PW, PH
from es8311 import ES8311
import ui
import config
import player

BLACK = ui.BLACK
WHITE = ui.WHITE
CYAN = ui.CYAN
GREY = ui.GREY
DK = ui.DK
GREEN = ui.GREEN
YELLOW = ui.YELLOW
RED = ui.RED
SKY = ui.SKY

RATE = 16000
REC_DIR = "/sd/rec"


def _recordings():
    try:
        return sorted([n for n in os.listdir(REC_DIR) if n.lower().endswith(".wav")], reverse=True)
    except OSError:
        return []


def _next_name():
    used = _recordings()
    n = 1
    while ("REC_%03d.WAV" % n) in used:
        n += 1
    return "REC_%03d.WAV" % n


def _wav_header(n_data):
    h = b"RIFF" + struct.pack("<I", 36 + n_data) + b"WAVE"
    h += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, RATE, RATE * 2, 2, 16)
    h += b"data" + struct.pack("<I", n_data)
    return h


def _duration_s(name):
    try:
        return (os.stat(REC_DIR + "/" + name)[6] - 44) // (RATE * 2)
    except OSError:
        return 0


# ---------- retro graphics ----------

def _cassette(cx, cy, spin, body=GREY):
    pframe(cx - 96, cy - 36, 192, 74, 3, body)
    prect(cx - 96, cy - 36, 192, 13, body)
    text_c(cx, cy - 34, "SORA TAPE", BLACK, 1)
    prect(cx - 70, cy - 14, 140, 36, DK)
    for rx in (cx - 36, cx + 36):
        pcircle(rx, cy + 4, 17, WHITE)
        pcircle(rx, cy + 4, 5, DK)
        for k in range(6):
            ang = spin * 0.4 + k * 1.0472
            ex = rx + int(15 * math.cos(ang))
            ey = cy + 4 + int(15 * math.sin(ang))
            pline(rx, cy + 4, ex, ey, GREY)


def _vu(cx, y, level):
    segs = 22
    sw, gap = 16, 4
    total = segs * (sw + gap) - gap
    x0 = cx - total // 2
    lit = level * segs // 100
    for i in range(segs):
        base = GREEN if i < segs * 6 // 10 else (YELLOW if i < segs * 85 // 100 else RED)
        prect(x0 + i * (sw + gap), y, sw, 18, base if i < lit else DK)


def _peak(buf, n):
    p = 0
    i = 0
    while i < n - 1:
        v = buf[i] | (buf[i + 1] << 8)
        if v >= 32768:
            v -= 65536
        v = v if v >= 0 else -v
        if v > p:
            p = v
        i += 64
    return p


# ---------- record / play ----------

def _record(lcd, inp, codec):
    try:
        os.mkdir(REC_DIR)
    except OSError:
        pass
    name = _next_name()
    path = REC_DIR + "/" + name
    f = open(path, "wb")
    f.write(_wav_header(0))

    i2s = I2S(0, sck=Pin(4), ws=Pin(5), sd=Pin(2),
              mode=I2S.RX, bits=16, format=I2S.MONO, rate=RATE, ibuf=20000)
    codec.start(RATE)
    codec.mic_setup(config.get("mic"))
    codec.amp_off()

    buf = bytearray(2048)
    mv = memoryview(buf)
    written = 0
    level = 0
    spin = 0
    last_ui = 0
    blink = True
    inp.reset()
    for _ in range(4):
        i2s.readinto(mv)
    try:
        while True:
            n = i2s.readinto(mv)
            f.write(mv[:n])
            written += n
            if ui.get_tap(inp):
                break
            now = ticks_ms()
            if ticks_diff(now, last_ui) > 120:
                last_ui = now
                blink = not blink
                spin += 1
                pk = _peak(buf, n)
                level = max(pk * 100 >> 15, int(level * 0.6))
                sec = written // (RATE * 2)
                lcd.fill_screen(BLACK)
                if blink:
                    pcircle(40, 22, 11, RED)
                text(64, 14, "REC", RED, 3)
                text(PW - 150, 14, "%d:%02d" % (sec // 60, sec % 60), WHITE, 3)
                _cassette(PW // 2, 74, spin, RED)
                _vu(PW // 2, 118, min(100, level))
                prect(PW // 2 - 70, 144, 140, 24, RED)
                text_c(PW // 2, 148, "STOP", WHITE, 2)
                lcd.swap()
    finally:
        i2s.deinit()
        f.flush()
        f.seek(4)
        f.write(struct.pack("<I", 36 + written))
        f.seek(40)
        f.write(struct.pack("<I", written))
        f.close()


def _play(lcd, inp, codec, name):
    path = REC_DIR + "/" + name
    f = open(path, "rb")
    try:
        rate, bits, ch, off, dsize = player.parse_wav(f)
    except ValueError:
        f.close()
        return
    i2s = I2S(0, sck=Pin(4), ws=Pin(5), sd=Pin(1),
              mode=I2S.TX, bits=16, format=I2S.MONO if ch == 1 else I2S.STEREO,
              rate=rate, ibuf=20000)
    codec.start(rate)
    codec.set_volume(95)
    codec.mute(False)
    codec.amp_on()
    buf = bytearray(2048)
    mv = memoryview(buf)
    left = dsize
    played = 0
    spin = 0
    last_ui = 0
    inp.reset()
    try:
        while left > 0:
            n = f.readinto(mv[: min(2048, left)])
            if not n:
                break
            i2s.write(mv[:n])
            left -= n
            played += n
            if ui.get_tap(inp):
                break
            now = ticks_ms()
            if ticks_diff(now, last_ui) > 120:
                last_ui = now
                spin += 1
                sec = played // (rate * 2 * ch)
                tot = dsize // (rate * 2 * ch)
                lcd.fill_screen(BLACK)
                text(20, 14, "PLAY", GREEN, 3)
                text(PW - 210, 14, "%d:%02d/%d:%02d" % (sec // 60, sec % 60, tot // 60, tot % 60), WHITE, 2)
                _cassette(PW // 2, 74, spin, GREEN)
                prect(60, 124, PW - 120, 12, DK)
                prect(60, 124, (PW - 120) * played // dsize, 12, GREEN)
                prect(PW // 2 - 70, 146, 140, 22, GREEN)
                text_c(PW // 2, 149, "STOP", BLACK, 2)
                lcd.swap()
    finally:
        codec.mute(True)
        codec.amp_off()
        i2s.deinit()
        f.close()


def _detail(lcd, inp, codec, name):
    BTN_Y, BTN_H = 104, 54
    third = PW // 3
    holder = [name]   # current filename (changes on rename); list = no closure rebind

    def draw(confirm=False):
        cur = holder[0]
        base = cur.rsplit(".", 1)[0]
        d = _duration_s(cur)
        lcd.fill_screen(BLACK)
        text_c(PW // 2, 40, base, WHITE, 3)
        text_c(PW // 2, 74, "LENGTH %d:%02d" % (d // 60, d % 60), GREY, 1)
        if confirm:
            text_c(PW // 2, 92, "TAP DELETE AGAIN TO CONFIRM", YELLOW, 1)
        # PLAY | RENAME | DELETE across the bottom thirds
        pframe(8, BTN_Y, third - 16, BTN_H, 3, GREEN)
        pcircle(42, BTN_Y + BTN_H // 2, 13, GREEN)
        text_c(third // 2 + 18, BTN_Y + BTN_H // 2 - 8, "PLAY", GREEN, 2)
        pframe(third + 8, BTN_Y, third - 16, BTN_H, 3, SKY)
        text_c(third + third // 2, BTN_Y + BTN_H // 2 - 8, "RENAME", SKY, 2)
        pframe(2 * third + 8, BTN_Y, third - 16, BTN_H, 3, RED)
        text_c(2 * third + third // 2, BTN_Y + BTN_H // 2 - 8, "DELETE", RED, 2)
        ui.header(base, CYAN)
        lcd.swap()

    confirm = False
    draw()
    inp.reset()
    while True:
        t = ui.get_tap(inp)
        if t:
            px, py = t
            if ui.in_back(px, py):
                return False
            if BTN_Y <= py <= BTN_Y + BTN_H:
                if px < third:                       # PLAY
                    _play(lcd, inp, codec, holder[0])
                    confirm = False
                    draw()
                elif px < 2 * third:                 # RENAME
                    newbase = ui.text_input(lcd, inp, "RENAME TAPE", holder[0].rsplit(".", 1)[0])
                    if newbase and newbase + ".WAV" != holder[0]:
                        try:
                            os.rename(REC_DIR + "/" + holder[0], REC_DIR + "/" + newbase + ".WAV")
                            holder[0] = newbase + ".WAV"
                        except OSError:
                            ui.toast(lcd, "RENAME FAILED", RED, 1200)
                    confirm = False
                    draw()
                else:                                # DELETE (two-tap confirm)
                    if confirm:
                        try:
                            os.remove(REC_DIR + "/" + holder[0])
                        except OSError:
                            pass
                        return True
                    confirm = True
                    draw(True)
        sleep_ms(20)


def _library(lcd, inp, codec):
    while True:
        recs = _recordings()
        if not recs:
            ui.toast(lcd, "NO RECORDINGS YET", GREY, 1300)
            return
        items = [(n.rsplit(".", 1)[0], "tap to open", CYAN,
                  "%d:%02d" % (_duration_s(n) // 60, _duration_s(n) % 60))
                 for n in recs]
        sel = ui.box_pick(lcd, inp, "TAPES", items, CYAN)
        if sel == -1:
            return
        _detail(lcd, inp, codec, recs[sel])


def _landing(lcd):
    recs = _recordings()
    lcd.fill_screen(BLACK)
    ui.header("TAPE RECORDER", RED)
    _cassette(PW // 2, 66, 0)
    # big round record button (left)
    pcircle(150, 132, 32, RED)
    pcircle_o(150, 132, 37, WHITE)
    text_c(150, 126, "REC", WHITE, 2)
    # tapes library button (right)
    pframe(322, 106, 296, 56, 3, CYAN)
    text_c(470, 116, "TAPES", CYAN, 3)
    text_c(470, 144, "%d saved" % len(recs), GREY, 1)
    lcd.swap()


def run(lcd, inp, bat=None):
    import orient

    gfx.init(lcd, orient.current())
    config.load()
    try:
        codec = ES8311()
        player.mount_sd()
    except OSError:
        ui.toast(lcd, "SD/CODEC ERROR", RED, 1800)
        return

    _landing(lcd)
    inp.reset()
    while True:
        t = ui.get_tap(inp)
        if t:
            px, py = t
            if ui.in_back(px, py):
                return
            dx, dy = px - 150, py - 132
            if dx * dx + dy * dy <= 42 * 42:  # record button
                _record(lcd, inp, codec)
                ui.flush(inp)
                _landing(lcd)
            elif 322 <= px <= 618 and 106 <= py <= 162:  # tapes
                _library(lcd, inp, codec)
                ui.flush(inp)
                _landing(lcd)
        sleep_ms(20)
