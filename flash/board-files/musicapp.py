# musicapp.py — music player with track list and live visualizer.
# Plays MP3 (via the waveshare_mp3 / minimp3 C module) and 16-bit WAV
# from the SD card root or /music.
#
# Track list:  tap a row to play, arrows to scroll, top-left < = back.
# Now playing: < back; a VOL- / bar / VOL+ row, and a PREV / PAUSE / NEXT row.
# Touch is release-based (one finger press = one action) to avoid mis-taps.
from time import sleep_ms, ticks_ms, ticks_diff
import os
from machine import I2S, Pin
import waveshare_lcd as wl
import gfx
from gfx import prect, pframe, text, text_c, text_width, touch_phys, PW, PH
from es8311 import ES8311
import player  # reuse mount_sd() and parse_wav()
import config
import gc

BLACK = wl.COLOR_BLACK
WHITE = wl.COLOR_WHITE
CYAN = wl.COLOR_CYAN
GREY = wl.COLOR_DARKGREY
YELLOW = wl.COLOR_YELLOW
GREEN = wl.COLOR_GREEN
RED = wl.COLOR_RED
SKY = wl.COLOR_SKYBLUE

ROWS_PER_PAGE = 5
ROW_H = 24
LIST_Y = 40

VBARS = 16
VBAR_W = 28
VBAR_GAP = 10
VIZ_X = (PW - VBARS * (VBAR_W + VBAR_GAP) + VBAR_GAP) // 2
VIZ_Y = 52
VIZ_H = 64


class _Tap:
    """Release-based single tap: one finger press = exactly ONE tap, immune to
    the touch controller's multi-pulse IRQ bursts and to a held finger (those
    were causing the volume to jump and the back/next/exit mis-taps). It only
    fires again after the finger has been lifted (a quiet gap)."""

    def __init__(self):
        self.armed = False  # require a release first (swallows the entry touch)
        self.seen = ticks_ms()

    def get(self, inp):
        now = ticks_ms()
        tx, ty = inp.point
        if tx or ty:
            inp.reset()
            self.seen = now
            if self.armed:
                self.armed = False
                return touch_phys(tx, ty)
        elif not self.armed and ticks_diff(now, self.seen) > 200:
            self.armed = True
        return None


def find_tracks():
    tracks = []
    for d in ("/sd", "/sd/music", "/sd/Music", "/sd/MUSIC"):
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            low = n.lower()
            if low.endswith(".wav") or low.endswith(".mp3"):
                tracks.append(d + "/" + n)
    return sorted(tracks)


