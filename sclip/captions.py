"""Draw captions, the hook title and the watermark as transparent images (Pillow), ready to blend onto frames."""
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import config

SYSTEM_FONTS = {
    "Impact": "/System/Library/Fonts/Supplemental/Impact.ttf",
    "Arial Black": "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "DIN Condensed": "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf",
    "Verdana Bold": "/System/Library/Fonts/Supplemental/Verdana Bold.ttf",
    "Arial Bold": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
}
STYLES = ["pop", "karaoke", "boxed", "bold", "neon", "outline", "clean", "minimal"]
# per style: (highlight the spoken word?, colour already-spoken words?, uppercase?, size factor, stroke factor, box, glow)
STYLE_SPEC = {
    "pop":     dict(active=True, past=False, upper=True, size=1.00, stroke=1.0, box=False, glow=False),
    "karaoke": dict(active=False, past=True, upper=True, size=1.00, stroke=1.0, box=False, glow=False),
    "boxed":   dict(active=True, past=False, upper=True, size=0.95, stroke=0.0, box=True, glow=False),
    "bold":    dict(active=True, past=False, upper=True, size=1.18, stroke=1.3, box=False, glow=False),
    "neon":    dict(active=True, past=False, upper=True, size=1.00, stroke=0.5, box=False, glow=True),
    "outline": dict(active=False, past=False, upper=True, size=1.05, stroke=1.6, box=False, glow=False),
    "clean":   dict(active=False, past=False, upper=False, size=0.85, stroke=0.0, box=False, glow=False),
    "minimal": dict(active=False, past=False, upper=False, size=0.80, stroke=0.6, box=False, glow=False),
}
KEYWORD_COLOR = "4DFF88"
MASK = re.compile(r"^(n[i1]gg\w*|f[a4]gg?\w*|retard\w*)$", re.I)   # slurs are masked on screen (audio untouched)


def fonts():
    found = {}
    for f in sorted(config.FONTS.glob("*.tt[fc]")) + sorted(config.FONTS.glob("*.otf")):
        found[f.stem.split("-")[0]] = str(f)
    from .plat import system_font
    for name, p in SYSTEM_FONTS.items():
        p = system_font(p)   # the Windows Fonts folder has the same fonts under other file names
        if p:
            found.setdefault(name, p)
    return found


WEIGHTS = {"Thin": 100, "ExtraLight": 200, "Light": 300, "Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700,
           "ExtraBold": 800, "Heavy": 800, "Black": 900}
PICKED_WEIGHT = "ExtraBold"   # a font you pick by name: caption weight, not a variable font's default (Montserrat = Thin)


def picked_font(family, base):
    """The font you chose in the editor, at the clip style's weight when the style already uses that family (else
    ExtraBold). A plain family name would load a variable font at its default weight: Montserrat's is Thin, which
    looks see-through under the caption's shadow."""
    if isinstance(base, (list, tuple)) and len(base) > 1 and base[0] == family:
        return (family, base[1])
    return (family, PICKED_WEIGHT)


@lru_cache(maxsize=64)
def font(name, size, weight=None):
    f = fonts()
    path = f.get(name) or f.get("Impact") or next(iter(f.values()), None)
    if not path:
        return ImageFont.load_default(size)
    ft = ImageFont.truetype(path, size)
    try:   # a variable font: set its weight axis (never leave it at the file's default)
        axes = ft.get_variation_axes()
    except (OSError, AttributeError):
        axes = None
    if axes:
        want = weight or WEIGHTS[PICKED_WEIGHT]
        try:
            ft.set_variation_by_axes([max(a["minimum"], min(a["maximum"], want)) if str(a.get("name", b"")).lower().find("weight") >= 0
                                      else a["default"] for a in axes])
        except (OSError, ValueError):
            pass
    return ft


def hexrgb(h, a=255):
    h = str(h).lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def to_bgra(img):
    """PIL RGBA -> (bgr float32, alpha float32 HxWx1) for fast blending."""
    a = np.asarray(img, dtype=np.float32)
    return a[..., 2::-1].copy(), a[..., 3:4] / 255.0


