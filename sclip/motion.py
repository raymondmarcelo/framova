"""Motion language: animated overlays the AI editor can put on a clip, written as DATA (no code runs).

Claude writes a list of elements; this module checks them and plays them back on every frame:
  text   big animated words ("COMIIIING", "NO WAY") - font, colour, size, place, how it enters / moves / leaves
  emoji  reaction emoji (skull, crying, fire...) - same animation controls
  flash  the screen floods with a colour (a white-out); never carries words (user asked)
  shake  the whole picture shakes (an impact)
  zoom   a slow push-in on part of the picture (a build-up)
Times are seconds from the clip start (source time, converted by the renderer); positions are fractions of the
9:16 canvas (x 0 = left, y 0 = top)."""
import math
import re

import cv2
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import captions, guard, pack

EMOJI_FONT = "/System/Library/Fonts/Apple Color Emoji.ttc"
FONTS = {"anton": ("Anton", "Regular"), "bebas": ("Bebas Neue", "Regular"), "montserrat": ("Montserrat", "Black"),
         "montserrat_xb": ("Montserrat", "ExtraBold"), "impact": ("Impact", "Regular")}
COLORS = {"white": "FFFFFF", "yellow": "FFE14D", "red": "FF3B3B", "green": "7EFD03", "cyan": "3FE0FF",
          "neon_green": "3FFF3A", "neon_yellow": "F7FF3A", "neon_cyan": "3EFFF5", "neon_red": "E1272D",
          "orange": "FF9A1F", "pink": "FF5FD2", "purple": "B04BFF", "black": "111111", "blue": "3A7BFF"}
# the user deleted slam / slam_big / stretch / drop / spin / the slides (in and out), the shake / pulse / wobble / float
# loops and the italic / gradient text options ("if you're gonna use these use the presets pack"); old clips that
# saved them fall back to the first entry (check)
INS = ("pop", "fade", "type", "blur_in", "none")
OUTS = ("fade", "pop", "blur", "none")
LOOKS = ("bw", "dark", "faded", "warm", "cold", "memory") + pack.LOOKS   # teal_look / warm_look = the poori pack's cc1 / cc2
LOOPS = ("none", "grow", "wave")
# "wave" = Premiere Pro's Wave Warp on a text layer (sine, direction 90: the wave travels right, letters move up and
# down). Defaults = the user's tutorial (Wave Width 1500, Wave Height 40, Wave Speed 1 on a 1920-wide sequence), kept
# as shares of the frame width so they scale to any canvas: one wave = 0.781 W, height = 0.0208 W, 1 wave per second.
# The steady flashing light over a whole clip (LOOK["flicker"], deagzzz): the picture's exposure pulses all the time,
# irregularly - measured on the user's 3 reference Shorts (still parts of the frame, black stays black so it is an
# exposure change, not a light added on top): +-8 % brightness (std 7.4-9.6 %), peaks 0.1-0.45 s apart (~0.26 s).
# Three sines in EV give that uneven rhythm; app.js flickerGain repeats this maths for the editor preview.
FLICKER = ((0.12, 3.85, 0.0), (0.09, 2.31, 1.3), (0.06, 6.07, 0.4))   # (EV, Hz, phase)


def flicker_gain(t, amount=1.0):
    """Brightness multiplier of the steady flicker at output time t (1.0 = unchanged)."""
    ev = sum(a * math.sin(2 * math.pi * f * t + ph) for a, f, ph in FLICKER)
    return 2.0 ** (float(amount) * ev)


WAVE = {"wave_width":(1500 / 1920, 0.1, 3.0), "wave_height": (40 / 1920, 0.002, 0.1), "wave_speed": (1.0, 0.0, 5.0)}

# How Claude is told about each effect: sclip/styles/effects.py (only the ones on the clip's style's list).


def _num(v, lo, hi, default=None):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if math.isnan(x):
        return default
    return min(hi, max(lo, x))


def _col(v, default):
    v = str(v or "").strip().lstrip("#")
    if re.fullmatch(r"[0-9A-Fa-f]{6}", v):
        return v.upper()
    return COLORS.get(v.lower(), default)


def _pos(v, default):
    if isinstance(v, (list, tuple)) and len(v) == 2:
        x, y = _num(v[0], 0, 1), _num(v[1], 0, 1)
        if x is not None and y is not None:
            return [round(x, 3), round(y, 3)]
    return list(default)


def _emoji_ok(s):
    s = str(s or "").strip()[:8]
    return s if s and not re.search(r"[A-Za-z0-9<>{}\\/\"']", s) else ""


