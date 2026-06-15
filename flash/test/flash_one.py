# flash_one.py <file> [<file> ...] — write small files to the board via a
# single mpremote exec each (no chunk handshake to stall), then reset once.
# Usage: python flash_one.py es8311.py
import base64
import subprocess
import sys

PORT = "COM20"


def write_file(fn):
    data = open(fn, "rb").read()
    b64 = base64.b64encode(data).decode()
    code = (
        "import binascii\n"
        "f=open('%s','wb')\n"
        "f.write(binascii.a2b_base64('%s'))\n"
        "f.close()\n"
        "import os;print('OK',os.stat('%s')[6])" % (fn, b64, fn)
    )
    r = subprocess.run(
        [sys.executable, "-m", "mpremote", "connect", PORT, "exec", code],
        capture_output=True, text=True, timeout=40,
    )
    print(fn, "->", r.stdout.strip(), r.stderr.strip()[:120], "rc", r.returncode)
    return r.returncode == 0


ok = True
for fn in sys.argv[1:]:
    try:
        if not write_file(fn):
            ok = False
            break
    except subprocess.TimeoutExpired:
        print(fn, "-> TIMEOUT")
        ok = False
        break

if ok:
    r = subprocess.run([sys.executable, "-m", "mpremote", "connect", PORT, "reset"],
                       capture_output=True, text=True, timeout=20)
    print("reset rc", r.returncode)
