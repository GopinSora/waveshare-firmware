# one-shot board diagnostic (run via: mpremote connect COM20 run diag.py)
import os
from machine import Pin

print("=== FILES / ===")
try:
    print(os.listdir("/"))
except Exception as e:
    print("ls err", repr(e))

print("=== CONFIG.TXT ===")
try:
    print(repr(open("/config.txt").read()))
except Exception as e:
    print("config read err", repr(e))

print("=== WRITE TEST ===")
try:
    f = open("/_wtest", "w"); f.write("hi"); f.close()
    print("wrote ok, readback:", repr(open("/_wtest").read()))
    os.remove("/_wtest")
    print("removed ok")
except Exception as e:
    print("WRITE ERR", repr(e))

print("=== RTC ===")
try:
    from pcf85063a import PCF85063A
    r = PCF85063A()
    print("datetime:", r.datetime(), "lost_power:", r.lost_power)
except Exception as e:
    print("rtc err", repr(e))

print("=== ACCEL m/s2 ===")
try:
    from qmi import QMI
    q = QMI()
    print("acc:", q.read_acc_xyz())
except Exception as e:
    print("imu err", repr(e))

print("=== CHARGE ===")
try:
    stat = Pin(47, Pin.IN, Pin.PULL_UP)
    print("BAT_STAT(47):", stat.value())
    import power
    print("voltage:", power.voltage())
    print("status(pct,v,chg,low):", power.status())
except Exception as e:
    print("power err", repr(e))

print("=== DONE ===")