def check(raw, dur, start):
    """Keep only valid elements; times become source time (start + t)."""
    out = []
    counts = {}
    for e in raw if isinstance(raw, list) else []:
        if not isinstance(e, dict):
            continue
        typ = e.get("type")
        if typ not in ("text", "emoji", "flash", "shake", "zoom", "whip", "grade", "glitch", "fade", "particles", "sound", "payoff"):
            continue
        counts[typ] = counts.get(typ, 0) + 1
        if counts[typ] > {"text": 8, "emoji": 4, "flash": 4, "shake": 4, "zoom": 3, "whip": 3, "grade": 2, "glitch": 3, "fade": 1, "particles": 3, "sound": 3, "payoff": 1}[typ]:
            continue
        if typ == "sound":   # a sound effect on a moment (most come automatically with transitions / red hits)
            at = _num(e.get("at"), 0, dur)
            # any of your sound files by name; the clip's style decides which it may play (styles.allowed_plan)
            if at is not None and re.fullmatch(r"[a-z0-9_]{1,32}", str(e.get("name") or "")):
                out.append({"type": "sound", "at": round(start + at, 2), "dur": 0.5, "name": e["name"]})
            continue
        if typ == "particles":
            f, t = _num(e.get("from"), 0, dur), _num(e.get("to"), 0, dur)
            if f is None or t is None or t - f < 0.3:
                continue
            ar = e.get("area")
            ar = [_num(v, 0, 1, d) for v, d in zip(ar, (0, 0, 1, 1))] if isinstance(ar, list) and len(ar) == 4 else [0, 0, 1, 1]
            out.append({"type": "particles", "from": round(start + f, 2), "to": round(start + t, 2),
                        "kind": e.get("kind") if e.get("kind") in ("sparkle", "dust", "hearts") else "sparkle",
                        "color": _col(e.get("color", "white"), "FFFFFF"), "amount": round(_num(e.get("amount"), 0.1, 1.0, 0.5), 2),
                        "area": [round(v, 3) for v in ar]})
            continue
        if typ in ("grade", "fade"):
            f, t = _num(e.get("from"), 0, dur), _num(e.get("to"), 0, dur)
            if f is None or t is None or t - f < 0.2:
                continue
            el = {"type": typ, "from": round(start + f, 2), "to": round(start + t, 2)}
            if typ == "grade":
                el["look"] = e.get("look") if e.get("look") in LOOKS else "faded"
            out.append(el)
            continue
        if typ == "zoom":
            f, t = _num(e.get("from"), 0, dur), _num(e.get("to"), 0, dur)
            if f is None or t is None or not 0.19 <= t - f <= 8:
                continue
            out.append({"type": "zoom", "from": round(start + f, 2), "to": round(start + t, 2),
                        "direction": e.get("direction") if e.get("direction") in ("out", "pulse") else "in",
                        "curve": "velocity" if e.get("curve") == "velocity" else "smooth",
                        "scope": "panels" if e.get("scope") == "panels" else ("cam" if e.get("scope") == "cam" else "full"),
                        "scale": round(_num(e.get("scale"), 1.02, 1.6, 1.15), 3), "center": _pos(e.get("center"), (0.5, 0.4))})
            continue
        if typ == "payoff":   # the poori pack's punchline card (aura / heart) on the payoff: its own fixed length
            at = _num(e.get("at"), 0, dur - 0.5)
            kind = e.get("kind") if e.get("kind") in pack.PAYOFFS else "aura"
            txt = re.sub(r"[^\w !?'*.,+“”\"-]", "", str(e.get("text") or pack.PAYOFFS[kind]["text"])).strip()[:24]
            if at is None or not txt or not (guard.on_screen_ok(e.get("text") or txt) and guard.on_screen_ok(txt)):
                continue
            out.append({"type": "payoff", "at": round(start + at, 2), "dur": round(min(pack.payoff_dur(kind), dur - at), 3),
                        "kind": kind, "text": txt})
            continue
        at = _num(e.get("at"), 0, dur - 0.1)
        if at is None:
            continue
        look = e.get("look") if e.get("type") == "text" and e.get("look") in pack.PRESETS else None
        d = _num(e.get("dur"), 0.2, 4.0, pack.native_dur(look) if look else 1.2)
        el = {"type": typ, "at": round(start + at, 2), "dur": round(min(d, dur - at), 2)}
        if typ == "glitch":
            el["dur"] = round(min(el["dur"], 0.6), 2)
        elif typ == "whip":
            el["dur"] = round(min(el["dur"], 0.6), 2)
            el["direction"] = e.get("direction") if e.get("direction") in ("left", "right", "up", "down") else "right"
        elif typ == "shake":
            el["amount"] = round(_num(e.get("amount"), 0.1, 1.0, 0.5), 2)
        elif typ == "flash":
            el["color"] = _col(e.get("color", "white"), "FFFFFF")
            el["strength"] = round(_num(e.get("strength"), 0.3, 0.95, 0.85), 2)
            el["area"] = e.get("area") if e.get("area") in ("full", "game", "cam") else "full"
            el["shape"] = e.get("shape") if e.get("shape") in ("hit", "dip", "decay", "add") else "hit"
            # no words on a flash, ever
        else:
            if typ == "text":
                txt = re.sub(r"[^\w !?'*.,-]", "", str(e.get("text") or "")).strip()[:30]
                if not txt or not (guard.on_screen_ok(e.get("text")) and guard.on_screen_ok(txt)):
                    continue
                el["text"] = txt
                el["font"] = e.get("font") if e.get("font") in FONTS else "anton"
                el["color"] = _col(e.get("color", "white"), "FFFFFF")
                el["glow"] = e.get("glow") is True
                el["outline"] = e.get("outline", True) is not False and not el["glow"]
                if e.get("from_color"):
                    el["from_color"] = _col(e.get("from_color"), el["color"])
                el["size"] = round(_num(e.get("size"), 0.03, 0.32, 0.12), 3)
                if look:   # a poori pack text preset: it brings its own colours, glow and in / out animation
                    el.update(look=look, size=round(_num(e.get("size"), 0.025, pack.SIZE_MAX, pack.SIZE), 4))
                    if e.get("look_color"):   # your colour: the preset turned to this hue (pack.recolor)
                        el["look_color"] = _col(e.get("look_color"), "FFFFFF")
            else:
                em = _emoji_ok(e.get("emoji"))
                if not em:
                    continue
                el["emoji"] = em
                el["size"] = round(_num(e.get("size"), 0.06, 0.4, 0.18), 3)
            el["pos"] = _pos(e.get("pos"), (0.5, 0.5) if el.get("look") else (0.5, 0.3))   # a preset: on the caption line
            el["rot"] = round(_num(e.get("rot"), -45, 45, 0), 1)
            el["in"] = e.get("in") if e.get("in") in INS else "pop"
            el["out"] = e.get("out") if e.get("out") in OUTS else "fade"
            el["loop"] = e.get("loop") if e.get("loop") in LOOPS else "none"
            if el.get("look"):
                el["in"] = el["out"] = el["loop"] = "none"
            if el["loop"] == "wave":   # optional: your own wave width / height / speed (else the tutorial's)
                for k, (dflt, lo, hi) in WAVE.items():
                    if e.get(k) is not None:
                        el[k] = round(_num(e.get(k), lo, hi, dflt), 4)
            keys = []
            for k in (e.get("keys") or [])[:8]:
                if isinstance(k, dict) and _num(k.get("t"), 0, el["dur"]) is not None:
                    keys.append({"t": _num(k.get("t"), 0, el["dur"]), "x": _num(k.get("x"), -0.2, 1.2), "y": _num(k.get("y"), -0.2, 1.2),
                                 "scale": _num(k.get("scale"), 0, 4), "rot": _num(k.get("rot"), -720, 720), "opacity": _num(k.get("opacity"), 0, 1)})
            if len(keys) >= 2:
                el["keys"] = sorted(keys, key=lambda k: k["t"])
        out.append(el)
    return out