_BOX = {}   # id(alpha) -> (weak ref, its visible box): captions are drawn the full canvas wide, mostly see-through


def _visible_box(alpha):
    """Rows/columns of a layer with any visible pixel. Outside them the blend gives back the frame's own pixels
    (alpha 0), so blending only this box draws exactly the same picture - about 4x less work for a caption."""
    import weakref
    key = id(alpha)
    hit = _BOX.get(key)
    if hit is not None and hit[0]() is alpha:
        return hit[1]
    a = alpha[..., 0] if alpha.ndim == 3 else alpha
    rows, cols = np.flatnonzero(a.any(axis=1)), np.flatnonzero(a.any(axis=0))
    box = (int(rows[0]), int(rows[-1]) + 1, int(cols[0]), int(cols[-1]) + 1) if len(rows) else None
    try:   # remembered only while the layer exists (a faded copy made for one frame is forgotten with it)
        _BOX[key] = (weakref.ref(alpha, lambda _r, k=key: _BOX.pop(k, None)), box)
    except TypeError:
        pass
    return box


def blend(frame, layer, x, y):
    bgr, alpha = layer
    box = _visible_box(alpha)
    if box is None:
        return
    r0, r1, c0, c1 = box
    if (r0, r1, c0, c1) != (0, alpha.shape[0], 0, alpha.shape[1]):
        bgr, alpha, x, y = bgr[r0:r1, c0:c1], alpha[r0:r1, c0:c1], x + c0, y + r0
    h, w = alpha.shape[:2]
    H, W = frame.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    sb, sa = bgr[y0 - y:y1 - y, x0 - x:x1 - x], alpha[y0 - y:y1 - y, x0 - x:x1 - x]
    roi = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = (roi * (1 - sa) + sb * sa).astype(np.uint8)


def clean_word(w):
    """Keep the spoken case (styles decide caps); drop commas/periods; mask slurs."""
    w = re.sub(r"[^\w'?!%$#&*-]", "", w)
    w = w.rstrip(".,") if not w.endswith("...") else w
    return "*" * len(w) if MASK.match(w) else w


def pages(words, max_words=3, max_chars=16, gap=0.6, pairs=()):
    """Group timed words into small caption pages: [(start, end, [word dicts])]."""
    out, cur = [], []
    for w in words:
        txt = clean_word(w["w"])
        if not txt:
            continue
        w = dict(w, t=txt)
        too_long = sum(len(x["t"]) + 1 for x in cur) + len(txt) > max_chars
        paired = len(cur) == 1 and (cur[0]["t"].lower(), txt.lower()) in pairs
        if cur and ((len(cur) >= max_words and not paired) or too_long or w["s"] - cur[-1]["e"] > gap):
            out.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.?!]$", w["w"]) and not w.get("cont"):   # a sentence end closes the page (not mid typed text)
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    res = []
    for i, p in enumerate(out):
        end = min(p[-1]["e"] + 0.4, out[i + 1][0]["s"]) if i + 1 < len(out) else p[-1]["e"] + 0.6
        res.append((p[0]["s"], end, p))
    return res


