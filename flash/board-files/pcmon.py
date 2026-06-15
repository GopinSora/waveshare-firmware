# pcmon.py — device-manager-style live PC monitor.
# Reads the pc_agent.py stream over USB serial. Low-latency polled exit.
import sys
import select
from time import sleep_ms, ticks_ms, ticks_diff
import waveshare_lcd as wl
import gfx
from gfx import prect, pframe, text, text_c, text_width, PW, PH
import ui

BLACK = ui.BLACK
WHITE = ui.WHITE
CYAN = ui.CYAN
GREY = ui.GREY
DK = ui.DK
GREEN = ui.GREEN
YELLOW = ui.YELLOW
RED = ui.RED
SKY = ui.SKY
ORANGE = ui.ORANGE

HIST = 96


def _col(p):
    return GREEN if p < 60 else (YELLOW if p < 85 else RED)


def _bar(x, y, w, h, pct, color):
    prect(x, y, w, h, DK)
    fw = int(w * max(0, min(100, pct)) / 100)
    if fw > 0:
        prect(x, y, fw, h, color)


def _rate(kbs):
    return "%.1fM" % (kbs / 1024) if kbs >= 1024 else "%dK" % kbs


def _waiting(lcd, dots):
    lcd.fill_screen(BLACK)
    ui.header("PC MONITOR", GREEN)
    text_c(PW // 2, 64, "WAITING FOR PC AGENT" + "." * dots, WHITE, 2)
    text_c(PW // 2, 96, "run  pc-agent/pc_agent.py  on your PC", GREY, 1)
    text_c(PW // 2, 112, "(close Thonny/mpremote first)", GREY, 1)
    lcd.swap()


def _render(lcd, info, d, hist):
    lcd.fill_screen(BLACK)
    ui.header("PC MONITOR", GREEN, right=d["time"])

    # CPU block (left)
    cpu = d["cpu"]
    text(12, 40, "CPU", GREY, 1)
    text(12, 52, (info.get("cpu", "CPU"))[:22], WHITE, 1)
    s = "%d" % cpu
    text(12, 66, s, _col(cpu), 5)
    text(12 + text_width(s, 5) + 4, 92, "%", GREY, 2)
    text(12, 116, "%d CORES / %d THR" % (info.get("phys", 0), info.get("log", 0)), GREY, 1)
    # per-core bars
    cores = d["cores"][:16]
    if cores:
        bw = max(4, 150 // len(cores) - 2)
        x = 12
        for c in cores:
            hh = max(2, int(28 * c / 100))
            prect(x, 158 - hh, bw, hh, _col(c))
            x += bw + 2
        text(12, 160, "CORES", GREY, 1)

    # sparkline (center)
    sx, sy, sw, sh = 210, 44, HIST * 2, 40
    pframe(sx - 2, sy - 2, sw + 4, sh + 4, 1, DK)
    x = sx
    for v in hist:
        h = max(1, int(sh * v / 100))
        prect(x, sy + sh - h, 2, h, _col(v))
        x += 2

    # MEM (center, under sparkline)
    rused = d["ram_used"] / 1024.0
    rtot = d["ram_total"] / 1024.0
    rpct = int(100 * d["ram_used"] / d["ram_total"]) if d["ram_total"] else 0
    text(210, 96, "RAM  %.1f / %.1f GB  %d%%" % (rused, rtot, rpct), WHITE, 1)
    _bar(210, 108, sw, 12, rpct, SKY)

    # GPU
    text(210, 128, "GPU  " + info.get("gpu", "n/a")[:30], WHITE, 1)
    if d["gpu_load"] >= 0:
        _bar(210, 140, sw, 12, d["gpu_load"], ORANGE)
        vt = d["vram_total"] / 1024.0
        vu = d["vram_used"] / 1024.0
        text(210, 156, "%d%%  VRAM %.1f/%.1f GB" % (d["gpu_load"], vu, vt), GREY, 1)
    else:
        text(210, 142, "no NVIDIA load data", GREY, 1)

    # NET / DISK (right)
    rx = PW - 96
    text(rx, 40, "NETWORK", GREY, 1)
    text(rx, 54, "UP", SKY, 1)
    text(rx + 30, 52, _rate(d["up"]), WHITE, 2)
    text(rx, 76, "DN", GREEN, 1)
    text(rx + 30, 74, _rate(d["down"]), WHITE, 2)
    text(rx, 104, "DISK C:", GREY, 1)
    _bar(rx, 116, 84, 12, d["disk"], _col(d["disk"]))
    text(rx, 132, "%d%% USED" % d["disk"], GREY, 1)
    lcd.swap()


def run(lcd, inp, bat=None):
    import orient

    gfx.init(lcd, orient.current())
    poller = select.poll()
    poller.register(sys.stdin, select.POLLIN)
    inp.reset()

    info = {"cpu": "CPU", "gpu": "n/a", "phys": 0, "log": 0}
    hist = [0] * HIST
    buf = ""
    have = False
    last_data = 0
    dots = 0
    last_wait = 0
    _waiting(lcd, 0)

    while True:
        now = ticks_ms()
        t = ui.get_tap(inp)
        if t and ui.in_back(t[0], t[1]):
            return

        while poller.poll(0):
            ch = sys.stdin.read(1)
            if ch == "\n":
                line, buf = buf, ""
                try:
                    p = line.split("|")
                    if line.startswith("INFO|"):
                        info = {"cpu": p[1], "phys": int(p[2]), "log": int(p[3]),
                                "ram": int(p[4]), "gpu": p[5]}
                        if len(p) > 6:  # auto-set the RTC from the PC clock
                            try:
                                from pcf85063a import PCF85063A

                                dt = [int(x) for x in p[6].split(",")]
                                PCF85063A().set_datetime(dt[0], dt[1], dt[2], 0,
                                                         dt[3], dt[4], dt[5])
                            except Exception:
                                pass
                    elif line.startswith("S|"):
                        d = {
                            "cpu": int(float(p[1])),
                            "cores": [int(float(c)) for c in p[2].split(",") if c],
                            "ram_used": int(p[3]), "ram_total": int(p[4]),
                            "up": float(p[5]), "down": float(p[6]), "disk": int(float(p[7])),
                            "gpu_load": int(float(p[8])), "vram_used": int(float(p[9])),
                            "vram_total": int(float(p[10])), "time": p[11],
                        }
                        hist.pop(0)
                        hist.append(d["cpu"])
                        have = True
                        last_data = now
                        _render(lcd, info, d, hist)
                except (ValueError, IndexError):
                    pass
            else:
                buf += ch
                if len(buf) > 400:
                    buf = ""

        if (not have or ticks_diff(now, last_data) > 3000):
            if ticks_diff(now, last_wait) > 600:
                last_wait = now
                dots = (dots + 1) % 4
                _waiting(lcd, dots)
                have = False
        sleep_ms(15)
