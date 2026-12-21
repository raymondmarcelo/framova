"""Step 5: render one vertical clip in an editing style (sclip/styles.py).

1. download only that moment (video)              4. captions word by word, hook, action captions, watermark
2. find the faces + the cam overlay's edges        5. flash / punch-in on the big moments, encode (60 fps if the source is)
3. compose every frame: cam panel + game panel     6. cover image, post text and a quality check
   (Gameplay), or one face-following crop (Fill / Track) when there is no cam on screen."""
import hashlib
import inspect
import json
import math
import pickle
import queue
import re
import subprocess
import tempfile
import threading
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import captions, config, director, encoding, motion, music, overlays, pack, regions, sources, styles, tracks
from . import ending as wholesome
from .plat import NO_WINDOW
from .util import CANCEL, LOW, Stopped, forget, get_log_hook, log, popen, run, set_log_hook, video_size, ffprobe_duration

ENCODER = None
FRAME_WORKERS = 4    # main frames drawn at once (picture, grade, grain): same code per frame, same pixels
ENDING_WORKERS = 4   # ending frames drawn at once (each stands alone; ~150 MB of float work per frame in flight)


def _encoder():
    return encoding.select_encoder("h264")


def _encode_args(fps):
    quality = 20 if ENCODER == "h264_qsv" else 19
    return encoding.video_args(ENCODER or "libx264", fps, quality=quality,
                               nvenc_preset="p5", software_preset="veryfast")


