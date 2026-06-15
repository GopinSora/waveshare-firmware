# recorder.py — clean voice recorder: onboard mic -> 16 kHz mono WAV on /sd/rec.
import os
import struct
from time import sleep_ms, ticks_ms, ticks_diff
from machine import I2S, Pin
import gfx
from gfx import prect, pframe, text, text_c, text_width, pcircle, pcircle_o, PW, PH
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


def _level_bar(x, y, w, h, level):
    prect(x, y, w, h, DK)
    if level > 0:
        c = GREEN if level < 70 else (YELLOW if level < 90 else RED)
        prect(x, y, w * (level if level < 100 else 100) // 100, h, c)
    for t in range(1, 10):
        prect(x + w * t // 10, y, 2, h, BLACK)


def _big_btn(x, y, w, h, label, color):
    prect(x, y, w, h, color)
    text_c(x + w // 2, y + h // 2 - 10, label, BLACK, 3)


# ---------- record / play ----------

def _record(lcd, inp, codec):
    try:
        os.mkdir(REC_DIR)
    except OSError:
        pass
    name = _next_name()
    f = open(REC_DIR + "/" + name, "wb")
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
            if ticks_diff(now, last_ui) > 110:
                last_ui = now
                blink = not blink
                pk = _peak(buf, n)
                level = max(pk * 100 >> 15, int(level * 0.55))
                sec = written // (RATE * 2)
                lcd.fill_screen(BLACK)
                if blink:
                    pcircle(30, 26, 12, RED)
                text(52, 14, "REC", RED, 3)
                text(PW - 8 - text_width("MIC %d" % config.get("mic"), 1), 10,
                     "MIC %d" % config.get("mic"), GREY, 1)
                text_c(PW // 2, 42, "%d:%02d" % (sec // 60, sec % 60), WHITE, 7)
                _level_bar(40, 114, PW - 80, 16, level)
                _big_btn(8, 138, PW - 16, 30, "STOP", RED)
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
    f = open(REC_DIR + "/" + name, "rb")
    try:
        rate, bits, ch, off, dsize = player.parse_wav(f)
    except ValueError:
        f.close()
        return
    i2s = I2S(0, sck=Pin(4), ws=Pin(5), sd=Pin(1),
              mode=I2S.TX, bits=16, format=I2S.MONO if ch == 1 else I2S.STEREO,
              rate=rate, ibuf=20000)
    codec.start(rate)
    codec.set_volume(max(60, config.get("vol")))
    codec.mute(False)
    codec.amp_on()
    buf = bytearray(2048)
    mv = memoryview(buf)
    left = dsize
    played = 0
    last_ui = 0
    base = name.rsplit(".", 1)[0]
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
            if ticks_diff(now, last_ui) > 150:
                last_ui = now
                sec = played // (rate * 2 * ch)
                tot = dsize // (rate * 2 * ch)
                lcd.fill_screen(BLACK)
                pcircle(30, 26, 11, GREEN)
                text(52, 16, "PLAYING", GREEN, 2)
                text_c(PW // 2, 46, base, WHITE, 3)
                text_c(PW // 2, 82, "%d:%02d / %d:%02d" % (sec // 60, sec % 60, tot // 60, tot % 60), GREY, 2)
                prect(40, 116, PW - 80, 16, DK)
                prect(40, 116, (PW - 80) * played // dsize, 16, GREEN)
                _big_btn(8, 138, PW - 16, 30, "STOP", GREEN)
                lcd.swap()
    finally:
        codec.mute(True)
        codec.amp_off()
        i2s.deinit()
        f.close()


def _detail(lcd, inp, codec, name):
    BTN_Y, BTN_H = 104, 54
    third = PW // 3
    holder = [name]

    def draw(confirm=False):
        cur = holder[0]
        base = cur.rsplit(".", 1)[0]
        d = _duration_s(cur)
        lcd.fill_screen(BLACK)
        text_c(PW // 2, 42, base, WHITE, 3)
        text_c(PW // 2, 76, "LENGTH  %d:%02d" % (d // 60, d % 60), GREY, 1)
        if confirm:
            text_c(PW // 2, 92, "TAP DELETE AGAIN TO CONFIRM", YELLOW, 1)
        pframe(8, BTN_Y, third - 16, BTN_H, 3, GREEN)
        text_c(third // 2, BTN_Y + BTN_H // 2 - 8, "PLAY", GREEN, 2)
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
                return
            if BTN_Y <= py <= BTN_Y + BTN_H:
                if px < third:
                    _play(lcd, inp, codec, holder[0])
                    confirm = False
                    draw()
                elif px < 2 * third:
                    newbase = ui.text_input(lcd, inp, "RENAME", holder[0].rsplit(".", 1)[0])
                    if newbase and newbase + ".WAV" != holder[0]:
                        try:
                            os.rename(REC_DIR + "/" + holder[0], REC_DIR + "/" + newbase + ".WAV")
                            holder[0] = newbase + ".WAV"
                        except OSError:
                            ui.toast(lcd, "RENAME FAILED", RED, 1200)
                    confirm = False
                    draw()
                else:
                    if confirm:
                        try:
                            os.remove(REC_DIR + "/" + holder[0])
                        except OSError:
                            pass
                        return
                    confirm = True
                    draw(True)
        sleep_ms(20)


def _library(lcd, inp, codec):
    while True:
        recs = _recordings()
        if not recs:
            ui.toast(lcd, "NO RECORDINGS YET", GREY, 1300)
            return
        items = [(n.rsplit(".", 1)[0], "", CYAN,
                  "%d:%02d" % (_duration_s(n) // 60, _duration_s(n) % 60)) for n in recs]
        sel = ui.pick(lcd, inp, "RECORDINGS", items, CYAN)
        if sel == -1:
            return
        _detail(lcd, inp, codec, recs[sel])


def _landing(lcd):
    recs = _recordings()
    lcd.fill_screen(BLACK)
    ui.header("VOICE RECORDER", RED)
    # big REC button (left)
    pcircle(160, 98, 44, RED)
    pcircle_o(160, 98, 49, WHITE)
    text_c(160, 90, "REC", WHITE, 3)
    text_c(160, 150, "TAP TO RECORD", GREY, 1)
    # recordings (right)
    pframe(330, 52, 300, 96, 3, CYAN)
    text_c(480, 74, "RECORDINGS", CYAN, 2)
    text_c(480, 108, "%d saved" % len(recs), GREY, 2)
    lcd.swap()


def run(lcd, inp, bat=None):
    import orient

    gfx.init(lcd, orient.current())
    config.load()
    try:
        codec = ES8311()
        player.mount_sd()
    except OSError:
        ui.toast(lcd, "SD / CODEC ERROR", RED, 1800)
        return

    _landing(lcd)
    inp.reset()
    while True:
        t = ui.get_tap(inp)
        if t:
            px, py = t
            if ui.in_back(px, py):
                return
            dx, dy = px - 160, py - 98
            if dx * dx + dy * dy <= 56 * 56:  # REC button
                _record(lcd, inp, codec)
                ui.flush(inp)
                _landing(lcd)
            elif 330 <= px <= 630 and 52 <= py <= 148:  # recordings
                _library(lcd, inp, codec)
                ui.flush(inp)
                _landing(lcd)
        sleep_ms(20)
