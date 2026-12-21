"""Builds dist/Framova-Mac.zip: Framova.app for the Mac, from this repo's committed code (git HEAD) - the exact same
app as the Windows copy, songs / sound effects / overlays included (assets/) - plus your media and settings from
workspace/ (put in ~/Framova/workspace on the Mac's first start; your projects are not included).

    python mac/make_app.py            (runs on Windows or the Mac; needs git, Pillow, OpenCV, numpy)

The zip keeps the Unix permissions (the app's program and scripts are executable), so the Mac's Archive Utility
unpacks a working app. Framova.app/Contents/MacOS/Framova = mac/Framova (copies the code to ~/Framova, runs
mac/setup.command once in Terminal, then mac/start.sh)."""
import io
import re
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MAC = ROOT / "mac"
DIST = ROOT / "dist"
APP = "Framova-Mac/Framova.app/Contents/"
WORKSPACE_KEEP = ["settings.json", "media"]   # yours; never runs/sources/cache/logs (songs, sfx, overlays: assets/, in git)
EXECUTABLE = re.compile(r"(\.sh|\.command)$|^clipper\.py$|^mac/Framova$")


def icon_png(size=1024):
    """The Framova mark (static/favicon.svg: the nova frame - a 9:16 frame whose top-right corner is a four-point
    star - white on black) on the Mac's icon grid: an 824 px rounded square in a 1024 canvas."""
    ss = 4                                   # drawn 4x larger, then shrunk: smooth edges
    n = size * ss
    box = 824 / 1024 * n                     # Apple's icon grid
    o = (n - box) / 2
    u = box / 64                             # one SVG unit
    img = np.zeros((n, n, 4), np.uint8)
    rr = int(round(15 / 64 * box))           # the SVG's rx 15
    x0, y0, x1, y1 = int(o), int(o), int(o + box), int(o + box)
    cv2.rectangle(img, (x0 + rr, y0), (x1 - rr, y1), (0, 0, 0, 255), -1)
    cv2.rectangle(img, (x0, y0 + rr), (x1, y1 - rr), (0, 0, 0, 255), -1)
    for cx, cy in ((x0 + rr, y0 + rr), (x1 - rr, y0 + rr), (x0 + rr, y1 - rr), (x1 - rr, y1 - rr)):
        cv2.circle(img, (cx, cy), rr, (0, 0, 0, 255), -1, cv2.LINE_AA)

    def pt(x, y):                            # translate(32 32) scale(0.72) translate(-32.25 -32.25), then the box
        return (o + (32 + 0.72 * (x - 32.25)) * u, o + (32 + 0.72 * (y - 32.25)) * u)

    def arc(cx, cy, r, a0, a1, k=24):
        return [(cx + r * np.cos(np.radians(a)), cy + r * np.sin(np.radians(a))) for a in np.linspace(a0, a1, k)]

    # M24 10 H21 A8 8 0 0 0 13 18 V52 A8 8 0 0 0 21 60 H34 A8 8 0 0 0 42 52 V32
    frame = [(24, 10), *arc(21, 18, 8, 270, 180), *arc(21, 52, 8, 180, 90), *arc(34, 52, 8, 90, 0), (42, 32)]
    poly = np.array([pt(x, y) for x, y in frame]) * 16
    w = int(round(6.5 * 0.72 * u))
    cv2.polylines(img, [poly.astype(np.int32)], False, (255, 255, 255, 255), w, cv2.LINE_AA, shift=4)
    for p in (poly[0], poly[-1]):            # round caps
        cv2.circle(img, tuple((p).astype(np.int32)), w * 8, (255, 255, 255, 255), -1, cv2.LINE_AA, shift=4)

    def quad(p0, c, p1, k=32):
        t = np.linspace(0, 1, k)[:, None]
        return (1 - t) ** 2 * np.array(p0) + 2 * (1 - t) * t * np.array(c) + t ** 2 * np.array(p1)

    # M42 2 Q43.4 12.6 54 14 Q43.4 15.4 42 26 Q40.6 15.4 30 14 Q40.6 12.6 42 2 Z
    star = np.vstack([quad((42, 2), (43.4, 12.6), (54, 14)), quad((54, 14), (43.4, 15.4), (42, 26)),
                      quad((42, 26), (40.6, 15.4), (30, 14)), quad((30, 14), (40.6, 12.6), (42, 2))])
    spoly = np.array([pt(x, y) for x, y in star]) * 16
    cv2.fillPoly(img, [spoly.astype(np.int32)], (255, 255, 255, 255), cv2.LINE_AA, shift=4)
    small = cv2.resize(img, (size, size), interpolation=cv2.INTER_AREA)
    return Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGRA2RGBA))


def icns_bytes():
    buf = io.BytesIO()
    icon_png().save(buf, format="ICNS", sizes=[(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512), (1024, 1024)])
    return buf.getvalue()


def main():
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", "app", "sclip", "clipper.py", "mac", "assets", ".claude"],
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        print("Note: uncommitted changes are NOT in the Mac app (it is built from git HEAD):\n" + dirty)
    version = re.search(r'APP_VERSION = "(v\d+)"', (ROOT / "app/static/app.js").read_text(encoding="utf-8")).group(1)
    tar = subprocess.run(["git", "-C", str(ROOT), "-c", "core.autocrlf=false", "archive", "--format=tar", "HEAD"], capture_output=True, check=True).stdout
    DIST.mkdir(exist_ok=True)
    out = DIST / "Framova-Mac.zip"
    now = time.localtime()[:6]

    def put(z, name, data, mode=0o644, when=now):
        zi = zipfile.ZipInfo(name, date_time=when)
        zi.create_system = 3                  # Unix: the Mac keeps the permissions below
        zi.external_attr = (0o100000 | mode) << 16
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, data)

    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        plist = (MAC / "Info.plist").read_text(encoding="utf-8").replace("VERSION", version.lstrip("v"))
        put(z, APP + "Info.plist", plist.encode())   # LSMinimumSystemVersion 14: the packages need it
        put(z, APP + "PkgInfo", b"APPL????")
        put(z, APP + "MacOS/Framova", (MAC / "Framova").read_bytes().replace(b"\r\n", b"\n"), 0o755)
        put(z, APP + "Resources/Framova.icns", icns_bytes())
        with tarfile.open(fileobj=io.BytesIO(tar)) as t:   # the code, exactly as committed
            for m in t.getmembers():
                if not m.isfile():
                    continue
                data = t.extractfile(m).read()
                exe = bool(m.mode & 0o100) or bool(EXECUTABLE.search(m.name))   # git's +x, or a script by name
                if exe:
                    data = data.replace(b"\r\n", b"\n")   # a script with Windows line ends won't run on the Mac
                put(z, APP + "Resources/app/" + m.name, data, 0o755 if exe else 0o644, time.localtime(m.mtime)[:6])
                n += 1
        ws = ROOT / "workspace"
        for item in WORKSPACE_KEEP:              # your own files, for the Mac's first start
            p = ws / item
            for f in ([p] if p.is_file() else sorted(p.rglob("*")) if p.is_dir() else []):
                if f.is_file():
                    put(z, APP + "Resources/workspace/" + f.relative_to(ws).as_posix(), f.read_bytes(),
                        when=time.localtime(f.stat().st_mtime)[:6])
        put(z, "Framova-Mac/Read me first.txt", (MAC / "README-MAC.txt").read_bytes().replace(b"\r\n", b"\n"))
    print(f"{out}  ({out.stat().st_size / 2**20:.0f} MB, {n} code files, Framova {version}, git {head})")


if __name__ == "__main__":
    sys.exit(main())
