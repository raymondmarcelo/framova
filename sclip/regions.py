"""Step 6: where is the facecam, where is the gameplay? Claude LOOKS at screenshots of the clip and says.

Three full-size screenshots (early / middle / late in the clip) get a light 10 % grid with numbers so coordinates are
easy to read off, then Claude (no tools, answers only) returns boxes as fractions of the frame:
  cam   = the whole webcam picture (the overlay box; for a cut-out / green-screen cam, the area around the person)
  game  = the game picture (without bars, borders, the cam, chat, alerts)
  avoid = things inside the game area to keep out of shot (chat box, alerts, donation pop-ups, logos)
The face detector double-checks the cam box. The result is kept in the clip json as "regions"."""
import re
import threading

import cv2
import numpy as np

from pathlib import Path

from . import ai, config
from .util import log

PROMPT = """These are screenshots from ONE livestream clip (early, middle, late). A light grid is drawn on them: the
numbers on the edges are fractions of the width (top) and height (left), 0.0 = left/top, 1.0 = right/bottom.

Find, as boxes [x0, y0, x1, y1] in those fractions:
1. "cam": the streamer's webcam picture - the WHOLE camera image (room and person), not just the face. If it is an
   overlay box, give the box's edges exactly. If the person is cut out over the game (green screen), give a box around
   the person with a little room. If the stream is only the camera, give the whole frame. null if there is no webcam.
2. "game": the game picture itself - without black bars, borders, frames around the stream, and without the cam.
   null if there is NO game on screen at all (a just-chatting / camera-only stream, an IRL stream).
3. "avoid": boxes inside the game picture that must stay out of shot: chat box, alerts, donation pop-ups, sub goals,
   logos/watermarks of the stream. [] if none.
4. "people": how many real people are on the webcam.
5. "cam_kind": "box" (webcam in its own rectangle), "cutout" (person cut out over the game, no box) or
   "fullscreen" (the stream is the camera).

Answer ONLY with JSON:
{"cam": [0.0, 0.0, 0.3, 0.3] or null, "cam_kind": "box", "game": [0, 0, 1, 1], "avoid": [[0.75, 0.1, 1.0, 0.6]], "people": 1,
 "notes": "one line: what you see (cam position, what's in the way)"}"""