def _msg(lcd, lines, color=WHITE):
    lcd.fill_screen(BLACK)
    y = (PH - len(lines) * 26) // 2
    for s in lines:
        text((PW - text_width(s, 2)) // 2, y, s, color, 2)
        y += 26
    text((PW - text_width("TAP TO GO BACK", 1)) // 2, PH - 12, "TAP TO GO BACK", GREY, 1)
    lcd.swap()


def _wait_tap(inp):
    inp.reset()
    while True:
        tx, ty = inp.point
        if tx or ty:
            inp.reset()
            return
        sleep_ms(50)


def _draw_list(lcd, tracks, page, sel_flash=-1):
    lcd.fill_screen(BLACK)
    text(8, 8, "X", GREY, 2)
    title = "MUSIC  (%d SONGS)" % len(tracks)
    text(40, 8, title, CYAN, 2)
    pages = (len(tracks) + ROWS_PER_PAGE - 1) // ROWS_PER_PAGE
    if pages > 1:
        pg = "%d/%d" % (page + 1, pages)
        text(PW - 120 - text_width(pg, 1), 12, pg, GREY, 1)
        text(PW - 100, 4, "^", WHITE, 3)
        text(PW - 48, 4, "v", WHITE, 3)
    start = page * ROWS_PER_PAGE
    y = LIST_Y
    for i in range(start, min(start + ROWS_PER_PAGE, len(tracks))):
        name = tracks[i].rsplit("/", 1)[-1]
        if len(name) > 44:
            name = name[:43] + "~"
        kind = "MP3" if name.lower().endswith(".mp3") else "WAV"
        color = SKY if i == sel_flash else WHITE
        text(16, y + 4, name.rsplit(".", 1)[0].upper(), color, 2)
        text(PW - 50, y + 8, kind, GREY, 1)
        prect(8, y + ROW_H - 2, PW - 16, 1, GREY)
        y += ROW_H
    lcd.swap()


def _track_list_screen(lcd, inp, tracks):
    """Returns track index to play, or -1 to exit."""
    page = 0
    pages = (len(tracks) + ROWS_PER_PAGE - 1) // ROWS_PER_PAGE
    _draw_list(lcd, tracks, page)
    tap = _Tap()
    inp.reset()
    while True:
        t = tap.get(inp)
        if t:
            px, py = t
            if px < 60 and py < 36:
                return -1
            if py < 36 and px > PW - 130 and pages > 1:
                page = (page - 1) % pages if px < PW - 64 else (page + 1) % pages
                _draw_list(lcd, tracks, page)
            elif py >= LIST_Y:
                row = (py - LIST_Y) // ROW_H
                idx = page * ROWS_PER_PAGE + row
                if 0 <= row < ROWS_PER_PAGE and idx < len(tracks):
                    _draw_list(lcd, tracks, page, sel_flash=idx)
                    return idx
        sleep_ms(20)


# ---------- now playing: big, well-separated touch targets ----------
NP_VOL_Y, NP_VOL_H = 52, 42          # volume row
NP_TR_Y, NP_TR_H = 104, 60           # transport row
NP_VBTN_W = 120                      # vol -/+ button width
NP_VM_X = 8
NP_VP_X = PW - 8 - NP_VBTN_W         # 512
NP_BAR_X = NP_VM_X + NP_VBTN_W + 12  # 140
NP_BAR_W = NP_VP_X - 12 - NP_BAR_X   # ~360
NP_TR_W = 196                        # prev/pause/next button width
NP_PREV_X = 8
NP_PAUSE_X = (PW - NP_TR_W) // 2     # 222
NP_NEXT_X = PW - 8 - NP_TR_W         # 436
BARDK = 0x18C3                       # dark bar background


def _np_button(x, y, w, h, label, color, filled=False):
    if filled:
        prect(x, y, w, h, color)
        text_c(x + w // 2, y + h // 2 - 7, label, BLACK, 2)
    else:
        pframe(x, y, w, h, 3, color)
        text_c(x + w // 2, y + h // 2 - 7, label, color, 2)


def _draw_vol(vol):
    prect(0, NP_VOL_Y, PW, NP_VOL_H, BLACK)
    _np_button(NP_VM_X, NP_VOL_Y, NP_VBTN_W, NP_VOL_H, "VOL -", CYAN)
    _np_button(NP_VP_X, NP_VOL_Y, NP_VBTN_W, NP_VOL_H, "VOL +", CYAN)
    by = NP_VOL_Y + 18
    prect(NP_BAR_X, by, NP_BAR_W, 14, BARDK)
    prect(NP_BAR_X, by, NP_BAR_W * vol // 100, 14, GREEN)
    text_c(NP_BAR_X + NP_BAR_W // 2, NP_VOL_Y + 1, "VOLUME  %d%%" % vol, GREY, 1)


def _draw_transport(paused):
    prect(0, NP_TR_Y, PW, NP_TR_H, BLACK)
    _np_button(NP_PREV_X, NP_TR_Y, NP_TR_W, NP_TR_H, "|<  PREV", SKY)
    _np_button(NP_PAUSE_X, NP_TR_Y, NP_TR_W, NP_TR_H, "PLAY" if paused else "PAUSE", GREEN, filled=not paused)
    _np_button(NP_NEXT_X, NP_TR_Y, NP_TR_W, NP_TR_H, "NEXT  >|", SKY)


def _draw_progress(lcd, sec, frac):
    prect(12, 30, PW - 24, 16, BLACK)
    text(12, 30, "%d:%02d" % (sec // 60, sec % 60), WHITE, 2)
    prect(12, 47, PW - 24, 4, BARDK)
    if frac > 0:
        prect(12, 47, int((PW - 24) * frac), 4, CYAN)


def _draw_np_all(lcd, name, idx, total, kind, vol, paused, sec, frac):
    lcd.fill_screen(BLACK)
    text(10, 6, "<", GREY, 2)
    nm = name.upper()
    if len(nm) > 28:
        nm = nm[:27] + "~"
    text(36, 7, nm, WHITE, 2)
    info = "%d/%d %s" % (idx + 1, total, kind)
    text(PW - 10 - text_width(info, 1), 10, info, GREY, 1)
    _draw_progress(lcd, sec, frac)
    _draw_vol(vol)
    _draw_transport(paused)


def _zone_np(px, py):
    if py < 28 and px < 60:
        return "back"
    if NP_VOL_Y <= py <= NP_VOL_Y + NP_VOL_H:
        if NP_VM_X <= px <= NP_VM_X + NP_VBTN_W:
            return "vol-"
        if NP_VP_X <= px <= NP_VP_X + NP_VBTN_W:
            return "vol+"
    if NP_TR_Y <= py <= NP_TR_Y + NP_TR_H:
        if NP_PREV_X <= px <= NP_PREV_X + NP_TR_W:
            return "prev"
        if NP_PAUSE_X <= px <= NP_PAUSE_X + NP_TR_W:
            return "pause"
        if NP_NEXT_X <= px <= NP_NEXT_X + NP_TR_W:
            return "next"
    return None


class _Stream:
    """Unified WAV/MP3 PCM source: returns (pcm_memoryview, nbytes, rate, ch)."""

    def __init__(self, path):
        self.f = open(path, "rb")
        self.is_mp3 = path.lower().endswith(".mp3")
        self.size = os.stat(path)[6]
        self.pos = 0
        if self.is_mp3:
            import waveshare_mp3 as m

            self.m = m
            m.init()
            self.inbuf = bytearray(16384)
            self.inmv = memoryview(self.inbuf)
            self.inlen = 0
            self.off = 0
            self.pcm = bytearray(m.MAX_PCM_BYTES)
            self.pcmmv = memoryview(self.pcm)
            self.rate = 0
            self.ch = 0
            # decode until first real frame to learn rate/channels
            for _ in range(64):
                n, r, c = self._next_frame()
                if n:
                    self.first = n
                    self.rate = r
                    self.ch = c
                    return
            raise ValueError("no MP3 audio found")
        else:
            rate, bits, ch, off, dsize = player.parse_wav(self.f)
            if bits != 16:
                raise ValueError("%d-bit WAV (need 16)" % bits)
            self.rate = rate
            self.ch = ch
            self.dleft = dsize
            self.pcm = bytearray(4096)
            self.pcmmv = memoryview(self.pcm)
            self.first = 0

    def _refill(self):
        rem = self.inlen - self.off
        if rem > 0:
            self.inmv[0:rem] = self.inmv[self.off : self.inlen]
        self.inlen = rem
        self.off = 0
        n = self.f.readinto(self.inmv[self.inlen :])
        if n:
            self.inlen += n
            self.pos += n
        return n

    def _next_frame(self):
        # returns (nbytes, rate, ch) of decoded PCM in self.pcm
        for _ in range(8):
            if self.inlen - self.off < 1600 and self._refill() is None and self.inlen == self.off:
                return 0, 0, 0
            consumed, samples, hz, ch = self.m.decode(self.inmv[: self.inlen], self.off, self.pcm)
            if consumed == 0:
                if self._refill() in (0, None) and self.inlen - self.off < 4:
                    return 0, 0, 0
                continue
            self.off += consumed
            if samples > 0:
                return samples * ch * 2, hz, ch
        return 0, 0, 0

    def read_pcm(self):
        """Returns nbytes of fresh PCM in self.pcmmv (0 = end of track)."""
        if self.is_mp3:
            if self.first:
                n = self.first
                self.first = 0
                return n
            n, _, _ = self._next_frame()
            return n
        if self.dleft <= 0:
            return 0
        n = self.f.readinto(self.pcmmv[: min(4096, self.dleft)])
        if not n:
            return 0
        self.dleft -= n
        self.pos += n
        return n

    def frac(self):
        return self.pos / self.size if self.size else 0

    def close(self):
        self.f.close()


def _play(lcd, inp, codec, tracks, idx):
    """Returns 'next' | 'prev' | 'back' | 'done'."""
    path = tracks[idx]
    name = path.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    kind = "MP3" if path.lower().endswith(".mp3") else "WAV"
    try:
        st = _Stream(path)
        if st.rate not in codec.RATES:
            raise ValueError("%dHz not supported" % st.rate)
        if st.ch not in (1, 2):
            raise ValueError("%d channels" % st.ch)
    except (ValueError, OSError) as e:
        _msg(lcd, [name.upper(), "SKIPPED: " + str(e)], YELLOW)
        sleep_ms(1600)
        return "next"

    _draw_np_all(lcd, name, idx, len(tracks), "%s %dK" % (kind, st.rate // 1000), codec.volume, False, 0, 0)
    lcd.swap()

    i2s = I2S(
        0,
        sck=Pin(4),
        ws=Pin(5),
        sd=Pin(1),
        mode=I2S.TX,
        bits=16,
        format=I2S.STEREO if st.ch == 2 else I2S.MONO,
        rate=st.rate,
        ibuf=20480,
    )
    codec.start(st.rate)
    codec.mute(False)
    codec.amp_on()

    byte_rate = st.rate * st.ch * 2
    played = 0
    paused = False
    result = "done"
    last_viz = ticks_ms()
    last_gc = ticks_ms()
    last_sec = -1
    tap = _Tap()
    inp.reset()

    try:
        while True:
            now = ticks_ms()
            t = tap.get(inp)
            if t:
                z = _zone_np(*t)
                if z == "back":
                    result = "back"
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
                    _draw_transport(paused)
                    lcd.swap()
                elif z == "vol-":
                    codec.set_volume(codec.volume - 5)
                    _draw_vol(codec.volume)
                    lcd.swap()
                elif z == "vol+":
                    codec.set_volume(codec.volume + 5)
                    _draw_vol(codec.volume)
                    lcd.swap()

            if paused:
                sleep_ms(40)
                continue

            n = st.read_pcm()
            if n == 0:
                break
            i2s.write(st.pcmmv[:n])
            played += n

            if ticks_diff(now, last_viz) > 250:
                last_viz = now
                sec = played // byte_rate
                if sec != last_sec:
                    last_sec = sec
                    _draw_progress(lcd, sec, st.frac())
                    lcd.swap()

            if ticks_diff(now, last_gc) > 1000:  # reclaim per-frame garbage (no hang)
                last_gc = now
                gc.collect()
    finally:
        codec.mute(True)
        i2s.deinit()
        st.close()
    return result


def run(lcd, inp, bat=None):
    gfx.init(lcd, gfx.FLIP)

    try:
        codec = ES8311()
    except OSError as e:
        _msg(lcd, ["AUDIO CODEC ERROR", str(e)], RED)
        _wait_tap(inp)
        return

    config.load()
    codec.set_volume(config.get("vol"))  # apply the saved default volume

    try:
        player.mount_sd()
    except OSError:
        _msg(lcd, ["NO SD CARD", "INSERT CARD AND RETRY"], RED)
        _wait_tap(inp)
        return

    tracks = find_tracks()
    if not tracks:
        _msg(lcd, ["NO MUSIC FOUND", "PUT MP3 OR WAV FILES ON THE SD CARD"], YELLOW)
        _wait_tap(inp)
        return

    while True:
        idx = _track_list_screen(lcd, inp, tracks)
        if idx < 0:
            break
        while True:
            r = _play(lcd, inp, codec, tracks, idx)
            if r == "back":
                break
            elif r == "prev":
                idx = (idx - 1) % len(tracks)
            else:  # next / done
                idx = (idx + 1) % len(tracks)

    config.set("vol", codec.volume)  # persist the chosen volume on exit
    codec.stop()
