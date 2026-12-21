"""The poori am "IshowSpeed Edits Full Pack" (Alight Motion), replayed by the engine - moved in from the approved
sample. Every effect is a numpy / OpenCV function of the layer and its time; the pack's own
numbers (keyframes, easing, effect values) are in assets/pack/poori.json, exported from the pack's XML with the user's
later changes baked in (blue_glow: no pop; red_neon: no white outline; payoff cards: no shake).

What it gives the engine (each is OFF until a style lists it, sclip/styles/effects.py):
- text looks  ("pack_text"): an animated text element with "look": one of PRESETS - orange_glow, pink_wave,
  gold_shine, lilac_type, pink_glow, red_burn, blue_glow, red_neon. The preset's own in / hold / out animation plays
  over the element's time (text_frame).
- grade looks ("pack_look"): "teal_look" (cc1) and "warm_look" (cc2), the pack's adjustment stacks (grade).
- payoff cards ("payoff"): "aura" (+999 AURA, cold face over gold words) and "heart" (W SPEED, mending heart over
  green words) - PUNCHLINE cards for the payoff at the end of a clip,
  not intros: drop flash, emoji pop, glowing words, snow, strobe over the pack's colour look (payoff_frame).

Font: the pack uses LEMON MILK, which isn't installed; bundled Montserrat in capitals stands in (Bold Italic =
ExtraBold leaned 12 degrees). Text is drawn at the pack's own size (52 px on a 1080 frame) - the approved pixels -
then scaled to the element's size."""
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "assets" / "pack" / "poori.json"
MONT = ROOT / "assets" / "fonts" / "Montserrat-VF.ttf"
EMOJI = ROOT / "assets" / "emoji"
FONTS = {"LEMONMILK-BoldItalic.otf": (800, True), "LEMONMILK-Bold.otf": (800, False), "LEMONMILK-Medium.otf": (800, False)}
PAD_BIG = 120        # canvas round a preset drawn bigger than REF_PX (x its scale): holds every glow / shadow / warp
REF_PX = 52          # the pack's text size on a 1080-wide frame (the approved sample)
REF_SIZE = REF_PX / 1080
SIZE = 0.12          # a preset's default size: as big as plain animated text
SIZE_MAX = 0.24
COMP_H = 1300        # the pack's canvas height: y positions are measured from its middle
PRESETS = ("orange_glow", "pink_wave", "gold_shine", "lilac_type", "pink_glow", "red_burn", "blue_glow", "red_neon")
LOOKS = ("teal_look", "warm_look")
PAYOFFS = {"aura": {"emoji": "\U0001f976", "text": "+999 AURA", "look": 1, "emoji_y": 683.0, "text_y": 817.0, "scale": 1.27},
          "heart": {"emoji": "❤️‍\U0001fa79", "text": "“W SPEED”", "look": 2, "emoji_y": 717.0,
                    "text_y": 843.0, "scale": 0.873}}


# ---------------------------------------------------------------- the pack's numbers
def _dec(v):
    if isinstance(v, dict) and "kf" in v:
        return ("kf", [(float(t), _dec(x), e) for t, x, e in v["kf"]])
    if isinstance(v, dict):
        return {k: _dec(x) for k, x in v.items()}
    if isinstance(v, list):
        return np.array(v, np.float64) if all(isinstance(x, (int, float)) for x in v) else [_dec(x) for x in v]
    return v


_DATA = None


def data():
    global _DATA
    if _DATA is None:
        raw = json.loads(DATA.read_text(encoding="utf-8"))
        def lay(d):
            return {"text": d["text"], "font": d["font"], "dur": float(d["dur"]), "fill": _dec(d.get("fill")),
                    "stroke": (_dec(d["stroke"][0]), float(d["stroke"][1])) if d.get("stroke") else None,
                    "shadow": _dec(d.get("shadow")), "tf": _dec(d["tf"]), "fx": [(n, _dec(p)) for n, p in d["fx"]]}
        _DATA = {"presets": {k: lay(v) for k, v in raw["presets"].items()},
                 "payoffs": {k: lay(v) for k, v in raw["payoffs"].items()}}   # one assignment (frames draw on threads)
    return _DATA


def native_dur(look):
    """How long the preset runs in the pack (s)."""
    return data()["presets"][look]["dur"]


# ---------------------------------------------------------------- keyframes and easing (Alight Motion's)
def _bezier(x1, y1, x2, y2, p):
    lo, hi = 0.0, 1.0
    for _ in range(40):   # find s where x(s) = p, then return y(s)
        s = (lo + hi) / 2
        x = 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3
        lo, hi = (s, hi) if x < p else (lo, s)
    s = (lo + hi) / 2
    return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3