class _PreviewWriter:
    """The editor's small picture-before-captions track, written by ffmpeg (OpenCV's own H.264 writer needs the
    OpenH264 DLL, which Windows doesn't have - the preview silently went missing there). Same API as cv2.VideoWriter."""

    def __init__(self, path, fps, size):
        self.proc = None
        try:
            self.proc = popen([config.need("ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                               "-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset",
                               "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
                              stdin=subprocess.PIPE)
        except Exception:
            self.proc = None

    def isOpened(self):
        return self.proc is not None and self.proc.poll() is None

    def write(self, frame):
        try:
            self.proc.stdin.write(np.ascontiguousarray(frame).tobytes())
        except Exception:
            self.proc = None

    def release(self):
        if self.proc is None:
            return
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=60)
        except Exception:
            pass
        forget(self.proc)


def src_fps(src):
    r = run([config.need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", src], check=False)
    try:
        a, b = r.stdout.strip().split("/")
        return float(a) / float(b or 1)
    except (ValueError, ZeroDivisionError):
        return 30.0


# ---------------------------------------------------------------- analysis
def _static_borders(grays, fx, fy, fs):
    """Edges that stay put while everything else moves = the cam overlay's frame. Returns (L, T, R, B) in the small
    frames' pixels, None for a side with no clear border."""
    if len(grays) < 6:
        return None, None, None, None
    acc = None
    for g in grays:
        e = cv2.Canny(g, 60, 160) > 0
        acc = e.astype(np.float32) if acc is None else acc + e
    static = (acc / len(grays)) >= 0.75
    h, w = static.shape
    def best(scores, lo, hi):
        lo, hi = int(max(0, lo)), int(min(len(scores) - 1, hi))
        if hi <= lo:
            return None
        i = lo + int(np.argmax(scores[lo:hi + 1]))
        return i if scores[i] >= 0.5 else None
    ya, yb = int(max(0, fy - 2.2 * fs)), int(min(h, fy + 2.2 * fs))
    cols = static[ya:yb].mean(axis=0) if yb > ya else np.zeros(w)
    L = best(cols, fx - 4 * fs, fx - 0.9 * fs)
    R = best(cols, fx + 0.9 * fs, fx + 4 * fs)
    xa, xb = int(max(0, L if L is not None else fx - 2.2 * fs)), int(min(w, R if R is not None else fx + 2.2 * fs))
    rows = static[:, xa:xb].mean(axis=1) if xb > xa else np.zeros(h)
    T = best(rows, fy - 4 * fs, fy - 0.9 * fs)
    B = best(rows, fy + 0.9 * fs, fy + 4 * fs)
    return L, T, R, B


def choose_layout(info, reg, st, choice=None, name="the clip"):
    """(info, layout): "stack" = the cam panel over the game, "full" = one picture.
    reg = where Claude saw the facecam and the game (None = Claude couldn't look: the face analysis decides).
    choice = what you picked in the editor (auto/stack/full); "layout" in a saved clip is only the result.
    A style with fixed_layout (wholesome) never changes it inside a clip and trusts what Claude SAW: a facecam over
    gameplay = stack for the whole clip; gameplay with no facecam = the clip on its own (never a cam panel guessed from
    a face in the game); camera only = one full picture."""
    no_game = bool(reg) and regions.no_game(reg)
    if no_game:
        log(f"  {name}: no gameplay on screen (camera only), so one full picture instead of two panels")
        info = dict(info, layout="full", why="camera only: no gameplay")
    if reg and reg.get("cam") and not no_game and choice != "full":
        info = dict(info, layout="stack", cam_union=info.get("cam_union") or (0, 0, 1, 1), face=info.get("face") or (1, 1))
    elif st.get("fixed_layout") and reg is not None and not reg.get("cam"):
        log(f"  {name}: Claude found no facecam, so the clip plays on its own (one full picture)")
        info = dict(info, layout="full", why="no facecam: the clip on its own")
    layout = choice if choice in ("stack", "full") else info["layout"]
    if layout == "stack" and "cam_union" not in info:
        layout = "full"
    return info, layout


def analyse(src, a, b):
    """Sample frames, find faces. Decide Gameplay (cam panel + game) vs Fill/Track, find who is in the cam,
    the cam overlay's borders, when the cam is on screen, and where faces are for a face-following crop."""
    cap = cv2.VideoCapture(str(src))
    fw, fh = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    samples, grays, t = [], [], a
    step = max(0.35, (b - a) / 48)
    sc = 640 / max(1, fw)
    dsc = min(1.0, 1280 / max(1, fw))   # detect on a bigger frame: small facecams (Kai's ~60 px face) were missed at 640
    while t < b:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(fr, (640, int(fh * sc))), cv2.COLOR_BGR2GRAY)
        if len(grays) < 28:
            grays.append(g)
        gd = cv2.cvtColor(cv2.resize(fr, (int(fw * dsc), int(fh * dsc))), cv2.COLOR_BGR2GRAY)
        faces = det.detectMultiScale(gd, 1.1, 5, minSize=(22, 22))
        samples.append((t, [(x / dsc, y / dsc, w / dsc, h / dsc) for x, y, w, h in faces]))
        t += step
    cap.release()
    # the facecam = the face that STAYS IN ONE PLACE (most samples), not the biggest face in each frame
    # (game characters are often bigger, but they move around)
    cells = {}
    for i, (_, fs) in enumerate(samples):
        for f in fs:
            k = (round((f[0] + f[2] / 2) / (fw * 0.04)), round((f[1] + f[3] / 2) / (fh * 0.05)))
            cells.setdefault(k, {})[i] = f
    merged = {}
    for k, hits in cells.items():   # join neighbouring cells (a face drifting a little)
        for k2 in [(k[0] + dx, k[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]:
            for i, f in cells.get(k2, {}).items():
                merged.setdefault(k, {}).setdefault(i, f)
    best = max(merged.values(), key=len) if merged else {}
    if len(best) >= max(3, 0.3 * len(samples)):
        big = [(samples[i][0], f) for i, f in sorted(best.items())]
    else:
        big = [(s[0], max(s[1], key=lambda f: f[2] * f[3])) for s in samples if s[1]]
    info = {"fw": fw, "fh": fh, "face_ratio": len(big) / max(1, len(samples))}
    # where faces are (for a crop that follows people instead of the screen centre)
    info["track"] = [(tt, f[0] + f[2] / 2, f[1] + f[3] / 2) for tt, f in big if f[2] > fw * 0.035] or [(a, fw / 2, fh / 2)]
    if len(big) < max(3, 0.3 * len(samples)):
        info.update(layout="full", why="no steady face: game crop", track=[(a, fw / 2, fh / 2)])
        return info
    cxs = np.array([f[0] + f[2] / 2 for _, f in big])
    cys = np.array([f[1] + f[3] / 2 for _, f in big])
    fx, fy = float(np.median(cxs)), float(np.median(cys))
    fwid = float(np.median([f[2] for _, f in big]))
    fhei = float(np.median([f[3] for _, f in big]))
    if fwid / fw > 0.16:
        info.update(layout="full", why="big face on screen: follow it")
        return info
    near = np.mean((np.abs(cxs - fx) < fw * 0.05) & (np.abs(cys - fy) < fh * 0.07))
    if near * info["face_ratio"] < 0.45:
        info.update(layout="full", why="faces move around (game characters): crop follows them")
        return info
    # who else is in the cam: faces that sit near the main face in many samples (a friend on the couch)
    ux0, uy0, ux1, uy1 = fx - fwid / 2, fy - fhei / 2, fx + fwid / 2, fy + fhei / 2
    grid = {}
    for _, fs in samples:
        for (x, y, w, h) in fs:
            cx, cy = x + w / 2, y + h / 2
            if abs(cx - fx) < 3.2 * fwid and abs(cy - fy) < 2.2 * fhei and 0.5 < w / fwid < 2 and abs(cx - fx) > 0.6 * fwid:
                k = (round(cx / (fwid * 0.6)), round(cy / (fhei * 0.6)))
                grid.setdefault(k, []).append((x, y, w, h))
    for k, fs in grid.items():
        if len(fs) >= 0.25 * len(samples):
            ux0 = min(ux0, float(np.median([f[0] for f in fs])))
            uy0 = min(uy0, float(np.median([f[1] for f in fs])))
            ux1 = max(ux1, float(np.median([f[0] + f[2] for f in fs])))
            uy1 = max(uy1, float(np.median([f[1] + f[3] for f in fs])))
    L, T, R, B = _static_borders(grays, fx * sc, fy * sc, fwid * sc)
    rect = [L / sc if L is not None else None, T / sc if T is not None else None, R / sc if R is not None else None, B / sc if B is not None else None]
    on = [any(abs(f[0] + f[2] / 2 - fx) < fw * 0.06 and abs(f[1] + f[3] / 2 - fy) < fh * 0.08 for f in fs) for _, fs in samples]
    smooth = [sum(on[max(0, i - 2):i + 3]) * 2 > len(on[max(0, i - 2):i + 3]) for i in range(len(on))]   # majority of 5: no flicker
    people = 1 + sum(1 for fs in grid.values() if len(fs) >= 0.25 * len(samples))
    info.update(layout="stack", why=f"facecam found ({people} {'person' if people == 1 else 'people'}): cam panel + game",
                cam_union=(ux0, uy0, ux1, uy1), face=(fwid, fhei), cam_rect=rect, cam_on=[(s[0], v) for s, v in zip(samples, smooth)])
    return info


def cam_crop(info, aspect, scale=1.0):
    """Crop of the source for the cam panel: everyone in the cam, head and shoulders, the panel's aspect,
    kept inside the cam overlay's borders when they were found."""
    fw, fh = info["fw"], info["fh"]
    ux0, uy0, ux1, uy1 = info["cam_union"]
    fwid, fhei = info["face"]
    L, T, R, B = info.get("cam_rect") or (None, None, None, None)
    # a border closer than ~1 face to the face is a false line (headset, mic arm): ignore that axis
    if L is not None and R is not None and R - L < 1.8 * fwid:
        L = R = None
    if T is not None and B is not None and B - T < 1.8 * fhei:
        T = B = None
    L, T = L if L is not None else 0, T if T is not None else 0
    R, B = R if R is not None else fw, B if B is not None else fh
    ch = max(fhei * 2.3, (uy1 - uy0) * 1.8) * scale    # tight: face + shoulders fill the panel
    cw = ch * aspect
    if cw < (ux1 - ux0) * 1.25 * scale:
        cw = (ux1 - ux0) * 1.25 * scale
        ch = cw / aspect
    for lim_w, lim_h in ((R - L, B - T), (fw, fh)):
        if cw > lim_w:
            cw, ch = lim_w, lim_w / aspect
        if ch > lim_h:
            ch, cw = lim_h, lim_h * aspect
    cx, cy = (ux0 + ux1) / 2, (uy0 + uy1) / 2 + 0.12 * ch
    x0 = min(max(L, cx - cw / 2), R - cw)
    y0 = min(max(T, cy - ch / 2), B - ch)
    x0, y0 = max(0, min(x0, fw - cw)), max(0, min(y0, fh - ch))
    return int(x0), int(y0), max(2, int(cw)), max(2, int(ch))


def game_crop(info, aspect):
    """Crop of the source for the game panel, kept clear of the cam overlay so faces don't show twice.
    Tries full-height crops at the left / centre / right, and bands above or below the cam; picks the biggest
    one that overlaps the cam least."""
    fw, fh = info["fw"], info["fh"]
    gw = min(fw, int(fh * aspect))
    full = [(int(x), 0, gw, fh) for x in ((fw - gw) / 2, 0, fw - gw)]
    if "cam_union" not in info:
        return full[0]
    ux0, uy0, ux1, uy1 = info["cam_union"]
    fwid, fhei = info.get("face", (ux1 - ux0, uy1 - uy0))
    cam = (ux0 - fwid * 0.9, uy0 - fhei * 0.9, ux1 + fwid * 0.9, uy1 + fhei * 1.6)   # the person, with shoulders
    cands = list(full)
    for top, bot in ((0, cam[1]), (cam[3], fh)):   # a band above or below the cam
        hh = bot - top
        if hh >= fh * 0.40:
            ww = min(fw, int(hh * aspect))
            cands.append((int((fw - ww) / 2), int(top), ww, int(hh)))
    def overlap(c):
        x, y, w, h = c
        ix = max(0, min(x + w, cam[2]) - max(x, cam[0]))
        iy = max(0, min(y + h, cam[3]) - max(y, cam[1]))
        return ix * iy
    best = min(cands, key=lambda c: (overlap(c) > 0, overlap(c), -c[2] * c[3], abs(c[0] + c[2] / 2 - fw / 2)))
    return best


def _cam_visible(cam_on, t):
    if not cam_on:
        return True
    return min(cam_on, key=lambda x: abs(x[0] - t))[1]


def _merge(cuts, start, end):
    cs = sorted([max(start, float(a)), min(end, float(b))] for a, b in (cuts or []) if float(b) > float(a))
    out = []
    for c in cs:
        if c[1] <= c[0]:
            continue
        if out and c[0] <= out[-1][1] + 0.02:
            out[-1][1] = max(out[-1][1], c[1])
        else:
            out.append(c)
    return out


def _track_x(track, t, default):
    if not track:
        return default
    if t <= track[0][0]:
        return track[0][1]
    for (t0, x0, _), (t1, x1, _) in zip(track, track[1:]):
        if t0 <= t <= t1:
            return x0 + (x1 - x0) * (t - t0) / max(1e-6, t1 - t0)
    return track[-1][1]


def panel_crops(reg, info, width, height, fraction):
    """Source-pixel crops for the standard split and the larger camera shot."""
    fw, fh = info["fw"], info["fh"]
    panel = int(round(height * fraction / 2)) * 2
    large = int(height * 0.66) // 2 * 2
    def crops(h, scale):
        if reg and reg.get("cam") and not regions.no_game(reg):
            return (regions.cam_rect(reg, width / h, fw, fh),
                    regions.game_crop(reg, width / (height - h), fw, fh))
        return cam_crop(info, width / h, scale), game_crop(info, width / (height - h))
    cam, game = crops(panel, 1.0)
    big_cam, big_game = crops(large, 1.1)
    return dict(cam=cam, game=game, big_cam=big_cam, big_game=big_game)


def focus_rect(fx, fy, zoom, aspect, fw, fh):
    """Crop (x, y, w, h) with this aspect, centred on (fx, fy) (fractions of the frame), zoom 1 = full frame height."""
    h = fh / max(1.0, zoom)
    w = h * aspect
    if w > fw:
        w, h = fw, fw / aspect
    x = min(max(0.0, fx * fw - w / 2), fw - w)
    y = min(max(0.0, fy * fh - h / 2), fh - h)
    return int(x), int(y), max(2, int(w)), max(2, int(h))


def _zoom_rect(r, z):
    """r zoomed in by z around its centre. Kept in fractions of a pixel, so slow zooms glide instead of stepping."""
    x, y, w, h = r
    if z <= 1.0005:
        return r
    zw, zh = w / z, h / z
    return x + (w - zw) / 2, y + (h - zh) / 2, zw, zh


def _crop(fr, r, size, up=False):
    """Cut r out of the frame and size it for its panel. up=True (the facecam only): upscale it properly.
    A rect with fractions of a pixel (mid-zoom) is resampled exactly, so the zoom is smooth."""
    x, y, w, h = r
    if all(float(v).is_integer() for v in r):
        x, y, w, h = int(x), int(y), int(w), int(h)
        if up:
            return regions.upscale(fr[y:y + h, x:x + w], size)
        return cv2.resize(fr[y:y + h, x:x + w], size, interpolation=cv2.INTER_AREA if w > size[0] else cv2.INTER_LINEAR)
    sx, sy = size[0] / w, size[1] / h
    if sx < 0.9:   # shrinking a lot: pre-shrink so it doesn't shimmer, then place exactly
        k = max(1, int(1 / sx))
        x0, y0 = int(x), int(y)
        part = fr[y0:int(y + h) + 2, x0:int(x + w) + 2]
        part = cv2.resize(part, (max(2, part.shape[1] // k), max(2, part.shape[0] // k)), interpolation=cv2.INTER_AREA)
        M = np.float32([[sx * k, 0, -(x - x0) / k * sx * k], [0, sy * k, -(y - y0) / k * sy * k]])
        return cv2.warpAffine(part, M, size, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    M = np.float32([[sx, 0, -x * sx], [0, sy, -y * sy]])
    out = cv2.warpAffine(fr, M, size, flags=cv2.INTER_LANCZOS4 if up else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if up and sx > 1.05:   # same light sharpening as regions.upscale
        amt = min(0.9, 0.35 + 0.15 * sx)
        out = cv2.addWeighted(out, 1 + amt, cv2.GaussianBlur(out, (0, 0), 1.0 + 0.25 * sx), -amt, 0)
    return out


_FACES = None
_FACES_LOCK = threading.Lock()   # frames are drawn on several threads; one detector, one caller at a time


PUNCHLINE_TRANSITION = 0.33
PUNCHLINE_HEART = "\u2764\ufe0f\u200d\U0001fa79"


def split_punchline(plan, start):
    return wholesome.split_ending(plan, start)


def punchline_spec(short, plan=None):
    spec = styles.get(short.get("style"))
    if not spec.get("ending"):
        return None
    saved = short.get("punchline") or {}
    content = wholesome.ending_content(short, (short.get("plan") if plan is None else plan) or {})
    track = None
    chorus = None
    if spec.get("music") and short.get("music", True) is not False:
        settings = config.load_settings()
        if settings.get("music", True):
            prior_track = saved.get("track") or (short.get("music_used") or {}).get("track")
            # the song you picked for this clip (editor) wins, then the one it was made with, then Settings' song
            # with nothing picked, styles that mix their songs (MIX_MUSIC: Deagzzz) spread them over the project
            mix = (short.get("source"), short.get("name")) if getattr(styles.kit(short.get("style")), "MIX_MUSIC", False) else None
            track = music.pick(short.get("music_track") or prior_track or settings.get("music_track"), short.get("style"), mix)
            if track:
                try:
                    cue = short.get("music_cue") or {}   # the drop you typed for this song (Music panel)
                    chorus = float(cue["at"]) if cue.get("track") == track.name and cue.get("at") is not None else music.find_chorus(track)
                except Exception as ex:
                    log(f"  music skipped for {short['name']}: {ex}")
                    track = None
    fps = short.get("fps") or 30
    return {**content,
            "transition": PUNCHLINE_TRANSITION,
            "duration": round((PUNCHLINE_TRANSITION + spec["still_end"]) * fps) / fps,
            "track": track.name if track else None, "chorus": chorus}


def sfx_muted(short, to_out, in_cut, main_dur):
    """The sound effects you removed in the editor (clip field sfx_off: [{"src": source s} | {"end": s into the
    ending}, "len": s]) as output-time ranges - kept by source time, so they follow the moment when cuts change."""
    out = []
    for m in short.get("sfx_off") or []:
        if m.get("end") is not None:
            t0 = main_dur + float(m["end"])
        elif m.get("src") is not None and not in_cut(float(m["src"])):
            t0 = to_out(float(m["src"]))
        else:
            continue
        out.append((t0, t0 + float(m.get("len") or 0.3)))
    return out


def music_drop_at(short, main_dur, out_dur):
    """Output time where the song's drop lands: the ending start, moved by the drop keyframe you dragged on the Music
    track (clip field music_drop = seconds from the ending start, so it follows the ending when cuts change)."""
    return min(out_dur - 0.5, max(1.0, main_dur + float(short.get("music_drop") or 0)))


def _source_time(out_t, start, end, cuts):
    """Output time of a render -> source time, walking that render's cuts."""
    t = start
    left = out_t
    for c0, c1 in _merge(cuts, start, end):
        if c0 - t >= left:
            break
        left -= c0 - t
        t = c1
    return min(end, t + left)


def payoff_at(short, plan=None):
    """Source time where the ending (freeze + drop) lands: Claude's payoff, NOT the end of the range. Older renders
    froze on that payoff and cut everything after it; the fixed ending sits at the range end, so the range has to end
    there. An older render's song drop is the exact frame it froze on; a fresh plan's music.at is moved off a word to
    the next short pause (never mid-sentence). None when there is nothing to move."""
    start, end = float(short["start"]), float(short["end"])
    used = short.get("music_used") or {}
    if used.get("at") is not None and not short.get("punchline"):
        t = _source_time(float(used["at"]), start, end, short.get("cuts") or [])
    else:
        hit = ((short.get("plan") if plan is None else plan) or {}).get("music", {}) or {}
        if hit.get("at") is None:
            return None
        t = start + float(hit["at"])
        for w in sorted((w for w in short.get("words_src") or [] if not w.get("other")), key=lambda w: w["s"]):
            if w["e"] <= t:
                continue
            if w["s"] - t >= 0.3:
                break
            t = max(t, w["e"])
        nxt = next((w["s"] for w in short.get("words_src") or [] if not w.get("other") and w["s"] >= t), end)
        t += min(0.15, max(0.0, nxt - t) / 2)
    return round(t, 2) if start + 3 <= t < end - 0.05 else None


def _wholesome_ending(punchline, hit, out_dur, W, H):
    """Build the whole ending in output time, independent of cuts and source-timed effects."""
    title = punchline.get("title")
    emo = punchline.get("heart") or {}
    keep = []
    rest = out_dur - hit
    blur_end = hit + PUNCHLINE_TRANSITION
    # measured on "W Speed for not telling" (21.43-22.25 s): full white for 2 frames, the white drains away over
    # ~0.3 s while the picture jolts up/down with vertical blur; then the picture is STILL (no shake after)
    # the white stays still (user asked): "static" = drawn between the bouncing picture and the bouncing heart/title
    keep += [{"type": "flash", "t0": hit, "dur": 0.36, "color": "FFFFFF", "strength": 1.0, "shape": "decay", "area": "full", "static": True},
             {"type": "grade", "t0": hit, "t1": out_dur, "look": "memory"},
             {"type": "fade", "t0": max(hit, out_dur - 0.5), "t1": out_dur}]
    emoji = emo.get("emoji") or PUNCHLINE_HEART
    size = float(emo.get("size") or 0.11)   # the style's ending look can make it bigger (deagzzz: 0.2)
    small = motion._emoji_img(emoji, int(size * W))
    big = motion._emoji_img(emoji, int(0.85 * W))
    pos = list(emo.get("pos") or [0.5, 0.62])
    if small is not None:
        heart = {"type": "emoji", "emoji": emoji, "t0": hit, "dur": rest, "pos": pos, "rot": 0, "in": "none", "out": "none",
                 "loop": "none", "size": size, "img": motion._bgra(small), "place_at": hit}   # face check once it's clear
        if big is not None:
            # the huge see-through heart: in the blur, holds, then shrinks INTO the small heart as that fades in
            keep.append({"type": "emoji", "emoji": emoji, "t0": hit, "dur": 0.84, "pos": list(pos), "rot": 0, "in": "none",
                         "out": "none", "loop": "none", "size": 0.85, "img": motion._bgra(big), "ghost_of": heart, "placed": True,
                         # same size, just fades - gently: a smooth S-curve over ~0.5 s (W Speed 21.78-22.2)
                         "keys": [{"t": 0.0, "scale": 1.0, "opacity": 0.6}, {"t": 0.33, "scale": 1.0, "opacity": 0.55}]
                                 + [{"t": round(0.33 + 0.5 * i / 10, 3), "scale": 1.0,
                                     "opacity": round(0.55 * (1 - (lambda q: q * q * (3 - 2 * q))(i / 10)), 3)} for i in range(1, 11)]})
        keep.append(heart)
    if title is not None:
        title = dict(title, at=0, dur=rest, keys=None, **{"in": "none", "out": "none", "loop": "none"})
        for overlay in motion.build([title], lambda _: hit, lambda _: False, W, H):
            overlay.pop("img0", None)
            overlay["place_at"] = hit
            overlay["ending"] = True   # the ending's title: never counted as a red hit (no boom on the drop)
            keep.append(overlay)
    if punchline.get("particles"):
        keep.append(dict(punchline["particles"], t0=hit, t1=out_dur))
    return keep, (hit, blur_end)


def _whip_parts(img, p):
    """The jolt's move on one layer (float, not clipped): bounce up and down, dying out, smeared vertically by how
    fast it moves. Returns (moved layer, brightness gain). Linear, so layers can be moved apart and stacked after."""
    H, W = img.shape[:2]
    amp = 0.06 * H * (1 - p) ** 1.5
    dy = amp * math.sin(2 * math.pi * 2.5 * p)
    vel = abs(math.cos(2 * math.pi * 2.5 * p)) * (1 - p) ** 1.5
    img = cv2.warpAffine(img, np.float32([[1, 0, 0], [0, 1, dy]]), (W, H), borderMode=cv2.BORDER_REFLECT)
    k = max(vel, 1.0 - p / 0.7 if p < 0.7 else 0.0)
    if k <= 0.02:
        return img, 1.0
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    n = max(3, int(k * 0.16 * H / 4)) | 1
    ker = np.zeros((n, n), np.float32)
    ker[:, n // 2] = 1.0 / n
    small = cv2.filter2D(small, -1, ker)
    return cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR), 1 + 0.15 * k


def _vertical_whip(canvas, p):
    """The jolt into the ending over a whole frame."""
    out, gain = _whip_parts(canvas.astype(np.float32), p)
    return np.clip(out * gain, 0, 255).astype(np.uint8)
_GRID = {}


def _caption_under_face(canvas, W, H, default):
    """Where the caption line goes in a one-picture clip: like the IRL reference, mid-frame - but under the face."""
    global _FACES
    k = 0.5
    g = cv2.cvtColor(cv2.resize(canvas, (int(W * k), int(H * k))), cv2.COLOR_BGR2GRAY)
    with _FACES_LOCK:
        if _FACES is None:
            _FACES = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        faces = _FACES.detectMultiScale(g, 1.1, 5, minSize=(40, 40))
    if not len(faces):
        return default
    low = max((fy + fh_ * 1.2) / k for fx, fy, fw_, fh_ in faces) / H
    return min(0.8, max(0.5, low + 0.06))


def _off_face(canvas, e, W, H):
    """Move a text / emoji element down out of any face it would cover."""
    global _FACES
    k = 0.5
    g = cv2.cvtColor(cv2.resize(canvas, (int(W * k), int(H * k))), cv2.COLOR_BGR2GRAY)
    with _FACES_LOCK:
        if _FACES is None:
            _FACES = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        faces = _FACES.detectMultiScale(g, 1.1, 5, minSize=(40, 40))
    if not len(faces) or e.get("img") is None:
        return
    eh, ew = e["img"].shape[0], e["img"].shape[1]
    x, y = e["pos"][0] * W, e["pos"][1] * H
    for fx, fy, fw_, fh_ in faces:
        fx, fy, fw_, fh_ = fx / k, fy / k, fw_ / k, fh_ / k
        fy1 = fy + fh_ * 1.15                                   # chin included
        if abs(x - (fx + fw_ / 2)) < (ew + fw_) / 2 and abs(y - (fy + fy1) / 2) < (eh + (fy1 - fy)) / 2:
            ny = min(0.93 * H, fy1 + eh / 2 + 12)
            log(f"  moved {e.get('text') or e.get('emoji')} off the face ({y / H:.2f} -> {ny / H:.2f})")
            e["pos"] = [e["pos"][0], ny / H]
            y = ny


def sensible_flashes(mels, jumps, ending_at=None, gap=4.0, max_hits=2, max_total=3):
    """Flashes that make sense (before, every clip had
    4, the white "scene cut" ones on no cut at all). A white flash only where the picture really jumps (`jumps`:
    output times of cuts of 1 s+ and big picture changes) and moved onto that jump; colour hits (on a big line) at most
    `max_hits`; any two flashes `gap` s apart (colour hits win); at most `max_total`; none in the first 0.5 s or the
    2 s before the ending (it brings its own white flash). Claude's plans only - flashes you place stay."""
    def white(e):
        c = str(e.get("color") or "FFFFFF").lstrip("#")
        try:
            return min(int(c[i:i + 2], 16) for i in (0, 2, 4)) >= 0xD0
        except ValueError:
            return True
    others = [e for e in mels if e["type"] != "flash" or e.get("ending") or e.get("static")]
    flashes = sorted((dict(e) for e in mels if e["type"] == "flash" and not e.get("ending") and not e.get("static")),
                     key=lambda e: e["t0"])
    def ok(t):
        return t >= 0.5 and (ending_at is None or t <= ending_at - 2.0)
    hits = [e for e in flashes if not white(e) and ok(e["t0"])]
    whites = []
    for e in flashes:
        if white(e):
            near = min(jumps, key=lambda j: abs(j - e["t0"]), default=None)
            if near is not None and abs(near - e["t0"]) <= 0.5 and ok(near):
                e["t0"] = round(near, 3)
                whites.append(e)
    kept = []
    for e in hits[:max_hits * 3]:
        if sum(1 for k in kept if not white(k)) < max_hits and all(abs(e["t0"] - k["t0"]) >= gap for k in kept):
            kept.append(e)
    for e in whites:
        if len(kept) < max_total and all(abs(e["t0"] - k["t0"]) >= gap for k in kept):
            kept.append(e)
    return others + sorted(kept, key=lambda e: e["t0"])


def scene_jumps(events, alone=0.6):
    """The picture changes that are a CUT: one sudden change on its own. A run of them (sampled 0.2 s apart) is just
    fast motion - driving, a fight - not a new scene (clip 01: 60 'changes' while he drove, none a cut)."""
    ev = sorted(events)
    return [e for i, e in enumerate(ev) if (i == 0 or e - ev[i - 1] > alone) and (i + 1 == len(ev) or ev[i + 1] - e > alone)]


def red_hits(tints, mels):
    """Output times of the red hits that get the vine boom: red tints, red flashes, red shouts. The ending's own red
    title is NOT one."""
    def is_red(c):
        c = captions.hexrgb(c) if isinstance(c, str) else c
        return c[0] > 190 and c[1] < 110 and c[2] < 110
    reds = [p for p, d, col in tints if is_red(col)]
    reds += [e["t0"] for e in mels if not e.get("ending") and ((e["type"] == "flash" and is_red(e["color"])) or
             (e["type"] == "text" and is_red(e["color"]) and e.get("in") != "type"))]
    return reds


def _sound_bed(path, src, a, dur, out_dur, song, mels, tints=(), typed=(), music_db=0.0, style=None, muted=()):
    """The clip's extra sound as one wav (output time): the song under the WHOLE clip - quiet under the talking, its
    chorus hitting full at the payoff (the song is placed so its drop lands exactly there) - plus a sound effect on
    every transition. Levels follow how loud the stream's talking is. None when there's nothing to add."""
    from . import sfx
    SR = sfx.SR
    events = []   # (output time, effect, gain)
    reds = red_hits(tints, mels)
    for e in mels:
        typ, t0 = e["type"], e.get("t0", 0)
        if typ == "sound":
            events.append((t0, e["name"], 0.55 if e["name"] != "typing" else 0.3))
            continue
        if typ == "flash":
            shape = e.get("shape", "hit")
            events.append((t0 - 0.15, "whoosh_soft", 0.5) if shape == "dip" else
                          (t0, "shimmer", 0.45) if shape == "decay" else (t0 - 0.2, "whoosh", 0.45))
        elif typ == "glitch":
            events.append((t0, "glitch", 0.45))
        elif typ == "whip":
            if song and 0 <= song[2] - t0 < 0.8:
                events.append((song[2] - 0.7, "riser", 0.55))     # the whip into the ending rises into the drop
            else:
                events.append((t0 + e["dur"] / 2 - 0.27, "whoosh", 0.55))
        elif typ == "shake":
            events.append((t0, "impact", 0.3))
    for t0 in sorted(reds):   # the vine boom on red hits only - at most 2, well apart
        if sum(1 for e in events if e[1] == "boom") < 2 and all(abs(t0 - e[0]) > 3.0 for e in events if e[1] == "boom"):
            events.append((t0, "boom", 0.55))
    typing = [(t0, min(0.8, t1 - t0)) for t0, t1, _ in typed]
    typing += [(e["t0"], min(0.9, e["dur"] * 0.5)) for e in mels if e["type"] == "text" and e.get("in") == "type"]
    # no sound effect on the drop itself
    # not too much: a hit sound at most every 0.6 s (the stronger one wins), typing is quiet and separate
    rank = {"boom": 0, "impact": 1, "boing": 2, "glitch": 3, "riser": 4, "whoosh": 5, "whoosh_soft": 6, "shimmer": 7}
    allowed = set(styles.kit(style).SOUNDS)   # only the sounds this style lists (sclip/styles/<style>)
    events = [e for e in events if e[1] in allowed and sfx.get(e[1]) is not None]   # only sounds you actually gave
    # the sounds you removed in the editor (right-click > Remove this sound): (output from, output to)
    off = lambda t: any(m0 - 0.3 <= t <= m1 + 0.05 for m0, m1 in muted)
    events = [e for e in events if not off(e[0])]
    typing = [ty for ty in typing if not off(ty[0])]
    kept = []
    for ev in sorted(events, key=lambda e: (rank.get(e[1], 9), e[0])):
        if all(abs(ev[0] - k[0]) >= 0.6 for k in kept):
            kept.append(ev)
    events = sorted(kept)
    if not song and not events and not typing:
        return None
    try:
        raw = subprocess.run(**NO_WINDOW, args=[config.need("ffmpeg"), "-v", "error", "-ss", f"{a:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
                              "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, timeout=120).stdout
        sp = np.frombuffer(raw, np.float32)
        fr = sp[:len(sp) // 800 * 800].reshape(-1, 800)
        rms = np.sqrt((fr ** 2).mean(1))
        speech_db = 20 * np.log10(np.percentile(rms, 75) + 1e-6) if len(rms) else -24.0
    except Exception:
        speech_db = -24.0
    n = int(out_dur * SR) + 1
    bed = np.zeros((n, 2), np.float32)
    music_only = None
    if song:
        track, chorus, ho = song
        x = sfx._read_wav(track)
        def lvl(t0, t1):
            seg = x[int(max(0, t0) * SR):int(max(0, t1) * SR)]
            return 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-6) if len(seg) else -12.0
        verse_db, chorus_db = lvl(chorus - 15, chorus - 1), lvl(chorus, chorus + 10)
        g_hit = 10 ** ((speech_db - 1 - chorus_db) / 20)     # the drop: as loud as his voice
        s0 = int(round((chorus - ho) * SR))                  # song sample playing at output 0
        idx = np.arange(n) + s0
        ok = (idx >= 0) & (idx < len(x))
        bed[ok] = x[idx[ok]]
        t = np.arange(n) / SR
        # the song RISES under the talking: from ~20 dB below his voice to ~8 dB below it right before the drop
        rise = np.clip(t / max(0.1, ho), 0, 1)
        g_bed_t = 10 ** ((speech_db - 20 + 12 * rise - verse_db) / 20)
        g = np.where(t < ho, g_bed_t, g_hit).astype(np.float32)
        ramp = (t >= ho - 0.03) & (t < ho)
        g[ramp] = g_bed_t[ramp] + (g_hit - g_bed_t[ramp]) * (t[ramp] - (ho - 0.03)) / 0.03
        g *= np.clip(t / 0.4, 0, 1) * np.clip((out_dur - t) / 1.3, 0, 1)
        bed *= g[:, None] * (10 ** (float(music_db or 0) / 20))   # your Music track volume
        music_only = bed.copy()   # the song alone (the editor plays it on its own Music track)
    ref = 10 ** (speech_db / 20) * 3.0                       # effects peak a little over the talking
    if typing:
        try:
            ty = sfx.get("typing") if "typing" in allowed else None
        except Exception:
            ty = None
        for k, (t0, d) in enumerate(typing):
            if ty is None:
                break
            off = int((1.0 + 2.3 * k) * SR) % max(1, len(ty) - int(d * SR) - 1)   # a different stretch each time
            seg = ty[off:off + int(d * SR)].copy()
            fl = min(len(seg), int(0.04 * SR))
            if fl:
                seg[-fl:] *= np.linspace(1, 0, fl)[:, None]
            i0 = max(0, int(t0 * SR))
            m = min(len(seg), n - i0)
            if m > 0:
                bed[i0:i0 + m] += seg[:m] * 0.3 * ref
    for t0, nm, gain in events:
        try:
            fx = sfx.get(nm)
        except Exception:
            continue
        if fx is None:   # only your own sound files are used
            continue
        i0 = int(t0 * SR)
        if i0 < 0:
            fx, i0 = fx[-i0:], 0
        m = min(len(fx), n - i0)
        if m > 0:
            bed[i0:i0 + m] += fx[:m] * gain * ref
    sfx.write_wav(path, bed)
    # stems for the editor, each on its own track: the song alone, and the sound effects alone (user asked)
    if music_only is not None:
        sfx.write_wav(path.with_name("music.wav"), music_only)
    if events or typing:
        sfx.write_wav(path.with_name("fx.wav"), bed - music_only if music_only is not None else bed)
    log(f"  sound: {'song + ' if song else ''}{len(events)} effects ({', '.join(f'{e[1]}@{e[0]:.1f}' for e in events)})"
        + (f" + typing x{len(typing)}" if typing else ""))
    return path


def _visual_events(src, a, dur, start, rate=5):
    """Source times where the picture changes a lot (a crash, an explosion, a cut-scene): game action that happens
    while nobody talks. Silence-trimming must never cut these. Sampled at `rate` fps, 160x90 grey."""
    cap = cv2.VideoCapture(str(src))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    step = max(1, int(round(fps / rate)))
    cap.set(cv2.CAP_PROP_POS_MSEC, a * 1000)
    i0 = int(round(cap.get(cv2.CAP_PROP_POS_FRAMES)))
    prev, diffs, i = None, [], 0
    while i <= dur * fps:
        if not cap.grab():
            break
        if i % step == 0:
            ok, f = cap.retrieve()
            if ok:
                g = cv2.cvtColor(cv2.resize(f, (160, 90), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.int16)
                if prev is not None:
                    diffs.append((start + i / fps, float(np.abs(g - prev).mean())))
                prev = g
        i += 1
    cap.release()
    if len(diffs) < 10:
        return []
    med = float(np.median([d for _, d in diffs]))
    return [round(t, 2) for t, d in diffs if d > max(2.5 * med, 20.0)]


def _peaks(source, start, end, extra=None, n=2):
    """Big moments inside the clip (source time): much louder than the clip's normal, plus the pick's own peak."""
    loud = config.read_json(config.SRC / source / "loudness.json", {}) or {}
    vals = {int(k): v for k, v in loud.items() if start <= int(k) <= end and v > -70}
    out = []
    if vals:
        med = float(np.median(list(vals.values())))
        for t in sorted(vals, key=lambda k: -vals[k]):
            if vals[t] < med + 7 or len(out) >= n:
                break
            if all(abs(t - p) >= 4 for p in out):
                out.append(float(t))
    if extra and start <= extra <= end and all(abs(extra - p) >= 3 for p in out):
        out = ([float(extra)] + out)[:n]
    return sorted(out), vals


def voices_track(src, a, dur, work):
    """The clip's audio with the game's music taken out (only voices), made once per clip window (Demucs, own process).
    None when it can't be made (the clip keeps its normal audio)."""
    import sys
    from . import separate
    if not separate.available():
        log("  remove game music: Demucs isn't installed, keeping the normal audio")
        return None
    out = Path(work) / f"{Path(str(src)).stem}_{a:.2f}_{dur:.2f}_voices.wav"
    if out.exists():
        return out
    raw = Path(work) / f"{out.stem}_in.wav"
    try:
        run([config.need("ffmpeg"), "-y", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{dur:.3f}", "-i", src, "-vn",
             "-ac", "2", "-ar", "44100", raw], timeout=300)
        log(f"  removing the game music ({dur:.0f} s of audio)")
        p = popen([sys.executable, "-m", "sclip.separate", str(raw), str(out)], cwd=str(config.ROOT),
                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            _, err = p.communicate(timeout=900)
        finally:
            forget(p)
        if CANCEL.is_set():
            raise Stopped("stopped by you")
        if p.returncode != 0 or not out.exists():
            log("  remove game music failed, keeping the normal audio:", (err or b"").decode("utf-8", "replace").strip()[-160:])
            out.unlink(missing_ok=True)
            return None
        return out
    finally:
        raw.unlink(missing_ok=True)


def apply_word_fixes(words, fixes):
    """Your caption fixes from the editor: a new spelling ("w"; several words share the old word's time; "" removes
    it from the captions) and show/hide. Matched by video time + the old word, so they survive re-renders."""
    if not fixes:
        return words
    words = [dict(w) for w in words]
    for f in fixes:
        best = None
        for i, w in enumerate(words):
            dt = abs(w["s"] - float(f["s"]))
            same = re.sub(r"\W", "", w["w"].lower()) == re.sub(r"\W", "", str(f.get("old", "")).lower())
            if dt <= (0.35 if same else 0.12) and (best is None or dt < best[0]):
                best = (dt, i)
        if best is None:
            continue
        w = words[best[1]]
        if isinstance(f.get("show"), bool):
            w["show"] = f["show"]
        if f.get("moved"):
            w["moved"] = True
        if isinstance(f.get("color"), str):   # your word accent from the Text panel ("" = no accent)
            w["color"] = f["color"]
        if isinstance(f.get("colors"), dict):   # one per typed word when you retyped it as several (split below)
            w["colors"] = {int(k): v for k, v in f["colors"].items() if str(k).isdigit() and isinstance(v, str)}
        if "w" in f:
            w["original"] = w["w"]
            w["w"] = f["w"]
            w["fixed"] = True
    return words


def split_caption_words(words):
    out = []
    for w in words:   # "two words" typed into one: split its time between them
        parts = w["w"].split() if w.get("fixed") else [w["w"]]
        if not parts:   # emptied: off the captions, but the audio stays (it isn't dead air to cut)
            out.append(dict(w, w="…", show=False))
            continue
        span = (w["e"] - w["s"]) / len(parts)
        cols = w.get("colors") or {}
        for k, t in enumerate(parts):
            # cont: more of the same typed text follows - a "!" inside what you typed doesn't end the caption
            d = dict(w, w=t, s=round(w["s"] + k * span, 3), e=round(w["s"] + (k + 1) * span, 3), cont=k < len(parts) - 1)
            d.pop("colors", None)
            if isinstance(cols.get(k), str):   # your accent for this typed word only
                d["color"] = cols[k]
            out.append(d)
    return out


_WHISPER = None
_WHISPER_LOCK = threading.Lock()


def clip_words(src, a, dur, start, work, lang=None):
    """Transcribe only this clip's audio (seconds) for exact caption timing. Cached per clip window.
    Runs the speech model in its own process (it can't share a process with OpenCV), kept loaded between clips
    (transcribe.ClipWorker). None if it fails."""
    global _WHISPER
    from . import transcribe
    key = f"{Path(str(src)).stem}_{a:.2f}_{dur:.2f}_v3"
    out = Path(work) / f"{key}.words.json"
    if out.exists():
        return config.read_json(out)
    wav = Path(work) / f"{key}.wav"
    try:
        run([config.need("ffmpeg"), "-y", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{dur:.3f}", "-i", src, "-vn", "-ac", "1", "-ar", "16000", wav], timeout=300)
        with _WHISPER_LOCK:
            if _WHISPER is None:
                _WHISPER = transcribe.ClipWorker()
        try:
            _WHISPER.run(wav, out, start, lang)
        except RuntimeError as ex:
            if CANCEL.is_set():
                raise Stopped("stopped by you")
            log("  exact caption timing failed, using YouTube's timing:", str(ex)[-120:])
            return None
        if CANCEL.is_set():
            raise Stopped("stopped by you")
        return config.read_json(out)
    finally:
        wav.unlink(missing_ok=True)


# ---------------------------------------------------------------- render
def apply_audio_offset(short, out, scratch, duration):
    short.pop("audio_original", None)
    offset = float(short.get("audio_offset") or 0)
    if offset:
        original = out.with_suffix(".original.m4a")
        shifted = scratch / "shifted.mp4"
        run([config.need("ffmpeg"), "-y", "-v", "error", "-i", out,
             "-vn", "-c:a", "copy", original])
        shift = (f"adelay={round(offset * 1000)}:all=1" if offset > 0
                 else f"atrim=start={-offset},asetpts=PTS-STARTPTS")
        run([config.need("ffmpeg"), "-nostdin", "-y", "-v", "error", "-i", out,
             "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-af",
             shift + f",apad=whole_dur={duration},atrim=duration={duration}",
             "-c:a", "aac", "-aac_coder", "fast", "-b:a", "128k", "-movflags", "+faststart", shifted], timeout=300)
        shifted.replace(out)
        short["audio_original"] = original.name


RUN = threading.local()   # per render thread: .abort (Event) cancels a background export, .progress(0..1) reports


def _stage(gen, depth=3):
    """Run one drawing stage (a generator of frames) on its own thread, `depth` frames ahead of the next stage.
    CapCut's parallel export (export_thread_parallel, can_parallel_export): while one frame gets its captions, the
    next is being graded and the one after that composed. The same frames come out in the same order, drawn by the
    same code, so the pixels are identical; an error in the stage is raised here. The thread keeps the caller's
    log and background priority."""
    q, stop = queue.Queue(maxsize=depth), threading.Event()
    job, hook = getattr(LOW, "job", None), get_log_hook()

    def put(item):
        while not stop.is_set():
            try:
                q.put(item, timeout=0.2)
                return True
            except queue.Full:
                pass
        return False

    def run():
        set_log_hook(hook)
        if job is not None:
            job.enter()
        try:
            for item in gen:
                if job is not None:
                    job.tick()   # boosted (Export took it over): the Mac lifts this thread here
                if not put((0, item)):
                    return
            put((1, None))
        except BaseException as ex:   # noqa: BLE001 - handed to the consumer
            put((2, ex))
        finally:
            gen.close()
    th = threading.Thread(target=run, daemon=True)
    th.start()
    try:
        while True:
            kind, item = q.get()
            if kind == 0:
                yield item
            elif kind == 1:
                return
            else:
                raise item
    finally:
        stop.set()
        th.join(timeout=30)


def _ticked(job, fn, *args):
    """fn on a worker of a background job: lifted first if Export took the job over (Lowered.tick)."""
    if job is not None:
        job.tick()
    return fn(*args)


def _ordered_map(fn, items, workers):
    """fn over items on `workers` threads, results in order, at most 2 x workers frames in memory."""
    from concurrent.futures import ThreadPoolExecutor
    job, hook = getattr(LOW, "job", None), get_log_hook()

    def init():
        set_log_hook(hook)
        if job is not None:
            job.enter()
    from collections import deque
    with ThreadPoolExecutor(max_workers=workers, initializer=init) as pool:
        pending = deque()
        for item in items:
            pending.append(pool.submit(_ticked, job, fn, item))
            if len(pending) >= 2 * workers:
                yield pending.popleft().result()
        while pending:
            yield pending.popleft().result()


def _read_ahead(stream, size, depth=8):
    """Raw frames from ffmpeg, read on their own thread: the decoder keeps going while a frame is being drawn
    (a pipe only holds ~64 KB, so reading in turns left ffmpeg idle most of the time)."""
    q, stop = queue.Queue(maxsize=depth), threading.Event()
    job = getattr(LOW, "job", None)

    def run():
        if job is not None:
            job.enter()
        while not stop.is_set():
            if job is not None:
                job.tick()
            try:
                raw = stream.read(size)
            except (ValueError, OSError):
                raw = b""
            item = raw if len(raw) == size else None
            while not stop.is_set():
                try:
                    q.put(item, timeout=0.2)
                    break
                except queue.Full:
                    pass
            if item is None:
                return
    threading.Thread(target=run, daemon=True).start()
    try:
        while True:
            raw = q.get()
            if raw is None:
                return
            yield raw
    finally:
        stop.set()


class _FrameOut:
    """Finished frames go to the encoder (and the editor's small preview) on their own thread, straight from the
    array (no bytes copy), so encoding overlaps drawing the next frame. Frames are never changed after put()."""

    def __init__(self, writer, preview, size):
        self.writer, self.preview, self.size, self.err = writer, preview, size, None
        self.q = queue.Queue(maxsize=6)
        self.job = getattr(LOW, "job", None)
        self.t = threading.Thread(target=self._run, daemon=True)
        self.t.start()

    def _run(self):
        if self.job is not None:
            self.job.enter()
        while True:
            item = self.q.get()
            if item is None:
                return
            if self.job is not None:
                self.job.tick()
            if self.err is not None:
                continue
            canvas, clean = item
            try:
                if clean is not None:
                    self.preview.write(cv2.resize(clean, self.size, interpolation=cv2.INTER_AREA))
                self.writer.stdin.write(memoryview(np.ascontiguousarray(canvas)).cast("B"))
            except (BrokenPipeError, OSError, ValueError) as ex:
                self.err = ex

    def put(self, canvas, clean=None):
        if self.err is not None:
            raise BrokenPipeError(str(self.err))
        self.q.put((canvas, clean))

    def close(self):
        self.q.put(None)
        self.t.join()


def _cached(work, tag, fn, src, *args):
    """A clip analysis kept between saves (same footage + same analysis code = same answer; re-rendering a clip
    for an export used to redo ~15 s of face / scene analysis every time)."""
    try:
        st = Path(src).stat()
        code = hashlib.sha1(inspect.getsource(fn).encode()).hexdigest()[:10]
        key = hashlib.sha1(repr((str(src), st.st_size, st.st_mtime_ns, args, code)).encode()).hexdigest()[:16]
        path = Path(work) / f".{tag}_{key}.pkl"
        if path.is_file():
            with open(path, "rb") as f:
                return pickle.load(f)
    except Exception:
        path = None
    out = fn(src, *args)
    if path is not None:
        try:
            with open(path, "wb") as f:
                pickle.dump(out, f)
        except Exception:
            pass
    return out


class _Side:
    """fn(*args) on its own thread, for steps of a render that don't wait for each other (the clip's own Whisper
    pass, Claude finding the facecam, the face analysis). The thread keeps the render's log and priority.
    result() waits and returns fn's answer, or raises its error."""

    def __init__(self, fn, *args):
        self.out, self.err = None, None
        job, hook = getattr(LOW, "job", None), get_log_hook()

        def body():
            set_log_hook(hook)
            if job is not None:
                job.enter()
            try:
                self.out = fn(*args)
            except BaseException as ex:   # noqa: BLE001 - raised again by result()
                self.err = ex
        self.th = threading.Thread(target=body, daemon=True)
        self.th.start()

    def result(self):
        self.th.join()
        if self.err is not None:
            raise self.err
        return self.out


def needs_ai(short):
    """Would render() ask Claude (where the facecam is, or a fresh edit plan for a new range)? The background export
    never does: it would spend your Claude usage on drafts you may never save (and wait minutes when it's limited)."""
    if not config.load_settings().get("ai_editor", True):
        return False
    start, end = round(float(short["start"]), 2), round(float(short["end"]), 2)
    if short.get("regions") is None:
        return True
    return short.get("ai_edit", True) and (short.get("plan") or {}).get("range") != [start, end]


def render(short, out_dir, work_dir=None, prep_only=False):
    """short: clip dict (url, start, end, hook, title, keywords, source, name, style, beats, cuts...) + optional
    per-clip look edits. Writes <name>.mp4, <name>_cover.jpg, <name>.txt, <name>.json. Returns the clip dict."""
    global ENCODER
    ENCODER = ENCODER or _encoder()
    s = config.load_settings()
    look = dict(s["look"])
    wanted = short.get("style") or look.get("style")
    if wanted == "auto":  # Older clips may store the chosen style in their saved plan.
        wanted = (short.get("plan") or {}).get("style")
    style_id = wanted if wanted in styles.STYLES else styles.DEFAULT
    st = styles.get(style_id)
    # per-clip edits from the editor win over the style
    cs = dict(st["caption"])
    hk = dict(st["hook"])
    if short.get("words_per_page"):
        cs["words"] = int(short["words_per_page"])
    if short.get("caption_size"):
        cs["size"] = int(cs["size"] * float(short["caption_size"]))
    if short.get("font"):
        cs["font"] = captions.picked_font(short["font"], cs.get("font"))
        cs["emph_font"] = cs["font"]
    if short.get("caption_color"):
        cs["color"] = short["caption_color"]
    if short.get("highlight_color"):
        cs["emph"] = short["highlight_color"]
    if short.get("hook_mode"):
        hk["mode"] = short["hook_mode"]
        if hk["mode"] != "none":
            hk = {**styles.STYLES["clean"]["hook"], **{k: v for k, v in hk.items() if k != "mode"}, "mode": short["hook_mode"]}
    if short.get("hook_color"):
        hk["fg"] = short["hook_color"]
    if short.get("hook_bg"):
        hk["bg"] = short["hook_bg"]
    legacy = short.get("caption_style") or (look.get("caption_style") if look.get("caption_override") else None)
    legacy = legacy if legacy in captions.STYLE_SPEC else None
    flip = bool(short.get("flip")) if "flip" in short else False
    watermark = short.get("watermark") if short.get("watermark") is not None else look.get("watermark")

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    work = Path(work_dir or out_dir / "_work")
    work.mkdir(parents=True, exist_ok=True)
    name = short["name"]
    out = out_dir / f"{name}.mp4"
    start, end = float(short["start"]), float(short["end"])
    dur = end - start

    # 1. the moment as video
    src, off = sources.fetch_moment(short, work)
    a = start - off
    srcdur = ffprobe_duration(src)
    if srcdur and a + dur > srcdur + 0.5:
        a = max(0.0, srcdur - dur - 0.3) if srcdur > dur else 0.0
        dur = min(dur, srcdur - a)
    fps = 60 if src_fps(src) >= 50 and s.get("fps", "auto") == "auto" else 30

    # 2. layout
    W, H = st["canvas"]
    CH = int(round(H * st["cam_frac"] / 2)) * 2
    GH = H - CH
    cam_bottom = (st["cam_pos"] == "bottom") != flip
    # These three don't need each other, so they run at the same time (they ran one after another: Claude's facecam
    # answer, then Whisper, ~1.5 min): the clip's own Whisper pass (skipped for a camera-only stream), Claude finding
    # the facecam, and the face analysis here.
    reg = short.get("regions")
    reuse = short.get("_reuse_words")   # a re-render / background export keeps the words it has: no Whisper
    whisper = None if (reuse or (reg and regions.no_game(reg))) else _Side(clip_words, src, a, dur, start, work, "en")
    facecam = (_Side(regions.find_or_reuse, short.get("source"), src, a, dur, name)
               if reg is None and s.get("ai_editor", True) else None)
    info = _cached(work, "analyse", analyse, src, a, a + dur)
    # step 6: Claude looks at screenshots and says where the webcam and the gameplay are (kept with the clip)
    if facecam is not None:
        try:
            reg = facecam.result()
        except Stopped:
            raise
        except Exception as ex:
            log(f"  couldn't ask Claude where the facecam is in {name}: {str(ex)[:120]}")
            reg = None
        if reg and reg.get("cam"):
            regions.remember(short.get("source"), reg)
        elif reg is None:
            # Claude couldn't look (usage limit, offline): the facecam sits in the same place for a whole stream, so
            # use where Claude found it in another clip of this stream (a wholesome clip came out gameplay-only)
            reg = regions.recall(short.get("source"))
            if reg:
                log(f"  {name}: facecam from another clip of this stream {reg['cam']} (Claude couldn't look)")
    short["regions"] = reg
    no_game = bool(reg) and regions.no_game(reg)
    info, layout = choose_layout(info, reg, st, short.get("layout_choice"), name)
    fw, fh = info["fw"], info["fh"]
    if not fw:
        fw, fh = video_size(src)
    game_mid = (0.5, 0.5)
    if layout == "stack":
        crops = panel_crops(reg, dict(info, fw=fw, fh=fh), W, H, st["cam_frac"])
        cx, cy, cw, ch = crops["cam"]
        gx, gy, gw, gh = crops["game"]
        big_cam, big_game = crops["big_cam"], crops["big_game"]
        CHB = int(H * 0.66) // 2 * 2
        game_mid = ((gx + gw / 2) / fw, (gy + gh / 2) / fh)
        cam_y, game_y = (GH, 0) if cam_bottom else (0, CH)
        seam = GH if cam_bottom else CH
    else:
        seam = int(H * 0.62)
    cw_full = min(fw, int(fh * W / H))

    # 3. timing: words, cuts, beats, peaks
    tr = config.read_json(config.SRC / short["source"] / "transcript.json", {"segments": []})
    src_words = [w for sg in tr["segments"] if not (sg["end"] < start or sg["start"] > end) for w in sg["words"]]
    if short.pop("_reuse_words", False):
        src_words = [dict(w, w=w.get("original", w["w"])) for w in short["words_src"]]
        exact = None
    else:
        exact = whisper.result() if whisper is not None else clip_words(src, a, dur, start, work, "en")
    if exact is not None:
        # the clip's own pass skips voices it isn't sure are speech (game characters, quiet lines). Those lines from
        # the whole-video transcript are kept too, OFF the captions ("other"), so the editor can still bring them back
        gaps = [dict(w, other=True) for w in src_words if start - 0.05 <= w["s"] <= end
                and not any(x["s"] - 0.6 <= w["s"] <= x["e"] + 0.6 for x in exact)]
        src_words = sorted(list(exact) + gaps, key=lambda w: w["s"])
    short["words_src"] = [w for w in src_words if start - 0.05 <= w["s"] <= end]
    short["words_src"] = apply_word_fixes(short["words_src"], short.get("words_fix"))
    peaks, loud = _peaks(short["source"], start, end, short.get("peak"))
    events = _cached(work, "events", _visual_events, src, a, dur, start)   # crashes / cut-scenes while nobody talks
    # the AI editor: Claude watches the clip and plans shots, tints, zooms, action captions and word colours.
    # The plan is kept with the clip (re-renders reuse it) and redone only when the clip's start/end change.
    pl = short.get("plan") if (short.get("plan") or {}).get("range") == [round(start, 2), round(end, 2)] else None
    if pl is None and s.get("ai_editor", True) and short.get("ai_edit", True):
        try:
            def cap_line(m):
                if cs.get("y") == "seam" and m in ("split", "cam") and layout == "stack":
                    return (seam if m == "split" else CHB) / H
                return 0.78 if cs.get("y") == "low" else float(cs.get("y_full") or 0.64)
            screen = (f"in split shots the cam fills y {'0-' + format(CH / H, '.2f') if not cam_bottom else format(GH / H, '.2f') + '-1'}, "
                      f"captions at y {cap_line('split'):.2f}; in cam shots the cam fills y 0-{CHB / H:.2f}, captions at y {cap_line('cam'):.2f}; "
                      f"in game shots captions at y {cap_line('game'):.2f}. The game slice in split shots is {W / GH * fh / fw:.2f} of the "
                      f"frame wide at zoom 1 ({W / GH * fh / fw:.2f}/zoom when zoomed), in game shots {W / H * fh / fw:.2f}/zoom, centred on focus x: "
                      f"pick focus x and zoom so the chat box and overlays fall OUTSIDE it."
                      if layout == "stack" else
                      (f"ONE full picture (camera only, no gameplay, so no white line): his face is in the upper half "
                       f"(about y 0.15-0.5). Captions and shouts sit at y {cap_line('game'):.2f}. Put the end card (emoji + title) "
                       f"BELOW the face: emoji at y 0.60-0.64, title at y 0.80-0.84. Nothing on the face. Use only \"split\" shots."
                       if no_game else f"captions at y {cap_line('game'):.2f}. The picture shown is {W / H * fh / fw:.2f}/zoom of the frame wide, centred on focus x."))
            try:   # the clip-editor skill (Claude Code locked to reading + writing edit.json)
                pl = director.skill_edit(work / f"edit_{name}", src, a, dur, start, short["words_src"], info, short,
                                         peaks, events, screen, style=style_id)
            except Stopped:
                raise
            except Exception as ex:
                log(f"  clip-editor skill failed for {name} ({str(ex)[:120]}), asking in one message instead")
                pl = None
            if not pl:
                pl = director.plan(src, a, dur, start, short["words_src"], info, dict(short, style=style_id), peaks, events, screen)
        except Stopped:
            raise
        except Exception as ex:
            log(f"  AI editor skipped for {name}: {str(ex)[:160]}")
            pl = None
        if pl:
            pl["range"] = [round(start, 2), round(end, 2)]
            log(f"  edit plan for {name}: {len(pl['shots'])} shots, {len(pl['tints'])} tints, {len(pl['beats'])} action captions"
                + (f" - {pl['notes']}" if pl.get("notes") else ""))
    if prep_only:
        # the waiting part is done (download, words, facecam, Claude's plan): the drawing run picks it all up from
        # the clip - same words (no second Whisper), same regions, same plan (its range matches) - so the same frames
        if pl:
            short["plan"] = pl
        short["_reuse_words"] = True
        return short
    pl = pl or {}
    punchline = punchline_spec(dict(short, style=style_id, fps=fps), pl)
    payoff = payoff_at(short, pl) if punchline and pl and not short.get("punchline") else None
    if payoff is not None:
        # the ending lands on the payoff (like the original edit), not on whatever plays after it: the clip ends there
        log(f"  {name}: ending on the payoff at {payoff - start:.2f} s (range ended at {dur:.2f} s)")
        end, dur = payoff, min(dur, payoff - start)
        short["end"] = end
        short["words_src"] = [w for w in short["words_src"] if w["s"] < end]
        peaks = [p for p in peaks if p < end]
        events = [e for e in events if e < end]
        pl = dict(pl, range=[round(start, 2), round(end, 2)])
    # the style's own touch (sclip/styles/<style>: wholesome's fixed shot with the ending kept apart), then only what the style uses: Claude's plan keeps its CLAUDE list, your edit its EFFECTS
    pl = styles.shape(style_id, pl, short=short, start=start, end=end, dur=dur, cs=cs)
    short["plan"] = pl or None
    if pl.get("beats") and not short.get("beats_manual"):
        short["beats"] = pl.get("beats", [])
    manual_layout = short.get("layout_choice") in ("stack", "full")
    shots = [] if manual_layout else [dict(x, f=start + x["from"], t=start + x["to"]) for x in pl.get("shots") or []]
    if st.get("no_zoom"):   # one framing size for the whole clip: no zoom jumps between shots either
        for x in shots:
            x["zoom"] = 1.0
    # cuts: yours from the editor win; otherwise automatic = Claude's "unnecessary" parts + dead air and fillers
    if short.get("cuts_manual"):
        cuts = _merge(short.get("cuts"), start, end)
    elif short.get("auto_cut", True):
        from . import cleanup
        keep_at = list(peaks) + [float(b["at"]) for b in (short.get("beats") or []) if isinstance(b, dict) and "at" in b]
        keep_at += events
        keep_at += [start + x["at"] for x in pl.get("tints") or []] + [start + x["at"] for x in pl.get("punches") or []]
        auto = cleanup.auto_cuts([w for w in short["words_src"] if not w.get("other")], start, end, keep_at=keep_at,
                                 ai_cuts=(short.get("ai_cuts") or []) + (pl.get("cuts") or []),
                                 # tight jump cuts like the reference clips; wholesome keeps its gentle pacing
                                 **({} if style_id == "wholesome" else {"max_share": 0.35, "gap": 0.35, "keep": 0.1}))
        cuts = _merge(auto, start, end)
    else:
        cuts = []
    def removed_before(ts):
        return sum(max(0.0, min(ts, c1) - c0) for c0, c1 in cuts if c0 < ts)
    def in_cut(ts):
        return any(c0 <= ts < c1 for c0, c1 in cuts)
    def to_out(ts):
        return ts - start - removed_before(ts)
    main_dur = to_out(end)
    out_dur = main_dur
    song = None
    ending_frames = 0
    if punchline:
        main_frames = max(1, round(main_dur * fps))
        main_dur = main_frames / fps
        ending_frames = round(punchline["duration"] * fps)
        out_dur = (main_frames + ending_frames) / fps
        punchline.update(at=main_dur, duration=ending_frames / fps)
        if punchline["track"]:
            # the drop lands on the ending start, or where you dragged its keyframe on the Music track (music_drop =
            # seconds from the ending start, kept relative so it follows the ending when cuts change)
            drop_at = music_drop_at(short, main_dur, out_dur)
            song = (music.path(punchline["track"]) or music.DIR / punchline["track"], punchline["chorus"], drop_at)
            log(f"  music: {song[0].stem} cue at {song[1]:.2f} s lands at {drop_at:.2f} s")
    if cuts:
        log(f"  cut {end - start - to_out(end):.1f} s from {name}")
    med = float(np.median(list(loud.values()))) if loud else -30
    kws = {k.upper().strip("!?.,") for k in (short.get("keywords") or [])}
    ai_cols = pl.get("colors") or []
    words = []
    game_voice = pl.get("game_voice") or []
    def streamer(w):   # every word is captioned; only YOU hide words (editor ● / ◌). The user asked: no auto-hiding
        return w.get("show") is not False   # of noise / game voices / rough-transcript lines
    spoken_words = [w for w in split_caption_words(short["words_src"]) if not in_cut((w["s"] + w["e"]) / 2) and streamer(w)]
    accent_marks = {}
    if style_id == "wholesome":
        for mark in ai_cols:
            at = mark["at"]
            # A mark at the start of a word belongs to it even when the preceding word ends there.
            candidates = [i for i, w in enumerate(spoken_words) if w["s"] - 0.2 <= at <= w["e"] + 0.1]
            if candidates:
                idx = min(candidates, key=lambda i: (not (spoken_words[i]["s"] <= at < spoken_words[i]["e"]),
                                                     abs(spoken_words[i]["s"] - at)))
                accent_marks[idx] = mark["color"] if pl.get("edited") else cs["emph"]
    for i, w in enumerate(spoken_words):
        if style_id == "wholesome":
            col = accent_marks.get(i)
        else:
            col = next((c["color"] for c in ai_cols if w["s"] - 0.2 <= c["at"] <= w["e"] + 0.1), None)
        picked = isinstance(w.get("color"), str)   # the colour you picked for this word wins ("" = none)
        if picked:
            col = w["color"] or None
        emph = not picked and (not ai_cols and ((cs.get("keywords") and w["w"].upper().strip("!?.,") in kws) or w["w"].endswith("!")
                                                or loud.get(int(w["s"]), -99) >= med + 6))
        words.append({"w": w["w"], "s": to_out(w["s"]), "e": to_out(min(w["e"], end)), "emph": bool(emph or col), "color": col, "forced": w.get("show") is True, "cont": bool(w.get("cont"))})
    if short.get("no_captions"):   # captions switched off for this project; the editor can still add them back
        words = [w for w in words if w["forced"]]
    pages = captions.pages(words, pairs=() if short.get("words_per_page") else cs.get("pairs", ()), max_words=int(cs.get("words") or 1),
                           max_chars=int(cs.get("max_chars") or (12 if int(cs.get("words") or 1) <= 2 else 26)))
    beats, beat_scale = [], {}
    if st.get("beats") or short.get("beats"):
        for bt in short.get("beats") or []:
            try:
                at = float(bt["at"])
            except (KeyError, TypeError, ValueError):
                continue
            if start <= at < end and not in_cut(at):
                txt = str(bt.get("text") or "").strip()[:40]
                if txt:
                    beats.append((to_out(at), to_out(at) + float(bt.get("dur") or 1.6), txt))
                    try:
                        beat_scale[round(to_out(at), 3)] = min(2.0, max(0.5, float(bt.get("size") or 1)))
                    except (TypeError, ValueError):
                        pass
    peaks_out = [to_out(p) for p in peaks if not in_cut(p)]
    flash_cols = (st["effects"].get("flash_colors") or ["E8383D"]) if st["effects"].get("flash") else []
    if pl:   # the AI's own tints / zooms / blur replace the style's automatic ones
        tints = [(to_out(start + x["at"]), x["dur"], captions.hexrgb(x["color"])) for x in pl.get("tints") or [] if not in_cut(start + x["at"])]
        punches = [(to_out(start + x["at"]), x["dur"], x["amount"], x["target"]) for x in pl.get("punches") or [] if not in_cut(start + x["at"])]
        blurs = [(to_out(start + x["from"]), to_out(start + x["to"])) for x in pl.get("blur") or []]
    else:
        tints = [(p, 0.3, captions.hexrgb(flash_cols[0])) for p in peaks_out[:1]] if flash_cols else []
        punches = [(p - 0.05, 0.6, 1.14, "cam") for p in peaks_out] if st["effects"].get("punch") else []
        blurs = []
    def _said_cut(e):   # a shout title whose every word you cut goes with them (cutting "HEY" removes the big HEY)
        if e.get("type") != "text":
            return False
        said = [re.sub(r"[^a-z0-9']", "", x.lower()) for x in str(e.get("text") or "").split()]
        said = [x for x in said if x]
        at, d_ = float(e.get("at", 0)), float(e.get("dur") or 1.5)
        near = [w for w in split_caption_words(short["words_src"]) if at - 1.0 <= w["s"] <= at + d_ + 1.0]
        hits = [w for w in near if re.sub(r"[^a-z0-9']", "", w["w"].lower()) in said]
        return bool(said and hits) and all(in_cut((w["s"] + w["e"]) / 2) for w in hits)
    mels = motion.build([e for e in pl.get("motion") or [] if not _said_cut(e)], to_out, in_cut, W, H)   # the AI's animated overlays
    breathe = st.get("breathe")
    if st.get("no_zoom"):
        breathe = False
        punches = []
        # no zooms, no glitch, no whips / shakes in the middle of a clip (the only jolt is the one into the ending)
        mels = [e for e in mels if e["type"] not in ("zoom", "glitch", "whip", "shake")]
        for e in mels:   # every text fades out
            if e["type"] == "text" and e.get("out") in (None, "none"):
                e["out"] = "fade"
    # one text at a time: words that are shouted (a big animated line) leave the normal captions completely, and an
    # action caption never shows on top of a shout - otherwise the same words appear twice
    if layout == "stack":
        # facecam + gameplay: every one of Claude's texts sits in the MIDDLE, centred on the white line and stays there - the off-face move
        # pushed a preset below the line when his face was low in the cam. Once you edit the plan, a text you moved
        # elsewhere stays where you put it; one you left in the middle still stays in the middle.
        for e in mels:
            if e["type"] != "text" or e.get("ending"):
                continue
            if not pl.get("edited"):
                e["pos"] = [0.5, seam / H]
            if abs(float((e.get("pos") or [0.5, 0.5])[1]) - seam / H) <= 0.03:
                e["on_line"] = True
    if not pl.get("edited"):   # Claude's flashes only where they make sense (sensible_flashes); yours stay
        mels = sensible_flashes(mels, [to_out(c1) for c0, c1 in cuts if c1 - c0 >= 1.0]
                                + [to_out(e) for e in scene_jumps(events) if start <= e < end and not in_cut(e)],
                                main_dur if punchline else None)
    texts = sorted([e for e in mels if e["type"] == "text"], key=lambda e: e["t0"])
    for a_, b_ in zip(texts, texts[1:]):   # two big lines never overlap: the earlier one ends as the next starts
        if a_["t0"] + a_["dur"] > b_["t0"] - 0.05:
            a_["dur"] = max(0.2, b_["t0"] - 0.05 - a_["t0"])
    # a payoff card (glowing words of its own) covers the captions too, for its whole fixed length, and a big title
    # never runs over it: it ends as the card starts, and one that would start on the card is left out
    cards = [(e["t0"], e["t0"] + e["dur"]) for e in mels if e["type"] == "payoff"]
    for e in texts:
        for a0, a1 in cards:
            if a0 - 0.05 <= e["t0"] < a1:
                e["dur"] = 0
            elif e["t0"] < a0 < e["t0"] + e["dur"] + 0.05:
                e["dur"] = max(0.2, a0 - 0.05 - e["t0"])
    mels = [e for e in mels if not (e["type"] == "text" and e["dur"] <= 0)]
    texts = [e for e in texts if e["dur"] > 0]
    # Only the words a shout actually SAYS leave the captions (not everything spoken while it's up), and a shout or an
    # action caption gives the line back as soon as he says something else - so every spoken word is on screen.
    def _tok(x):
        return re.sub(r"[^a-z0-9']", "", str(x).lower())
    gone = set()
    for e in texts:
        said = {_tok(x) for x in str(e.get("text") or "").split()} - {""}
        for i, w in enumerate(words):
            if not w["forced"] and e["t0"] - 0.8 <= w["s"] <= e["t0"] + e["dur"] + 1.0 and _tok(w["w"]) in said:
                gone.add(i)
    gone_s = {round(spoken_words[i]["s"], 3) for i in gone}   # for the editor: which words went into a big title
    words = [w for i, w in enumerate(words) if i not in gone]
    def _next_talk(a0, a1):
        return next((w["s"] for w in words if a0 + 0.05 < w["s"] < a1), None)
    for e in texts:
        nt = _next_talk(e["t0"], e["t0"] + e["dur"])
        if nt is not None:
            e["dur"] = max(0.6, nt - 0.05 - e["t0"])
    beats = [(b0, max(b0 + 0.9, min(b1, (_next_talk(b0, b1) or b1) - 0.05)), bt) for b0, b1, bt in beats]
    shouts = [(e["t0"], e["t0"] + e["dur"]) for e in texts]
    beats = [b for b in beats if not any(b[0] < a1 and a0 < b[1] for a0, a1 in shouts + cards)]
    if gone:
        pages = captions.pages(words, pairs=() if short.get("words_per_page") else cs.get("pairs", ()), max_words=int(cs.get("words") or 1),
                               max_chars=int(cs.get("max_chars") or (12 if int(cs.get("words") or 1) <= 2 else 26)))
    cap_stop = main_dur if punchline else None
    if cap_stop is not None:   # a big title is gone when the ending starts (the ending brings its own title)
        for e in texts:
            if e["t0"] < cap_stop < e["t0"] + e["dur"]:
                e["dur"] = max(0.2, cap_stop - e["t0"])
    ending_blur = None
    ending_effects = []
    if punchline:
        ending_effects, ending_blur = _wholesome_ending(punchline, main_dur, out_dur, W, H)
    # what happened to every caption word, exactly as drawn - the editor shows it and lets you bring any of them back
    cap_log = []
    for w in split_caption_words(short["words_src"]):
        mid = (w["s"] + w["e"]) / 2
        if not start - 0.05 <= w["s"] <= end:
            continue
        t = to_out(mid)
        if in_cut(mid):
            why = "cut"
        elif w.get("show") is False:
            why = "you"
        elif round(w["s"], 3) in gone_s or any(a0 <= t < a1 for a0, a1 in cards):
            why = "title"
        elif w.get("show") is True:
            why = ""
        elif any(b0 <= t < b1 for b0, b1, _ in beats):
            why = "action"
        elif cap_stop is not None and t >= cap_stop:
            why = "ending"
        elif any(e["t0"] <= t < e["t0"] + e["dur"] for e in texts) or any(a0 <= t < a1 for a0, a1 in cards):
            why = "title"
        else:
            why = ""
        cap_log.append({"s": round(w["s"], 3), "w": w["w"], "why": why})
    short["caption_log"] = cap_log
    if breathe:
        punches = []   # the style's own camera moves replace single punch-ins
        if song:
            beat, phase = music.beats(song[0])
            b_off = song[1] - song[2]                            # song time = output time + b_off
            period = beat if 0.7 <= beat <= 1.4 else beat * 2 if beat < 0.7 else beat / 2
            b_phase = phase - b_off
        else:
            period, b_phase = 1.2, 0.0
        first_text = min([e["t0"] for e in mels if e["type"] == "text"] or [3.0])
        b_from = max(1.0, min(first_text, 4.0))
        b_until = song[2] if song else 1e9
        scene_cuts = sorted({round(to_out(c1), 2) for c0, c1 in cuts} | {round(to_out(e), 2) for e in events if not in_cut(e)})
    def breath(t):
        """The reference's cam: always gently zooming in and out on the beat (about +-10 %), from the first shout on."""
        if not breathe or t < b_from or t >= b_until:
            return 1.0
        k = min(1.0, (t - b_from) / 0.6) * min(1.0, (b_until - t) / 0.3)
        return 1.0 + breathe["amp"] * k * (0.5 - 0.5 * math.cos(2 * math.pi * (t - b_phase) / period))
    def push(t):
        """The reference's game panel: a slow push-in that starts over at every scene change."""
        if not breathe:
            return 1.0
        last = max([c for c in scene_cuts if c <= t] or [0.0])
        p = min(1.0, (t - last) / 2.5)
        return 1.0 + breathe["push"] * (1 - (1 - p) ** 2)
    def zoom_at(t, target):
        """Punch-ins glide: eased in (~0.22 s), held, eased back out (~0.3 s) - like the reference's cam zooms."""
        z = breath(t) if (target == "cam" or layout != "stack") else push(t)
        for p, d, amt, tg in punches:
            if (tg == target or layout != "stack") and p - 0.12 <= t < p + d + 0.3:
                if t < p + 0.1:
                    k = (t - (p - 0.12)) / 0.22
                elif t < p + d:
                    k = 1.0
                else:
                    k = 1 - (t - (p + d)) / 0.3
                k = max(0.0, min(1.0, k))
                k = k * k * (3 - 2 * k)
                z = max(z, (1.0 + (amt - 1.0) * k) * (breath(t) if target == "cam" else 1.0))
        return z
    def shot_at(ts):
        return next((x for x in shots if x["f"] <= ts < x["t"]), shots[-1] if shots else None)
    # Explicit captions take precedence where the automatic edit suppresses speech.
    manual = []
    for cue in short.get("caption_cues") or []:
        cs0, ce = to_out(cue["s"]), to_out(cue["e"])
        if ce > max(0, cs0) and cs0 < out_dur and cue["e"] > start:
            cols = cue_colors(cue_accent(cue, ai_cols, short.get("words_src")), cue.get("accent_you"), len(cue["w"].split()), pl, style_id, cs)
            manual.append((cs0, ce, cue["w"], cue.get("style") or {}, {str(k): c for k, c in cols.items()},
                           cue_word_at(cue, short.get("words_src"))))
    forced = [(w["s"], w["e"], w["w"]) for w in words if w["forced"]]
    non_text_overlays = [e for e in mels if e["type"] != "text"]
    # the pack's text presets stay OUT of the editor's caption-preview picture: the editor draws them live from the
    # same drawer (/api/clip/preset-text), so an edited preset shows as itself, not over the old one
    live_texts = [e for e in mels if e["type"] == "text" and e.get("look") in pack.PRESETS]
    preview_els = [e for e in mels if not any(e is x for x in live_texts)]
    page_cache, build_cache, build_lock = {}, {}, threading.Lock()
    hook_img = captions.draw_hook_box(short.get("hook"), hk, W) if hk.get("mode", "none") != "none" else None
    hook_layer = captions.to_bgra(hook_img) if hook_img else None
    hook_until = 4.0 if hk.get("mode") == "intro" else 1e9
    wm_img = captions.draw_watermark(watermark, look, W)
    wm_layer = captions.to_bgra(wm_img) if wm_img else None
    div = divider(st, short)

    def word_colors(pw):
        colors = {}
        emphasis_count = 0
        for i, w in enumerate(pw):
            if w.get("color"):
                colors[i] = w["color"]
            elif w.get("emph") and cs.get("emph"):
                emphasis_count += 1
                colors[i] = (cs.get("emph2") if emphasis_count % 2 == 0 else None) or cs["emph"]
        return colors

    def caption_layer(pw, act):
        key = (id(pw), act)
        if key in page_cache:
            return page_cache[key]
        if legacy:
            lk = dict(look, caption_style=legacy, keywords=list(kws), caption_size=short.get("caption_size") or 1.0,
                      highlight_color=short.get("highlight_color") or look.get("highlight_color"), font=short.get("font") or look.get("font"))
            img = captions.draw_page(pw, act, lk, width=W)
        else:
            img = captions.draw_styled([captions.style_case(w["t"], cs["case"]) for w in pw], act, cs, W, colors=word_colors(pw))
        page_cache[key] = captions.to_bgra(img) if img else None
        return page_cache[key]

    def blend_build_page(canvas, cap_y, pw, ps, pe, t, look_override=None):
        build_style = look_override or cs
        # Lay out the complete phrase, then reveal independent word images at their final positions.
        # Each image includes its halo, even where it crosses into a neighbouring word's space.
        key = id(pw)
        layers = build_cache.get(key)   # frames are drawn several at a time: never clear what another uses
        if layers is None:
            text = [captions.style_case(w["t"], build_style["case"]) for w in pw]
            colors = word_colors(pw)
            layers = []
            for i, w in enumerate(pw):
                info = {}
                img = captions.draw_styled(text, -1, build_style, W, colors=colors, info=info, word_index=i)
                box = img.getbbox()
                if box:
                    layers.append((w["s"], box[0], box[1] - info["cap_mid"], captions.to_bgra(img.crop(box))))
            with build_lock:
                build_cache[key] = layers
                while len(build_cache) > 8:   # the oldest phrases (dicts keep insertion order)
                    build_cache.pop(next(iter(build_cache)), None)
        fade_out = min(1.0, max(0.0, (pe - t) / max(0.01, min(0.16, (pe - ps) / 3))))
        for start_at, x, y, (bgr, alpha) in layers:
            opacity = min(1.0, max(0.0, (t - start_at) / 0.09)) * fade_out
            if opacity > 0:
                captions.blend(canvas, (bgr, alpha if opacity == 1 else alpha * opacity), x, int(cap_y + y))

    def draw_beat(canvas, beat, t, cap_y):
        btxt = captions.style_case(beat[2], "upper")
        # typed like on a keyboard: whole letters appear one by one (the text so far is drawn fresh each time,
        # left edge locked to where the full caption starts, so it grows to the right)
        n_show = len(btxt)
        if cs.get("beat_type"):
            n_show = max(1, min(len(btxt), int((t - beat[0]) / (0.7 / max(1, len(btxt)))) + 1))
        bsc = beat_scale.get(round(beat[0], 3), 1.0)
        key = ("beat", beat[2], n_show, bsc)
        if key not in page_cache:
            bcol = cs.get("beat_color") or cs.get("emph") or "FFE14D"
            bcs = dict(cs, font=cs.get("beat_font") or cs["font"], size=int((cs.get("beat_size") or cs["size"]) * bsc),
                       fx=cs.get("beat_fx") or cs.get("fx"), wrap=None)
            bw = btxt.split()   # word by word, so a big caption wraps onto two lines instead of running off
            binfo = {}
            full = captions.draw_styled(bw, 0, bcs, W, colors={i: bcol for i in range(len(bw))}, info=binfo)
            img = full
            if n_show < len(btxt) and full is not None and binfo.get("cells"):
                # typed: the full caption's layout stays put (also over two lines), letters are uncovered in order
                mask, done = Image.new("L", full.size, 0), 0
                for wi, word in enumerate(bw):
                    cell = next((c for c in binfo["cells"] if c[4] == wi), None)
                    k = max(0, min(len(word), n_show - done))
                    if cell and k:
                        x0, y0, x1, y1 = cell[:4]
                        mask.paste(255, (int(x0), int(y0), int(x0 + (x1 - x0) * k / len(word)), int(y1)))
                    done += len(word) + 1
                img = full.copy()
                img.putalpha(Image.composite(full.getchannel("A"), Image.new("L", full.size, 0), mask))
            page_cache[key] = captions.to_bgra(img) if img is not None else None
        lay = page_cache[key]
        if lay:
            fo = min(1.0, max(0.0, (beat[1] - t) / 0.25))   # fades out at the end
            if fo < 1.0:
                lay = (lay[0], lay[1] * fo)
            captions.blend(canvas, lay, 0, cap_y - lay[1].shape[0] // 2)

    def finish_frame(canvas, t, mode, overlays_to_draw):
        if hook_layer and t < hook_until:
            hy = (seam if mode == "gameplay" else int(H * 0.2)) - hook_layer[1].shape[0] // 2
            captions.blend(canvas, hook_layer, 0, hy)
        if wm_layer:
            captions.blend(canvas, wm_layer, W - wm_layer[1].shape[1] - 30, H - wm_layer[1].shape[0] - 60)
        canvas = motion.overlays(canvas, t, overlays_to_draw)
        if ending_blur and ending_blur[0] <= t < ending_blur[1]:
            canvas = _vertical_whip(canvas, (t - ending_blur[0]) / (ending_blur[1] - ending_blur[0]))
        canvas = motion.fade_out(canvas, t, overlays_to_draw)
        return canvas

    def finish_ending(canvas, t, mode):
        """An ending frame: the picture bounces, the white flash stays STILL on top of it, and the heart / title (and
        hook / watermark) bounce on top of the white - each layer moved by the same jolt, then stacked."""
        whites = [e for e in ending_effects if e["type"] == "flash" and e.get("static")]
        if not (ending_blur and ending_blur[0] <= t < ending_blur[1]):
            return finish_frame(motion.flashes(canvas, t, whites), t, mode, ending_effects)
        p = (t - ending_blur[0]) / (ending_blur[1] - ending_blur[0])
        def top(c):   # everything drawn over the picture, on a plain background
            if hook_layer and t < hook_until:
                captions.blend(c, hook_layer, 0, (seam if mode == "gameplay" else int(H * 0.2)) - hook_layer[1].shape[0] // 2)
            if wm_layer:
                captions.blend(c, wm_layer, W - wm_layer[1].shape[1] - 30, H - wm_layer[1].shape[0] - 60)
            return motion.overlays(c, t, ending_effects)
        on_black = top(np.zeros_like(canvas)).astype(np.float32)
        on_white = top(np.full_like(canvas, 255)).astype(np.float32)
        cover = 1 - (on_white - on_black) / 255.0          # how much the heart / title cover each pixel
        pic, gain = _whip_parts(canvas.astype(np.float32), p)
        over, _ = _whip_parts(on_black, p)
        cover, _ = _whip_parts(cover, p)
        pic = motion.flashes(np.clip(pic * gain, 0, 255).astype(np.uint8), t, whites).astype(np.float32)
        out = pic * (1 - np.clip(cover, 0, 1)) + over * gain
        return motion.fade_out(np.clip(out, 0, 255).astype(np.uint8), t, ending_effects)

    reader = popen([config.need("ffmpeg"), "-v", "error", "-ss", f"{a:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
                    "-vf", f"fps={fps}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    has_audio = bool(run([config.need("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                          "-of", "csv=p=0", src], check=False).stdout.strip())
    enc = [config.need("ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-"]
    encode_dir = tempfile.TemporaryDirectory(dir=out_dir, prefix=".encode-")
    bed_path = _sound_bed(Path(encode_dir.name) / "bed.wav", src, a, dur, out_dur, song, mels + ending_effects, tints,
                          beats if cs.get("beat_type") else [], music_db=short.get("music_db") or 0, style=style_id,
                          muted=sfx_muted(short, to_out, in_cut, main_dur)) if has_audio or song else None
    voices = voices_track(src, a, dur, work) if (has_audio and short.get("music_off")) else None
    clip_tracks = tracks.of(dict(short, style=style_id), st)   # your extra tracks (FilmCraft's V2.. / A2..): overlays + added sound
    tracks_wav = tracks.audio_mix(clip_tracks, out_dur, Path(encode_dir.name) / "tracks.wav") if has_audio else None
    if has_audio:
        if voices:   # your switch: the game's music is gone, only the voices play
            enc += ["-i", str(voices)]
        else:
            enc += ["-ss", f"{a:.3f}", "-t", f"{dur:.3f}", "-i", str(src)]
        if bed_path:
            enc += ["-i", str(bed_path)]
        if tracks_wav:
            enc += ["-i", str(tracks_wav)]
        norm = "loudnorm=I=-14:TP=-1.5:LRA=11"
        if cuts:
            keep, t0 = [], start
            for c0, c1 in cuts:
                if c0 > t0:
                    keep.append((t0 - start, c0 - start))
                t0 = max(t0, c1)
            if end > t0:
                keep.append((t0 - start, end - start))
            split = f"[1:a]asetpts=PTS-STARTPTS,aresample=48000,asplit={len(keep)}" + "".join(f"[s{i}]" for i in range(len(keep))) + ";"
            parts = "".join(f"[s{i}]atrim=start={k0:.3f}:end={k1:.3f},asetpts=PTS-STARTPTS[k{i}];" for i, (k0, k1) in enumerate(keep))
            graph = split + parts + "".join(f"[k{i}]" for i in range(len(keep))) + f"concat=n={len(keep)}:v=0:a=1[sp];"
        else:
            graph = "[1:a]asetpts=PTS-STARTPTS,aresample=48000[sp];"
        if short.get("audio_mix"):
            expr = "1"
            for m in short["audio_mix"]:
                left, right = to_out(m["start"]), to_out(m["end"])
                if right <= left:
                    continue
                gain = str(10 ** (m["db"] / 20))
                if m["fade_in"]:
                    gain += f"*min(1,(t-{left})/{m['fade_in']})"
                if m["fade_out"]:
                    gain += f"*min(1,({right}-t)/{m['fade_out']})"
                expr = f"if(between(t,{left},{right}),{gain},{expr})"
            graph = graph.removesuffix("[sp];") + f"[dry];[dry]{norm},volume='{expr}':eval=frame[sp];"
            norm = "anull"
        if punchline:
            # Move source sound before mixing, so sliding audio cannot move the song's chorus.
            offset = float(short.get("audio_offset") or 0)
            if offset > 0:
                graph += f"[sp]adelay={round(offset * 1000)}:all=1[shift];"
            elif offset < 0:
                graph += f"[sp]atrim=start={-offset},asetpts=PTS-STARTPTS[shift];"
            speech = "shift" if offset else "sp"
            graph += (f"[{speech}]apad=whole_dur={out_dur},atrim=duration={main_dur},"
                      f"afade=t=out:st={max(0, main_dur - 0.05):.6f}:d=0.05,"
                      f"apad=whole_dur={out_dur}[pa];")
            talk = "pa"
        else:
            talk = "sp"
        # the stream stem is the talking alone: the song and the sound effects are their own stems / tracks
        stem_graph = (graph + f"[{talk}]{norm}[aout]").replace("[1:a]", "[0:a]")
        mix = f"[{talk}][2:a]amix=inputs=2:normalize=0:duration=first," if bed_path else f"[{talk}]"
        # the same mix before its loudness step: how much that step lifts the music / effects stems (stems_gain_db)
        pre_graph = (graph + mix + "anull,{trim}ebur128=framelog=quiet[aout]").replace("[1:a]", "[0:a]").replace("[2:a]", "[1:a]")
        mixed_graph = (graph + mix + f"{norm},{{trim}}ebur128=framelog=quiet[aout]").replace("[1:a]", "[0:a]").replace("[2:a]", "[1:a]")
        if tracks_wav:   # your audio tracks at their own level, after the loudness step (not lifted by it)
            graph += mix + f"{norm}[normed];[normed][{3 if bed_path else 2}:a]amix=inputs=2:normalize=0:duration=first[aout]"
        else:
            graph += mix + f"{norm}[aout]"
        enc += ["-filter_complex", graph, "-map", "0:v", "-map", "[aout]"]
        enc += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
    elif bed_path:
        enc += ["-i", str(bed_path), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k"]
    enc += _encode_args(fps)
    enc += ["-pix_fmt", "yuv420p", "-movflags", "+faststart", "-t", f"{out_dur:.3f}", str(out)]
    writer = popen(enc, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    dust_lp = None
    track_frames = tracks.Frames(clip_tracks, out_dur, W, H, fps)
    dust_els = [e for e in mels + ending_effects if e["type"] == "particles" and e["kind"] == "dust"]
    if dust_els and overlays.path("dust") and styles.overlay_ok(style_id, "dust"):
        dust_lp = overlays.Loop(overlays.path("dust"), W, H, fps)
        for e in dust_els:
            e["video"] = True
    cap_full = None   # caption line in one-picture clips: just under the face
    fixed_x = None
    frame_bytes = fw * fh * 3
    n, smooth_x, brightness, cover = 0, None, [], None
    segments = []
    # the cover comes from a drawn frame: before the ending when there is one (the ending holds a frozen frame)
    peak_t = max(0.0, min((main_dur if punchline else out_dur) - 0.1, to_out(float(short.get("peak", start + dur * 0.7)))))
    # Save a small, frame-aligned picture track before speech lettering. The editor
    # can change text against the original composition without rendering on each edit.
    preview_size = (540, 2 * round(270 * H / W))
    preview_file = Path(encode_dir.name) / (name + ".caption-preview.mp4")
    preview = _PreviewWriter(preview_file, fps, preview_size)
    try:
        frames_out = _FrameOut(writer, preview, preview_size)

        def source_frames():
            k = 0
            for raw in _read_ahead(reader.stdout, frame_bytes):
                ts = start + k / fps
                k += 1
                if ts < end and not in_cut(ts):
                    yield np.frombuffer(raw, np.uint8).reshape(fh, fw, 3), ts

        comp = {"frozen": None}
        use_gpu = False
        if s.get("gpu_render", "auto") != "off":
            from . import gpu as _gpu
            use_gpu = _gpu.available()
            log(f"  {name}: drawing frames on the graphics card" if use_gpu else
                f"  {name}: drawing frames on the CPU ({_gpu.why_not() or 'no graphics card'})")

        # Frames are drawn several at a time (FilmCraft's export renders frames in parallel; CapCut's
        # export_thread_parallel): 1a decides, in order, what each frame shows - it owns the tracking state (smooth_x,
        # fixed_x) and reads the grain / dust videos one frame each, as before - then FRAME_WORKERS threads draw the
        # pictures with the same code as before, and 1b takes them back in order. Same inputs, same code per frame,
        # so the SAME pixels.
        def recipes():    # 1a. what each frame shows
            smooth_x = fixed_x = None
            face_asked = False
            n = 0
            for fr, ts in source_frames():
                if punchline and n >= main_frames:
                    continue   # drain FFmpeg, including extra frames due to cut rounding
                t = n / fps
                shot = shot_at(ts)
                lay = shot["layout"] if shot else "split"
                foc = shot.get("focus") if shot else None
                zc, zg = zoom_at(t, "cam"), zoom_at(t, "game")
                cam_vis = layout == "stack" and (st.get("fixed_layout") or bool(reg and reg.get("cam") and not no_game) or _cam_visible(info.get("cam_on"), a + (ts - start)))
                blur_k = next(((t - b0) / max(0.1, b1 - b0) for b0, b1 in blurs if b0 <= t < b1), 0.0)
                need_face = False
                if cam_vis and lay == "cam":
                    mode = "cam"      # the reaction big: cam takes ~2/3 of the screen, the game stays in a strip below
                    gr = focus_rect(foc[0], foc[1], shot.get("zoom") or 1.0, W / (H - CHB), fw, fh) if foc else big_game
                    op = (_zoom_rect(big_cam, zc), _zoom_rect(gr, zg))
                    seam_now = CHB
                elif lay == "game" and (cam_vis or foc):
                    mode = "game"     # the action big: a tall slice of the game around the focus
                    fx, fy = foc or game_mid
                    op = (_zoom_rect(focus_rect(fx, fy, shot.get("zoom") or 1.0, W / H, fw, fh), zg),)
                    seam_now = int(H * 0.64)
                elif cam_vis:
                    mode = "gameplay"
                    gr = focus_rect(foc[0], foc[1], shot.get("zoom") or 1.0, W / GH, fw, fh) if foc else (gx, gy, gw, gh)
                    op = (_zoom_rect((cx, cy, cw, ch), zc), _zoom_rect(gr, zg))
                    seam_now = seam
                else:
                    mode = "fill"
                    if st.get("no_zoom"):   # one fixed framing for the whole clip: no pans or slides
                        if fixed_x is None:
                            xs = [p[1] for p in (info.get("track") or [])]
                            fixed_x = float(np.median(xs)) if xs else fw / 2
                        target = fixed_x
                        foc = None
                    elif foc:
                        target = foc[0] * fw
                    else:
                        target = _track_x(info.get("track"), a + (ts - start), fw / 2)
                    smooth_x = target if smooth_x is None else smooth_x + (target - smooth_x) * (0.25 if foc else 0.06)
                    zf = (shot.get("zoom") if foc else 1.0) or 1.0
                    r = focus_rect(smooth_x / fw, foc[1] if foc else 0.5, zf, W / H, fw, fh)
                    if breathe:   # never a still frame: a little extra room, then a slow handheld-like drift
                        rx, ry, rw, rh = _zoom_rect(r, max(zc, zg) * 1.05)
                        rx += rw * 0.014 * (math.sin(2 * math.pi * t / 3.3) + 0.6 * math.sin(2 * math.pi * t / 5.1 + 1.0))
                        ry += rh * 0.010 * (math.sin(2 * math.pi * t / 4.1 + 2.0) + 0.5 * math.sin(2 * math.pi * t / 2.7))
                        op = ((min(max(0.0, rx), fw - rw), min(max(0.0, ry), fh - rh), rw, rh),)
                    else:
                        op = (_zoom_rect(r, max(zc, zg)),)
                    if not face_asked and cs.get("y") == "seam":
                        need_face = face_asked = True   # the caption line goes under the face of the first such frame
                    if layout == "full" and info.get("why", "").startswith("big face"):
                        mode = "track"
                    seam_now = int(H * 0.62)
                if not segments or segments[-1]["layout"] != mode:
                    segments.append({"start": round(t, 2), "end": round(t, 2), "layout": mode})
                segments[-1]["end"] = round(t + 1 / fps, 2)
                layers = track_frames.next(t) if track_frames else None   # read in order, one frame each
                dust = dust_lp.next() if dust_lp is not None else None
                yield {"n": n, "t": t, "fr": fr, "mode": mode, "op": op, "blur_k": blur_k, "seam_now": seam_now,
                       "layers": layers, "dust": dust, "need_face": need_face,
                       "keep": bool(punchline) and n >= main_frames - 8}   # the ending freezes on one of the last frames
                n += 1

        def draw(rc):     # (workers) the picture, then colour hits, dust (overlay tracks: compose)
            fr, mode, op, blur_k, t = rc["fr"], rc["mode"], rc["op"], rc["blur_k"], rc["t"]

            def soften(img):   # build-up blur, stronger towards the payoff
                if blur_k <= 0:
                    return img
                f = max(2, int(4 + 14 * blur_k))
                hh, ww = img.shape[:2]
                return cv2.resize(cv2.GaussianBlur(cv2.resize(img, (max(8, ww // f), max(8, hh // f))), (0, 0), 1.2), (ww, hh))
            if mode == "cam":
                canvas = np.empty((H, W, 3), np.uint8)
                canvas[:CHB] = _crop(fr, op[0], (W, CHB), up=True)
                canvas[CHB:] = soften(_crop(fr, op[1], (W, H - CHB)))
            elif mode == "game":
                canvas = soften(_crop(fr, op[0], (W, H)))
            elif mode == "gameplay":
                canvas = np.empty((H, W, 3), np.uint8)
                canvas[cam_y:cam_y + CH] = _crop(fr, op[0], (W, CH), up=True)
                canvas[game_y:game_y + GH] = soften(_crop(fr, op[1], (W, GH)))
                if div:
                    px = int(div.get("px", 8))
                    col = captions.hexrgb(div["color"])
                    canvas[max(0, seam - px // 2):seam + px - px // 2] = (col[2], col[1], col[0])
            else:
                canvas = soften(_crop(fr, op[0], (W, H)))
            pre = canvas.copy() if (rc["keep"] or rc["need_face"]) else None
            # colour tint: a strong hit that holds a moment then fades (the AI's beats, or the style's one flash)
            for p, d, col in tints:
                if p <= t < p + d:
                    k = (t - p) / d
                    al = (0.42 if pl else 0.25) * (1.0 if k < 0.5 else 1 - (k - 0.5) / 0.5)
                    canvas[:] = (canvas.astype(np.float32) * (1 - al) + np.array((col[2], col[1], col[0]), np.float32) * al).astype(np.uint8)
            if dust_lp is not None:
                for e in dust_els:
                    if e["t0"] <= t < e["t1"]:
                        env = max(0.0, min(1.0, (t - e["t0"]) / 0.4, (e["t1"] - t) / 0.4))
                        canvas = overlays.screen(canvas, rc["dust"], env * (0.6 + 0.6 * e["amount"]))
                        break
            return rc, pre, canvas

        def draw_gpu(rc):  # the same picture on the graphics card (sclip/gpu.py; tests/test_gpu_parity.py)
            from . import gpu as G
            mode, op, blur_k, t = rc["mode"], rc["op"], rc["blur_k"], rc["t"]
            fr = G.upload(rc["fr"])
            if mode == "cam":
                canvas = G.torch().empty((3, H, W), device="cuda")
                canvas[:, :CHB] = G.crop(fr, op[0], (W, CHB), up=True)
                canvas[:, CHB:] = G.soften(G.crop(fr, op[1], (W, H - CHB)), blur_k)
            elif mode == "game":
                canvas = G.soften(G.crop(fr, op[0], (W, H)), blur_k)
            elif mode == "gameplay":
                canvas = G.torch().empty((3, H, W), device="cuda")
                canvas[:, cam_y:cam_y + CH] = G.crop(fr, op[0], (W, CH), up=True)
                canvas[:, game_y:game_y + GH] = G.soften(G.crop(fr, op[1], (W, GH)), blur_k)
                if div:
                    px = int(div.get("px", 8))
                    col = captions.hexrgb(div["color"])
                    canvas[:, max(0, seam - px // 2):seam + px - px // 2] = G.torch().tensor(
                        [float(col[2]), float(col[1]), float(col[0])], device="cuda").view(3, 1, 1)
            else:
                canvas = G.soften(G.crop(fr, op[0], (W, H)), blur_k)
            pre = G.download(canvas) if (rc["keep"] or rc["need_face"]) else None
            for p, d, col in tints:
                if p <= t < p + d:
                    k = (t - p) / d
                    al = (0.42 if pl else 0.25) * (1.0 if k < 0.5 else 1 - (k - 0.5) / 0.5)
                    canvas = G.tint(canvas, al, (col[2], col[1], col[0]))
            if dust_lp is not None:
                for e in dust_els:
                    if e["t0"] <= t < e["t1"]:
                        env = max(0.0, min(1.0, (t - e["t0"]) / 0.4, (e["t1"] - t) / 0.4))
                        if rc["dust"] is not None:
                            canvas = G.screen(canvas, G.upload(rc["dust"]), env * (0.6 + 0.6 * e["amount"]))
                        break
            return rc, pre, G.download(canvas)

        gpu_state = {"on": use_gpu, "warned": False}

        def draw_any(rc):
            if gpu_state["on"]:
                try:
                    return draw_gpu(rc)
                except Exception as ex:   # out of graphics memory, driver trouble: the CPU draws the rest
                    gpu_state["on"] = False
                    if not gpu_state["warned"]:
                        gpu_state["warned"] = True
                        log(f"  graphics card drawing stopped ({str(ex)[:120]}); drawing on the CPU instead")
            return draw(rc)

        flicker = float(st.get("flicker") or 0)   # the style's steady flashing light (motion.FLICKER), 0 = none

        def graded():     # 1b. the drawn frames back in order (+ what needs the order: caption line, frozen frame)
            cap_full = None
            for rc, pre, canvas in _ordered_map(draw_any, recipes(), FRAME_WORKERS):
                if flicker:   # the style's steady flashing light (deagzzz): the picture only, under captions/text
                    canvas = cv2.convertScaleAbs(canvas, alpha=motion.flicker_gain(rc["t"], flicker))
                if rc["need_face"]:
                    cap_full = _caption_under_face(pre, W, H, float(cs.get("y_full") or 0.64))
                if rc["keep"]:
                    comp["frozen"] = pre
                yield rc["n"], rc["t"], canvas, rc["mode"], rc["seam_now"], cap_full, rc["layers"]

        # 3. faces, motion, captions, overlays -> encoder. Drawn FRAME_WORKERS frames at a time (FilmCraft's export:
        # every frame is a function of the edit and its time, so any thread can draw it): what needs the frame order
        # stays here - moving text off a face (decided on its first frame, before any later frame uses it: the frames
        # in flight are finished first), progress, the cover, and the encoder. Same code per frame: the SAME pixels.
        def compose(n, t, canvas, mode, seam_now, cap_full, layers=None):   # (workers)
            if mels:
                if mode == "gameplay":
                    panels = {"cam": (cam_y, cam_y + CH), "game": (game_y, game_y + GH)}
                elif mode == "cam":
                    panels = {"cam": (0, CHB), "game": (CHB, H)}
                else:
                    panels = {"cam": (0, H), "game": (0, H)}
                canvas = motion.camera(canvas, t, mels, panels)
            clean = None
            if layers:   # your overlay tracks over the picture, under the captions. The editor's caption-preview
                # picture leaves them out: the editor draws them live (their own track, opacity, blend)
                if preview.isOpened():
                    clean = canvas.copy()
                canvas = tracks.apply(canvas, layers)
            # captions: an action caption (*SHOCKED*) replaces speech while it shows
            cap_y = seam_now if (cs.get("y") == "seam" and mode in ("gameplay", "cam")) else int(H * (0.78 if cs.get("y") == "low" else (cap_full or float(cs.get("y_full") or 0.64))))
            beat = next((b for b in beats if b[0] <= t < b[1]), None)
            covered = beat or (cap_stop is not None and t >= cap_stop) or any(
                e["t0"] <= t < e["t0"] + e["dur"] for e in texts) or any(a0 <= t < a1 for a0, a1 in cards)
            hit = next(((txt, sty, acc, a0, a1, wat) for a0, a1, txt, sty, acc, wat in reversed(manual) if a0 <= t < a1), None)
            explicit, cue_style, cue_acc, cue_a, cue_b, cue_at = hit if hit else (None, {}, {}, 0, 0, None)
            # a block without your Text-panel look is a normal caption: it builds word by word with Claude's colours
            plain_cue = bool(hit) and not any(k in cue_style for k in ("font", "size", "color", "spacing", "line", "bold", "italic", "underline", "case", "align")) and not legacy
            if covered and explicit is None:
                explicit = next((txt for a0, a1, txt in forced if a0 <= t < a1), None)
            if any(a0 <= t < a1 for a0, a1 in cards):   # a payoff card is in the picture already: no caption over it
                explicit = None
            if explicit:
                if preview.isOpened() and clean is None:
                    clean = canvas.copy()
                    if beat:
                        draw_beat(clean, beat, t, cap_y)
                if plain_cue or (hit and not legacy and cs.get("anim") == "build"):
                    ck = ("cue-words", explicit, cue_a, cue_b, json.dumps(cue_style, sort_keys=True), json.dumps(cue_acc, sort_keys=True), json.dumps(cue_at))
                    if ck not in page_cache:   # its words where he says them (cue_word_at), else spread; colours by position
                        toks = explicit.split()
                        step, span = (cue_b - cue_a) / max(1, len(toks)), cue_b - cue_a
                        wat = cue_at if cue_at and len(cue_at) == len(toks) else [[k / len(toks), (k + 1) / len(toks)] for k in range(len(toks))]
                        page_cache[ck] = [{"t": captions.clean_word(tk) or tk, "w": tk, "s": cue_a + wat[k][0] * span, "e": cue_a + wat[k][1] * span,
                                           "color": cue_acc.get(str(k)),   # already resolved (cue_colors)
                                           "emph": False} for k, tk in enumerate(toks)]
                    pw_cue = page_cache[ck]
                    yy = int(H * cue_style["y"]) if cue_style.get("y") else cap_y
                    if cs.get("anim") == "build":
                        blend_build_page(canvas, yy, pw_cue, cue_a, cue_b, t, cue_caption_style(cs, cue_style))
                    else:
                        lay = caption_layer(pw_cue, -1)
                        if lay is not None:
                            captions.blend(canvas, lay, 0, yy - lay[1].shape[0] // 2)
                    explicit = None   # drawn
                key = ("manual-caption", explicit, json.dumps(cue_style, sort_keys=True))
                if explicit and key not in page_cache:
                    tokens = explicit.split()
                    if legacy and not cue_style:
                        img = captions.draw_page([{"t": token} for token in tokens], -1, dict(look, caption_style=legacy), W)
                    else:
                        c2 = cue_caption_style(cs, cue_style)
                        case_ = c2.get("case")
                        img = captions.draw_styled([captions.style_case(token, case_) for token in tokens], -1, c2, W,
                                                   colors={int(k): c for k, c in cue_acc.items()})   # as the live preview draws it
                    page_cache[key] = captions.to_bgra(img)
                lay = page_cache.get(key) if explicit else None
                if lay is not None:
                    yy = int(H * cue_style["y"]) if cue_style.get("y") else cap_y
                    captions.blend(canvas, lay, 0, yy - lay[1].shape[0] // 2)
            elif beat:
                draw_beat(canvas, beat, t, cap_y)
            elif cap_stop is not None and t >= cap_stop:
                pass   # the ending (whip into the drop onwards) carries no speech captions, like the reference
            elif not any(e["type"] in ("text", "payoff") and e["t0"] <= t < e["t0"] + e["dur"] for e in mels):   # an animated word / card replaces the caption
                for (ps, pe, pw) in pages:
                    if ps - 0.05 <= t < pe and cs.get("anim") == "build" and not legacy:
                        if cap_stop is not None and pe > cap_stop:   # the last caption is gone (blurred out) before the ending
                            pe = cap_stop
                            if t >= pe:
                                break
                        if preview.isOpened() and clean is None:
                            clean = canvas.copy()
                        blend_build_page(canvas, cap_y, pw, ps, pe, t)
                        break
                    if ps - 0.05 <= t < pe:
                        act = max([i for i, w in enumerate(pw) if w["s"] <= t + 0.03] or [0])
                        lay = caption_layer(pw, act)
                        if lay:
                            if preview.isOpened() and clean is None:
                                clean = canvas.copy()
                            captions.blend(canvas, lay, 0, cap_y - lay[1].shape[0] // 2)
                        break
            if preview.isOpened() and clean is None and any(e["t0"] <= t < e["t0"] + e["dur"] for e in live_texts):
                clean = canvas.copy()
            canvas = finish_frame(canvas, t, mode, non_text_overlays if explicit else mels)
            if preview.isOpened():
                clean = canvas if clean is None else finish_frame(clean, t, mode, preview_els)
            return n, t, canvas, (clean if preview.isOpened() else None)

        def to_place(t):   # text / emoji whose first frame is this one: placed off the faces (in order)
            return [e for e in mels if e["type"] in ("text", "emoji") and "placed" not in e
                    and e.get("place_at", e["t0"]) <= t < e["t0"] + e["dur"]]

        def emit(fut):
            nonlocal cover, drawn
            n, t, canvas, clean = fut.result()
            if n % (fps // 2) == 0:
                brightness.append(float(canvas.mean()))
            if cover is None and t >= peak_t:
                cover = canvas.copy()
            frames_out.put(canvas, clean)
            drawn = n + 1

        from collections import deque
        from concurrent.futures import ThreadPoolExecutor
        job, hook = getattr(LOW, "job", None), get_log_hook()

        def init():
            set_log_hook(hook)
            if job is not None:
                job.enter()
        drawn = 0
        pool, flight = ThreadPoolExecutor(max_workers=FRAME_WORKERS, initializer=init), deque()
        try:
            for n, t, canvas, mode, seam_now, cap_full, layers in _stage(graded()):
                if getattr(RUN, "abort", None) is not None and RUN.abort.is_set():
                    raise Stopped("background export replaced")   # you changed the draft again
                if job is not None:
                    job.tick()
                if n % 30 == 0 and getattr(RUN, "progress", None):
                    RUN.progress(n / max(1.0, out_dur * fps))
                # placement is decided on the clean picture, before flashes / blurs, and never changes after
                placing = to_place(t) if mels else []
                if placing:
                    while flight:   # earlier frames are drawn with the old position, as before
                        emit(flight.popleft())
                for e in placing:   # an overlay that would sit on a face moves just below it (checked on its first frame)
                    e["placed"] = True
                    if not e.get("on_line"):   # text pinned to the white line stays in the middle
                        _off_face(canvas, e, W, H)
                    for g in mels:   # the big see-through heart follows its small heart
                        if g.get("ghost_of") is e:
                            g["pos"] = list(e["pos"])
                flight.append(pool.submit(_ticked, job, compose, n, t, canvas, mode, seam_now, cap_full, layers))
                if len(flight) >= 2 * FRAME_WORKERS:
                    emit(flight.popleft())
            while flight:
                emit(flight.popleft())
        finally:
            for f in flight:
                f.cancel()
            pool.shutdown(wait=True)
        n = drawn
        if punchline and comp["frozen"] is not None:
            ending_dust = next((e for e in ending_effects if e.get("video")), None)
            for e in ending_effects:
                if e["type"] in ("text", "emoji") and "placed" not in e:
                    _off_face(comp["frozen"], e, W, H)
                    for ghost in ending_effects:
                        if ghost.get("ghost_of") is e:
                            ghost["pos"] = list(e["pos"])
            # where the heart and title really ended up (moved off faces): the editor's ending preview draws them there
            shown = {e["type"]: [round(float(v), 3) for v in e["pos"]] for e in ending_effects
                     if e["type"] in ("text", "emoji") and "ghost_of" not in e and e.get("pos")}
            punchline["shown"] = {"heart": shown.get("emoji"), "title": shown.get("text")}
            frozen = comp["frozen"]

            def layers():   # the overlay tracks / dust videos are read in order, one frame each, as before
                for k in range(n, main_frames + ending_frames):
                    g = track_frames.next(k / fps) if track_frames else None
                    d = dust_lp.next() if (k >= main_frames and ending_dust is not None) else None
                    yield k, g, d

            def ending_frame(item):   # every ending frame stands alone: drawn on several threads at once
                k, g, d = item
                t = k / fps
                canvas = frozen.copy()
                if g:   # the overlay tracks sit on the held picture (graded and jolted with it, as the grain was)
                    canvas = tracks.apply(canvas, g)
                if k >= main_frames:
                    if d is not None:
                        env = max(0.0, min(1.0, (t - main_dur) / 0.4, (out_dur - t) / 0.4))
                        canvas = overlays.screen(canvas, d, env * (0.6 + 0.6 * ending_dust["amount"]))
                    canvas = motion.camera(canvas, t, ending_effects)
                    canvas = finish_ending(canvas, t, mode)
                return canvas

            for canvas in _ordered_map(ending_frame, layers(), ENDING_WORKERS):
                frames_out.put(canvas, canvas if preview.isOpened() else None)
                n += 1
    except BrokenPipeError:
        pass
    finally:
        if "frames_out" in locals():
            frames_out.close()   # every queued frame is written before the encoder is closed
        preview.release()
        track_frames.close()
        if dust_lp is not None:
            dust_lp.close()
        reader.stdout.close()
        reader.wait()
        try:
            writer.stdin.close()
        except BrokenPipeError:
            pass
        err = writer.stderr.read().decode("utf-8", "replace")
        writer.wait()
        forget(reader)
        forget(writer)
    if CANCEL.is_set():
        out.unlink(missing_ok=True)
        raise Stopped("stopped by you")
    if writer.returncode != 0 or n == 0:
        raise RuntimeError("encode failed: " + err.strip()[-300:])

    short.pop("audio_stems", None)
    short.pop("stems_gain_db", None)
    short.pop("stems_gain_end_db", None)
    music_wav = Path(encode_dir.name) / "music.wav"
    fx_wav = music_wav.with_name("fx.wav")
    if has_audio and (fx_wav.is_file() or (punchline and music_wav.is_file()) or tracks_wav):   # (your audio tracks
        # too: the editor plays them from their own files, so its talking must not have them baked in)
        # the editor plays each sound on its own track (user asked): the talking (stream), the ending's music, and
        # the sound effects - so the music belongs to the ending and the effects never sit inside the clip audio.
        # The exported video still has them all mixed.
        try:
            stream_in = ["-i", str(voices)] if voices else ["-ss", f"{a:.3f}", "-t", f"{dur:.3f}", "-i", str(src)]
            stems = {"stream": f"{name}.stream.m4a"}
            run([config.need("ffmpeg"), "-y", "-v", "error", *stream_in,
                 "-filter_complex", stem_graph, "-map", "[aout]", "-c:a", "aac", "-b:a", "160k", "-t", f"{n / fps:.3f}",
                 str(out_dir / stems["stream"])], timeout=300)
            if punchline and music_wav.is_file():
                stems["music"] = f"{name}.music.m4a"
                run([config.need("ffmpeg"), "-y", "-v", "error", "-i", str(music_wav), "-t", f"{n / fps:.3f}",
                     "-c:a", "aac", "-b:a", "160k", str(out_dir / stems["music"])], timeout=120)
            # the music and effects stems are written BEFORE the export's loudness step (loudnorm over the whole
            # mix): the editor plays them that much louder, or the music sounds far too low. loudnorm is dynamic:
            # measured +14 dB under the talking but +19 dB on the ending (music alone), so both are kept.
            if bed_path and norm != "anull":
                def lufs(args):
                    r = run([config.need("ffmpeg"), "-nostdin", "-hide_banner", *args, "-f", "null", "-"], check=False, timeout=300)
                    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr or "")
                    return float(found[-1]) if found else None
                def gain(t0, t1):   # the export's mix (without your audio tracks) vs the same mix before loudnorm
                    trim = f"atrim=start={t0:.3f}:end={t1:.3f},asetpts=PTS-STARTPTS,"
                    final = lufs([*stream_in, "-i", str(bed_path), "-filter_complex", mixed_graph.replace("{trim}", trim),
                                  "-map", "[aout]"])
                    before = lufs([*stream_in, "-i", str(bed_path), "-filter_complex", pre_graph.replace("{trim}", trim),
                                   "-map", "[aout]"])
                    if final is not None and before is not None and final > -70 and before > -70:
                        return round(max(-12.0, min(30.0, final - before)), 2)
                    return None
                total = n / fps
                split = main_dur if punchline and 1 < main_dur < total - 0.3 else total
                g_main = gain(0, split)
                if g_main is not None:
                    short["stems_gain_db"] = g_main
                    g_end = gain(split, total) if split < total else None
                    short["stems_gain_end_db"] = g_end if g_end is not None else g_main
            else:
                short["stems_gain_db"] = short["stems_gain_end_db"] = 0.0
            if fx_wav.is_file():
                stems["sfx"] = f"{name}.sfx.m4a"
                run([config.need("ffmpeg"), "-y", "-v", "error", "-i", str(fx_wav), "-t", f"{n / fps:.3f}",
                     "-c:a", "aac", "-b:a", "160k", str(out_dir / stems["sfx"])], timeout=120)
            short["audio_stems"] = stems
        except Exception as ex:
            log(f"  separate audio tracks skipped for {name}: {str(ex)[:120]}")
    if has_audio and not punchline:
        apply_audio_offset(short, out, Path(encode_dir.name), n / fps)
    else:
        short.pop("audio_original", None)
    short.pop("caption_preview", None)
    short["tracks_live"] = True   # the caption preview below has no overlay-track items: the editor draws them live
    short["texts_live"] = True    # ... nor the pack's text presets; where and how long each one was drawn:
    short["preset_texts"] = [{"at": e["at"], "t0": round(e["t0"], 4), "dur": round(e["dur"], 4), "pos": [round(float(v), 4) for v in e["pos"]],
                              "text": e["text"], "look": e["look"]} for e in live_texts]
    if preview_file.is_file() and abs((ffprobe_duration(preview_file) or 0) - n / fps) < .1:
        preview_file.replace(out_dir / preview_file.name)
        short["caption_preview"] = preview_file.name
    encode_dir.cleanup()

    # 6. cover, post text, quality check
    if cover is not None:
        cv2.imwrite(str(out_dir / f"{name}_cover.jpg"), cover, [cv2.IMWRITE_JPEG_QUALITY, 88])
    qc = quality(n / fps, brightness, info, layout)
    qc = with_audio_check(qc, out, n / fps)
    if st.get("fixed_layout") and layout != "stack" and not no_game and reg is None and short.get("layout_choice") != "full":
        # Claude couldn't look and the face detector found no cam: say so instead of quietly shipping gameplay only
        # (when Claude looked and saw no facecam, the clip on its own is the intended result)
        qc["notes"].append("no facecam found, so this shows gameplay only: export again when Claude is available, "
                          "or pick Gameplay in the editor's Layout")
        qc["level"] = "WARN" if qc["level"] == "PASS" else qc["level"]
        log(f"  {name}: WARNING no facecam found - wholesome shows gameplay only")
    credit = short.get("channel") or ""
    src_link = short.get("url", "") if str(short.get("url", "")).startswith("http") else ""
    post = f"{short.get('title', '')}\n\n{short.get('hashtags', '')}\n\n" + (f"Credit: {credit}" + (f" ({src_link})" if src_link else "") + "\n" if credit else "")
    (out_dir / f"{name}.txt").write_text(post, encoding="utf-8")
    short.pop("music_used", None)
    short.pop("punchline", None)
    if punchline:
        short["punchline"] = punchline
    if song:
        # "at" = the ending start (as before); "drop" = where the song's drop actually landed
        short["music_used"] = {"track": song[0].name, "chorus": song[1],
                               "at": round(punchline["at"] if punchline else song[2], 2), "drop": round(song[2], 2)}
    short = dict(short, file=out.name, cover=f"{name}_cover.jpg", duration=round(n / fps, 4 if punchline else 1), layout=layout, fps=fps,
                 layout_why=info.get("why", ""), qc=qc, look=dict(look, style=style_id), style=style_id, segments=segments, cuts=cuts,
                 canvas=[W, H])
    if style_id == "wholesome":
        short["wholesome_version"] = wholesome.VERSION
    config.write_json(out_dir / f"{name}.json", short)
    return short


PREVIEW_TEXT = {"clean": ["turbulence"], "punch": ["WAIT"], "hype": ["RONALDO"], "glow": ["OH", "MY", "GOSH"],
                "classic": ["WHEN", "I", "JUMP", "ON", "THIS", "BLOCK"], "wholesome": ["LET'S", "PLAY", "FOOTBALL"],
                "deagzzz": ["I", "WANT", "TO", "ACCEPT"]}


def divider(st, short):
    """The line between the facecam and the gameplay: the style's, in the clip's own colour if you picked one
    (clip field `line_color`, editor: Line next to Cam on top)."""
    div = st.get("divider")
    lc = str(short.get("line_color") or "").lstrip("#")
    return {**div, "color": lc.upper()} if div and len(lc) == 6 else div


def cue_word_at(cue, src_words=None):
    """Where each word of a caption block falls in it: [from, to] as shares (0-1) of the block, so its words follow
    his voice when you move or stretch the block (user: one kind of caption, not "red" lines and "orange" blocks whose
    words were spread evenly). The block's own `at` (kept from the line it was made from); else worked out from the
    transcript words it was made from (they are marked `moved`; blocks made before `at` existed); else None = spread
    evenly (a caption you typed yourself, with no voice under it)."""
    words = str(cue.get("w") or "").split()
    n = len(words)
    at = cue.get("at")
    if isinstance(at, list) and len(at) == n and all(isinstance(x, (list, tuple)) and len(x) == 2 for x in at):
        return [[float(x[0]), float(x[1])] for x in at]
    if not n or not src_words:
        return None
    norm = lambda t: re.sub(r"[^a-z0-9']", "", str(t).lower())
    runs, run = [], []   # words that left the automatic captions for a block, in order
    for w in src_words:
        if w.get("moved"):
            if run and float(w["s"]) - float(run[-1]["e"]) > 1.0:
                runs.append(run)
                run = []
            run.append(w)
        elif run:
            runs.append(run)
            run = []
    if run:
        runs.append(run)
    want, best = [norm(t) for t in words], None
    for r in runs:
        parts = []   # (token, s, e): a word typed as several shares its time
        for w in r:
            ts = str(w.get("original") or w.get("w") or "").split()
            step = (float(w["e"]) - float(w["s"])) / max(1, len(ts))
            parts += [(t, float(w["s"]) + k * step, float(w["s"]) + (k + 1) * step) for k, t in enumerate(ts)]
        for i in range(0, max(0, len(parts) - n) + 1):
            win = parts[i:i + n]
            if len(win) < n:
                break
            score = sum(norm(t) == x for (t, _, _), x in zip(win, want)) / n
            if score >= 0.5 and (best is None or score > best[0]):
                best = (score, win)
    if best is None:
        return None
    win = best[1]
    a0, span = win[0][1], max(1e-3, win[-1][2] - win[0][1])
    return [[round((s0 - a0) / span, 3), round((e0 - a0) / span, 3)] for _, s0, e0 in win]


def cue_accent(cue, marks, src_words=None):
    """{word index: colour} for a caption block: the colours it remembers; else each of Claude's marks inside the
    block's time finds the transcript word it lands on (as render does) and the same word in the block's text gets it
    (blocks made before blocks remembered their colours)."""
    if cue.get("accent"):
        return dict(cue["accent"])
    s0, e0 = float(cue.get("s") or 0), float(cue.get("e") or 0)
    toks = [re.sub(r"[^a-z0-9']", "", t.lower()) for t in str(cue.get("w") or "").split()]
    if not toks or e0 <= s0:
        return {}
    out = {}
    for m in marks or []:
        at = float(m["at"])
        if not s0 - 0.25 <= at < e0:
            continue
        cand = [w for w in (src_words or []) if float(w["s"]) - 0.2 <= at <= float(w["e"]) + 0.1]
        if not cand:
            continue
        w = min(cand, key=lambda w: (not (float(w["s"]) <= at < float(w["e"])), abs(float(w["s"]) - at)))
        said = re.sub(r"[^a-z0-9']", "", str(w.get("original") or w["w"]).lower())
        k = next((i for i, t in enumerate(toks) if t == said and str(i) not in out), None)
        if k is not None:
            out[str(k)] = m["color"]
    return out


def cue_colors(acc, mine, n, pl, style_id, cs):
    """{word index: colour} for a caption block: Claude's accents (in the wholesome style the style's own
    highlight until you edit the plan, like normal captions) and the accents you picked in the Text panel, which win
    ("" = you took the accent off)."""
    out = {}
    for k, c in (acc or {}).items():
        if str(k).isdigit() and int(k) < n and c:
            out[int(k)] = c if (pl.get("edited") or style_id != "wholesome") else cs.get("emph") or c
    for k, c in (mine or {}).items():
        if str(k).isdigit() and int(k) < n and isinstance(c, str):
            if c:
                out[int(k)] = c
            else:
                out.pop(int(k), None)
    return out


def caption_spec(short):
    """The clip's caption look exactly as render() builds it (style + your editor changes)."""
    name = short.get("style")
    st = styles.get((short.get("plan") or {}).get("style") if name == "auto" else name)
    cs = dict(st["caption"])
    if short.get("words_per_page"):
        cs["words"] = int(short["words_per_page"])
    if short.get("caption_size"):
        cs["size"] = int(cs["size"] * float(short["caption_size"]))
    if short.get("font"):
        cs["font"] = captions.picked_font(short["font"], cs.get("font"))
        cs["emph_font"] = cs["font"]
    if short.get("caption_color"):
        cs["color"] = short["caption_color"]
    if short.get("highlight_color"):
        cs["emph"] = short["highlight_color"]
    return cs, next(k for k, v in styles.STYLES.items() if v is st)


def cue_caption_style(cs, cue_style):
    cs = dict(cs)
    if cue_style:   # a caption block you styled in the Text panel
        if cue_style.get("font"):
            cs["font"] = captions.picked_font(cue_style["font"], cs.get("font")); cs.pop("emph_font", None)
        if cue_style.get("size"):
            cs["size"] = int(cs["size"] * float(cue_style["size"]))
        if cue_style.get("color"):
            cs["color"] = cue_style["color"]
        if "spacing" in cue_style:
            cs["tracking"] = cue_style["spacing"]
        if cue_style.get("line"):
            cs["leading"] = cue_style["line"]
        for k in ("bold", "italic", "underline", "align"):
            if k in cue_style:
                cs[k] = cue_style[k]
        cs["case"] = cue_style.get("case") or cs.get("case")
    return cs


def caption_png(short, words, upto=None, cue_style=None, changes=None, with_cells=False):
    """One caption page for the editor's live preview, as PNG bytes, drawn like render() draws it: the clip's font,
    glow, Claude's word colours, the word-by-word build (upto = words shown so far) and a caption block's own style.
    words = [{"w": text, "s": source start, "e": source end}]. The picture's vertical middle is where the caption
    line sits (cap_y), so the editor centres it on that line. Returns None for nothing to draw."""
    import io
    short = dict(short, **{k: v for k, v in (changes or {}).items() if k in ("font", "caption_size", "caption_color", "words_per_page")})
    cs, style_id = caption_spec(short)
    W = int((short.get("canvas") or styles.get(short.get("style"))["canvas"])[0])
    pl = short.get("plan") or {}
    ai_cols = pl.get("colors") or []
    case = cs.get("case")
    cue_acc = (cue_style or {}).get("accent") or (cue_accent({"s": (cue_style or {}).get("src", [0, 0])[0], "e": (cue_style or {}).get("src", [0, 0])[1],
                                                              "w": " ".join(str(w.get("w") or "") for w in words)}, ai_cols, short.get("words_src")) if cue_style else {})
    cue_mine = (cue_style or {}).get("accent_you") if isinstance((cue_style or {}).get("accent_you"), dict) else None
    if cue_style and not any(k in cue_style for k in ("font", "size", "color", "spacing", "line", "bold", "italic", "underline", "case", "align")):
        cue_style = None   # a plain block (no look of its own): drawn exactly like a normal caption
    cs = cue_caption_style(cs, cue_style)
    case = cs.get("case")
    text = [captions.style_case(captions.clean_word(str(w.get("w") or "")) or str(w.get("w") or ""), case) for w in words]
    keep = [i for i, t in enumerate(text) if t]
    text = [text[i] for i in keep]
    words = [words[i] for i in keep]
    if not text:
        return None
    colors = {}
    if cue_acc or cue_mine:   # a caption block: Claude's coloured words and yours, by position
        colors = cue_colors(cue_acc, cue_mine, len(words), pl, style_id, cs)
    elif not cue_style:
        kws = {k.upper().strip("!?.,") for k in (short.get("keywords") or [])}
        n_emph = 0
        for m in ai_cols:   # each of Claude's colour marks goes to ONE word: the one it lands in (as render does)
            at = float(m["at"])
            cand = [i for i, w in enumerate(words) if float(w["s"]) - 0.2 <= at <= float(w["e"]) + 0.1]
            if cand:
                i = min(cand, key=lambda i: (not (float(words[i]["s"]) <= at < float(words[i]["e"])), abs(float(words[i]["s"]) - at)))
                colors[i] = m["color"] if (pl.get("edited") or style_id != "wholesome") else cs.get("emph") or m["color"]
        for i, w in enumerate(words):   # the accents you picked in the Text panel win ("" = none), as render does
            if isinstance(w.get("c"), str):
                if w["c"]:
                    colors[i] = w["c"]
                else:
                    colors.pop(i, None)
        for i, w in enumerate(words):
            if i in colors or isinstance(w.get("c"), str):
                continue
            if not ai_cols and cs.get("emph") and ((cs.get("keywords") and str(w["w"]).upper().strip("!?.,") in kws) or str(w["w"]).endswith("!")):
                n_emph += 1
                colors[i] = (cs.get("emph2") if n_emph % 2 == 0 else None) or cs["emph"]
    build = cs.get("anim") == "build"
    info = {}
    img = captions.draw_styled(text, -1, cs, W, colors=colors, info=info)
    if img is None:
        return None
    if build and upto is not None and not with_cells:   # only the words said so far (each with its own halo)
        img = Image.new("RGBA", img.size, (0, 0, 0, 0))
        for i in range(min(len(text), max(0, int(upto)))):
            part = captions.draw_styled(text, -1, cs, W, colors=colors, word_index=i)
            if part is not None:
                img.alpha_composite(part)
    mid = info.get("cap_mid", img.height / 2) if build else img.height / 2   # where render puts the caption line
    half = int(max(mid, img.height - mid)) + 1   # pad so the caption line is the picture's middle
    off = int(half - mid)
    out = Image.new("RGBA", (W, half * 2), (0, 0, 0, 0))
    out.alpha_composite(img, (0, off))
    buf = io.BytesIO()
    out.save(buf, "PNG", optimize=False, compress_level=1)
    if not with_cells:
        return buf.getvalue()
    cells = [[c[0], c[1] + off, c[2], c[3] + off, c[4]] for c in info.get("cells") or []]
    return {"png": buf.getvalue(), "cells": cells if build else [], "w": W, "h": half * 2}


def style_preview(style_id, out_path, width=360):
    """The style picker's card: one real frame from a downloaded moment, laid out the way the style lays it out,
    with the style's real caption drawn by the same code as the clips (so the card is exactly what you get)."""
    st = styles.get(style_id)
    W, H = st["canvas"]
    CH = int(round(H * st["cam_frac"] / 2)) * 2
    GH = H - CH
    vids = sorted((config.WORKSPACE / "cache").glob("*.mp4"), key=lambda p: -p.stat().st_size)
    canvas = None
    for v in vids[:4]:
        try:
            dur = ffprobe_duration(v)
            info = analyse(v, min(2.0, dur / 3), min(dur, 7.0))
            if info.get("layout") != "stack":
                continue
            cap = cv2.VideoCapture(str(v))
            cap.set(cv2.CAP_PROP_POS_MSEC, min(3.0, dur / 2) * 1000)
            ok, fr = cap.read()
            cap.release()
            if not ok:
                continue
            fh, fw = fr.shape[:2]
            cx, cy, cw, ch = cam_crop(info, W / CH)
            gx, gy, gw, gh = game_crop(info, W / GH)
            cam = cv2.resize(fr[cy:cy + ch, cx:cx + cw], (W, CH), interpolation=cv2.INTER_AREA)
            game = cv2.resize(fr[gy:gy + gh, gx:gx + gw], (W, GH), interpolation=cv2.INTER_AREA)
            canvas = np.empty((H, W, 3), np.uint8)
            bottom = st["cam_pos"] == "bottom"
            canvas[(GH if bottom else 0):(GH if bottom else 0) + CH] = cam
            canvas[(0 if bottom else CH):(0 if bottom else CH) + GH] = game
            break
        except Exception:
            continue
    if canvas is None:   # nothing downloaded yet: neutral two-tone background
        canvas = np.zeros((H, W, 3), np.uint8)
        canvas[:CH] = (70, 50, 60)
        canvas[CH:] = (60, 90, 70)
    seam = (H - CH) if st["cam_pos"] == "bottom" else CH
    if st.get("divider"):
        px, col = int(st["divider"]["px"]), captions.hexrgb(st["divider"]["color"])
        canvas[seam - px // 2:seam + px - px // 2] = (col[2], col[1], col[0])
    cs = st["caption"]
    words = PREVIEW_TEXT.get(style_id, ["WAIT"])
    colors = {2: cs["emph"], 3: cs["emph"], 4: cs["emph"]} if style_id == "classic" else None
    if style_id == "wholesome":
        colors = {2: cs["emph"]}
    elif style_id == "deagzzz":
        colors = {3: "FF3B3B"}   # the ref's "I WANT TO ACCEPT", ACCEPT in neon red
    img = captions.draw_styled([captions.style_case(w, cs["case"]) for w in words], 0, cs, W, colors=colors)
    cap_y = seam if cs.get("y") == "seam" else int(H * 0.78)
    lay = captions.to_bgra(img)
    captions.blend(canvas, lay, 0, cap_y - lay[1].shape[0] // 2)
    if st["hook"].get("mode", "none") != "none":
        hook = captions.to_bgra(captions.draw_hook_box("GTA 6 MAKES FLYING THROUGH CLOUDS TERRIFYING", st["hook"], W))
        captions.blend(canvas, hook, 0, seam - hook[1].shape[0] // 2)
    small = cv2.resize(canvas, (width, int(H * width / W)), interpolation=cv2.INTER_AREA)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), small, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return out_path


@lru_cache(maxsize=256)
def audio_check(path, modified, duration):
    """Measure the finished audio. The timestamp invalidates the cache for a replaced file."""
    from .util import has_stream
    if not has_stream(path, "audio"):
        return "No audio track", "FAIL"
    result = run([config.need("ffmpeg"), "-hide_banner", "-nostats", "-i", path, "-map", "0:a:0",
                  "-af", "silencedetect=noise=-50dB:d=0.25", "-f", "null", "-"], check=False)
    if result.returncode:
        return "Audio check unavailable", "WARN"
    seconds = sum(float(v) for v in re.findall(r"silence_duration: ([\d.eE+-]+)", result.stderr))
    fraction = min(1, seconds / max(.01, duration))
    if fraction > .65:
        return f"Audio below −50 dB for {fraction:.0%} of the clip", "FAIL" if fraction > .9 else "WARN"
    return None, "PASS"


def with_audio_check(qc, path, duration):
    note, audio_level = audio_check(path, path.stat().st_mtime_ns, duration)
    notes = list(qc.get("notes") or [])
    if note:
        notes.append(note)
    levels = ("PASS", "WARN", "FAIL")
    return {"notes": notes, "level": max((qc["level"], audio_level), key=levels.index)}


def saved_quality(short, path):
    qc = short.get("qc") or {}
    notes = qc.get("notes") or []
    remaining = [v for v in notes if not re.fullmatch(r"silence \d+%", v)]
    if len(remaining) == len(notes):
        return qc
    # Older versions called uncaptained time silence. Preserve their other checks.
    level = "FAIL" if any(v.startswith("only ") for v in remaining) else ("WARN" if remaining else "PASS")
    return with_audio_check({"level": level, "notes": remaining}, path, float(short.get("duration") or .01))


def quality(secs, brightness, info, layout):
    notes, level = [], "PASS"
    def warn(msg, fail=False):
        nonlocal level
        notes.append(msg)
        if fail:
            level = "FAIL"
        elif level == "PASS":
            level = "WARN"
    if secs < 6:
        warn(f"only {secs:.0f} s long", fail=True)
    if brightness and np.mean(brightness[:2]) < 18:
        warn("opens on a black frame")
    if brightness and min(brightness) < 8:
        warn("has black frames")
    if layout == "stack" and info.get("face_ratio", 1) < 0.5:
        warn("face not visible half the time")
    return {"level": level, "notes": notes}
