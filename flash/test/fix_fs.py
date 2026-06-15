# create + mount the internal lfs2 filesystem (the custom build never did this)
import os
import rp2

bdev = rp2.Flash()
try:
    fs = os.VfsLfs2(bdev, progsize=256)
    print("existing lfs2 found")
except Exception as e:
    print("no fs (%s) -> formatting" % e)
    os.VfsLfs2.mkfs(bdev, progsize=256)
    fs = os.VfsLfs2(bdev, progsize=256)
try:
    os.mount(fs, "/")
    print("mounted /")
except Exception as e:
    print("mount note:", e)

with open("/config.txt", "w") as f:
    f.write("bright=60\n")
print("WRITE OK, readback:", repr(open("/config.txt").read()))
print("listdir /:", os.listdir("/"))