def draw_page(page_words, active, look, width=1080, scale=1.0):
    """One caption image: the page's words, word `active` highlighted. Returns PIL RGBA."""
    style = look.get("caption_style", "pop")
    spec = STYLE_SPEC.get(style, STYLE_SPEC["pop"])
    size = int(92 * scale * float(look.get("caption_size") or 1.0) * spec["size"])
    f = font(look.get("font", "Impact"), size)
    fbig = font(look.get("font", "Impact"), int(size * 1.12))
    base = hexrgb(look.get("caption_color", "FFFFFF"))
    hi = hexrgb(look.get("highlight_color", "FFE14D"))
    kws = {k.upper() for k in look.get("keywords", [])}
    space = int(size * 0.28)
    items = []
    for i, w in enumerate(page_words):
        is_active = i == active and spec["active"]
        ff = fbig if is_active else f
        txt = w["t"].upper() if spec["upper"] else w["t"].lower()
        bb = ff.getbbox(txt, stroke_width=0)
        items.append((txt, ff, bb[2] - bb[0], i))
    # wrap into lines no wider than the frame
    lines, cur, cw = [], [], 0
    for it in items:
        if cur and cw + space + it[2] > width - 90:
            lines.append(cur)
            cur, cw = [], 0
        cur.append(it)
        cw += it[2] + (space if len(cur) > 1 else 0)
    if cur:
        lines.append(cur)
    lh = int(size * 1.18)
    H = lh * len(lines) + 40
    img = Image.new("RGBA", (width, H), (0, 0, 0, 0))
    glow = Image.new("RGBA", (width, H), (0, 0, 0, 0)) if spec["glow"] else None
    d = ImageDraw.Draw(img)
    gd = ImageDraw.Draw(glow) if glow else None
    stroke = int(max(4, size // 13) * spec["stroke"])
    for li, line in enumerate(lines):
        total = sum(x[2] for x in line) + space * (len(line) - 1)
        x = (width - total) // 2
        y = 20 + li * lh
        if spec["box"]:
            d.rounded_rectangle((x - 26, y - 10, x + total + 26, y + lh + 4), radius=22, fill=(0, 0, 0, 200))
        for txt, ff, w, i in line:
            col = base
            if txt.upper().strip("?!") in kws:
                col = hexrgb(KEYWORD_COLOR)
            if spec["active"] and i == active:
                col = hi
            if spec["past"] and i <= active:
                col = hi
            dy = -int(size * 0.06) if (spec["active"] and i == active) else 0
            if style in ("clean", "minimal"):
                d.text((x + 3, y + dy + 4), txt, font=ff, fill=(0, 0, 0, 170))
            if gd:
                gd.text((x, y + dy), txt, font=ff, fill=hi if i == active else (120, 255, 200, 255), stroke_width=10, stroke_fill=hi if i == active else (60, 255, 170, 255))
            d.text((x, y + dy), txt, font=ff, fill=col, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
            x += w + space
    if glow:
        from PIL import ImageFilter
        glow = glow.filter(ImageFilter.GaussianBlur(14))
        glow.alpha_composite(img)
        img = glow
    return img


# Mac-only fonts -> the nearest font that ships with the app (so Windows looks the same, near enough)
FALLBACK = {("Avenir Next", "Bold"): ("Montserrat", "Bold"), ("Avenir Next", "Heavy"): ("Montserrat", "ExtraBold"),
            ("Avenir Next", "Heavy Italic"): ("Montserrat", "ExtraBold"), ("Avenir Next Condensed", "Heavy"): ("Anton", "Regular"),
            ("Impact", "Regular"): ("Anton", "Regular")}


@lru_cache(maxsize=64)
def style_font(spec, size):
    """spec = (family, weight) from styles.FONTS, or a plain font name."""
    from .styles import FONTS
    if isinstance(spec, (tuple, list)) and tuple(spec) in FONTS:
        from .plat import system_font
        path, idx, wght = FONTS[tuple(spec)]
        path = system_font(path)
        if not path and tuple(spec) in FALLBACK:   # a Mac-only font (Avenir Next): the closest bundled one
            path, idx, wght = FONTS[FALLBACK[tuple(spec)]]
        if path and Path(path).exists():
            f = ImageFont.truetype(str(path), size, index=idx)
            if wght:   # variable font (Montserrat): pick the exact weight
                try:
                    f.set_variation_by_axes([wght])
                except (OSError, ValueError):
                    pass
            return f
    name = spec[0] if isinstance(spec, (tuple, list)) else spec
    weight = WEIGHTS.get(spec[1]) if isinstance(spec, (tuple, list)) and len(spec) > 1 else None
    return font(name or "Impact", size, weight)


def style_case(txt, case):
    if case == "title":
        return txt[:1].upper() + txt[1:].lower()
    if case == "upper":
        return txt.upper()
    if case == "lower":
        return txt.lower()
    return txt


def draw_styled(words, active, cs, width=1080, scale=1.0, colors=None, info=None, word_index=None):
    """Caption page in a style: words = [str], active = index being spoken, colors = per-word hex (or None).
    word_index draws just that word at its position in the full page, including its entire halo.
    Returns PIL RGBA, or None for an empty page. info (a dict) gets "base0" (y of the first line's baseline) and
    "cells" [(x0, y0, x1, y1, word index)]: a split of the picture into one cell per word (for word-by-word reveals)."""
    words = [w for w in words if w]
    if not words:
        return None
    size = int(cs["size"] * scale)
    f = style_font(tuple(cs["font"]) if isinstance(cs["font"], (list, tuple)) else cs["font"], size)
    stroke = max(0, int(size * cs.get("stroke", 0.08)))
    space = int(size * float(cs.get("space") or 0.26))   # gap between words
    track = int(size * float(cs.get("tracking") or 0))   # extra space between letters (the backflip clip's wide spacing)

    colors = colors or {}
    accent = style_font(tuple(cs["emph_font"]), size) if cs.get("emph_font") and colors else f

    def measure(txt, f):
        if not track:
            bb = f.getbbox(txt)
            return bb[2] - bb[0]
        return int(sum(f.getlength(c) for c in txt) + track * (len(txt) - 1))

    def put(drawer, xy, txt, f, **kw):
        if not track:
            drawer.text(xy, txt, font=f, **kw)
            return
        x, y = xy
        for c in txt:
            drawer.text((x, y), c, font=f, **kw)
            x += f.getlength(c) + track

    items = []
    for i, w in enumerate(words):
        items.append((w, measure(w, accent if i in colors else f), i))
    lines, cur, cw = [], [], 0
    for it in items:
        if cur and cw + space + it[1] > int(cs.get("wrap") or width - 48):
            lines.append(cur)
            cur, cw = [], 0
        cur.append(it)
        cw += it[1] + (space if len(cur) > 1 else 0)
    if cur:
        lines.append(cur)
    asc, desc = f.getmetrics()
    lh = int(size * cs["leading"]) if cs.get("leading") else int((asc + desc) * (0.92 if len(lines) > 1 else 1.02))
    fx = cs.get("fx") or legacy_fx(cs)
    reach = max([abs(l.get("dx", 0)) + abs(l.get("dy", 0)) + l.get("w", 0) + l.get("spread", 0) + 2.2 * l.get("blur", 0) for l in fx] + [0])
    pad = int(size * reach) + max(16, size // 8)
    H = lh * (len(lines) - 1) + max(lh, asc + desc) + pad * 2   # room for the last line's full letters
    places = []   # (x, y, text, word index)
    for li, line in enumerate(lines):
        total = sum(x[1] for x in line) + space * (len(line) - 1)
        align = cs.get("align")
        x = 48 if align == "left" else (width - total - 48) if align == "right" else (width - total) // 2
        y = pad + li * lh
        for txt, w, i in line:
            places.append((x, y, txt, i))
            x += w + space
    if info is not None:
        info["base0"] = pad + asc
        hb = f.getbbox("H")      # cap top / baseline relative to where a line is drawn
        # Build captions keep their first row on the caption anchor as pages wrap - or, with "anchor": "block"
        # (deagzzz: two lines sit either side of the white line, one line sits on it), the middle of all the rows.
        info["cap_mid"] = pad + (hb[1] + hb[3]) / 2 + (lh * (len(lines) - 1) / 2 if cs.get("anchor") == "block" else 0)
        cells = []
        # split lines halfway between one line's baseline and the next line's cap top (not at the line pitch:
        # with tight leading that cut through the letters)
        gap = lambda k: int(pad + (k - 1) * lh + (hb[3] + lh + hb[1]) / 2)
        for li, line in enumerate(lines):
            ly0 = 0 if li == 0 else gap(li)
            ly1 = H if li == len(lines) - 1 else gap(li + 1)
            row = [p for p in places if p[1] == pad + li * lh]
            for k, (x, y, txt, i) in enumerate(row):
                w = next(it[1] for it in items if it[2] == i)
                cx0 = 0 if k == 0 else (row[k - 1][0] + next(it[1] for it in items if it[2] == row[k - 1][3]) + x) // 2
                cx1 = width if k == len(row) - 1 else (x + w + row[k + 1][0]) // 2
                cells.append((cx0, ly0, cx1, ly1, i))
        info["cells"] = cells
    if word_index is not None:
        places = [p for p in places if p[3] == word_index]
    from PIL import ImageFilter
    out = Image.new("RGBA", (width, H), (0, 0, 0, 0))
    # effect layers back to front (halo -> shadow -> outline), each drawn on its own layer, then the fill on top
    for l in fx:
        layer = Image.new("RGBA", (width, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        sw = int(size * (l.get("w", 0) + l.get("spread", 0)))
        dx, dy = int(size * l.get("dx", 0)), int(size * l.get("dy", 0))
        for x, y, txt, i in places:
            face = accent if i in colors else f
            col = hexrgb(colors.get(i, cs["color"]) if l.get("per_word") else l.get("color", "000000"))
            if l.get("type") == "extrude":
                # solid 3D block: the letter stamped step by step from itself out to (dx, dy), hard edges, no blur
                n = max(1, int(l.get("steps", 10)))
                for k in range(1, n + 1):
                    put(ld, (x + dx * k // n, y + dy * k // n), txt, face, fill=col, stroke_width=sw, stroke_fill=col)
            elif l.get("join") == "square" and sw > 2:
                # square corners (the Kai action-caption plate): stamp the text across a square instead of a round stroke
                r = max(1, sw // 3)
                for ox in range(-sw + r, sw - r + 1, max(1, r)):
                    for oy in range(-sw + r, sw - r + 1, max(1, r)):
                        put(ld, (x + dx + ox, y + dy + oy), txt, face, fill=col, stroke_width=r, stroke_fill=col)
            else:
                put(ld, (x + dx, y + dy), txt, face, fill=col, stroke_width=sw, stroke_fill=col)
        if l.get("blur"):
            blur = ImageFilter.GaussianBlur(size * l["blur"])
            # Blur premultiplied colour so the transparent black outside the glyph cannot darken its halo.
            layer = layer.convert("RGBa").filter(blur).convert("RGBA") if l.get("per_word") else layer.filter(blur)
        a = float(l.get("alpha", 1.0))
        if a < 1:
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        out.alpha_composite(layer)
    fill = Image.new("RGBA", (width, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fill)
    grad = cs.get("gradient")   # [top colour, bottom colour] for words in the base colour (the backflip clip's lime)
    gmask = Image.new("L", (width, H), 0) if grad else None
    gd = ImageDraw.Draw(gmask) if grad else None
    bold = max(1, size // 26) if cs.get("bold") else 0   # your Text panel's B: a same-colour outline thickens the letters
    for x, y, txt, i in places:
        wc = colors.get(i)
        if grad and not wc:
            put(gd, (x, y), txt, f, fill=255)
        elif bold:
            col = hexrgb(wc or cs["color"])
            put(fd, (x, y), txt, accent if wc else f, fill=col, stroke_width=bold, stroke_fill=col)
        else:
            put(fd, (x, y), txt, accent if wc else f, fill=hexrgb(wc or cs["color"]))
    if cs.get("underline"):   # U: one bar under each line
        thick = max(2, size // 16)
        for li in range(len(lines)):
            row = [p for p in places if p[1] == pad + li * lh]
            if row:
                x0 = row[0][0]
                x1 = max(p[0] + next(it[1] for it in items if it[2] == p[3]) for p in row)
                yb = row[0][1] + asc + max(2, size // 14)
                fd.rectangle((x0, yb, x1, yb + thick), fill=hexrgb(cs["color"]))
    if grad:
        top, bot = hexrgb(grad[0]), hexrgb(grad[1])
        asc_px = f.getbbox("H")
        ramp = Image.new("RGBA", (1, H))
        for yy in range(H):   # top of the letters -> bottom of the letters
            rel = min(1, max(0, (yy - pad - asc_px[1]) / max(1, (asc_px[3] - asc_px[1]) + (len(lines) - 1) * lh)))
            ramp.putpixel((0, yy), tuple(int(top[k] + (bot[k] - top[k]) * rel) for k in range(3)) + (255,))
        ramp = ramp.resize((width, H))
        out.paste(ramp, (0, 0), gmask)
    out.alpha_composite(fill)
    if cs.get("italic"):   # I: lean the whole caption (and its glow) like italic type
        k = 0.2
        out = out.transform(out.size, Image.AFFINE, (1, k, -k * H / 2, 0, 1, 0), resample=Image.BICUBIC)
    return out


def legacy_fx(cs):
    """Effect layers for a caption spec without "fx" (older settings)."""
    st = float(cs.get("stroke", 0.08))
    kind = cs.get("shadow")
    fx = []
    if cs.get("glow"):
        fx.append({"type": "glow", "spread": st + 0.08, "blur": 0.14, "color": cs["glow"], "alpha": 0.8})
    if kind == "hard":
        fx.append({"type": "shadow", "dx": 0.045, "dy": 0.045, "w": st, "color": "000000"})
    elif kind:
        fx.append({"type": "shadow", "dx": 0.04, "dy": 0.055, "w": st, "blur": 0.06, "color": "000000", "alpha": 0.65})
    if st:
        fx.append({"type": "stroke", "w": st, "color": "000000"})
    return fx


def draw_hook_box(text, hk, width=1080):
    """OpusClip-style hook: dark text on a light rounded box (colours from the style / your edits)."""
    text = (text or "").strip()
    if not text or hk.get("mode") == "none":
        return None
    size = int(hk.get("size", 56))
    f = style_font(tuple(hk.get("font", ("Avenir Next", "Heavy"))), size)
    words, lines, cur = text.upper().split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if f.getbbox(trial)[2] > width - 220 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    lines.append(cur)
    asc, desc = f.getmetrics()
    lh = int((asc + desc) * 0.98)
    tw = max(f.getbbox(l)[2] for l in lines)
    padx, pady = 30, 18
    Hh = lh * len(lines) + pady * 2
    img = Image.new("RGBA", (width, Hh + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0 = (width - tw) // 2 - padx
    d.rounded_rectangle((x0, 4, x0 + tw + padx * 2, 4 + Hh), radius=16, fill=hexrgb(hk.get("bg", "FFFFFF"), 245))
    for i, l in enumerate(lines):
        lw = f.getbbox(l)[2]
        d.text(((width - lw) // 2, 4 + pady + i * lh), l, font=f, fill=hexrgb(hk.get("fg", "000000")))
    return img


def draw_hook(text, look, width=1080):
    """The hook title: big caps on a solid block."""
    text = (text or "").upper().strip()
    if not text:
        return None
    f = font(look.get("font", "Impact"), 74)
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if f.getbbox(trial)[2] > width - 160 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    lines.append(cur)
    lh = 84
    tw = max(f.getbbox(l)[2] for l in lines)
    H = lh * len(lines) + 34
    img = Image.new("RGBA", (width, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bg = hexrgb(look.get("hook_bg", "000000"), 235)
    x0 = (width - tw) // 2 - 28
    d.rounded_rectangle((x0, 4, x0 + tw + 56, H - 4), radius=18, fill=bg)
    for i, l in enumerate(lines):
        lw = f.getbbox(l)[2]
        d.text(((width - lw) // 2, 14 + i * lh), l, font=f, fill=hexrgb(look.get("hook_color", "FFFFFF")))
    return img


def draw_watermark(text, look, width=1080):
    if not text:
        return None
    f = font("Arial Bold", 38)
    bb = f.getbbox(text)
    img = Image.new("RGBA", (bb[2] + 24, bb[3] + 20), (0, 0, 0, 0))
    a = int(255 * float(look.get("watermark_opacity", 0.6)))
    ImageDraw.Draw(img).text((12, 6), text, font=f, fill=(255, 255, 255, a), stroke_width=2, stroke_fill=(0, 0, 0, a // 2))
    return img