def ease(spec, p):
    if not spec:
        return p
    kind, *a = spec.split()
    a = [float(x) for x in a]
    if kind == "cubicBezier":
        return _bezier(*a, p)
    if kind == "elastic":   # overshoots and settles
        return 1 - math.exp(-4 * p) * math.cos(2 * math.pi * p / max(0.08, a[2] * 2.6)) if p < 1 else 1.0
    if kind == "cyclic":    # flickers between the two values (period = a[0] of the layer's time)
        return 0.5 + 0.5 * math.sin(2 * math.pi * p / max(1e-3, a[0]))
    return p


def at(v, u):
    """Value at u (0..1 of the layer's time). Each segment eases with the easing of the keyframe it arrives at."""
    if not (isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], str) and v[0] == "kf"):
        return v
    ks = v[1]
    if u <= ks[0][0]:
        return ks[0][1]
    if u >= ks[-1][0]:
        return ks[-1][1]
    for (t0, v0, _), (t1, v1, e1) in zip(ks, ks[1:]):
        if t0 <= u <= t1:
            q = ease(e1, (u - t0) / max(1e-9, t1 - t0))
            return v0 + (v1 - v0) * q
    return ks[-1][1]


def fx(lay, name):
    return [p for n, p in lay["fx"] if n == name]


# ---------------------------------------------------------------- drawing text (premultiplied RGBA float images)
_FONT = {}


def font(name, px):
    key = (name, px)
    f = _FONT.get(key)
    if f is None:
        wght, _ = FONTS.get(name, (700, False))
        f = ImageFont.truetype(str(MONT), px)
        f.set_variation_by_axes([wght])
        _FONT[key] = f
    return f


