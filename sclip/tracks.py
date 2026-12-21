"""Extra tracks on a clip's timeline, FilmCraft's model (crates/project/src/track.rs, sequence.rs): video tracks
V2, V3 ... over the footage (V1) and audio tracks under it. Each track holds items (a media file placed at an output
time); a video item has an opacity and a blend mode (FilmCraft's intrinsic Opacity effect: "opacity" + "blend",
crates/render/src/blend.rs). The style's film grain is no longer drawn automatically: it is an item on an Overlay
track that you can move, trim, fade, re-blend or delete.

Times are seconds on the EDITED timeline (output time). Blends use the W3C Compositing formulas on display (sRGB)
values - exactly what the editor's live preview does with CSS mix-blend-mode, so the preview matches the export.

Media comes ONLY from your own folders: overlays, sfx and music (yours in workspace/<folder>, then the built-in
ones in assets/<folder>) and workspace/media (files you add in the editor). A video item can also be a picture (png/jpg/webp, its transparency kept), be
placed and sized like CapCut's picture-in-picture (`fit` fill|fit, `x`/`y` centre as fractions of the frame,
`scale`), fade in / out (`fade_in`/`fade_out` s), and a video you add plays its own sound (`sound`, `volume_db`)."""
import json
import re
import subprocess
import uuid
from pathlib import Path

import numpy as np

from . import config
from .util import forget, popen, run

FOLDERS = {"overlays": config.ROOT / "assets" / "overlays", "media": config.WORKSPACE / "media",   # media = your uploads
           "sfx": config.ROOT / "assets" / "sfx", "music": config.ROOT / "assets" / "music"}   # the built-in ones
OWN = {k: config.WORKSPACE / k for k in ("overlays", "sfx", "music")}   # yours, on this computer: these win


def _dirs(folder):
    return ([OWN[folder]] if folder in OWN else []) + [FOLDERS[folder]]
VIDEO_EXT = {".mp4", ".mov", ".webm", ".m4v", ".mkv"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}   # stills on a video track (FilmCraft imports stills as clips)
FITS = ("fill", "fit")   # cover the frame / fit inside it (CapCut's default for a clip you add)
ADJUST = ("brightness", "contrast", "saturation")   # CapCut's Adjustment, -100..100 (0 = as shot)
# the blend modes the browser draws (CSS mix-blend-mode = W3C Compositing), so the preview is the export
BLENDS = ("normal", "multiply", "screen", "overlay", "darken", "lighten", "color-dodge", "color-burn", "hard-light",
          "soft-light", "difference", "exclusion", "hue", "saturation", "color", "luminosity")
SR = 48000


# ---------------- your media
def resolve(src):
    """'overlays/film_grain.mp4' -> its path, only inside your media folders (None otherwise)."""
    folder, _, name = str(src or "").partition("/")
    if folder not in FOLDERS or not name or name != Path(name).name or name.startswith("."):
        return None
    return next((p for p in (d / name for d in _dirs(folder)) if p.is_file()), None)


def kind_of(path):
    ext = Path(path).suffix.lower()
    return "video" if ext in VIDEO_EXT else "audio" if ext in AUDIO_EXT else "image" if ext in IMAGE_EXT else None


def track_kind(kind):
    """The track a media kind goes on: pictures go on video tracks."""
    return "video" if kind == "image" else kind


_DUR = {}
_DIMS = {}


def dims(path):
    """(width, height) of a video or picture (display size, rotation applied), (0, 0) if unknown / audio."""
    path = Path(path)
    key = (str(path), path.stat().st_mtime_ns)
    if key not in _DIMS:
        r = run([config.need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                 "stream=width,height:stream_side_data=rotation", "-of", "json", str(path)], check=False, timeout=30)
        w = h = 0
        try:
            st = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
            w, h = int(st.get("width") or 0), int(st.get("height") or 0)
            rot = next((abs(int(float(s.get("rotation") or 0))) for s in st.get("side_data_list") or [] if "rotation" in s), 0)
            if rot % 180 == 90:
                w, h = h, w
        except (ValueError, TypeError, IndexError):
            pass
        _DIMS[key] = (w, h)
    return _DIMS[key]