def screenshots(src, a, dur, n=3, width=1280):
    """Full frames at 15 / 50 / 85 % of the clip, with a labelled 10 % grid. Returns (jpegs, raw frames)."""
    cap = cv2.VideoCapture(str(src))
    shots, raws = [], []
    for k in range(n):
        t = a + dur * (0.15 + 0.7 * k / max(1, n - 1))
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, f = cap.read()
        if not ok:
            continue
        raws.append(f.copy())
        h, w = f.shape[:2]
        g = cv2.resize(f, (width, int(width * h / w)), interpolation=cv2.INTER_AREA)
        gh, gw = g.shape[:2]
        over = g.copy()
        for i in range(1, 10):
            x, y = int(gw * i / 10), int(gh * i / 10)
            cv2.line(over, (x, 0), (x, gh), (255, 255, 255), 1)
            cv2.line(over, (0, y), (gw, y), (255, 255, 255), 1)
        g = cv2.addWeighted(over, 0.35, g, 0.65, 0)
        for i in range(1, 10):
            x, y = int(gw * i / 10), int(gh * i / 10)
            for (px, py, txt) in ((x - 12, 16, f".{i}"), (3, y + 5, f".{i}")):
                cv2.putText(g, txt, (px, py), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3)
                cv2.putText(g, txt, (px, py), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        ok, buf = cv2.imencode(".jpg", g, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if ok:
            shots.append(buf.tobytes())
    cap.release()
    return shots, raws


def _box(v):
    if not isinstance(v, (list, tuple)) or len(v) != 4:
        return None
    try:
        x0, y0, x1, y1 = (min(1.0, max(0.0, float(t))) for t in v)
    except (TypeError, ValueError):
        return None
    if x1 - x0 < 0.04 or y1 - y0 < 0.04:
        return None
    return [round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4)]


def _faces_in(raws, box):
    """How many of the screenshots have a face inside the box (the detector's double-check)."""
    casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    hits = 0
    for f in raws:
        h, w = f.shape[:2]
        x0, y0, x1, y1 = int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)
        crop = cv2.cvtColor(f[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
        if crop.size == 0:
            continue
        sc = 640 / max(1, crop.shape[1]) if crop.shape[1] < 640 else 1.0
        crop = cv2.resize(crop, None, fx=sc, fy=sc) if sc != 1.0 else crop
        if len(casc.detectMultiScale(crop, 1.1, 5, minSize=(24, 24))):
            hits += 1
    return hits


def _memory(source):
    if not source or Path(str(source)).name != str(source) or str(source) in (".", ".."):
        return None
    return config.SRC / str(source) / "regions.json"


def remember(source, reg):
    """Keep where Claude found the facecam, for the other clips of this stream."""
    f = _memory(source)
    if f is not None and f.parent.is_dir() and reg and reg.get("cam"):
        config.write_json(f, reg)


def recall(source):
    """Where Claude found the facecam in another clip of this stream (None when it never looked)."""
    f = _memory(source)
    if f is None:
        return None
    reg = config.read_json(f) or None
    if reg is None:   # older projects: clips of the same stream rendered before this memory existed
        for clip in sorted(config.RUNS.glob("*/*.json"), key=lambda p: -p.stat().st_mtime)[:400]:
            d = config.read_json(clip) or {}
            if isinstance(d, dict) and d.get("source") == source and (d.get("regions") or {}).get("cam"):
                reg = d["regions"]
                remember(source, reg)
                break
    return dict(reg, notes=f"from another clip of this stream; {reg.get('notes') or ''}"[:200]) if reg and reg.get("cam") else None


_LOCKS = {}
_LOCKS_GUARD = threading.Lock()


def _source_lock(source):
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(str(source), threading.Lock())


def reuse(source, src, a, dur, name="the clip"):
    """The cam box Claude found in another clip of this stream, if it still fits this clip: only a webcam in its own
    box (a cut-out streamer moves, a camera-only stream may switch to a game) and only when the face detector sees a
    face inside that box in at least one of 6 frames of this clip. Otherwise None (then Claude looks)."""
    f = _memory(source)
    reg = config.read_json(f) if f is not None else None
    if not isinstance(reg, dict) or not reg.get("cam") or reg.get("cam_kind", "box") != "box" or no_game(reg):
        return None
    _, raws = screenshots(src, a, dur, n=6)
    hits = _faces_in(raws, reg["cam"]) if raws else 0
    if not hits:
        return None
    log(f"  regions for {name}: cam {reg['cam']} reused from another clip of this stream (face in {hits} of {len(raws)} frames)")
    return dict(reg, checked=f"reused; face found in {hits} of {len(raws)} frames")


def find_or_reuse(source, src, a, dur, name="the clip"):
    """One clip of a stream asks Claude at a time; the others wait and reuse its box when it fits (see reuse)."""
    with _source_lock(source):
        reg = reuse(source, src, a, dur, name)
        if reg:
            return reg
        reg = find(src, a, dur, name)
        if reg and reg.get("cam"):
            remember(source, reg)
        return reg


def find(src, a, dur, name="the clip"):
    """Ask Claude where the cam and the game are. Returns {"cam", "game", "avoid", "people", "notes", "checked"} or None."""
    if not ai.can_see():
        return None
    shots, raws = screenshots(src, a, dur)
    if not shots:
        return None
    log(f"  Claude is finding the facecam and the gameplay in {name}")
    txt = ai.ask_vision(PROMPT, shots, timeout=300, what=f"Finding the facecam in {name}")
    try:
        raw = ai.parse_json(txt)
    except RuntimeError:
        return None
    if not isinstance(raw, dict):
        return None
    out = {"cam": _box(raw.get("cam")), "game": _box(raw.get("game")) if raw.get("game") is not None else None,
           "avoid": [b for b in (_box(x) for x in (raw.get("avoid") or [])[:6]) if b],
           "people": int(raw.get("people") or 1) if str(raw.get("people") or "1").isdigit() else 1,
           "notes": str(raw.get("notes") or "")[:200],
           "cam_kind": raw.get("cam_kind") if raw.get("cam_kind") in ("box", "cutout", "fullscreen") else "box"}
    if out["cam"]:
        hits = _faces_in(raws, out["cam"])
        out["checked"] = f"face found in {hits} of {len(raws)} screenshots"
        if hits == 0:
            log(f"  note: no face detected inside Claude's cam box for {name} (kept it: faces turned away are common)")
    log(f"  regions for {name}: cam {out['cam']}, game {out['game']}, avoid {len(out['avoid'])} - {out['notes']}")
    return out


# ---------- turning boxes into crops

def no_game(reg):
    """True when there's nothing but the camera: then the clip is ONE full picture, not cam over 'game'.
    (Claude says game null / cam_kind fullscreen, or the cam box is nearly the whole frame, or the game box is mostly
    the cam.)"""
    cam, game = reg.get("cam"), reg.get("game")
    if not cam:
        return False
    if reg.get("cam_kind") == "fullscreen" or game is None:
        return True
    area = lambda b: max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    if area(cam) >= 0.8:
        return True
    ix = max(0.0, min(cam[2], game[2]) - max(cam[0], game[0])) * max(0.0, min(cam[3], game[3]) - max(cam[1], game[1]))
    return area(game) > 0 and ix / area(game) >= 0.7


def cam_rect(reg, aspect, fw, fh):
    """The facecam crop for a panel: a boxed webcam FILLS the panel (trim its long side); a cut-out person is framed
    WHOLE (head to shoulders, nothing clipped) with the game behind them filling the sides."""
    if reg.get("cam_kind") == "cutout":
        return fit(reg["cam"], aspect, fw, fh, cover=False)
    return fit(reg["cam"], aspect, fw, fh, cover=True)


def fit(box, aspect, fw, fh, cover=True):
    """A crop (x, y, w, h) with this aspect for a box (fractions): cover = fill the panel (trim the box's long side)."""
    bx0, by0, bx1, by1 = box[0] * fw, box[1] * fh, box[2] * fw, box[3] * fh
    bw, bh = bx1 - bx0, by1 - by0
    if cover:
        h = bh if bw / bh >= aspect else bw / aspect
    else:
        h = bh if bw / bh <= aspect else bw / aspect
    w = h * aspect
    w, h = min(w, fw), min(h, fh)
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    x = min(max(0.0, cx - w / 2), fw - w)
    y = min(max(0.0, cy - h / 2), fh - h)
    return int(x), int(y), int(w), int(h)


def game_crop(reg, aspect, fw, fh):
    """The biggest crop with the game panel's aspect that stays inside the game box and clear of the cam and the
    'avoid' boxes (chat, alerts). Tries shrinking a little and sliding before accepting an overlap."""
    gx0, gy0, gx1, gy1 = reg["game"][0] * fw, reg["game"][1] * fh, reg["game"][2] * fw, reg["game"][3] * fh
    blocks = [b for b in ([reg.get("cam")] + list(reg.get("avoid") or [])) if b]
    blocks = [(b[0] * fw, b[1] * fh, b[2] * fw, b[3] * fh) for b in blocks]
    full_h = min(gy1 - gy0, (gx1 - gx0) / aspect)
    best, best_score = None, -1e18
    for s in (1.0, 0.92, 0.85, 0.78, 0.7, 0.62):
        h = full_h * s
        w = h * aspect
        for fx in np.linspace(0, 1, 21):
            for fy in np.linspace(0, 1, 9):
                x = gx0 + (gx1 - gx0 - w) * fx
                y = gy0 + (gy1 - gy0 - h) * fy
                over = sum(max(0, min(x + w, b[2]) - max(x, b[0])) * max(0, min(y + h, b[3]) - max(y, b[1])) for b in blocks)
                centre = abs((x + w / 2) - (gx0 + gx1) / 2) / fw + abs((y + h / 2) - (gy0 + gy1) / 2) / fh
                score = w * h - over * 6 - centre * w * h * 0.15
                if score > best_score:
                    best, best_score = (int(x), int(y), int(w), int(h)), score
    return best


def upscale(img, size):
    """Resize to size; when enlarging, Lanczos + a light unsharp mask so an upscaled small cam stays crisp."""
    h, w = img.shape[:2]
    k = size[0] / max(1, w)
    if k <= 1.05:
        return cv2.resize(img, size, interpolation=cv2.INTER_AREA)
    up = cv2.resize(img, size, interpolation=cv2.INTER_LANCZOS4)
    amt = min(0.9, 0.35 + 0.15 * k)
    blur = cv2.GaussianBlur(up, (0, 0), 1.0 + 0.25 * k)
    return cv2.addWeighted(up, 1 + amt, blur, -amt, 0)