def text_mask(txt, fname, px, spacing, reveal=None, pad=260):
    """White letters (alpha 0..1) with Alight's letter spacing (share of the size), centred on a padded canvas, each
    letter with its own visibility for the Text Transform reveal."""
    txt = txt.upper()
    f = font(fname, px)
    track = spacing * px
    widths = [f.getlength(c) for c in txt]
    total = sum(widths) + track * (len(txt) - 1)
    asc, desc = f.getmetrics()
    w, h = int(total) + 2 * pad, asc + desc + 2 * pad
    out = np.zeros((h, w), np.float32)
    x = pad
    n = len(txt)
    for i, c in enumerate(txt):
        vis = 1.0 if reveal is None else reveal(i, n)
        if vis > 0.01 and c != " ":
            im = Image.new("L", (int(widths[i] + px), h), 0)
            ImageDraw.Draw(im).text((px // 2, pad), c, font=f, fill=255)
            a = np.asarray(im, np.float32) / 255 * vis
            x0 = int(x) - px // 2
            out[:, max(0, x0):x0 + a.shape[1]] = np.maximum(out[:, max(0, x0):x0 + a.shape[1]], a[:, max(0, -x0):][:, :max(0, w - max(0, x0))])
        x += widths[i] + track
    if FONTS.get(fname, (0, False))[1]:   # Bold Italic: lean it
        k = math.tan(math.radians(12))
        M = np.float32([[1, -k, k * h / 2], [0, 1, 0]])
        out = cv2.warpAffine(out, M, (w, h), flags=cv2.INTER_LINEAR)
    return out


def blur(img, sigma):
    if sigma < 0.3:
        return img
    if sigma > 12:   # big blurs on a smaller copy (same look, much faster)
        k = int(sigma // 6)
        small = cv2.resize(img, (max(1, img.shape[1] // k), max(1, img.shape[0] // k)), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), sigma / k)
        return cv2.resize(small, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    return cv2.GaussianBlur(img, (0, 0), sigma)


def over(top, bottom):
    """Premultiplied 'normal' compositing of RGBA float images."""
    return top + bottom * (1 - top[..., 3:4])


def rgba(color, alpha):
    c = np.zeros(alpha.shape + (4,), np.float32)
    c[..., :3] = np.asarray(color[:3], np.float32) * alpha[..., None]
    c[..., 3] = alpha
    return c


def value_noise(h, w, cell, z, seed=0, off=0):
    """Smooth noise 0..1 (bilinear-upsampled random grid), moving through z (evolution).
    off = the canvas is cut `off` px in on every side of a (h + 2 off) x (w + 2 off) one: same noise, smaller picture."""
    H, Wd = h + 2 * off, w + 2 * off
    def grid(s):
        rng = np.random.default_rng(seed * 1000 + s)
        g = rng.random((int(H / cell) + 3, int(Wd / cell) + 3)).astype(np.float32)
        return cv2.resize(g, (int(Wd + 3 * cell), int(H + 3 * cell)), interpolation=cv2.INTER_CUBIC)[off:off + h, off:off + w]
    z0 = math.floor(z)
    q = z - z0
    q = q * q * (3 - 2 * q)
    return np.clip(grid(z0) * (1 - q) + grid(z0 + 1) * q, 0, 1)


def displace(img, dx, dy):
    h, w = img.shape[:2]
    mx = np.broadcast_to(np.arange(w, dtype=np.float32)[None, :] - dx, (h, w))
    my = np.broadcast_to(np.arange(h, dtype=np.float32)[:, None] - dy, (h, w))
    return cv2.remap(img, np.ascontiguousarray(mx, np.float32), np.ascontiguousarray(my, np.float32), cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def bevel(img, a, p, smooth_new=False, k=1.0):
    """Smooth Bevel: light from angle_s across the letters' blurred edge -> highlight (colour_s), shade on the far side.
    k = drawing scale (text drawn k times the pack's size): the radius grows with it, the slope is put back."""
    r = float(p["radius"])
    elev = float(p["elevation"][1]) if smooth_new else float(p["elevation_s"])
    inten = float(p["intensity"][1]) if smooth_new else float(p["intensity_s"])
    inten_d = float(p["intensity"][0]) if smooth_new else float(p["intensity_d"]) * 0.5
    col = p["color_s"][:3]
    hgt = blur(a, r * k)
    gx = cv2.Sobel(hgt, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(hgt, cv2.CV_32F, 0, 1, ksize=3)
    ang = math.radians(float(p["angle_s"]))
    lit = -(gx * math.cos(ang) - gy * math.sin(ang)) * elev * min(1.0, r / 6)
    if k != 1.0:
        lit = lit * k
    spec = float(p["spec"])
    hi = np.clip(lit, 0, 1) ** (1 + spec / 60) * inten * a
    lo = np.clip(-lit, 0, 1) * inten_d * 0.45 * a
    out = img.copy()
    out[..., :3] = out[..., :3] * (1 - lo[..., None])
    out[..., :3] = out[..., :3] + (np.asarray(col, np.float32) * a[..., None] - out[..., :3]) * hi[..., None]
    return out


def glow_add(img, strength, amount, sizes=(0.25, 0.6, 1.0), k=1.0):
    """Deep Glow: the layer's own colours blurred at several radii and ADDED (bmode 2) around it (k = drawing scale)."""
    base = 150 * strength * k
    g = sum(blur(img, base * s) * wgt for s, wgt in zip(sizes, (1.6, 1.0, 0.6))) / 3.2 * 2.4
    out = img.copy()
    out[..., :3] += g[..., :3] * amount
    out[..., 3] = np.clip(np.maximum(out[..., 3], g[..., 3] * amount * 0.9), 0, 1)
    out[..., :3] = np.minimum(out[..., :3], out[..., 3:4] + 0.6)   # light can exceed the alpha a little (added)
    return out


def text_layer(lay, u, text=None, px=REF_PX):
    """Everything inside a pack text layer at u (0..1 of its time), as a premultiplied RGBA float image (RGB).
    px = letter size it is DRAWN at: every pixel number of the pack (blur, glow, bevel, noise, warp, shadow, outline)
    grows with px / REF_PX, so a big preset is sharp and keeps the look. REF_PX = the approved pixels exactly."""
    k = px / REF_PX
    fname = lay["font"]
    sp = fx(lay, "textspacing")
    spacing = float(at(sp[0]["letterspacing"], u)) if sp else 0.0
    tt = fx(lay, "texttransform")
    reveal = None
    if tt:   # Text Transform: letters come in left to right as `end` grows
        end_ = float(at(tt[0]["end"], u))
        def reveal(i, n, end_=end_):   # measured: `end` x letters are showing, the next one fading in
            return float(np.clip((end_ * n - i) / 1.2 + 0.5, 0, 1))
    # the pack's canvas is 260 px round the text, ~4x what any frame shows; a big one is drawn with less round it
    # (`off` px cut per side; noise and wave keep the full canvas's pattern) - the drawing time grows with the area
    pad_full = int(round(260 * k))
    pad = pad_full if px == REF_PX else int(round(PAD_BIG * k))
    off = pad_full - pad
    a = text_mask(lay["text"] if text is None else text, fname, px, spacing, reveal, pad=pad)
    h, w = a.shape
    fill = lay.get("fill")
    color = np.asarray(fill[:3] if fill is not None else (1, 1, 1), np.float32)
    img = rgba(color, a)
    ys, xs = np.nonzero(a > 0.5)
    y0, y1 = (ys.min(), ys.max()) if len(ys) else (0, h)
    for name, p in lay["fx"]:
        if name == "solidcolor":   # Alight keeps the colour bright between keyframes (no grey middle)
            c = np.asarray(at(p["color"], u)[:3], np.float32)
            img = rgba(c / max(1e-3, float(c.max())), a)
        elif name == "gradientoverlay2":
            c1, c2 = p["color1"][:3], p["color2"][:3]
            go = p.get("offset", np.zeros(2))
            span = max(1.0, (y1 - y0) * float(p["scale"]) * 1.6, abs(float(go[1])) * 1.5 * k)
            g = np.clip((np.arange(h, dtype=np.float32) - ((y0 + y1) / 2 + go[1] * 0.6 * k)) / span + 0.5, 0, 1)[:, None]
            col = np.asarray(c1, np.float32) * (1 - g[..., None]) + np.asarray(c2, np.float32) * g[..., None]
            al = float(p["alpha"])
            img[..., :3] = img[..., :3] * (1 - al) + col * a[..., None] * al
        elif name == "turbulence2":
            n = value_noise(h, w, 28 * k / float(p["scale"]), float(at(p["evolution"], u)) * 1.5, off=off)
            n = (np.clip((n - 0.5) * 2.2 * float(p["intensity"]) + 0.5, 0, 1) ** 3 * 0.4)[..., None]
            col = np.asarray(p["color1"][:3], np.float32) * (1 - n) + np.asarray(p["color2"][:3], np.float32) * n
            img = img * 0 + np.concatenate([col * a[..., None], a[..., None]], -1)
        elif name == "stripes":
            xs_ = np.nonzero(a.max(0) > 0.5)[0]
            tx0, tx1 = (xs_.min(), xs_.max()) if len(xs_) else (0, w)
            frac = 0.95 - (1.19 - float(at(p["phase"], u))) / 0.35 * 0.3
            cx_ = tx0 + (tx1 - tx0) * frac
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            d = (xx - cx_) + (yy - (y0 + y1) / 2) * math.tan(math.radians(float(p["angle"]) - 90))
            band = np.clip(1 - np.abs(d) / max(4.0 * k, (tx1 - tx0) * float(p["width"]) * 1.6), 0, 1) ** 0.6
            img[..., :3] += (np.asarray(p["color"][:3], np.float32) * a[..., None] - img[..., :3]) * (band * a * 0.9)[..., None]
        elif name in ("smoothbevel", "smoothbevelnew"):
            img = bevel(img, a, p, smooth_new=(name == "smoothbevelnew"), k=k)
    if lay.get("stroke"):   # an outline ("centered": half outside the letters)
        col, size = lay["stroke"]
        ring = np.clip(cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(size * k * 2 + 1),) * 2)) - a * 0.999, 0, 1)
        img = over(img, rgba(col, ring))
    for name, p in lay["fx"]:   # effects on the whole layer, in the pack's order
        if name == "dropshadow":
            al = img[..., 3]
            pos = p["position"]
            sh = displace(blur(al, max(1.0, float(p["strength"]) * 260) * k), pos[0] * 1.5 * k, pos[1] * 1.5 * k)
            img = over(img, rgba(p["colorshadow"][:3], np.clip(sh * min(1.0, float(p["alpha"])), 0, 1)))
        elif name == "deepglow2":
            img = glow_add(img, float(p["strength"]), float(p["oalpha"]) * 0.55, sizes=(0.1, 0.25, 0.55), k=k)
        elif name == "deepglow":
            img = glow_add(img, float(p["strength"]) * 1.2, float(p["alphaa"]) * 0.6, sizes=(0.5, 1.0), k=k)
        elif name == "edgeglow":   # a glow hugging the outside of the letters; inside it screens
            st_ = float(p["strength"])
            g = glow_add(img, 0.06 + 0.12 * st_, 0.22 + 0.5 * st_, sizes=(0.3, 0.7, 1.4), k=k) - img
            inside = np.clip(img[..., 3:4] * 1.2, 0, 1)
            lit = img.copy()
            lit[..., :3] = 1 - (1 - img[..., :3]) * (1 - np.clip(g[..., :3] * (0.25 + 0.2 * st_), 0, 1))
            img = img + g * (1 - inside)
            img[..., :3] = img[..., :3] * (1 - inside) + lit[..., :3] * inside
        elif name == "wavewarp2":
            ph = float(at(p["phase"], u))
            xs_ = np.arange(w, dtype=np.float32) + off
            dy = (float(p["m1"]) * 9 * k) * np.sin(2 * np.pi * (xs_ / (260 * k) + ph))
            img = displace(img, 0, np.broadcast_to(dy[None, :], (h, w)))
        elif name == "fractalwarp4":
            offs = at(p["offs"], u)
            n1 = value_noise(h, w, 90 * k, float(offs[0]) / 400, seed=1, off=off) - 0.5
            n2 = value_noise(h, w, 90 * k, float(offs[0]) / 400, seed=2, off=off) - 0.5
            m = float(p["mag"]) * 1300 * float(p["intensity"]) * k
            img = displace(img, n1 * m, n2 * m)
        elif name == "randomdisplace":
            mag = float(at(p["mag"], u))
            if mag > 0.3:
                ev = float(at(p["evolution"], u))
                n1 = value_noise(h, w, 22 * k, ev, seed=3, off=off) - 0.5
                n2 = value_noise(h, w, 22 * k, ev, seed=4, off=off) - 0.5
                img = displace(img, n1 * mag * 0.5 * k, n2 * mag * 0.35 * k)
    if lay.get("shadow"):   # the layer's own soft shadow, behind everything
        s = lay["shadow"]
        so = s.get("offset", np.zeros(2))
        sh = displace(blur(img[..., 3], float(s.get("size", 30)) / 2.5 * k), so[0] * k, so[1] * k)
        img = over(img, rgba(s.get("color", np.zeros(4))[:3], sh * float(s.get("opacity", 0.5))))
    return img


def motion_sub(lay, u, dur):
    """Motion blur: tune = shutter in frames (30 fps); the layer is laid at several moments across it."""
    mb = fx(lay, "motionblur4")
    tune = sum(float(at(p["tune"], u)) for p in mb) if mb else 0.0
    if tune < 0.05:
        return (0.0,)
    span = tune / 30 / dur
    return tuple(span * k / 7 for k in range(8))


def transform(img_at, lay, u, sub=(0.0,), scale=1.0):
    """Scale / lean / fade the layer on its own canvas (premultiplied), averaged over the motion-blur sub-times.
    img_at(uu) draws the layer at uu; scale = the element's size over the pack's."""
    acc = None
    tf = lay["tf"]
    for du in sub:
        uu = min(1.0, max(0.0, u - du))
        img = img_at(uu) if len(sub) > 1 else img_at(u)
        h, w = img.shape[:2]
        sc = at(tf.get("scale", np.array([1.0, 1.0])), uu)
        sx, sy = (float(sc[0]), float(sc[1])) if np.ndim(sc) else (float(sc), float(sc))
        sx, sy = sx * scale, sy * scale
        op = float(at(tf.get("opacity", 1.0), uu))
        skew = tf.get("skew")
        kx = math.tan(float(skew[0])) if skew is not None else 0.0
        ow, oh = 2 * int(w * scale / 2), 2 * int(h * scale / 2)   # even: its centre lands on a whole pixel when pasted
        cx, cy = ow / 2, oh / 2
        M = np.float32([[sx, kx * sy, cx - sx * w / 2 - kx * sy * h / 2], [0, sy, cy - sy * h / 2]])
        if abs(sx) < 1e-3 or abs(sy) < 1e-3 or op <= 0.002:
            warped = np.zeros((oh, ow, 4), np.float32)
        else:
            warped = cv2.warpAffine(img, M, (ow, oh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) * op
        acc = warped if acc is None else acc + warped
    return acc / len(sub)


def _crop_even(img):
    """Crop a premultiplied image evenly round its centre (the centre stays on the same pixel)."""
    ys, xs = np.nonzero(img[..., 3] > 1e-4)
    if not len(ys):
        return img[:2, :2]
    h, w = img.shape[:2]
    hx = int(max(w / 2 - xs.min(), xs.max() + 1 - w / 2)) + 1
    hy = int(max(h / 2 - ys.min(), ys.max() + 1 - h / 2)) + 1
    x0, y0 = max(0, w // 2 - hx), max(0, h // 2 - hy)
    return np.ascontiguousarray(img[y0:h // 2 + hy, x0:w // 2 + hx])


def text_frame(look, text, lt, dur, size, W=1080, color=None):
    """The preset text at lt seconds into an element dur seconds long (the preset's own animation stretched over it),
    `size` = letter size as a share of the frame width (REF_SIZE = the pack's). PREMULTIPLIED BGRA float32 (the glow
    adds light past the letters' edges, as in Alight), even-sized and centred - draw it with paste().
    `color` ("RRGGBB"): the whole preset turned to that colour (recolor)."""
    lay = data()["presets"][look]
    u = min(1.0, max(0.0, lt / max(0.05, dur)))
    scale = size * W / REF_PX
    f, sp = font(lay["font"], REF_PX), fx(lay, "textspacing")
    txt = (lay["text"] if text is None else text).upper()
    spacing = max(float(np.max(at(sp[0]["letterspacing"], 1.0))), float(np.max(at(sp[0]["letterspacing"], 0.0)))) if sp else 0.0
    width = sum(f.getlength(c) for c in txt) + spacing * REF_PX * (len(txt) - 1)
    scale = min(scale, 0.9 * W / max(1.0, width * 1.12))   # a long text shrinks to fit the frame (1.12 = the biggest pop)
    px = max(REF_PX, int(round(REF_PX * scale)))   # drawn at its real size: sharp (text_layer scales the pack's numbers)
    img = transform(lambda uu: text_layer(lay, uu, text, px), lay, u, motion_sub(lay, u, dur), scale * REF_PX / px)
    img = _crop_even(img[..., [2, 1, 0, 3]])   # the layer is drawn RGB; frames are BGR
    return recolor(img, look, color) if color else img


_HUE = {}


def own_hue(look):
    """The preset's main hue in degrees: the hue of its settled frame, weighted by how coloured and visible each pixel
    is (a circular mean, so reds on both sides of 0 average to red)."""
    if look not in _HUE:
        img = text_frame(look, None, 1.2, 2.0, REF_SIZE)
        hsv = cv2.cvtColor(np.ascontiguousarray(img[..., :3]), cv2.COLOR_BGR2HSV)
        wgt = hsv[..., 1] * np.minimum(hsv[..., 2], 1) * img[..., 3]
        ang = np.radians(hsv[..., 0])
        _HUE[look] = float(np.degrees(np.arctan2((np.sin(ang) * wgt).sum(), (np.cos(ang) * wgt).sum())) % 360)
    return _HUE[look]


def recolor(img, look, color):
    """The preset in your colour: every pixel's hue
    turns by the same angle, so the preset's main hue lands on `color`'s and its shine, glow, gradient and bevel keep
    their shape. Works on the premultiplied picture directly (premultiplying never changes hue or saturation; V may
    go past 1 where the glow adds light). A grey / white `color` takes the colour out instead."""
    c = str(color).lstrip("#")
    target = cv2.cvtColor(np.float32([[[int(c[4:6], 16), int(c[2:4], 16), int(c[0:2], 16)]]]) / 255, cv2.COLOR_BGR2HSV)[0, 0]
    hsv = cv2.cvtColor(np.ascontiguousarray(img[..., :3], np.float32), cv2.COLOR_BGR2HSV)
    if target[1] < 0.15:
        hsv[..., 1] = 0
    else:
        hsv[..., 0] = (hsv[..., 0] + (target[0] - own_hue(look))) % 360
    out = img.copy()
    out[..., :3] = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    return out


def straight(img):
    """A premultiplied text_frame as a straight-alpha BGRA uint8 picture (for sizes / placement checks)."""
    a = np.clip(img[..., 3:4], 0, 1)
    rgb = np.clip(img[..., :3] / np.maximum(a, 1e-4), 0, 1) * (a > 1e-4)
    return (np.dstack([rgb, a]) * 255 + 0.5).astype(np.uint8)


def turn(img, rot=0.0):
    """A text_frame turned rot degrees about its centre (even-sized again), as paste lays it."""
    if abs(rot) < 0.1:
        return img
    h, w = img.shape[:2]
    r = math.radians(-rot)
    c, s_ = math.cos(r), math.sin(r)
    A = np.array([[c, -s_], [s_, c]])
    corners = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]]) @ A.T
    ow, oh = 2 * (int(np.ptp(corners[:, 0]) / 2) + 1), 2 * (int(np.ptp(corners[:, 1]) / 2) + 1)
    M = np.hstack([A, np.array([[ow / 2], [oh / 2]]) - A @ np.array([[w / 2], [h / 2]])])
    return cv2.warpAffine(img, M, (ow, oh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)


def paste(canvas, img, x, y, rot=0.0):
    """Lay a premultiplied text_frame centred at (x, y) on a BGR uint8 frame (rotated rot degrees), like Alight's
    normal blend: frame x (1 - alpha) + colour."""
    img = turn(img, rot)
    h, w = img.shape[:2]
    x0, y0 = int(round(x - w / 2)), int(round(y - h / 2))
    H, W = canvas.shape[:2]
    cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if cx1 <= cx0 or cy1 <= cy0:
        return canvas
    part = img[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
    dst = canvas[cy0:cy1, cx0:cx1].astype(np.float32) / 255
    canvas[cy0:cy1, cx0:cx1] = (np.clip(dst * (1 - part[..., 3:4]) + part[..., :3], 0, 1) * 255).astype(np.uint8)
    return canvas


# ---------------------------------------------------------------- the colour looks (cc1 teal / cc2 warm) and the payoff cards
def soft_light(a, b):
    return np.where(b < 0.5, 2 * a * b + a * a * (1 - 2 * b), 2 * a * (1 - b) + np.sqrt(np.clip(a, 0, 1)) * (2 * b - 1))


def colorize(img, hue_deg, sat):
    lum = (img @ np.float32([0.114, 0.587, 0.299]))[..., None]       # BGR
    hsv = np.uint8([[[int(hue_deg / 2) % 180, int(sat * 255), 255]]])
    tint = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0, 0].astype(np.float32) / 255
    return np.clip(lum * tint / max(1e-3, tint @ np.float32([0.114, 0.587, 0.299])), 0, 1)


def smear(img, cx, falloff_to, alpha):
    """Lift + Stretch Segment + Wipe: the column of the picture at cx stretched sideways, fading toward falloff_to."""
    H, W = img.shape[:2]
    col = img[:, int(np.clip(cx, 0, W - 1))][:, None, :]
    band = blur(np.repeat(col, W, axis=1), 6)
    xs = np.arange(W, dtype=np.float32)
    fade = np.clip(1 - np.abs(xs - cx) / max(1.0, abs(falloff_to - cx)), 0, 1) ** 1.5
    return band * (fade * alpha)[None, :, None]


_ELL = {}


def grade(img, t, which, flicker=True):
    """cc1 (which=1, teal_look) / cc2 (which=2, warm_look): the pack's adjustment layers, top-down as Alight draws them,
    on a BGR uint8 frame. flicker = the look's own exposure flicker (-0.13..+0.14 every ~0.26 s); the grade element
    leaves it out (a style with the steady flashing light, deagzzz, already pulses the picture the same way)."""
    H, W = img.shape[:2]
    k = W / 1080
    f = img.astype(np.float32) / 255
    g = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None, None]
    f = f * (1 - 0.25) + f * g * 0.25
    lum = f.mean(-1, keepdims=True)
    f = np.clip(f * np.where(lum > 0.5, 1.1, 0.88 + 0.24 * lum), 0, 1)
    ell = _ELL.get((H, W))
    if ell is None:   # the blurred ellipse in the middle (sample: 420 x 720 px radii on 1080 x 1920)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        ell = blur(np.clip(1 - (((xx - W / 2) / (420 * k)) ** 2 + ((yy - H / 2) / (720 * H / 1920)) ** 2), 0, 1), 60 * k)[..., None]
        _ELL[(H, W)] = ell
    ev = (0.5 if which == 1 else 0.4) * 0.5
    f = np.clip(f * (1 + (2 ** ev - 1) * ell), 0, 1)
    f = np.clip(f + smear(f, 245 * k, 700 * k, 0.8 * 0.22) + 2 * smear(f, W - 2, W - 2 - 618 * k, 0.2 * (0.59 if which == 2 else 1)), 0, 1)
    if which == 1:
        grey = f.mean(-1, keepdims=True)
        f = grey + (f - grey) * 0.55
        tint = colorize(f, 178, 0.45)
        f = f + (soft_light(f, tint) - f) * 0.9
    else:
        warm, cool = colorize(f, 28, 0.75), colorize(f, 185, 0.5)
        lum_ = f.mean(-1, keepdims=True)
        tint = warm * lum_ + cool * (1 - lum_)
        f = f + (soft_light(f, tint) - f) * 0.75
    if which == 2:   # orange colour dodge (50 %) + orange screen on the bright parts (threshold 0.4)
        orange = np.float32([0, 0xa9 / 255, 1.0])
        f = f + (np.clip(f / np.maximum(1e-3, 1 - orange * 0.5), 0, 1) - f) * 0.5 * 0.35
        bright = (f.mean(-1, keepdims=True) > 0.4).astype(np.float32)
        f = 1 - (1 - f) * (1 - orange * bright * 0.5 * 0.35)
    if flicker:
        e = -0.13 + 0.27 * (0.5 + 0.5 * math.sin(2 * math.pi * t / 0.26))
        f = np.clip(f * 2 ** e, 0, 1)
    return (f * 255).astype(np.uint8)


def flash_in(frame, lt):
    """drop_flash: the picture slides down from 750 px (pack) above with heavy motion blur and a white exposure flash
    (+1.01 -> 0) over the first 0.43 s."""
    if lt >= 0.432:
        return frame
    H = frame.shape[0]
    u = lt / 0.432
    q = _bezier(0.0, 1.0, 1.0, 1.0, u)
    off = (1 - q) * 751 * (H / COMP_H)
    vel = abs(_bezier(0.0, 1.0, 1.0, 1.0, min(1, u + 0.02)) - q) * 751 * 40 * (H / 1920)
    shifted = np.roll(frame, int(-off), axis=0)
    k = int(min(301, max(1, vel * (1 - u) * 0.6))) | 1
    if k > 1:
        shifted = cv2.blur(shifted, (1, k))
    expo = 1.01 * (1 - _bezier(0.0, 1.0, 0.828125, 1.0, u))
    return np.clip(shifted.astype(np.float32) * 2 ** expo, 0, 255).astype(np.uint8)


_STARS = np.random.default_rng(7).random((23, 3))


def stars(frame, u):
    """snow: 23 small soft white dots drifting upward (the tutorial's Simple Stars), added on top."""
    H, W = frame.shape[:2]
    k = H / 1920
    f = frame.astype(np.float32)
    layer_ = np.zeros((H, W), np.float32)
    for i, (x, y, s) in enumerate(_STARS):
        py = (y * H - (171 + (400 - 171) * u) * 0.9 * (0.5 + s) * k) % H
        r = (2 + 6 * s * s) * W / 1080
        tw = 0.7 + 0.3 * math.sin(u * 12 + i)
        cv2.circle(layer_, (int(x * W), int(py)), max(1, int(r)), tw, -1, cv2.LINE_AA)
    layer_ = blur(layer_, 1.2) + blur(layer_, 5) * 0.5
    return np.clip(f + layer_[..., None] * 255 * 0.9, 0, 255).astype(np.uint8)


_EMO = {}


def emoji_img(emoji, px):
    """The emoji picture (assets/emoji, iOS) as a premultiplied BGRA float image with 100 px of room round it."""
    key = (emoji, px)
    out = _EMO.get(key)
    if out is None:
        name = "-".join(f"{ord(c):x}" for c in emoji if c != "️") + ".png"
        if (EMOJI / name).is_file():
            im = Image.open(EMOJI / name).convert("RGBA")
        else:   # no picture: the system's emoji font, or nothing drawn
            from .motion import _emoji_img
            im = _emoji_img(emoji, px) or Image.new("RGBA", (px, px), (0, 0, 0, 0))
        im = im.resize((px, px), Image.LANCZOS)
        a = np.asarray(im, np.float32) / 255
        out = np.zeros((px + 200, px + 200, 4), np.float32)
        out[100:100 + px, 100:100 + px, :3] = a[..., [2, 1, 0]] * a[..., 3:4]
        out[100:100 + px, 100:100 + px, 3] = a[..., 3]
        _EMO[key] = out
    return out


def _lay_on(can, img, x, y, sx=1.0, sy=1.0, op=1.0):
    """Premultiplied img (any channel order matching can) centred at (x, y) on a float frame."""
    H, W = can.shape[:2]
    h, w = img.shape[:2]
    M = np.float32([[sx, 0, x - sx * w / 2], [0, sy, y - sy * h / 2]])
    warped = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) * op
    return can * (1 - warped[..., 3:4]) + warped[..., :3]


def payoff_frame(frame, lt, kind, text=None):
    """The pack's payoff card over a BGR uint8 frame, lt seconds in: its colour look, the emoji (with a see-through copy
    popping out of it), the glowing words, snow, a fast strobe and the drop flash. None of the sample's shake (removed:
    the user asked). Returns a new frame."""
    spec, lay = PAYOFFS[kind], data()["payoffs"][kind]
    dur = lay["dur"]
    if lt >= dur:
        return frame
    H, W = frame.shape[:2]
    k = W / 1080
    u = lt / dur
    can = grade(frame, lt, spec["look"]).astype(np.float32) / 255
    ey = H * (0.5 + (spec["emoji_y"] - COMP_H / 2) / COMP_H)
    ty = H * (0.5 + (spec["text_y"] - COMP_H / 2) / COMP_H)
    emo = emoji_img(spec["emoji"], max(8, int(135 * k)))
    can = _lay_on(can, glow_add(emo, 0.875 * k, 1.39 * 0.4), W / 2, ey)
    if lt < 0.483:   # the quick see-through copy growing out of it
        q = lt / 0.483
        s = 1 + 5.25 * _bezier(0, 0, 0.37, 1, q)
        can = _lay_on(can, emo * (1 - q), W / 2, ey, s, s)
    sc = at(lay["tf"].get("scale", np.array([1.0, 1.0])), u)
    sx, sy = (float(sc[0]), float(sc[1])) if np.ndim(sc) else (float(sc), float(sc))
    timg = text_layer(lay, u, text)[..., [2, 1, 0, 3]]   # RGB -> BGR (premultiplied)
    can = _lay_on(can, timg, W / 2, ty, sx * spec["scale"] * k, sy * spec["scale"] * k)
    out = (np.clip(can, 0, 1) * 255).astype(np.uint8)
    out = stars(out, u)
    e = 0.14 + (-0.18 - 0.14) * (0.5 + 0.5 * math.sin(2 * math.pi * lt / 0.0875))   # strobe
    out = np.clip(out.astype(np.float32) * 2 ** (e * 0.3), 0, 255).astype(np.uint8)
    return flash_in(out, lt)


def payoff_dur(kind):
    return data()["payoffs"][kind]["dur"]