# ---------- drawing ----------

def _text_img(text, font, size_px, color, outline, W, glow=False):
    fx = [{"type": "shadow", "dx": 0.0, "dy": 0.06, "w": 0.1, "color": "000000"},
          {"type": "stroke", "w": 0.1, "color": "000000"}] if outline else []
    if glow:   # the wholesome shout: a soft halo in the word's own colour + a soft dark shadow, no outline
        fx = [{"type": "glow", "color": color, "spread": 0.05, "blur": 0.16, "alpha": 0.9},
              {"type": "shadow", "dx": 0.05, "dy": 0.08, "blur": 0.025, "color": "141414", "alpha": 0.9}]
    cs = {"font": FONTS[font], "size": size_px, "color": color, "fx": fx, "space": 0.22}
    return _tight(captions.draw_styled(text.split(), -1, cs, width=W))


EMOJI_DIR = Path(__file__).resolve().parent.parent / "assets" / "emoji"   # optional pictures; not in this repo


def _emoji_img(emoji, size_px):
    """The emoji as an iOS-style picture, size_px tall. From assets/emoji if you put pictures there
    (<codepoints>.png, not included in this repo), else the Mac's own emoji font. None when neither is there."""
    key = "-".join(f"{ord(c):x}" for c in str(emoji) if c != "\ufe0f")
    png = EMOJI_DIR / f"{key}.png"
    if png.exists():
        img = Image.open(png).convert("RGBA")
        k = size_px / max(1, img.height)
        return img.resize((max(2, int(img.width * k)), max(2, int(img.height * k))), Image.LANCZOS)
    if not Path(EMOJI_FONT).exists():
        return None
    f = ImageFont.truetype(EMOJI_FONT, 160)
    bb = f.getbbox(emoji)
    # room on every side (the glyph can reach above / below its line), so nothing gets cut off
    img = Image.new("RGBA", (bb[2] - min(0, bb[0]) + 80, bb[3] - min(0, bb[1]) + 80), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((40 - min(0, bb[0]), 40 - min(0, bb[1])), emoji, font=f, embedded_color=True)
    img = _tight(img)
    if img is None:
        return None
    k = size_px / max(1, img.height)
    return img.resize((max(2, int(img.width * k)), max(2, int(img.height * k))), Image.LANCZOS)


def _tight(img):
    if img is None:
        return None
    bb = img.getchannel("A").getbbox()
    return img.crop(bb) if bb else None


def _bgra(img):
    a = np.asarray(img, dtype=np.uint8)
    return np.ascontiguousarray(a[..., [2, 1, 0, 3]])


def build(elements, to_out, in_cut, W, H):
    """Elements (source times) -> playable list (output times) with their pictures drawn once."""
    out = []
    for e in elements:
        e = dict(e)
        if e["type"] in ("zoom", "grade", "fade", "particles"):
            if in_cut(e["from"]) and in_cut(e["to"]):
                continue
            e["t0"], e["t1"] = to_out(e["from"]), to_out(e["to"])
            out.append(e)
            continue
        if in_cut(e["at"]):
            continue
        e["t0"] = to_out(e["at"])
        if e["type"] == "text" and e.get("look") in pack.PRESETS:   # drawn fresh every frame (overlays)
            e["img"] = pack.straight(pack.text_frame(e["look"], e["text"], e["dur"] * 0.6, e["dur"], e["size"], W, e.get("look_color")))
            out.append(e)
            continue
        if e["type"] == "text":
            img = _text_img(e["text"], e["font"], int(e["size"] * W), e["color"], e["outline"], W, e.get("glow"))
            if img is None:
                continue
            e["img"] = _bgra(img)
            if e["in"] == "type":   # typewriter: one picture per number of letters shown
                e["prefix"] = {}
            if e.get("from_color"):   # the colour it enters in; cross-fades into its own colour
                im0 = _text_img(e["text"], e["font"], int(e["size"] * W), e["from_color"], e["outline"], W, e.get("glow"))
                if im0 is not None and im0.size == img.size:
                    e["img0"] = _bgra(im0)
        elif e["type"] == "emoji":
            img = _emoji_img(e["emoji"], int(e["size"] * W))
            if img is None:
                continue
            e["img"] = _bgra(img)
        out.append(e)
    return out


def _ease_out(p):
    return 1 - (1 - p) ** 3


def _back_out(p, s=1.9):
    p -= 1
    return 1 + p * p * ((s + 1) * p + s)


def _state(e, t, W, H):
    """(x, y, sx, sy, rot, opacity) of a text/emoji element at output time t, or None when not showing."""
    lt = t - e["t0"]
    d = e["dur"]
    if lt < 0 or lt >= d:
        return None
    x, y = e["pos"][0] * W, e["pos"][1] * H
    sx = sy = 1.0
    rot, op = e["rot"], 1.0
    if e.get("keys"):
        ks = e["keys"]
        a = ks[0] if lt <= ks[0]["t"] else ks[-1]
        b = a
        for k0, k1 in zip(ks, ks[1:]):
            if k0["t"] <= lt <= k1["t"]:
                a, b = k0, k1
                break
        q = 0 if b["t"] == a["t"] else _ease_out((lt - a["t"]) / (b["t"] - a["t"]))
        def lerp(key, cur, scale=1.0):
            va, vb = a.get(key), b.get(key)
            if va is None or vb is None:
                return cur * scale   # this key doesn't move it: stay where it is
            return (va + (vb - va) * q) * scale
        x, y = lerp("x", x / W, W), lerp("y", y / H, H)
        s = lerp("scale", 1.0)
        sx = sy = s
        rot, op = lerp("rot", rot), lerp("opacity", op)
    ti = min(0.35, d * 0.35) if e["in"] != "type" else min(0.9, d * 0.5)
    to = 0.0 if e["out"] == "none" else min(0.25, d * 0.25)
    if lt < ti and not e.get("keys"):
        p = lt / max(1e-3, ti)
        kind = e["in"]
        if kind == "pop":
            s = max(0.0, _back_out(p))
            sx, sy = sx * s, sy * s
        elif kind == "fade":
            op *= p
        elif kind == "blur_in":
            s = 1.45 - 0.45 * _ease_out(p)
            sx, sy = sx * s, sy * s
            op *= min(1, p * 2.5)
    if e["loop"] == "grow":
        k = 1 + 0.18 * lt / d
        sx, sy = sx * k, sy * k
    if to and lt > d - to:
        q = (lt - (d - to)) / to
        kind = e["out"]
        if kind in ("fade", "blur"):
            op *= 1 - q
        elif kind == "pop":
            s = max(0.0, 1 - q * q)
            sx, sy = sx * s, sy * s
    return x, y, sx, sy, rot, max(0.0, min(1.0, op))


def wave_warp(img, x_left, lt, W, sx=1.0, sy=1.0, e=None):
    """Premiere's Wave Warp (sine, direction 90) on a BGRA picture whose left edge is at screen x `x_left`, drawn at
    scale (sx, sy): each column moves up/down by height * sin(2pi * (x / width - speed * lt)), x and height in screen
    pixels. The picture grows by the wave height top and bottom (its centre stays put)."""
    e = e or {}
    lam = float(e.get("wave_width", WAVE["wave_width"][0])) * W
    amp = float(e.get("wave_height", WAVE["wave_height"][0])) * W / max(sy, 1e-3)   # screen px -> picture px
    speed = float(e.get("wave_speed", WAVE["wave_speed"][0]))
    pad = int(math.ceil(amp)) + 2
    src = cv2.copyMakeBorder(img, pad, pad, 0, 0, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    h, w = src.shape[:2]
    xs = np.arange(w, dtype=np.float32)
    dy = (amp * np.sin(2 * np.pi * ((x_left + xs * sx) / lam - speed * lt))).astype(np.float32)
    map_x = np.broadcast_to(xs, (h, w)).copy()
    map_y = np.arange(h, dtype=np.float32)[:, None] - dy[None, :]
    return cv2.remap(src, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))


def _blur_amt(e, t):
    """Gaussian sigma (px) for blur_in / blur out at output time t."""
    lt, d = t - e["t0"], e["dur"]
    b = 0.0
    if e.get("in") == "blur_in":
        ti = min(0.35, d * 0.35)
        if lt < ti:
            b = max(b, 14 * (1 - lt / ti))
    if e.get("out") == "blur":
        to = min(0.25, d * 0.25)
        if lt > d - to:
            b = max(b, 12 * (lt - (d - to)) / to)
    return b


def _paste(canvas, img, x, y, sx, sy, rot, op):
    """Draw a BGRA picture centred at (x, y), scaled (sx, sy), rotated rot degrees, with opacity op."""
    if op <= 0.01 or sx <= 0.02 or sy <= 0.02:
        return
    h, w = img.shape[:2]
    if abs(rot) < 0.1 and abs(sx - 1) < 1e-3 and abs(sy - 1) < 1e-3:
        out = img
    else:
        r = math.radians(-rot)
        c, s = math.cos(r), math.sin(r)
        A = np.array([[c * sx, -s * sy], [s * sx, c * sy]])
        corners = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]]) @ A.T
        ow, oh = int(np.ptp(corners[:, 0])) + 2, int(np.ptp(corners[:, 1])) + 2
        if ow > 6000 or oh > 6000:
            return
        M = np.hstack([A, np.array([[ow / 2], [oh / 2]]) - A @ np.array([[w / 2], [h / 2]])])
        out = cv2.warpAffine(img, M, (ow, oh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    oh, ow = out.shape[:2]
    x0, y0 = int(x - ow / 2), int(y - oh / 2)
    H, W = canvas.shape[:2]
    cx0, cy0, cx1, cy1 = max(0, x0), max(0, y0), min(W, x0 + ow), min(H, y0 + oh)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    part = out[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0].astype(np.float32)
    al = part[..., 3:4] / 255.0 * op
    dst = canvas[cy0:cy1, cx0:cx1].astype(np.float32)
    canvas[cy0:cy1, cx0:cx1] = (dst * (1 - al) + part[..., :3] * al).astype(np.uint8)


# Remaining magnification from feature tracking the first 45 frames of the 60 fps Kai Cenat GTA VI reference (legacy punch_a).
# At 100 ms the motion is near peak speed; the last half-second is a gradual release.
_RELEASE_FRAMES = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 18, 21, 24, 27, 30, 33, 36, 39, 42, 45)
_RELEASE_GAIN = (1, .992, .972, .943, .890, .815, .735, .650, .573, .508, .455,
                 .372, .276, .207, .155, .114, .078, .053, .036, .025, .014, .006, 0)


def zoom_gain(p, direction, curve):
    """Fraction of extra magnification at normalized time p, independent of the export fps."""
    if direction == "pulse":
        # A reaction can start in the middle of a continuous shot: ease in before the release.
        if p < 0.36:
            return (1 - math.cos(math.pi * p / 0.36)) / 2
        p = (p - 0.36) / 0.64
        direction = "out"
    release_t = p if direction == "out" else 1 - p
    if curve == "velocity":
        return float(np.interp(45 * release_t, _RELEASE_FRAMES, _RELEASE_GAIN))
    return (1 + math.cos(math.pi * release_t)) / 2


def camera(canvas, t, els, panels=None):
    """Whole-picture moves under the captions: zoom push-ins, shakes, whips, colour floods, grades.
    panels = {"cam": (y0, y1), "game": (y0, y1)} rows of each panel in this frame (for a flash on one panel).
    Returns the new canvas."""
    H, W = canvas.shape[:2]
    for e in els:
        if e["type"] == "grade" and e["t0"] <= t < e["t1"]:
            k = min(1.0, (t - e["t0"]) / 0.2)            # eases in over 0.2 s
            f = canvas.astype(np.float32)
            look = e["look"]
            grey = f.mean(axis=2, keepdims=True) if look != "memory" else None   # memory mixes its grey in one matrix
            if look == "bw":
                g = np.repeat(grey, 3, axis=2)
            elif look == "dark":
                g = f * 0.5
            elif look == "faded":
                g = (f * 0.4 + grey * 0.6) * 0.72
            elif look == "warm":
                g = f * np.array([0.82, 0.95, 1.12], np.float32)
            elif look in pack.LOOKS:   # the poori pack's cc1 (teal) / cc2 (warm) adjustment stacks
                g = pack.grade(canvas, t, 1 if look == "teal_look" else 2, flicker=False).astype(np.float32)
            elif look == "memory":   # soft, warm, half-drained, lifted blacks, dark corners
                # (f * 0.45 + grey * 0.55) * (B .86, G .95, R 1.08) * 0.8 + 14, as one colour matrix
                if e.get("mix") is None:
                    m = np.array([0.86, 0.95, 1.08], np.float32) * 0.8
                    e["mix"] = np.hstack([np.diag(m * 0.45) + m[:, None] * (0.55 / 3), np.full((3, 1), 14, np.float32)]).astype(np.float32)
                g = cv2.transform(f, e["mix"])
                if e.get("vig") is None or e["vig"].shape[:2] != (H, W):
                    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
                    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
                    e["vig"] = cv2.merge([np.clip(1.15 - 0.45 * r ** 2, 0.45, 1.0).astype(np.float32)] * 3)
                g = cv2.multiply(g, e["vig"])
                small = cv2.resize(g, (W // 6, H // 6), interpolation=cv2.INTER_AREA)
                bloom = cv2.resize(cv2.GaussianBlur(cv2.max(small - 120, 0), (0, 0), 6), (W, H))
                g = cv2.scaleAdd(bloom, 0.6, g)                   # soft glow off the bright parts
                if e.get("grain") is None or e["grain"][0].shape[:2] != (H, W):
                    rng = np.random.default_rng(7)
                    e["grain"] = [cv2.merge([cv2.resize(rng.normal(0, 7, (H // 2, W // 2)).astype(np.float32), (W, H),
                                                        interpolation=cv2.INTER_NEAREST)] * 3) for _ in range(4)]
                g = cv2.add(g, e["grain"][int(t * 24) % 4])       # film grain
            else:
                g = f * np.array([1.15, 0.98, 0.82], np.float32)
            if k >= 1:
                canvas = np.clip(g, 0, 255, out=g).astype(np.uint8)
            else:
                canvas = np.clip(cv2.addWeighted(f, 1 - k, g.astype(np.float32), k, 0), 0, 255).astype(np.uint8)
    for e in els:   # the poori pack's payoff card: look, emoji, words, snow, strobe, drop flash (pack.payoff_frame)
        if e["type"] == "payoff" and e["t0"] <= t < e["t0"] + e["dur"]:
            canvas = pack.payoff_frame(canvas, t - e["t0"], e["kind"], e.get("text"))
    for e in els:
        if e["type"] == "zoom" and e["t0"] <= t < e["t1"]:
            p = (t - e["t0"]) / max(0.1, e["t1"] - e["t0"])
            k = 1 + (e["scale"] - 1) * zoom_gain(p, e.get("direction"), e.get("curve"))
            bands = sorted(set(panels.values())) if panels and e.get("scope") == "panels" else [(0, H)]
            if panels and e.get("scope") == "cam":
                bands = [panels["cam"]]
            canvas = canvas.copy()
            for y0, y1 in bands:
                h = y1 - y0
                cx, cy = e["center"][0] * W, e["center"][1] * h
                zw, zh = W / k, h / k
                x = min(max(0, cx - zw / 2), W - zw)
                y = min(max(0, cy - zh / 2), h - zh)
                matrix = np.float32([[k, 0, -x * k], [0, k, -y * k]])
                canvas[y0:y1] = cv2.warpAffine(canvas[y0:y1], matrix, (W, h), borderMode=cv2.BORDER_REPLICATE)
    for e in els:
        if e["type"] == "shake" and e["t0"] <= t < e["t0"] + e["dur"]:
            lt = t - e["t0"]
            decay = 1 - lt / e["dur"]
            amp = W * 0.035 * e["amount"] * decay
            dx, dy = amp * math.sin(lt * 71), amp * math.cos(lt * 57)
            M = np.float32([[1, 0, dx], [0, 1, dy]])     # moves the picture only - no zoom
            canvas = cv2.warpAffine(canvas, M, (W, H), borderMode=cv2.BORDER_REFLECT)
    for e in els:
        if e["type"] == "whip" and e["t0"] <= t < e["t0"] + e["dur"]:
            p = (t - e["t0"]) / e["dur"]
            k = math.sin(math.pi * p)                    # blur builds then clears: a whip pan between moments
            n = max(3, int(k * 41)) | 1
            small = cv2.resize(canvas, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
            ker = np.zeros((n, n), np.float32)
            if e["direction"] in ("left", "right"):
                ker[n // 2, :] = 1.0 / n
            else:
                ker[:, n // 2] = 1.0 / n
            small = cv2.filter2D(small, -1, ker)
            canvas = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)
            canvas = np.clip(canvas.astype(np.float32) * (1 + 0.35 * k), 0, 255).astype(np.uint8)
    for e in els:
        if e["type"] == "glitch" and e["t0"] <= t < e["t0"] + e["dur"]:
            canvas = _glitch(canvas, (t - e["t0"]) / e["dur"], int(t * 60))
    canvas = flashes(canvas, t, [e for e in els if not e.get("static")], panels)
    for e in els:
        if e["type"] == "particles" and e["t0"] <= t < e["t1"]:
            canvas = _particles(canvas, e, t)
    return canvas


def flashes(canvas, t, els, panels=None):
    """Colour flashes (white-outs, washes). "static" ones (the wholesome ending's white) are drawn by the renderer
    itself, between the bouncing picture and the bouncing heart/title, so the white never moves."""
    H = canvas.shape[0]
    for e in els:
        if e["type"] == "flash" and e["t0"] <= t < e["t0"] + e["dur"]:
            lt, d = t - e["t0"], e["dur"]
            shape = e.get("shape", "hit")
            if shape == "dip":      # fade up to the colour, a beat of it, back down
                p = lt / d
                env = min(1.0, p / 0.45) if p < 0.6 else max(0.0, 1 - (p - 0.6) / 0.4)
            elif shape == "decay":  # snaps on, drains away over the whole duration
                env = min(1.0, lt / 0.04) * (1 - lt / d) ** 1.3
            elif shape == "add":    # deagzzz colour hit: the colour ADDED over the picture (black turns the colour,
                env = max(0.0, 1 - lt / d)   # the picture stays visible), full on the first frame, falling evenly to 0
            else:                   # (measured: green +187 / red +174 of 255, gone in 0.47-0.5 s)
                env = min(1.0, lt / 0.04) * (1.0 if lt < d * 0.75 else max(0.0, 1 - (lt - d * 0.75) / (d * 0.25)))
            al = e["strength"] * env
            col = captions.hexrgb(e["color"])
            y0, y1 = (panels or {}).get(e.get("area")) or (0, H)
            if shape == "add":
                canvas[y0:y1] = cv2.add(canvas[y0:y1], np.full_like(canvas[y0:y1], 0) + np.array(
                    [round(col[2] * al), round(col[1] * al), round(col[0] * al)], np.uint8))
                continue
            part = canvas[y0:y1].astype(np.float32)
            canvas[y0:y1] = (part * (1 - al) + np.array((col[2], col[1], col[0]), np.float32) * al).astype(np.uint8)
    return canvas


def fade_out(canvas, t, els):
    """Fade to black - the very last step, so the text and emoji fade with the picture."""
    for e in els:
        if e["type"] == "fade" and t >= e["t0"]:
            k = min(1.0, (t - e["t0"]) / max(0.1, e["t1"] - e["t0"]))
            canvas = (canvas.astype(np.float32) * (1 - k)).astype(np.uint8)
    return canvas


def _particles(canvas, e, t):
    """Floating glints / dust / small hearts drifting up through an area, twinkling; they fade in and out with
    the element. Same seed every frame, so each particle keeps its path."""
    if e.get("video"):   # drawn by the renderer from the dust overlay video
        return canvas
    H, W = canvas.shape[:2]
    if "parts" not in e:   # "parts" is set last: ending frames are drawn on several threads at once
        rng = np.random.default_rng(11)
        n = int(18 + 50 * e["amount"])
        x0, y0, x1, y1 = e["area"]
        parts = [(rng.uniform(x0, x1) * W, rng.uniform(y0, y1) * H, rng.uniform(0.02, 0.07) * H,   # x, y, rise / s
                  rng.uniform(-0.01, 0.01) * W, rng.uniform(0, 6.28), rng.uniform(2.0, 6.0),       # drift, phase, twinkle
                  rng.uniform(0.6, 1.4)) for _ in range(n)]
        col = captions.hexrgb(e["color"])
        e["bgr"] = np.array((col[2], col[1], col[0]), np.float32)
        if e["kind"] == "hearts":
            im = _emoji_img("❤️", int(W * 0.035))
            e["sprite"] = _bgra(im) if im is not None else None
        e["parts"] = parts
    lt, life = t - e["t0"], e["t1"] - e["t0"]
    env = max(0.0, min(1.0, lt / 0.35, (life - lt) / 0.35))
    glow = np.zeros((H // 2, W // 2), np.float32)
    for (px, py, rise, drift, ph, tw, sz) in e["parts"]:
        x = px + drift * lt
        y = py - rise * lt
        a = env * (0.55 + 0.45 * math.sin(ph + lt * tw))
        if a <= 0.02:
            continue
        if e["kind"] == "hearts" and e.get("sprite") is not None:
            _paste(canvas, e["sprite"], x, y, sz, sz, 10 * math.sin(ph + lt * 2), a)
            continue
        r = (2.2 if e["kind"] == "sparkle" else 1.4) * sz
        cv2.circle(glow, (int(x / 2), int(y / 2)), max(1, int(r)), float(a), -1, lineType=cv2.LINE_AA)
        if e["kind"] == "sparkle" and a > 0.5:   # four-point glint
            L = int(r * 3.5 * a)
            cv2.line(glow, (int(x / 2) - L, int(y / 2)), (int(x / 2) + L, int(y / 2)), float(a) * 0.8, 1, cv2.LINE_AA)
            cv2.line(glow, (int(x / 2), int(y / 2) - L), (int(x / 2), int(y / 2) + L), float(a) * 0.8, 1, cv2.LINE_AA)
    if glow.any():
        glow = cv2.GaussianBlur(glow, (0, 0), 1.2) + cv2.GaussianBlur(glow, (0, 0), 5) * 1.5
        glow = cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
        f = canvas.astype(np.float32)
        canvas = np.clip(f + glow * e["bgr"] * 0.9, 0, 255).astype(np.uint8)   # light adds (glows), never darkens
    return canvas


def _glitch(canvas, p, seed):
    """A digital glitch: horizontal bands torn sideways, colour channels split, a few blocky slices. Strongest in the
    middle of its time."""
    H, W = canvas.shape[:2]
    k = math.sin(math.pi * min(1.0, max(0.0, p)))
    rng = np.random.default_rng(seed)
    out = canvas.copy()
    for _ in range(int(6 + 14 * k)):
        y0 = int(rng.integers(0, H - 8))
        h = int(rng.integers(6, max(8, int(H * 0.08 * k) + 8)))
        dx = int(rng.normal(0, W * 0.12 * k))
        out[y0:y0 + h] = np.roll(out[y0:y0 + h], dx, axis=1)
    s = int(W * 0.025 * k) + 1
    out[..., 2] = np.roll(out[..., 2], s, axis=1)
    out[..., 0] = np.roll(out[..., 0], -s, axis=1)
    if k > 0.5:   # blocky slices
        for _ in range(3):
            y0 = int(rng.integers(0, H - 40))
            h = int(rng.integers(20, 120))
            sm = cv2.resize(out[y0:y0 + h], (W // 24, max(1, h // 24)), interpolation=cv2.INTER_AREA)
            out[y0:y0 + h] = cv2.resize(sm, (W, out[y0:y0 + h].shape[0]), interpolation=cv2.INTER_NEAREST)
    return np.clip(out.astype(np.float32) * (1 + 0.25 * k), 0, 255).astype(np.uint8)


def overlays(canvas, t, els):
    """Text / emoji on top of everything (after captions)."""
    H, W = canvas.shape[:2]
    for e in els:
        if e["type"] in ("text", "emoji"):
            st = _state(e, t, W, H)
            if st is None:
                continue
            img = e["img"]
            if e.get("look") in pack.PRESETS and e["type"] == "text":   # the preset's own animation, this frame
                pack.paste(canvas, pack.text_frame(e["look"], e["text"], t - e["t0"], e["dur"], e["size"], W, e.get("look_color")),
                           st[0], st[1], st[4])
                continue
            if e.get("in") == "type" and e["type"] == "text":
                lt = t - e["t0"]
                n = len(e["text"])
                k = min(n, int(n * lt / max(0.1, min(0.9, e["dur"] * 0.5))) + 1)
                if k < n:
                    if k not in e["prefix"]:
                        im = _text_img(e["text"][:k], e["font"], int(e["size"] * W), e["color"], e["outline"], W, e.get("glow"))
                        e["prefix"][k] = _bgra(im) if im is not None else None
                    img = e["prefix"][k]
                    if img is None:
                        continue
                    # typed text grows from the left edge of the full word, not from the middle
                    st = (st[0] - (e["img"].shape[1] - img.shape[1]) / 2 * st[2],) + tuple(st[1:])
            if e.get("img0") is not None and img is e["img"]:   # yellow -> green during the entrance
                lt = t - e["t0"]
                q = min(1.0, max(0.0, (lt - 0.08) / 0.3))
                if q < 1:
                    img = (e["img0"].astype(np.float32) * (1 - q) + e["img"].astype(np.float32) * q).astype(np.uint8)
            if st[2] <= 0.02 or st[3] <= 0.02:   # nothing to draw yet (pop's first frame: the wave maths needs a height)
                continue
            if e.get("loop") == "wave":   # bend it on the screen's own x, like Premiere (moving it doesn't change the bend)
                img = wave_warp(img, st[0] - img.shape[1] * st[2] / 2, t - e["t0"], W, st[2], st[3], e)
            bl = _blur_amt(e, t)
            if bl > 0.4:   # room around the picture first, so the blur fades out instead of hitting a square edge
                pad = int(bl * 3) + 2
                img = cv2.GaussianBlur(cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0)), (0, 0), bl)
            _paste(canvas, img, *st)
    return canvas
