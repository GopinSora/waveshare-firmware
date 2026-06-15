# wipe every file/dir on the internal filesystem so the FROZEN modules run
# (stale .py on the lfs were shadowing the frozen fixes) and configs regenerate.
import os


def rmrf(p):
    try:
        if os.stat(p)[0] & 0x4000:          # directory
            for f in os.listdir(p):
                rmrf(p.rstrip("/") + "/" + f)
            os.rmdir(p)
        else:
            os.remove(p)
    except Exception as e:
        print("err", p, repr(e))


for f in os.listdir("/"):
    rmrf("/" + f)
print("after wipe, listdir / =", os.listdir("/"))