def duration(path):
    path = Path(path)
    key = (str(path), path.stat().st_mtime_ns)
    if key not in _DUR:
        r = run([config.need("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                check=False, timeout=30)
        try:
            _DUR[key] = round(float((r.stdout or "").strip()), 3)
        except ValueError:
            _DUR[key] = 0.0
    return _DUR[key]


def library(style=None):
    """Every usable file in your media folders: [{src, name, kind, folder, duration}]. With a style: only the
    overlays that style lists (OVERLAYS in sclip/styles/<style>); your added media, sounds and songs stay."""
    out = []
    for folder in FOLDERS:
        seen = set()
        for d in _dirs(folder):
            for p in (sorted(d.iterdir()) if d.is_dir() else []):
                k = kind_of(p) if p.is_file() and not p.name.startswith(".") else None
                if k and p.name not in seen and not p.name.endswith(".part") and (style is None or overlay_ok(f"{folder}/{p.name}", style)):
                    seen.add(p.name)
                    out.append(info(p, folder))
    return out


def overlay_ok(src, style):
    """A file from assets/overlays only goes on a clip whose style lists it; everything else always may."""
    from . import styles
    folder, _, name = str(src or "").partition("/")
    return folder != "overlays" or styles.overlay_ok(style, Path(name).stem)


def info(p, folder):
    """{src, name, kind, folder, duration, w, h} of one of your files."""
    k = kind_of(p)
    w, h = dims(p) if k in ("video", "image") else (0, 0)
    return {"src": f"{folder}/{p.name}", "name": p.stem, "kind": k, "folder": folder,
            "duration": 0.0 if k == "image" else duration(p), "w": w, "h": h}


def safe_name(name):
    name = re.sub(r"[^\w.\- ]", "_", str(name or ""))[-100:].strip(" .")
    return name if kind_of(name) else None


# ---------------- the tracks of a clip
def default_tracks(short, st):
    """Tracks for a clip you haven't edited yet: the style's film grain as an Overlay item over the whole clip (what
    the render used to add by itself), screen-blended at the style's strength."""
    film = float(st.get("film") or 0)
    if film <= 0 or not _any_grain() or not overlay_ok(_any_grain(), short.get("style")):
        return []
    return [{"id": "v2", "kind": "video", "name": "Overlay", "hidden": False, "items": [
        {"id": "grain", "src": _any_grain(), "start": 0.0, "dur": 0.0, "full": True, "in": 0.0, "loop": True,
         "opacity": round(film, 3), "blend": "screen", "name": "Film grain"}]}]


def _any_grain():
    for ext in (".mp4", ".mov", ".webm"):
        if resolve(f"overlays/film_grain{ext}"):
            return f"overlays/film_grain{ext}"
    return None


def _num(v, lo, hi, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return default if x != x else max(lo, min(hi, x))


def check(raw):
    """Keep only sane tracks/items (your media only, times and levels in range). Raises on nonsense."""
    if not isinstance(raw, list):
        raise ValueError("Invalid tracks")
    out = []
    for k, tr in enumerate(raw[:12]):
        if not isinstance(tr, dict) or tr.get("kind") not in ("video", "audio"):
            continue
        items = []
        for it in (tr.get("items") or [])[:60]:
            if not isinstance(it, dict):
                continue
            p = resolve(it.get("src"))
            if not p or track_kind(kind_of(p)) != tr["kind"]:
                continue
            item = {"id": re.sub(r"[^\w-]", "", str(it.get("id") or uuid.uuid4().hex[:8]))[:24] or uuid.uuid4().hex[:8],
                    "src": it["src"], "name": str(it.get("name") or p.stem)[:60],
                    "start": round(_num(it.get("start"), 0, 36000, 0), 3),
                    "dur": round(_num(it.get("dur"), 0, 36000, 0), 3),
                    "in": round(_num(it.get("in"), 0, 36000, 0), 3),
                    "loop": bool(it.get("loop")), "full": bool(it.get("full"))}
            if item["dur"] < 0.05 and not item["full"]:
                continue
            if tr["kind"] == "video":
                item["opacity"] = round(_num(it.get("opacity"), 0, 1, 1), 3)
                item["blend"] = it.get("blend") if it.get("blend") in BLENDS else "normal"
                # where it sits (CapCut's picture-in-picture): written only when not the old full-frame cover
                if it.get("fit") in FITS and it["fit"] != "fill":
                    item["fit"] = it["fit"]
                # CapCut's Transform: scale (width when not uniform) + scale_y, rotation in degrees (clockwise)
                for key, lo, hi, default in (("x", -1, 2, .5), ("y", -1, 2, .5), ("scale", .05, 5, 1),
                                             ("rot", -3600, 3600, 0)):
                    v = round(_num(it.get(key), lo, hi, default), 4)
                    if v != default:
                        item[key] = v
                if it.get("scale_y") is not None:
                    item["scale_y"] = round(_num(it.get("scale_y"), .05, 5, 1), 4)
                if it.get("blend_off"):   # the Blend box unticked: drawn plainly at full strength
                    item["blend_off"] = True
                adj = it.get("adj") if isinstance(it.get("adj"), dict) else {}
                adj = {k: round(_num(adj.get(k), -100, 100, 0), 1) for k in ADJUST if adj.get(k) is not None}
                adj = {k: v for k, v in adj.items() if v}
                if adj:
                    item["adj"] = adj
                    if it.get("adj_off"):
                        item["adj_off"] = True
                if kind_of(p) == "video" and it.get("sound"):   # a clip you add plays its own sound
                    item["sound"] = True
                    item["volume_db"] = round(_num(it.get("volume_db"), -60, 12, 0), 1)
                    for key in ("afade_in", "afade_out"):   # its sound's fades (the Audio tab)
                        v = round(_num(it.get(key), 0, 30, 0), 3)
                        if v > 0:
                            item[key] = v
            else:
                item["volume_db"] = round(_num(it.get("volume_db"), -60, 12, 0), 1)
            if kind_of(p) != "image":
                v = round(_num(it.get("speed"), .1, 10, 1), 3)
                if v != 1:
                    item["speed"] = v
            for key in ("fade_in", "fade_out"):   # seconds; the picture's fade (video), the level (audio)
                v = round(_num(it.get(key), 0, 30, 0), 3)
                if v > 0:
                    item[key] = v
            items.append(item)
        out.append({"id": re.sub(r"[^\w-]", "", str(tr.get("id") or f"t{k}"))[:24] or f"t{k}", "kind": tr["kind"],
                    "name": str(tr.get("name") or ("Video" if tr["kind"] == "video" else "Audio"))[:40],
                    "hidden": bool(tr.get("hidden")), "muted": bool(tr.get("muted")), "items": items})
    return out


def of(short, st):
    """The clip's tracks: yours, or the default ones."""
    trs = short["tracks"] if isinstance(short.get("tracks"), list) else default_tracks(short, st)
    # an overlay the clip's style doesn't list is left out (you can't bring another style's overlays in)
    return [dict(tr, items=[it for it in tr.get("items") or [] if overlay_ok(it.get("src"), short.get("style"))])
            for tr in trs]


def span(item, total):
    """(start, end) of an item on a timeline `total` seconds long."""
    if item.get("full"):
        return 0.0, total
    return item["start"], min(total, item["start"] + item["dur"])


def video_items(tracks, total):
    """Visible video items, bottom track first (V2 under V3), each with its (start, end)."""
    out = []
    for tr in tracks:
        if tr["kind"] == "video" and not tr.get("hidden"):
            for it in tr["items"]:
                a, b = span(it, total)
                if b - a > 1e-3 and resolve(it["src"]):
                    out.append((it, a, b))
    return out


# ---------------- the export: frames
def fade(item, t, a, b):
    """0-1: the item's fade in / fade out at output time t (linear, as the editor's preview)."""
    k = 1.0
    fi, fo = float(item.get("fade_in") or 0), float(item.get("fade_out") or 0)
    if fi > 0:
        k = min(k, (t - a) / fi)
    if fo > 0:
        k = min(k, (b - t) / fo)
    return max(0.0, min(1.0, k))


def is_default_place(item):
    return (item.get("fit") or "fill") == "fill" and item.get("x", .5) == .5 and item.get("y", .5) == .5 \
        and item.get("scale", 1) == 1 and item.get("scale_y") is None and not item.get("rot")


def place(item, mw, mh, W, H):
    """Where a picture of mw x mh goes on the W x H frame before its rotation: (left, top, width, height) in pixels,
    unrounded. Cover ("fill") or fit inside ("fit"), times `scale` (and `scale_y` for the height when not uniform),
    centred on (x, y) as fractions of the frame; `rot` turns it about that centre. The editor's preview uses the same
    numbers (placeBox in app.js) and CSS rotate()."""
    k = (max if (item.get("fit") or "fill") == "fill" else min)(W / mw, H / mh)
    sx = float(item.get("scale", 1))
    sy = float(item["scale_y"]) if item.get("scale_y") is not None else sx
    w, h = mw * k * sx, mh * k * sy
    return float(item.get("x", .5)) * W - w / 2, float(item.get("y", .5)) * H - h / 2, w, h


def _box(item, mw, mh, W, H):
    """Integer box (left, top, w, h) and its visible part (x0, y0, x1, y1) on the frame, or None when off-frame."""
    left, top, w, h = place(item, mw, mh, W, H)
    wi, hi = max(1, int(round(w))), max(1, int(round(h)))
    left, top = int(round(left)), int(round(top))
    x0, y0, x1, y1 = max(0, left), max(0, top), min(W, left + wi), min(H, top + hi)
    if x1 <= x0 or y1 <= y0:
        return None
    return (left, top, wi, hi), (x0, y0, x1, y1)


def adjust(img, item):
    """CapCut's Adjustment as the browser's CSS filters draw it (Filter Effects spec, on sRGB values, clamped after
    each step, in this order): brightness(b) contrast(c) saturate(s), each 1 + value / 100."""
    adj = item.get("adj")
    if not adj or item.get("adj_off"):
        return img
    x = img.astype(np.float32) / 255.0
    b = 1 + float(adj.get("brightness", 0)) / 100
    c = 1 + float(adj.get("contrast", 0)) / 100
    s = max(0.0, 1 + float(adj.get("saturation", 0)) / 100)
    if b != 1:
        x = np.clip(x * b, 0, 1)
    if c != 1:
        x = np.clip((x - 0.5) * c + 0.5, 0, 1)
    if s != 1:   # BGR order; the spec's matrix is for RGB
        m = np.array([[0.213 + 0.787 * s, 0.715 - 0.715 * s, 0.072 - 0.072 * s],
                      [0.213 - 0.213 * s, 0.715 + 0.285 * s, 0.072 - 0.072 * s],
                      [0.213 - 0.213 * s, 0.715 - 0.715 * s, 0.072 + 0.928 * s]], np.float32)
        x = np.clip(x[..., ::-1] @ m.T, 0, 1)[..., ::-1]
    return (x * 255.0 + 0.5).astype(np.uint8)


def _turned(img, alpha, item, W, H):
    """A picture already scaled to its box, turned by `rot` degrees about the box centre and cut to the frame:
    (bgr, alpha, x0, y0) or None. Its corners become see-through (alpha), as the browser draws a rotated element."""
    import cv2
    hi, wi = img.shape[:2]
    cx = float(item.get("x", .5)) * W
    cy = float(item.get("y", .5)) * H
    a = np.radians(float(item.get("rot", 0)))
    bw = int(np.ceil(abs(wi * np.cos(a)) + abs(hi * np.sin(a)))) + 2
    bh = int(np.ceil(abs(wi * np.sin(a)) + abs(hi * np.cos(a)))) + 2
    m = cv2.getRotationMatrix2D((wi / 2, hi / 2), -float(item.get("rot", 0)), 1.0)   # cv2: + = anticlockwise
    m[0, 2] += bw / 2 - wi / 2
    m[1, 2] += bh / 2 - hi / 2
    bgr = cv2.warpAffine(img, m, (bw, bh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    base = alpha if alpha is not None else np.ones((hi, wi), np.float32)
    al = cv2.warpAffine(base, m, (bw, bh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    L, T = int(round(cx - bw / 2)), int(round(cy - bh / 2))
    x0, y0, x1, y1 = max(0, L), max(0, T), min(W, L + bw), min(H, T + bh)
    if x1 <= x0 or y1 <= y0:
        return None
    return (np.ascontiguousarray(bgr[y0 - T:y1 - T, x0 - L:x1 - L]), np.ascontiguousarray(al[y0 - T:y1 - T, x0 - L:x1 - L]),
            x0, y0)


class Reader:
    """One video item's frames, in order, from its in-point (looped when asked, at its speed): cover-cropped to
    W x H, or scaled, turned and placed where you put it. next() -> (bgr, alpha or None, x0, y0) or None."""

    def __init__(self, item, W, H, fps):
        self.W, self.H, self.item = W, H, item
        p = resolve(item["src"])
        self.done, self.proc, self.turn = False, None, bool(item.get("rot"))
        speed = float(item.get("speed", 1))
        pts = f"setpts=PTS/{speed:.6f}," if speed != 1 else ""
        if is_default_place(item):
            vf = f"{pts}fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},format=bgr24"
            self.x0 = self.y0 = 0
            self.w, self.h = W, H
        else:
            mw, mh = dims(p)
            box = _box(item, mw, mh, W, H) if mw and mh else None
            if not box and not (self.turn and mw and mh):
                self.done = True
                return
            if self.turn:   # the whole scaled picture: turned and cut to the frame in next()
                left, top, wi, hi = place(item, mw, mh, W, H)
                self.w, self.h = max(1, int(round(wi))), max(1, int(round(hi)))
                self.x0 = self.y0 = 0
                vf = f"{pts}fps={fps},scale={self.w}:{self.h}:flags=bicubic,setsar=1,format=bgr24"
            else:
                (left, top, wi, hi), (x0, y0, x1, y1) = box
                self.x0, self.y0, self.w, self.h = x0, y0, x1 - x0, y1 - y0
                vf = (f"{pts}fps={fps},scale={wi}:{hi}:flags=bicubic,setsar=1,crop={self.w}:{self.h}:{x0 - left}:{y0 - top},"
                      "format=bgr24")
        loop = ["-stream_loop", "-1"] if item.get("loop") else []
        self.proc = popen([config.need("ffmpeg"), "-v", "error", *loop, "-ss", f"{item.get('in', 0):.3f}", "-i", str(p),
                           "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)

    def next(self):
        if self.done:
            return None
        n = self.w * self.h * 3
        raw = self.proc.stdout.read(n)
        if len(raw) < n:
            self.done = True
            return None
        img = adjust(np.frombuffer(raw, np.uint8).reshape(self.h, self.w, 3), self.item)
        if self.turn:
            return _turned(img, None, self.item, self.W, self.H)
        return img, None, self.x0, self.y0

    def close(self):
        if self.proc is None:
            return
        try:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait(timeout=5)
        except Exception:
            pass
        forget(self.proc)


class Still:
    """A picture item: decoded, adjusted, placed (and turned) once, its transparency kept; the same layer every
    frame."""

    def __init__(self, item, W, H, fps=None):
        import cv2
        self.layer = None
        p = resolve(item["src"])
        img = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_UNCHANGED) if p else None
        if img is None:
            return
        if img.dtype != np.uint8:
            img = (img / 257).astype(np.uint8) if img.dtype == np.uint16 else np.clip(img, 0, 255).astype(np.uint8)
        if img.ndim == 2:
            img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        mh, mw = img.shape[:2]
        left, top, w, h = place(item, mw, mh, W, H)
        wi, hi = max(1, int(round(w))), max(1, int(round(h)))
        if item.get("rot"):
            big = cv2.resize(img, (wi, hi), interpolation=cv2.INTER_AREA if wi < mw else cv2.INTER_CUBIC)
            alpha = big[..., 3].astype(np.float32) / 255.0 if big.shape[2] == 4 else None
            self.layer = _turned(adjust(np.ascontiguousarray(big[..., :3]), item), alpha, item, W, H)
            return
        box = _box(item, mw, mh, W, H)
        if not box:
            return
        (left, top, wi, hi), (x0, y0, x1, y1) = box
        interp = cv2.INTER_AREA if wi < mw else cv2.INTER_CUBIC
        img = cv2.resize(img, (wi, hi), interpolation=interp)[y0 - top:y1 - top, x0 - left:x1 - left]
        alpha = None
        if img.shape[2] == 4:
            alpha = img[..., 3].astype(np.float32) / 255.0
            img = np.ascontiguousarray(img[..., :3])
            if alpha.min() >= 1.0:
                alpha = None
        self.layer = (adjust(img, item), alpha, x0, y0)

    def next(self):
        return self.layer

    def close(self):
        self.layer = None


class Frames:
    """All visible video / picture items of a render: next(t) -> [(layer, item, fade)] for output time t (called once
    per output frame, in order); layer = (bgr, alpha or None, x0, y0). A reader opens on its item's first frame and
    closes after its last."""

    def __init__(self, tracks, total, W, H, fps):
        self.items = video_items(tracks, total)
        self.W, self.H, self.fps = W, H, fps
        self.readers = {}

    def __bool__(self):
        return bool(self.items)

    def next(self, t):
        out = []
        for k, (it, a, b) in enumerate(self.items):
            if a - 1e-6 <= t < b:
                rd = self.readers.get(k)
                if rd is None:
                    cls = Still if kind_of(it["src"]) == "image" else Reader
                    rd = self.readers[k] = cls(it, self.W, self.H, self.fps)
                f = rd.next()
                if f is not None:
                    out.append((f, it, fade(it, t, a, b)))
            elif t >= b and k in self.readers:
                self.readers.pop(k).close()
        return out

    def close(self):
        for rd in self.readers.values():
            rd.close()
        self.readers.clear()


def _lum(c):
    return 0.3 * c[..., 0] + 0.59 * c[..., 1] + 0.11 * c[..., 2]


def _clip_color(c):
    lum = _lum(c)[..., None]
    n = c.min(-1, keepdims=True)
    x = c.max(-1, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        c = np.where(n < 0, lum + (c - lum) * lum / np.maximum(lum - n, 1e-6), c)
        c = np.where(x > 1, lum + (c - lum) * (1 - lum) / np.maximum(x - lum, 1e-6), c)
    return c


def _set_lum(c, lum):
    return _clip_color(c + (lum - _lum(c))[..., None])


def _sat(c):
    return c.max(-1) - c.min(-1)


def _set_sat(c, s):
    mx, mn = c.max(-1, keepdims=True), c.min(-1, keepdims=True)
    rng = mx - mn
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(rng > 1e-6, (c - mn) * s[..., None] / np.maximum(rng, 1e-6), 0.0)
    return out


def _mix(b, s, mode):
    """W3C blend B(cb, cs) on 0-1 RGB floats."""
    if mode == "multiply":
        return b * s
    if mode == "screen":
        return b + s - b * s
    if mode == "overlay":
        return _mix(s, b, "hard-light")
    if mode == "darken":
        return np.minimum(b, s)
    if mode == "lighten":
        return np.maximum(b, s)
    if mode == "color-dodge":
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(b <= 0, 0.0, np.where(s >= 1, 1.0, np.minimum(1.0, b / np.maximum(1 - s, 1e-6))))
    if mode == "color-burn":
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(b >= 1, 1.0, np.where(s <= 0, 0.0, 1 - np.minimum(1.0, (1 - b) / np.maximum(s, 1e-6))))
    if mode == "hard-light":
        return np.where(s <= 0.5, b * 2 * s, _mix(b, 2 * s - 1, "screen"))
    if mode == "soft-light":
        d = np.where(b <= 0.25, ((16 * b - 12) * b + 4) * b, np.sqrt(b))
        return np.where(s <= 0.5, b - (1 - 2 * s) * b * (1 - b), b + (2 * s - 1) * (d - b))
    if mode == "difference":
        return np.abs(b - s)
    if mode == "exclusion":
        return b + s - 2 * b * s
    if mode == "hue":
        return _set_lum(_set_sat(s, _sat(b)), _lum(b))
    if mode == "saturation":
        return _set_lum(_set_sat(b, _sat(s)), _lum(b))
    if mode == "color":
        return _set_lum(s, _lum(b))
    if mode == "luminosity":
        return _set_lum(b, _lum(s))
    return s


def blend(canvas, layer, mode, opacity):
    """canvas (BGR uint8) with `layer` blended on top: (1 - opacity) * canvas + opacity * B(canvas, layer)."""
    if layer is None or opacity <= 0.001:
        return canvas
    import cv2
    canvas = np.ascontiguousarray(canvas, dtype=np.uint8)
    layer = np.ascontiguousarray(layer, dtype=np.uint8)
    if mode == "screen":   # the film grain: OpenCV's uint8 routines (~10x faster), same maths
        return cv2.add(canvas, cv2.multiply(cv2.bitwise_not(canvas), layer, scale=opacity / 255.0))
    if mode == "normal":
        return cv2.addWeighted(layer, opacity, canvas, 1 - opacity, 0)
    if mode == "multiply" and opacity >= 0.999:
        return cv2.multiply(canvas, layer, scale=1 / 255.0)
    b = canvas[..., ::-1].astype(np.float32) / 255.0   # RGB: the non-separable modes weigh the channels
    s = layer[..., ::-1].astype(np.float32) / 255.0
    out = np.clip(_mix(b, s, mode), 0, 1)
    out = b + (out - b) * opacity
    return (out[..., ::-1] * 255.0 + 0.5).astype(np.uint8)


def apply(canvas, layers):
    """Every overlay of this frame, bottom track first: (1 - a) * canvas + a * B(canvas, layer) over the layer's box,
    a = opacity x fade x the picture's own transparency (W3C compositing, as CSS draws it in the editor)."""
    for lay in layers or ():
        (img, alpha, x0, y0), it = lay[0], lay[1]
        off = bool(it.get("blend_off"))   # the Blend box unticked
        op = (1.0 if off else float(it.get("opacity", 1))) * (lay[2] if len(lay) > 2 else 1.0)
        if op <= 0.001:
            continue
        mode = "normal" if off else it.get("blend", "normal")
        h, w = img.shape[:2]
        if alpha is None and x0 == 0 and y0 == 0 and (h, w) == canvas.shape[:2]:
            canvas = blend(canvas, img, mode, op)
            continue
        canvas = np.array(canvas, dtype=np.uint8, copy=True)
        region = canvas[y0:y0 + h, x0:x0 + w]
        if alpha is None:
            canvas[y0:y0 + h, x0:x0 + w] = blend(region, img, mode, op)
        else:
            mixed = blend(region, img, mode, 1.0).astype(np.float32)
            base = region.astype(np.float32)
            a = (alpha * op)[..., None]
            canvas[y0:y0 + h, x0:x0 + w] = (base + (mixed - base) * a + 0.5).astype(np.uint8)
    return canvas


# ---------------- the export: sound
def audio_mix(tracks, total, path):
    """Your audio items, and the sound of video clips you added, mixed into one wav (48 kHz stereo, output time) at
    their own levels with their fades, or None. The export adds it AFTER the loudness step, so an item plays at the
    level you set (as FilmCraft's clip volume)."""
    n = int(total * SR) + 1
    bed, used = np.zeros((n, 2), np.float32), False
    for tr in tracks:
        if tr.get("muted") or (tr["kind"] == "video" and tr.get("hidden")):
            continue
        for it in tr["items"]:
            if tr["kind"] == "video" and not it.get("sound"):
                continue
            p = resolve(it["src"])
            a, b = span(it, total)
            if not p or b - a < 0.01 or kind_of(p) == "image":
                continue
            loop = ["-stream_loop", "-1"] if it.get("loop") else []
            speed = float(it.get("speed", 1))
            # speed like the editor's preview plays it (Web Audio playbackRate): faster = higher, as a tape
            af = ["-af", f"aresample={SR},asetrate={SR * speed:.3f},aresample={SR}"] if speed != 1 else []
            r = subprocess.run([config.need("ffmpeg"), "-v", "error", *loop, "-ss", f"{it.get('in', 0):.3f}", "-t",
                                f"{(b - a) * speed:.3f}", "-i", str(p), "-vn", "-ac", "2", *af, "-ar", str(SR),
                                "-f", "f32le", "-"], capture_output=True, timeout=300, **_no_window())
            x = np.frombuffer(r.stdout, np.float32)
            x = x[:len(x) // 2 * 2].reshape(-1, 2)
            i0 = int(round(a * SR))
            m = min(len(x), n - i0)
            if m > 0:
                g = np.full(m, 10 ** (float(it.get("volume_db", 0)) / 20), np.float32)
                fi, fo = (it.get("afade_in"), it.get("afade_out")) if tr["kind"] == "video" else (it.get("fade_in"), it.get("fade_out"))
                if fi or fo:   # a video's sound has its own fades (Audio tab); its picture's are fade_in / fade_out
                    tt = a + np.arange(m, dtype=np.float64) / SR
                    k = np.ones(m)
                    if fi:
                        k = np.minimum(k, (tt - a) / float(fi))
                    if fo:
                        k = np.minimum(k, (b - tt) / float(fo))
                    g *= np.clip(k, 0, 1).astype(np.float32)
                bed[i0:i0 + m] += x[:m] * g[:, None]
                used = True
    if not used:
        return None
    from . import sfx
    sfx.write_wav(path, bed)
    return path


def _no_window():
    from .plat import NO_WINDOW
    return NO_WINDOW


def summary(tracks):
    return json.dumps(tracks, sort_keys=True)
