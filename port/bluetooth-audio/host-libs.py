from pathlib import Path
import re
import shutil
import subprocess
import sys

root, target = map(Path, sys.argv[1:])
root = root.resolve()
target.mkdir(parents=True, exist_ok=True)
libdir = target / "lib"
libdir.mkdir(exist_ok=True)
libpaths = [root / name for name in ["lib","usr/lib"]]
app = root / "usr/bin/qemu-system-aarch64"
shutil.copy2(app, target / app.name)
shutil.copy2(root / "lib/ld-musl-aarch64.so.1", target / "ld-musl-aarch64.so.1")
pending = [app]
seen = set()
while pending:
    p = pending.pop()
    out = subprocess.check_output(["readelf", "-dW", p]).decode()
    for name in re.findall(r'\(NEEDED\).*?\[([^\]]+)\]', out):
        if name in seen: continue
        seen.add(name)
        src = next(d / name for d in libpaths if (d / name).exists())
        shutil.copy2(src,libdir/name)
        pending.append(src)
