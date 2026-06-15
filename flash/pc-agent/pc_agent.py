# pc_agent.py — streams real PC stats to the Waveshare bar display.
#
#   pip install pyserial psutil
#   python pc_agent.py
#
# Sends one INFO line on connect, then S lines twice a second.
#   INFO|cpu_name|phys|logical|ram_total_mb|gpu_name|Y,m,d,H,M,S  (sets the RTC)
#   S|cpu|c0,c1,..|ram_used_mb|ram_total_mb|up_kbs|down_kbs|disk|gpu_load|vram_used|vram_total|HH:MM:SS
import time
import subprocess

try:
    import psutil
    import serial
    import serial.tools.list_ports
except ImportError:
    raise SystemExit("Missing deps. Run:  pip install pyserial psutil")

VID_RPI = 0x2E8A
INTERVAL = 0.5


def cpu_name():
    try:
        import winreg

        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                           r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    except Exception:
        import platform

        return platform.processor() or "CPU"


def _nvidia_smi():
    try:
        out = subprocess.check_output(
            ["nvidia-smi",
             "--query-gpu=name,utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL, timeout=2,
        ).decode().strip().splitlines()[0]
        name, load, used, total = [x.strip() for x in out.split(",")]
        return name, float(load), float(used), float(total)
    except Exception:
        return None


def gpu_name_fallback():
    try:
        out = subprocess.check_output(
            ["wmic", "path", "win32_VideoController", "get", "name"],
            stderr=subprocess.DEVNULL, timeout=3,
        ).decode(errors="ignore").splitlines()
        names = [l.strip() for l in out[1:] if l.strip()]
        return names[0] if names else "GPU"
    except Exception:
        return "GPU"


def find_port():
    for p in serial.tools.list_ports.comports():
        if p.vid == VID_RPI:
            return p.device
    return None


def main():
    phys = psutil.cpu_count(logical=False) or 0
    logical = psutil.cpu_count() or 0
    ram_total_mb = psutil.virtual_memory().total // (1024 * 1024)
    cname = cpu_name()
    has_nv = _nvidia_smi() is not None
    gname = _nvidia_smi()[0] if has_nv else gpu_name_fallback()
    print("CPU:", cname, "| GPU:", gname)

    last_net = psutil.net_io_counters()
    last_t = time.time()
    ser = None
    while True:
        if ser is None:
            port = find_port()
            if not port:
                print("Waiting for board...")
                time.sleep(2)
                continue
            try:
                ser = serial.Serial(port, 115200, timeout=1, write_timeout=2)
                print("Connected:", port)
                # INFO also carries the PC clock so the board can auto-set its RTC
                ser.write(("INFO|%s|%d|%d|%d|%s|%s\n" % (
                    cname[:40], phys, logical, ram_total_mb, gname[:40],
                    time.strftime("%Y,%m,%d,%H,%M,%S"))).encode())
            except serial.SerialException:
                ser = None
                time.sleep(2)
                continue
        try:
            cores = psutil.cpu_percent(percpu=True)
            cpu = sum(cores) / len(cores) if cores else 0.0
            vm = psutil.virtual_memory()
            net = psutil.net_io_counters()
            now = time.time()
            dt = max(now - last_t, 0.001)
            up = (net.bytes_sent - last_net.bytes_sent) / dt / 1024
            down = (net.bytes_recv - last_net.bytes_recv) / dt / 1024
            last_net, last_t = net, now
            disk = psutil.disk_usage("C:\\").percent
            if has_nv:
                g = _nvidia_smi()
                gload, vused, vtot = (g[1], g[2], g[3]) if g else (-1, 0, 0)
            else:
                gload, vused, vtot = -1, 0, 0
            line = "S|%.0f|%s|%d|%d|%.0f|%.0f|%.0f|%.0f|%.0f|%.0f|%s\n" % (
                cpu, ",".join("%.0f" % c for c in cores),
                vm.used // (1024 * 1024), ram_total_mb, up, down, disk,
                gload, vused, vtot, time.strftime("%H:%M:%S"),
            )
            ser.write(line.encode())
            ser.reset_input_buffer()
        except serial.SerialException:
            print("Board disconnected, reconnecting...")
            try:
                ser.close()
            except Exception:
                pass
            ser = None
            time.sleep(2)
            continue
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
