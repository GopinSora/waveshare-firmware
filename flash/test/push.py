# Host-side reliable file uploader: pushes files to the board using many
# small mpremote exec calls (base64 chunks) instead of `fs cp`, which has
# proven flaky on this setup. Usage: python push.py file1.py file2.py ...
import base64
import pathlib
import subprocess
import sys
import time

PORT = "COM20"
CHUNK = 3000


def mp_exec(code, retries=6):
    for attempt in range(retries):
        try:
            r = subprocess.run(
                [sys.executable, "-m", "mpremote", "connect", PORT, "resume", "exec", code],
                capture_output=True,
                text=True,
                timeout=15,
            )
        except subprocess.TimeoutExpired:
            time.sleep(1.5)
            continue
        if r.returncode == 0:
            return r.stdout
        if "failed to access" in (r.stdout + r.stderr):
            time.sleep(1.5)
            continue
        raise RuntimeError((r.stdout + r.stderr).strip())
    raise RuntimeError("board unresponsive after retries (try replugging USB)")


def push(arg):
    # arg is "localpath" or "localpath=remotepath"
    if "=" in arg:
        src, dest = arg.split("=", 1)
    else:
        src, dest = arg, None
    p = pathlib.Path(src)
    data = p.read_bytes()
    name = dest or p.name
    # create remote parent dirs if needed
    parts = name.split("/")[:-1]
    cur = ""
    for d in parts:
        cur = cur + "/" + d if cur else d
        mp_exec("import os\ntry:\n    os.mkdir('%s')\nexcept OSError:\n    pass" % cur)
    for i in range(0, len(data), CHUNK):
        b64 = base64.b64encode(data[i : i + CHUNK]).decode()
        mode = "wb" if i == 0 else "ab"
        mp_exec(
            "import binascii\n"
            "f = open('%s', '%s')\n"
            "f.write(binascii.a2b_base64('%s'))\n"
            "f.close()" % (name, mode, b64)
        )
    out = mp_exec("import os; print(os.stat('%s')[6])" % name).strip()
    status = "OK" if out == str(len(data)) else "SIZE MISMATCH (%s vs %d)" % (out, len(data))
    print("pushed %-24s %6d bytes  %s" % (name, len(data), status))


if __name__ == "__main__":
    for f in sys.argv[1:]:
        push(f)
    print("ALL PUSHED")
