"""The review app: a small web server that only listens on this Mac (127.0.0.1) and serves the UI in app/static.
No updater, no analytics, no outside calls except the ones you trigger (downloads, your AI tool)."""
import base64
import datetime
import json
import mimetypes
import os
import re
import shutil
import tempfile
import threading
import time
import traceback
import uuid
import webbrowser
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from sclip import ai, autopilot, cleanup, config, exporting, guard, overlays, pick, pipeline, render, sources, styles, tracks, voice
from sclip import ending as wholesome
from sclip.util import run, CANCEL, Stopped, log, set_log_hook, slug, stop_all

STATIC = Path(__file__).resolve().parent / "static"
LANDING = Path(__file__).resolve().parent.parent / "landing"   # Framova's landing page, served at /landingpage/
PORT = 8765
JOBS = {}
JOB_LOCK = threading.Lock()
STATE_LOCK = threading.Lock()
CAPTION_CACHE = {}   # editor live-caption pictures
FILM_FRAMES = 80   # thumbnails in a timeline strip picture (app.js FILM_FRAMES must match)
PREVIEW_LOCK = threading.Lock()
PRESET_CACHE, PRESET_LOCK = {}, threading.Lock()   # the editor's live text presets (preset_sheet), newest last
_PRESET_POOL = None
_PRESET_PROCS, _PRESET_PROCS_LOCK = None, threading.Lock()


def _preset_procs():
    """Processes that draw a preset's animation frames (sclip/preset_cells.py): one frame each, on every core."""
    global _PRESET_PROCS
    with _PRESET_PROCS_LOCK:
        if _PRESET_PROCS is None:
            import multiprocessing
            from concurrent.futures import ProcessPoolExecutor
            n = max(2, min(8, (os.cpu_count() or 4) - 1))
            _PRESET_PROCS = ProcessPoolExecutor(max_workers=n, mp_context=multiprocessing.get_context("spawn"))
        return _PRESET_PROCS


def _preset_cells_sheet(look, text, color, size, dur, rot, W, H, fps, times, k):
    """preset_sheet's animation drawn in processes, the same pixels (each frame shrunk on its own k-pixel grid).
    None if the processes fail (the threads draw it then)."""
    global _PRESET_PROCS
    import cv2
    import numpy as np
    from sclip import preset_cells
    try:
        pool = _preset_procs()
        got = [f.result() for f in [pool.submit(preset_cells.frame_cells, look, text, lt, dur, size, W, color, rot, k)
                                    for lt in times]]
    except Exception as e:   # a broken pool (a worker killed): start a new one next time
        print(f"  preset processes failed ({e}); drawing on threads", flush=True)
        with _PRESET_PROCS_LOCK:
            _PRESET_PROCS = None
        return None
    out = {}
    for qx in (0, 1):
        for qy in (0, 1):
            cells = [c[(qx, qy)] for _, c in got]
            x0 = min(ax for ax, _, _ in cells); y0 = min(ay for _, ay, _ in cells)
            x1 = max(ax + a.shape[1] * k for ax, _, a in cells); y1 = max(ay + a.shape[0] * k for _, ay, a in cells)
            cw, ch = (x1 - x0) // k, (y1 - y0) // k
            cols = max(1, min(len(cells), int(np.ceil(np.sqrt(len(cells) * ch / cw)))))
            rows = int(np.ceil(len(cells) / cols))
            sheet = np.zeros((rows * ch, cols * cw, 4), np.uint8)
            for i, (ax, ay, a) in enumerate(cells):
                r, c = divmod(i, cols)
                tx, ty = c * cw + (ax - x0) // k, r * ch + (ay - y0) // k
                sheet[ty:ty + a.shape[0], tx:tx + a.shape[1]] = a
            mask = np.zeros_like(sheet)
            mask[..., 3] = sheet[..., 3]
            url = lambda a: "data:image/png;base64," + base64.b64encode(cv2.imencode(".png", a)[1].tobytes()).decode()
            out[(qx, qy)] = {"fps": fps, "n": len(cells), "cols": cols, "rows": rows, "dx": x0 / W, "dy": y0 / H,
                             "w": (x1 - x0) / W, "h": (y1 - y0) / H,
                             "mask": url(mask), "color": url(np.ascontiguousarray(sheet[..., :3]))}
    return out


# Drawn sheets are kept on disk too (CapCut / FilmCraft keep their rendered effect frames): a preset's animation takes
# ~10-15 s to draw, and the memory cache is gone after every restart, so the editor showed only the still frame again.
# The name holds everything the pixels depend on: the sheet's own numbers + the drawing code and pack files.
PRESET_DIR = config.WORKSPACE / "cache" / "presets"
PRESET_DISK_MAX = 600 * 2**20


@lru_cache(maxsize=1)
def _preset_code():
    root = Path(__file__).resolve().parent.parent
    files = [Path(__file__), root / "sclip" / "pack.py", root / "sclip" / "preset_cells.py", root / "sclip" / "motion.py",
             root / "assets" / "pack" / "poori.json"]
    return [(f.name, f.stat().st_size, int(f.stat().st_mtime)) for f in files if f.exists()]


def _preset_disk(key):
    import hashlib
    return PRESET_DIR / (hashlib.sha1(repr((key, _preset_code())).encode()).hexdigest() + ".json")


def _preset_save(path, out):
    """Write a drawn sheet (all four parities) and keep the folder under PRESET_DISK_MAX, oldest use out first."""
    try:
        PRESET_DIR.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({f"{qx}{qy}": v for (qx, qy), v in out.items()}))
        os.replace(tmp, path)
        files = sorted(PRESET_DIR.glob("*.json"), key=lambda f: f.stat().st_mtime)
        total = sum(f.stat().st_size for f in files)
        for f in files[:-1]:
            if total <= PRESET_DISK_MAX:
                break
            total -= f.stat().st_size
            f.unlink(missing_ok=True)
    except OSError:
        pass


def preset_sheet(look, text, color, size, dur, rot, W, H, fps, still, px, py):
    """A pack text preset as the editor draws it over the caption-preview picture: the render's own frames
    (pack.text_frame at W, turned like pack.paste, at the times motion.overlays uses), each laid in its cell exactly
    where paste puts it on the canvas and shrunk to the caption preview's 540 px (INTER_AREA) on the SAME pixel grid -
    the cell starts on a canvas pixel the shrink keeps whole, picked by the parity of the centre pixel (px, py:
    round(x) % 2, round(y) % 2). Two pictures so the browser lays them like paste (frame x (1 - alpha) + premultiplied
    colour, the glow ADDS light): `mask` = black with the alpha, `color` = the premultiplied colour on black (drawn
    plus-lighter). dx / dy = the cell's corner from the centre pixel, w / h its size (shares of the frame).
    still: one frame, the settled one (motion's e["img"], dur x 0.6). All four parities are made at once (the frames
    are the slow part, ~0.45 s each), so moving the text costs nothing."""
    global _PRESET_POOL
    import cv2
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor
    from sclip import pack
    key = (look, text, color, size, dur, rot, W, H, fps, still)
    while True:
        with PRESET_LOCK:
            got = PRESET_CACHE.get(key)
            if isinstance(got, dict):
                PRESET_CACHE[key] = PRESET_CACHE.pop(key)
                return got[(px, py)]
            if got is None:   # nobody is making it: this request does
                PRESET_CACHE[key] = busy = threading.Event()
                if _PRESET_POOL is None:
                    _PRESET_POOL = ThreadPoolExecutor(max_workers=6)
                break
        got.wait(120)   # another request is drawing the same preset
    disk = _preset_disk(key)
    try:
        out = {tuple(int(c) for c in q): v for q, v in json.loads(disk.read_text()).items()}
        os.utime(disk)   # newest use: kept longest by the size cap
    except (OSError, ValueError, TypeError):
        out = None
    if out is not None:
        with PRESET_LOCK:
            PRESET_CACHE[key] = out
            while len(PRESET_CACHE) > 16:
                PRESET_CACHE.pop(next(iter(PRESET_CACHE)))
        busy.set()
        return out[(px, py)]
    try:
        k = W // 540 if W % 540 == 0 and (H * 540) % W == 0 else 1   # the caption preview's shrink (1080 -> 540: 2)
        s = 1 / k if k > 1 else min(1.0, 540 / W)
        times = [dur * 0.6] if still else [i / fps for i in range(max(1, int(np.ceil(dur * fps - 1e-6))))]
        out = _preset_cells_sheet(look, text, color, size, dur, rot, W, H, fps, times, k) if k > 1 and len(times) > 1 else None
        if out is not None:
            _preset_save(disk, out)
            with PRESET_LOCK:
                PRESET_CACHE[key] = out
                while len(PRESET_CACHE) > 16:
                    PRESET_CACHE.pop(next(iter(PRESET_CACHE)))
            busy.set()
            return out[(px, py)]
        frames = list(_PRESET_POOL.map(lambda lt: pack.turn(pack.text_frame(look, text, lt, dur, size, W, color), rot), times))
        out = {}
        for qx in (0, 1):
            for qy in (0, 1):
                # paste: corner = round(centre - w / 2) = centre pixel - w / 2 (frames are even-sized)
                offs = [(-f.shape[1] // 2, -f.shape[0] // 2) for f in frames]
                x0 = min(o[0] for o in offs); x1 = max(o[0] + f.shape[1] for o, f in zip(offs, frames))
                y0 = min(o[1] for o in offs); y1 = max(o[1] + f.shape[0] for o, f in zip(offs, frames))
                if k > 1:   # the cell's edges on canvas pixels the shrink keeps whole
                    x0 -= (qx + x0) % k; x1 += (-(qx + x1)) % k
                    y0 -= (qy + y0) % k; y1 += (-(qy + y1)) % k
                cw, ch = max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s))
                cols = max(1, min(len(frames), int(np.ceil(np.sqrt(len(frames) * ch / cw)))))
                rows = int(np.ceil(len(frames) / cols))
                sheet = np.zeros((rows * ch, cols * cw, 4), np.float32)
                for i, (f, (ox, oy)) in enumerate(zip(frames, offs)):
                    big = np.zeros((y1 - y0, x1 - x0, 4), np.float32)
                    big[oy - y0:oy - y0 + f.shape[0], ox - x0:ox - x0 + f.shape[1]] = f
                    # a glow brighter than white (red_neon) is clipped per canvas pixel by paste, before the shrink
                    np.minimum(big[..., :3], 1.0, out=big[..., :3])
                    r, c = divmod(i, cols)
                    sheet[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] = cv2.resize(big, (cw, ch), interpolation=cv2.INTER_AREA)
                sheet = np.clip(sheet * 255 + 0.5, 0, 255).astype(np.uint8)
                mask = np.zeros_like(sheet)
                mask[..., 3] = sheet[..., 3]
                url = lambda a: "data:image/png;base64," + base64.b64encode(cv2.imencode(".png", a)[1].tobytes()).decode()
                out[(qx, qy)] = {"fps": fps, "n": len(frames), "cols": cols, "rows": rows, "dx": x0 / W, "dy": y0 / H,
                                 "w": (x1 - x0) / W, "h": (y1 - y0) / H,
                                 "mask": url(mask), "color": url(np.ascontiguousarray(sheet[..., :3]))}
    except BaseException:
        with PRESET_LOCK:
            PRESET_CACHE.pop(key, None)
        busy.set()
        raise
    _preset_save(disk, out)
    with PRESET_LOCK:
        PRESET_CACHE[key] = out
        while len(PRESET_CACHE) > 16:
            PRESET_CACHE.pop(next(iter(PRESET_CACHE)))
    busy.set()
    return out[(px, py)]


# ---------------- jobs (long work runs in a thread, the UI polls its log)
def start_job(kind, fn, *args, **meta):
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "kind": kind, "status": "running", "log": [], "started": time.time(), "result": None, "error": None, **meta}
    def hook(line):
        job["log"].append(f"{datetime.datetime.now():%H:%M:%S} {line}")
        del job["log"][:-400]
    def body():
        set_log_hook(hook)
        try:
            job["result"] = fn(*args)
            job["status"] = "done"
        except Stopped:
            job["status"], job["error"] = "stopped", "stopped by you"
            hook("Stopped. Shorts that were already finished are kept.")
        except Exception as e:
            job["status"], job["error"] = "failed", str(e)[:500]
            hook("FAILED: " + str(e)[:500])
            traceback.print_exc()
    with JOB_LOCK:
        fresh_start()
        JOBS[jid] = job
    threading.Thread(target=body, daemon=True).start()
    return job


def fresh_start():
    """A new piece of work after 'Stop everything': lift the stop, unless something is still winding down."""
    if CANCEL.is_set() and not any(j["status"] == "running" for j in JOBS.values()):
        CANCEL.clear()


def stop_everything():
    print("Stop all requested", flush=True)
    running = [j for j in JOBS.values() if j["status"] == "running"]
    killed = stop_all()
    deadline = time.time() + 8   # let the job threads notice and finish cleaning up
    while time.time() < deadline and any(j["status"] == "running" for j in running):
        time.sleep(0.3)
    for j in running:
        if j["status"] == "running":
            j["status"], j["error"] = "stopped", "stopped by you"
    if not any(j["status"] == "running" for j in JOBS.values()):
        CANCEL.clear()   # everything has stopped: don't leave later work (status checks, new runs) stuck
    return {"jobs": len(running), "programs": killed}


def job_view(j, full=False):
    v = {k: j[k] for k in ("id", "kind", "status", "started", "error") if k in j}
    v["log"] = j["log"] if full else j["log"][-6:]
    v["label"] = j.get("label", j["kind"])
    v["run"] = j.get("run")
    v["result"] = j["result"] if isinstance(j["result"], (dict, str, int)) else None
    return v


# ---------------- shorts library
def all_shorts(only_run=None):
    st = config.load_state()["shorts"]
    out = []
    for rd in ([config.RUNS / only_run] if only_run else sorted(config.RUNS.glob("*"), reverse=True)):
        if not rd.is_dir():
            continue
        for jf in sorted(rd.glob("*.json")):
            if jf.name in ("candidates.json", "picks.json", "shorts.json", "project.json"):
                continue
            d = config.read_json(jf, {})
            if not d.get("file") or not (rd / d["file"]).exists():
                continue
            key = f"{rd.name}/{d['name']}"
            meta = st.get(key, {})
            out.append({
                "key": key, "run": rd.name, "name": d["name"], "file": d["file"], "cover": d.get("cover"),
                "hook": d.get("hook", ""), "title": d.get("title", ""), "hashtags": d.get("hashtags", ""), "channel": d.get("channel", ""),
                "url": d.get("url", ""), "start": d.get("start"), "end": d.get("end"), "duration": d.get("duration"),
                "score": d.get("score"), "why": d.get("why", ""), "tags": d.get("tags", []), "qc": render.saved_quality(d, rd / d["file"]),
                "layout": d.get("layout"), "layout_why": d.get("layout_why", ""), "keywords": d.get("keywords", []),
                "root": d.get("root") or d["name"], "version": d.get("version", 1), "parent": d.get("parent"),
                "look": {**(d.get("look") or {}), **{k: d[k] for k in ("caption_style", "caption_size", "flip", "font", "watermark",
                         "highlight_color", "caption_color", "hook_color", "hook_bg", "hook_mode", "words_per_page") if k in d}},
                "hook_mode": d.get("hook_mode") or styles.get(d.get("style"))["hook"].get("mode", "none"),
                "music_off": bool(d.get("music_off")), "made": jf.stat().st_mtime, "voice": d.get("voice"),
                "decision": meta.get("decision"), "scheduled": meta.get("scheduled"), "posted": meta.get("posted"),
                "grades": d.get("grades") or {}, "analysis": d.get("analysis") or d.get("why", ""),
                "rank": d.get("rank"), "segments": d.get("segments") or [], "cuts": d.get("cuts") or [], "source": d.get("source", ""),
                "source_title": d.get("source_title", ""), "text": d.get("text", ""),
                "style": d.get("style") or "clean", "beats": d.get("beats") or [], "layout_choice": d.get("layout_choice") or "auto", "canvas": d.get("canvas") or [1080, 1920], "fps": d.get("fps", 30), "av_linked": d.get("av_linked", True), "audio_offset": d.get("audio_offset", 0), "audio_mix": d.get("audio_mix", []), "audio_original": d.get("audio_original"),
                "audio_stems": d.get("audio_stems") or {},   # talking / music / sound effects: each its own editor track
                # the line between the facecam and the gameplay: your colour, else the style's (None = no line)
                "line_color": d.get("line_color"), "line": styles.get(d.get("style")).get("divider"),
                "music_used": d.get("music_used"),   # the song + drop the render mixed (the editor sees when the drop moved since)
                # your extra tracks (FilmCraft's V2.. / A2..); the default = the style's film grain on an Overlay track
                "tracks": d.get("tracks"), "tracks_default": tracks.default_tracks(d, styles.get(d.get("style"))),
                "tracks_live": bool(d.get("tracks_live")),
                # the pack's text presets aren't in the caption-preview picture: the editor draws them (presetTexts)
                "texts_live": bool(d.get("texts_live")), "preset_texts": d.get("preset_texts") or [],
                "plan": d.get("plan"), "footage_splits": d.get("footage_splits", []),
            })
    return out


# ---------------- projects (one run = one project, like OpusClip's dashboard)
def latest_clips(clips):
    latest = {}
    for clip in clips:
        key = (clip["run"], clip["root"])
        if key not in latest or clip["version"] > latest[key]["version"]:
            latest[key] = clip
    return list(latest.values())


def project_info(rd, shorts=None):
    p = config.read_json(rd / "project.json", {}) or {}
    clips = [s for s in (shorts if shorts is not None else all_shorts()) if s["run"] == rd.name]
    latest = latest_clips(clips)
    thumb = p.get("thumbnail") or (f"/media/{rd.name}/{clips[0]['cover']}" if clips and clips[0].get("cover") else "")
    running = any(j["status"] == "running" and (j.get("result_run") == rd.name or j.get("run") == rd.name) for j in JOBS.values())
    status = p.get("status") or "done"
    if status == "processing" and not running:
        status = "stopped" if p.get("step") != "Done" else "done"   # app was closed while it worked
    return {"id": rd.name, "title": p.get("title") or (clips[0]["source_title"] or clips[0]["title"] if clips else rd.name),
            "thumbnail": thumb, "created": p.get("created") or rd.stat().st_mtime, "status": status, "step": p.get("step", ""),
            "progress": p.get("progress", 100), "detail": p.get("detail", ""), "eta": p.get("eta", 0), "now": time.time(), "clips": len(latest), "duration": p.get("duration", 0),
            "source_url": p.get("source_url", "") or (clips[0]["url"] if clips else ""), "options": p.get("options", {}),
            "channel": p.get("channel", "") or (clips[0]["channel"] if clips else ""), "window": p.get("window", ""),
            "ai_warning": p.get("ai_warning", ""), "guard_note": p.get("guard_note", "")}


def projects():
    sh = all_shorts()
    out = [project_info(rd, sh) for rd in config.RUNS.glob("*") if rd.is_dir()]
    out = [p for p in out if p["clips"] or p["status"] in ("processing", "failed", "stopped")]
    return sorted(out, key=lambda p: -p["created"])


def set_meta(key, **kv):
    with STATE_LOCK:
        st = config.load_state()
        m = st["shorts"].setdefault(key, {})
        for k, v in kv.items():
            if v is None:
                m.pop(k, None)
            else:
                m[k] = v
        config.save_state(st)


def code_stamp(ui_only=False):
    """When the app's code last changed (newest file): the version you see on the dashboard."""
    root = config.ROOT
    files = list((root / "app" / "static").glob("*"))
    if not ui_only:
        files += [root / "clipper.py", *(root / "sclip").glob("*.py"), *(root / "app").glob("*.py"),
                  *(root / "assets" / "clip_refs").glob("*.json"), *(root / ".claude" / "skills" / "clip-editor").rglob("*.md")]
    return max((f.stat().st_mtime for f in files if f.is_file()), default=0.0)


RUNNING_STAMP = code_stamp()   # the version this copy of the app started with


def version_info():
    disk = code_stamp()
    name = lambda t: "v" + datetime.datetime.fromtimestamp(t).strftime("%Y.%m.%d-%H%M")
    return {"running": name(RUNNING_STAMP), "on_disk": name(disk), "restart": disk > RUNNING_STAMP + 1,
            "ui": code_stamp(ui_only=True)}


def summary():
    sh = all_shorts()
    s = config.load_settings()
    return {
        "setup_done": s.get("setup_done"),
        "to_review": sum(1 for x in latest_clips(sh) if not x["decision"]),
        "approved": sum(1 for x in sh if x["decision"] == "approved"),
        "scheduled": sum(1 for x in sh if x["scheduled"]),
        "posted": sum(1 for x in sh if x["posted"]),
        "total": len(sh),
        "autopilot": autopilot.status(),
        "jobs": [job_view(j, j["kind"] == "make") for j in sorted(JOBS.values(), key=lambda j: -j["started"])[:8]],
        "disk_free_gb": round(config.disk_free_gb(), 1),
        "claude": ai.claude_status() if s.get("ai") == "claude" else None,
        "light_mode": config.light_mode(),
        "version": version_info(),
    }


def context_for(short, pad=25):
    tr = config.read_json(config.SRC / short_source(short) / "transcript.json", {"segments": []})
    a, b = float(short["start"]) - pad, float(short["end"]) + pad
    return "\n".join(f"{g['start']:.1f} | {g['text']}" for g in tr["segments"] if a <= g["start"] <= b)[:6000]


def short_source(short):
    d = config.read_json(config.RUNS / short["run"] / f"{short['name']}.json", {})
    return d.get("source", "")


# a new ending title when the clip had none: the style's own title look (wholesome: glowing green caps under the heart)
ENDING_TITLE = wholesome.TITLE


def prepare_save(d):
    """Check and complete an editor save (the same for Save, Export and the background export)."""
    sh = load_short(d["run"], d["name"])
    allowed = ("caption_style", "caption_size", "flip", "layout", "watermark", "font", "highlight_color", "caption_color",
               "hook", "title", "hashtags", "start", "end", "keywords", "cuts", "words_per_page", "hook_mode", "hook_color", "hook_bg",
               "style", "beats", "plan", "plan_redo", "words_fix", "music_off", "caption_cues", "av_linked", "audio_offset", "audio_mix", "footage_splits",
               "punchline_title", "music", "music_db", "music_track", "music_drop", "music_cue", "sfx_off", "tracks", "line_color")
    changes = {k: v for k, v in (d.get("changes") or {}).items() if k in allowed}
    if "line_color" in changes:   # "RRGGBB", or "" / None = the style's own line colour
        lc = str(changes["line_color"] or "").lstrip("#").upper()
        if lc and not re.fullmatch(r"[0-9A-F]{6}", lc):
            raise ValueError("The line colour must be a colour like FF3B3B")
        changes["line_color"] = lc or None
    if "style" in changes and changes["style"] not in styles.AVAILABLE:
        raise ValueError("Choose one of the editing styles")
    ranged = "start" in changes or "end" in changes
    legacy_body_plan = None
    if styles.get(changes.get("style", sh.get("style"))).get("ending"):
        # Recover older end cards before plan edits or range shifts discard their original elements.
        # the older render froze on the payoff and cut what came after it: the range now ENDS there, so the
        # ending lands on the same frame (a moved end moves the payoff by the same amount, as before).
        # A version converted before this fix lost the payoff: it is read from the original it came from,
        # as long as its range was never moved (an end you drag there is kept as you set it).
        origin = sh if not sh.get("punchline") else None
        if origin is None and sh.get("parent") and float(changes.get("end", sh["end"])) == float(sh["end"]):
            par = config.read_json(config.RUNS / d["run"] / f"{sh['parent']}.json") or {}
            if (par and not par.get("punchline") and par.get("start") == sh["start"] and par.get("end") == sh["end"]
                    and sh.get("duration", 0) > par.get("duration", 0) + 0.05):
                origin = par
        payoff = render.payoff_at(origin) if origin else None
        if payoff is not None:
            changes["end"] = round(float(changes.get("end", sh["end"])) - (float(sh["end"]) - payoff), 2)
            ranged = True
        if not sh.get("punchline"):
            changes["punchline"] = render.punchline_spec(sh)
            if sh.get("plan"):
                _, body_motion = render.split_punchline(sh["plan"], sh["start"])
                legacy_body_plan = dict(sh["plan"], motion=body_motion)
                legacy_body_plan.pop("music", None)
                sh["plan"] = legacy_body_plan
        if "cuts" not in changes and not changes.get("plan_redo"):
            changes["cuts"] = sh.get("cuts", [])
        if "punchline_title" in changes:   # the ending's title, typed in the editor ("" = no title)
            pt = changes.pop("punchline_title") or {}
            base = changes.get("punchline") or sh.get("punchline") or render.punchline_spec(sh) or {}
            text = re.sub(r"\s+", " ", str(pt.get("text") or "")).strip()[:40]
            if text and not guard.on_screen_ok(text):
                raise ValueError("That title can't go on the video (no links, handles or promo)")
            title = None
            if text:
                title = {**wholesome.title_base(sh), **(base.get("title") or {}), "text": text}
                if re.fullmatch(r"[0-9A-Fa-f]{6}", str(pt.get("color") or "")):
                    title["color"] = pt["color"].upper()
            changes["punchline"] = {**{k: base.get(k) for k in ("title", "heart", "particles")},
                                    "title": title, "title_disabled": not bool(text)}
    changes.pop("punchline_title", None)
    if "tracks" in changes:   # your overlay / audio tracks: your media only, sane times and levels
        changes["tracks"] = tracks.check(changes["tracks"])
    if "music" in changes:   # the ending's music on / off
        changes["music"] = bool(changes["music"])
    if "music_track" in changes:   # the song you picked for this clip: one of its style's songs only
        from sclip import music
        song = music.pick(str(changes["music_track"] or ""), changes.get("style", sh.get("style")))
        if not changes["music_track"] or song is None or str(changes["music_track"]) not in (song.name, song.stem):
            raise ValueError("That song isn't one of this style's songs")
        changes["music_track"] = song.name
    if "sfx_off" in changes:   # sound effects you removed (right-click > Remove this sound)
        keep = []
        for m in (changes["sfx_off"] or [])[:60] if isinstance(changes["sfx_off"], list) else []:
            if not isinstance(m, dict):
                continue
            ln = round(max(0.05, min(5.0, float(m.get("len") or 0.3))), 2)
            if m.get("end") is not None:
                keep.append({"end": round(max(0.0, min(10.0, float(m["end"]))), 2), "len": ln})
            elif m.get("src") is not None:
                keep.append({"src": round(float(m["src"]), 2), "len": ln})
        changes["sfx_off"] = keep
    if "music_cue" in changes:   # where the drop is IN the song, typed in the Music panel (for that song only)
        c = changes["music_cue"]
        changes["music_cue"] = ({"track": str(c["track"]), "at": round(max(0.0, min(1200.0, float(c["at"]))), 2)}
                                if isinstance(c, dict) and c.get("track") and c.get("at") is not None else None)
    if "music_drop" in changes:   # the drop keyframe on the Music track: seconds from the ending start
        changes["music_drop"] = round(max(-120.0, min(2.0, float(changes["music_drop"] or 0))), 2)
    if "music_db" in changes:   # the ending's music volume (its own track)
        changes["music_db"] = round(max(-30.0, min(12.0, float(changes["music_db"]))), 1)
    if "av_linked" in changes and not isinstance(changes["av_linked"], bool):
        raise ValueError("Invalid track link state")
    normalize_caption_edits(sh, changes)
    if changes.pop("plan_redo", None):
        changes["plan"] = None          # Claude edits it again
    elif ranged and "plan" not in changes:
        # a new range keeps the edit: the timeline is moved to the new start/end (no fresh AI edit)
        from sclip import director
        st, en = float(changes.get("start", sh["start"])), float(changes.get("end", sh["end"]))
        changes["plan"] = director.shift_plan(sh.get("plan"), float(sh["start"]), float(sh["end"]), st, en)
    elif "plan" in changes:
        # your edits to the AI's timeline: checked exactly like Claude's (times = seconds from the clip start)
        from sclip import director
        st, en = float(sh["start"]), float(sh["end"])
        pl = director.check(changes["plan"], en - st, [], st, has_cam=sh.get("layout") == "stack")
        if not pl:
            raise ValueError("that edit could not be read")
        pl["range"] = [round(st, 2), round(en, 2)]
        pl["style"] = (sh.get("plan") or {}).get("style", "")
        pl["edited"] = True
        changes["plan"] = pl
    elif legacy_body_plan is not None:
        changes["plan"] = legacy_body_plan
    if "layout" in changes:
        changes["layout_choice"] = changes.pop("layout")
    st, en = float(changes.get("start", sh["start"])), float(changes.get("end", sh["end"]))
    if "footage_splits" in changes:
        changes["footage_splits"] = sorted({round(float(t), 4) for t in changes["footage_splits"] if st < float(t) < en})
    if "cuts" in changes:
        changes["cuts"] = render._merge(changes["cuts"], st, en)
        if en - st - sum(b - a for a, b in changes["cuts"]) < 1 / float(sh.get("fps") or 30) - 1e-6:
            raise ValueError("Keep at least one frame of footage")
        changes["cuts_manual"] = True   # you edited the cuts in the transcript: keep exactly yours
    if "audio_mix" in changes:
        for m in changes["audio_mix"]:
            if not (0 <= m["start"] < m["end"] < float("inf") and -60 <= m["db"] <= 12 and
                    all(0 <= m[k] < float("inf") for k in ("fade_in", "fade_out"))):
                raise ValueError("Invalid audio level or fade")
    if "audio_offset" in changes:
        offset = float(changes["audio_offset"])
        limit = float(sh["duration"])
        if "cuts" in changes:
            limit = max(limit, en - st - sum(b - a for a, b in changes["cuts"]))
        if not abs(offset) <= limit:
            raise ValueError("Audio offset exceeds clip duration")
        changes["audio_offset"] = round(offset, 3)
    if "start" in changes or "end" in changes:
        st, en = float(changes.get("start", sh["start"])), float(changes.get("end", sh["end"]))
        if en - st < 3 or en - st > 600:
            raise ValueError("a clip must be between 3 s and 10 min long")
    if styles.get(changes.get("style", sh.get("style"))).get("ending"):   # a style with the freeze ending
        merged = dict(sh, **changes)
        plan = merged.get("plan")
        changes["punchline"] = render.punchline_spec(merged, plan)
        if plan is not None:
            changes["plan"] = wholesome.body_plan(plan, st, en)
    return sh, changes


def pre_key(d):
    """The background export a save can reuse: same clip, same saved version, same draft."""
    import hashlib
    f = config.RUNS / d["run"] / f"{d['name']}.json"
    stamp = f.stat().st_mtime_ns if f.is_file() else 0
    return hashlib.sha1(json.dumps([wholesome.VERSION, d["run"], d["name"], stamp, d.get("changes") or {}], sort_keys=True).encode()).hexdigest()[:16]


# Save = save the edit, not the video (FilmCraft's Save Project, seen with REA: it writes only the project file; the
# video is made by Export). The saved draft lives next to the clip; Export renders it into the next version.
def draft_file(run, name):
    folder = (config.RUNS / run).resolve()
    if folder.parent != config.RUNS.resolve() or not name or Path(name).name != name or name in (".", ".."):
        raise ValueError("Invalid clip")
    return folder / ".drafts" / f"{name}.json"


def saved_draft(run, name, sh):
    """The editor's saved draft for this clip, if it was saved on this same render of it."""
    d = config.read_json(draft_file(run, name)) or {}
    return d if d.get("state") and d.get("made") == sh.get("made") else None


def drop_draft(run, name, changes):
    """A version was rendered: its saved draft is now part of it (a newer saved draft is kept)."""
    f = draft_file(run, name)
    d = config.read_json(f) or {}
    if d and json.dumps(d.get("changes") or {}, sort_keys=True) == json.dumps(changes or {}, sort_keys=True):
        f.unlink(missing_ok=True)


# Seek-friendly copies of source footage (FilmCraft makes proxies in the background the same way). When you edit cuts
# or audio, the editor plays the original download; YouTube puts a keyframe only every ~4 s, so each jump on the
# timeline decoded up to 240 full-HD frames (250-450 ms). The copy has the same frames at the same times (checked:
# start time and frame count identical) with a keyframe every 0.2 s, made once per download in ~8 s on the GPU.
# Only the editor plays it; renders use the original.
SEEK_DIR = config.WORKSPACE / "cache" / "seek"
SEEK_JOBS = set()
SEEK_LOCK = threading.Lock()


def seek_copy(path):
    """The seek-friendly copy of a source video if it's ready; otherwise None (and it starts being made)."""
    from sclip import encoding
    from sclip.util import run as run_cmd
    path = Path(path)
    out = SEEK_DIR / (path.stem + ".mp4")
    try:
        if out.is_file() and out.stat().st_mtime_ns >= path.stat().st_mtime_ns:
            return out
    except OSError:
        return None
    with SEEK_LOCK:
        if path in SEEK_JOBS:
            return None
        SEEK_JOBS.add(path)

    def make():
        tmp = out.with_name(out.stem + ".part.mp4")
        try:
            SEEK_DIR.mkdir(parents=True, exist_ok=True)
            gop = ["-g", "12", "-keyint_min", "12", "-bf", "0"]
            tries = [["-c:v", "libx264", "-preset", "veryfast", "-tune", "fastdecode", "-crf", "20", *gop]]
            if encoding.select_encoder("h264") == "h264_nvenc":
                tries.insert(0, ["-c:v", "h264_nvenc", "-preset", "p2", "-rc", "vbr", "-cq", "23", *gop])
            for args in tries:
                r = run_cmd([config.need("ffmpeg"), "-nostdin", "-y", "-v", "error", "-i", str(path), "-map", "0:v:0",
                             "-map", "0:a?", *args, "-c:a", "copy", "-movflags", "+faststart", str(tmp)],
                            check=False, timeout=900)
                if r.returncode == 0 and tmp.is_file():
                    tmp.replace(out)
                    log(f"  seek-friendly copy of {path.name} ready (smooth timeline jumps)")
                    return
            log(f"  couldn't make a seek-friendly copy of {path.name}: {(r.stderr or '').strip()[-160:]}")
        except Exception as ex:
            log(f"  couldn't make a seek-friendly copy of {path.name}: {str(ex)[:160]}")
        finally:
            tmp.unlink(missing_ok=True)
            with SEEK_LOCK:
                SEEK_JOBS.discard(path)
    threading.Thread(target=make, daemon=True).start()
    return None


def source_audio(path):
    """The source download's sound as plain 16-bit PCM wav (cached next to the seek copy). The editor schedules every
    kept piece of it on its own audio clock while you edit cuts (FilmCraft: playback follows the audio clock, the
    mixer reads samples straight off the timeline), instead of seeking the video element's own sound at each cut -
    Chrome let that sound fall behind the picture after the jumps. PCM, so no AAC priming shifts it."""
    from sclip.util import run as run_cmd
    path = Path(path)
    out = SEEK_DIR / (path.stem + ".pcm.wav")
    with SEEK_LOCK:
        try:
            if out.is_file() and out.stat().st_mtime_ns >= path.stat().st_mtime_ns:
                return out
        except OSError:
            return None
        SEEK_DIR.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.stem + ".part.wav")
        r = run_cmd([config.need("ffmpeg"), "-nostdin", "-y", "-v", "error", "-i", str(path), "-map", "0:a:0", "-vn",
                     "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(tmp)], check=False, timeout=300)
        if r.returncode != 0 or not tmp.is_file():
            tmp.unlink(missing_ok=True)
            return None
        tmp.replace(out)
        return out


_RAW_GAIN = {}
_STEM_GAIN = {}


def _lufs(args):
    r = run([config.need("ffmpeg"), "-nostdin", "-hide_banner", *args, "-vn", "-af", "ebur128", "-f", "null", "-"],
            check=False, timeout=120)
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr or "")
    return float(found[-1]) if found else None


def stems_gain_db(short, run_dir, raw_db=0.0):
    """(under the talking, on the ending): how much louder the music / sound-effects stems play in the export than in
    their files - they are written before the export's loudness step over the whole mix, which is dynamic (+14 dB
    under the talking, +19 dB on the ending of a quiet stream). Renders store both; for older renders the ending is
    measured (only music + effects play there) and under the talking it is the talking's own step (`raw_db`)."""
    if short.get("stems_gain_db") is not None:
        main = float(short["stems_gain_db"])
        return main, float(short.get("stems_gain_end_db", main))
    stems = short.get("audio_stems") or {}
    movie, music = run_dir / Path(short.get("file") or "").name, run_dir / Path(stems.get("music") or "").name
    at = (short.get("punchline") or {}).get("at") or (short.get("music_used") or {}).get("at")
    if not stems.get("music") or not at or not movie.is_file() or not music.is_file():
        return 0.0, 0.0
    key = (str(movie), movie.stat().st_mtime_ns, music.stat().st_mtime_ns)
    if key not in _STEM_GAIN:
        a = f"{float(at) + 0.05:.3f}"
        final, alone = _lufs(["-ss", a, "-i", str(movie)]), _lufs(["-ss", a, "-i", str(music)])
        gain = 0.0
        if final is not None and alone is not None and final > -70 and alone > -70:
            gain = round(max(-12.0, min(30.0, final - alone)), 2)
        if len(_STEM_GAIN) > 256:
            _STEM_GAIN.clear()
        _STEM_GAIN[key] = gain
    return float(raw_db or _STEM_GAIN[key]), _STEM_GAIN[key]


def raw_gain_db(short, cached, run_dir):
    """How much quieter the render made the talking than the original download (its loudness step), in dB.
    While you edit cuts or the range, the editor plays the original download; without this its talking played ~5 dB
    louder than the clip's own, so the ending's music sounded softer after shortening a clip (the export was fine)."""
    stem = (short.get("audio_stems") or {}).get("stream")
    if not cached or not stem or not (run_dir / stem).is_file():
        return 0.0
    src, off = cached
    main = float((short.get("punchline") or {}).get("at") or short.get("duration") or 0)
    if main <= 1:
        return 0.0
    key = (str(src), str(run_dir / stem), (run_dir / stem).stat().st_mtime_ns, round(short["start"], 3), round(main, 3))
    if key not in _RAW_GAIN:
        def lufs(args):
            r = run([config.need("ffmpeg"), "-nostdin", "-hide_banner", *args, "-vn", "-af", "ebur128", "-f", "null", "-"],
                    check=False, timeout=120)
            found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr or "")
            return float(found[-1]) if found else None
        rendered = lufs(["-t", f"{main:.3f}", "-i", str(run_dir / stem)])
        original = lufs(["-ss", f"{max(0.0, short['start'] - off):.3f}", "-t", f"{main:.3f}", "-i", str(src)])
        gain = 0.0
        if rendered is not None and original is not None and rendered > -60 and original > -60:
            gain = round(max(-24.0, min(30.0, rendered - original)), 2)   # quiet streams get ~+19 dB
        if len(_RAW_GAIN) > 256:
            _RAW_GAIN.clear()
        _RAW_GAIN[key] = gain
    return _RAW_GAIN[key]


def load_short(run, name):
    d = config.read_json(config.RUNS / run / f"{name}.json")
    if not d:
        raise ValueError("Short not found")
    return d


def caption_transport(short, picture, run_dir):
    """Put the clip's sound and clean picture on one seekable media timeline. With stems that sound is the TALKING
    only (the stream stem): the ending's music and the sound effects play on their own editor tracks, each with its
    own mute (user asked: sound effects on a separate audio track). Without stems: the finished audio."""
    stem = (short.get("audio_stems") or {}).get("stream")
    movie = run_dir / Path(stem if stem and (run_dir / Path(stem).name).is_file() else short.get("file") or (short["name"] + ".mp4")).name
    folder = run_dir / "_preview"
    output = folder / (picture.stem + (".talk" if stem and movie.name == Path(stem).name else "") + picture.suffix)
    with PREVIEW_LOCK:
        version = max(movie.stat().st_mtime_ns, picture.stat().st_mtime_ns)
        if not output.is_file() or output.stat().st_mtime_ns < version:
            folder.mkdir(exist_ok=True)
            temp = folder / (uuid.uuid4().hex + ".mp4")
            try:
                run([config.need("ffmpeg"), "-y", "-v", "error", "-i", picture, "-i", movie,
                     "-map", "0:v:0", "-map", "1:a:0?", "-c", "copy",
                     "-movflags", "+faststart", temp], timeout=60)
                temp.replace(output)
            finally:
                temp.unlink(missing_ok=True)
    return output.relative_to(run_dir).as_posix()


def source_offset(short, cached):
    from sclip.util import ffprobe_duration
    path, offset = cached
    duration = ffprobe_duration(path)
    if duration and short["end"] - offset > duration + 0.5:
        span = short["end"] - short["start"]
        return short["start"] - max(0., duration - span - 0.3)
    return offset


@lru_cache(maxsize=16)
def preview_analysis(path, modified, start, end):
    # Older projects can have a detected facecam without stored region boxes.
    return render._cached(config.WORKSPACE / "cache", "analyse", render.analyse, path, start, end)


def source_preview(short, cached, run_dir):
    from sclip import regions
    from sclip.util import video_size
    st = styles.get(short.get("style"))
    w, h = short.get("canvas") or st["canvas"]
    reg = short.get("regions") or {}
    frac = st["cam_frac"]
    spec = {"caption": st["caption"], "count": short.get("words_per_page"),
            "font": short.get("font"), "size": short.get("caption_size"), "color": short.get("caption_color"),
            "bottom": (st["cam_pos"] == "bottom") != bool(short.get("flip")), "fraction": frac,
            "film": st.get("film", 0) if overlays.path("film_grain") and styles.overlay_ok(short.get("style"), "film_grain") else 0,
            "dust": bool(overlays.path("dust")) and styles.overlay_ok(short.get("style"), "dust"),
            "still": bool(st.get("still_end")), "slow": bool(st.get("slowmo")),
            "fixed_layout": bool(st.get("fixed_layout")), "flicker": float(st.get("flicker") or 0)}
    if cached:
        path = cached[0]
        offset = source_offset(short, cached)
        width, height = video_size(path)
        if width and height:
            spec.update(offset=offset, divider=render.divider(st, short), no_zoom=bool(st.get("no_zoom")))
            info = {"fw": width, "fh": height}
            if short.get("layout") == "stack" and not reg.get("cam"):
                info = preview_analysis(path, path.stat().st_mtime_ns, short["start"] - offset, short["end"] - offset)
            if (reg.get("cam") and not regions.no_game(reg)) or info.get("cam_union"):
                spec.update(render.panel_crops(reg, info, w, h, frac))
            spec["detected_cam"] = bool(reg.get("cam") and not regions.no_game(reg))

    preview = Path(short.get("caption_preview") or (short["name"] + ".caption-preview.mp4")).name
    if (run_dir / preview).is_file():
        if st["caption"].get("anim") == "build" and not short.get("caption_style") and not (short.get("look") or {}).get("caption_override"):
            try:
                spec["transport"] = caption_transport(short, run_dir / preview, run_dir)
            except (OSError, RuntimeError) as ex:
                log(f"Clean caption playback unavailable: {ex}")
        return dict(spec, picture=preview)
    return spec if "offset" in spec else None


def normalize_caption_edits(sh, changes):
    if "words_fix" in changes:   # your fixes to the captions: [{"s": video time, "old", "w"?, "show"?}]
        fx = []
        for x in changes["words_fix"] if isinstance(changes["words_fix"], list) else []:
            try:
                e = {"s": round(float(x["s"]), 3), "old": str(x.get("old") or "")[:40]}
            except (KeyError, TypeError, ValueError):
                continue
            if "w" in x:
                e["w"] = re.sub(r"\s+", " ", str(x["w"])).strip()[:60]
            if isinstance(x.get("show"), bool):
                e["show"] = x["show"]
            if isinstance(x.get("moved"), bool):   # the line became a caption block with your own timing
                e["moved"] = x["moved"]
            if isinstance(x.get("color"), str) and re.fullmatch(r"(?:[0-9A-Fa-f]{6})?", x["color"]):
                e["color"] = x["color"].upper()   # your word accent ("" = no accent, even where Claude put one)
            if isinstance(x.get("colors"), dict):   # per typed word of a word you retyped as several ("please SPEED")
                cs = {str(int(k)): v.upper() for k, v in list(x["colors"].items())[:20]
                      if str(k).isdigit() and isinstance(v, str) and re.fullmatch(r"(?:[0-9A-Fa-f]{6})?", v)}
                if cs:
                    e["colors"] = cs
            fx.append(e)
        # keep your earlier fixes too (a new one on the same word wins)
        merged = {(round(o["s"], 3), o.get("old", "")): dict(o) for o in sh.get("words_fix") or []}
        for edit in fx:
            key = (edit["s"], edit["old"])
            merged[key] = {**merged.get(key, {}), **edit}
        changes["words_fix"] = list(merged.values())
    if "caption_cues" in changes:
        cues = []
        for cue in changes["caption_cues"]:
            text = " ".join(str(cue.get("w") or "").split())[:200]
            a, b = float(cue["s"]), float(cue["e"])
            if not text or not 0 <= a < b < float("inf"):
                raise ValueError("Each caption needs text and a positive duration.")
            item = {"s": round(a, 3), "e": round(b, 3), "w": text}
            st = cue.get("style") if isinstance(cue.get("style"), dict) else {}
            clean = {}   # your Text panel settings for this block (CapCut-style); anything else is dropped
            if isinstance(st.get("font"), str) and st["font"] in __import__("sclip.captions", fromlist=["fonts"]).fonts():
                clean["font"] = st["font"]
            for k, lo, hi in (("size", 0.3, 3.0), ("spacing", -0.1, 0.6), ("line", 0.6, 2.0), ("y", 0.05, 0.95)):
                if isinstance(st.get(k), (int, float)):
                    clean[k] = round(min(hi, max(lo, float(st[k]))), 3)
            for k in ("bold", "italic", "underline"):
                if isinstance(st.get(k), bool):
                    clean[k] = st[k]
            if st.get("case") in ("upper", "lower", "title", "none"):
                clean["case"] = st["case"]
            if st.get("align") in ("left", "center", "right"):
                clean["align"] = st["align"]
            if isinstance(st.get("color"), str) and re.fullmatch(r"[0-9A-Fa-f]{6}", st["color"]):
                clean["color"] = st["color"].upper()
            if clean:
                item["style"] = clean
            acc = cue.get("accent") if isinstance(cue.get("accent"), dict) else {}
            acc = {str(int(k)): str(v).upper() for k, v in acc.items()
                   if str(k).isdigit() and int(k) < 60 and isinstance(v, str) and re.fullmatch(r"[0-9A-Fa-f]{6}", v)}
            if acc:   # Claude's coloured words, kept when a line became a block (by word position)
                item["accent"] = acc
            mine = cue.get("accent_you") if isinstance(cue.get("accent_you"), dict) else {}
            mine = {str(int(k)): str(v).upper() for k, v in mine.items()
                    if str(k).isdigit() and int(k) < 60 and isinstance(v, str) and re.fullmatch(r"(?:[0-9A-Fa-f]{6})?", v)}
            if mine:   # the accents you picked in the Text panel ("" = you took Claude's off)
                item["accent_you"] = mine
            at = cue.get("at")   # where each word falls in the block (render.cue_word_at): words follow his voice
            try:
                at = [[round(min(1.0, max(0.0, float(x[0]))), 3), round(min(1.0, max(0.0, float(x[1]))), 3)] for x in at]
            except (TypeError, ValueError, IndexError, KeyError):
                at = None
            if at and len(at) == len(text.split()) and all(x[0] <= x[1] for x in at):
                item["at"] = at
            cues.append(item)
        changes["caption_cues"] = cues


def schedule_plan(every_minutes, start):
    """Spread the approved, not yet scheduled Shorts over today/tomorrow (a plan only - nothing is posted)."""
    sh = [x for x in all_shorts() if x["decision"] == "approved" and not x["posted"]]
    hh, mm = [int(v) for v in start.split(":")]
    now = datetime.datetime.now()
    t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if t < now:
        t = now + datetime.timedelta(minutes=10)
    plan = []
    for x in sh:
        plan.append({"key": x["key"], "hook": x["hook"], "at": t.strftime("%Y-%m-%d %H:%M")})
        t += datetime.timedelta(minutes=int(every_minutes))
    return plan


# ---------------- request handling
class Handler(BaseHTTPRequestHandler):
    server_version = "StreamClipper"

    def log_message(self, *a):
        pass

    def _bad_origin(self):
        ok = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
        if LAN and LAN.remote(self):   # a paired device on the home network (Mac access): this computer's own address
            ok = {LAN.own_host(self)}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") not in ok or (origin is not None and origin not in {f"http://{h}" for h in ok})

    def send_json(self, code, data):
        b = json.dumps(data, ensure_ascii=False).encode()
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)
        except ConnectionError:   # the browser gave up on this request: nobody to answer
            self.close_connection = True

    def send_file(self, p):
        p = Path(p)
        if not p.is_file():
            return self.send_json(404, {"error": "not found"})
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        size = p.stat().st_size
        rng = self.headers.get("Range")
        a, b, code = 0, size - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)", rng or "")
        if m:
            a = int(m[1]) if m[1] else max(0, size - int(m[2] or 0))
            b = int(m[2]) if m[1] and m[2] else size - 1
            b = min(b, size - 1)
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(b - a + 1))
        if code == 206:
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.send_header("Cache-Control", "no-cache")
        try:
            self.end_headers()
        except ConnectionError:
            self.close_connection = True
            return
        with open(p, "rb") as f:
            f.seek(a)
            left = b - a + 1
            try:
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except ConnectionError:   # the player stopped reading (a seek); Windows says ConnectionAbortedError
                pass

    def handle_one_request(self):
        # A browser that drops a request (the video player seeking, a closed tab) is not an error: answering it
        # would only fail again on the closed socket (440 of these filled the Windows log).
        try:
            super().handle_one_request()
        except ConnectionError:
            self.close_connection = True

    def do_GET(self):
        if LAN and LAN.handle(self, "GET"):
            return
        if self._bad_origin():
            return self.send_json(403, {"error": "forbidden"})
        u = urlparse(self.path)
        p, q = unquote(u.path), {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if p in ("/", "/index.html"):
                return self.send_file(STATIC / "index.html")
            if p.startswith("/api/style-preview/"):
                sid = p.rsplit("/", 1)[-1].removesuffix(".jpg")
                if sid not in styles.AVAILABLE:
                    return self.send_json(404, {})
                f = config.WORKSPACE / "previews" / f"{sid}.jpg"
                newest = max((styles.newest(), (config.ROOT / "sclip" / "captions.py").stat().st_mtime))
                if not f.exists() or f.stat().st_mtime < newest:
                    from sclip import render as render_mod
                    with PREVIEW_LOCK:
                        render_mod.style_preview(sid, f)
                return self.send_file(f)
            if p == "/api/media/library":   # your media for the tracks (overlays, added files, sfx, music)
                style = q.get("style") if q.get("style") in styles.STYLES else None   # only that style's overlays
                return self.send_json(200, {"media": tracks.library(style)})
            if p in ("/api/media/file", "/api/media/waveform", "/api/media/thumb"):
                f = tracks.resolve(q.get("src"))
                if not f:
                    return self.send_json(404, {"error": "not found"})
                if p == "/api/media/file":
                    return self.send_file(f)
                if p == "/api/media/thumb":   # one frame of a video you added, for its timeline block
                    thumb = config.WORKSPACE / "cache" / "thumbs" / (q["src"].replace("/", "__") + ".jpg")
                    with PREVIEW_LOCK:
                        if not thumb.exists() or thumb.stat().st_mtime < f.stat().st_mtime:
                            thumb.parent.mkdir(parents=True, exist_ok=True)
                            at = min(1.0, tracks.duration(f) * .1)
                            run([config.need("ffmpeg"), "-y", "-v", "error", "-ss", f"{at:.3f}", "-i", f, "-frames:v", "1",
                                 "-vf", "scale=-2:52", thumb], check=False, timeout=60)
                    if not thumb.exists():
                        return self.send_json(404, {"error": "no picture"})
                    return self.send_file(thumb)
                wave = config.WORKSPACE / "cache" / "waves" / (q["src"].replace("/", "__") + ".png")
                with PREVIEW_LOCK:
                    if not wave.exists() or wave.stat().st_mtime < f.stat().st_mtime:
                        wave.parent.mkdir(parents=True, exist_ok=True)
                        from sclip import waveform
                        waveform.picture(f, wave)
                return self.send_file(wave)
            if p == "/api/clip/overlay":
                name = q.get("name")
                asset = overlays.path(name) if name in ("film_grain", "dust") else None
                return self.send_file(asset) if asset else self.send_json(404, {"error": "Overlay unavailable"})
            if p == "/api/clip/preset-text":   # a text preset's frames for the editor (preset_sheet)
                if any(not q.get(k) or q[k] in (".", "..") or q[k] != Path(q[k]).name for k in ("run", "name")):
                    return self.send_json(400, {"error": "Invalid clip"})
                from sclip import pack
                sh = load_short(q["run"], q["name"])
                look = q.get("look")
                text = re.sub(r"[^\w !?'*.,-]", "", str(q.get("text") or "")).strip()[:30]   # as motion.build keeps it
                if look not in pack.PRESETS or not text or not guard.on_screen_ok(text):
                    return self.send_json(200, {"n": 0})
                color = q["color"].upper() if re.fullmatch(r"[0-9A-Fa-f]{6}", q.get("color") or "") else None
                try:
                    size = min(pack.SIZE_MAX, max(0.025, float(q.get("size") or pack.SIZE)))
                    dur = min(4.0, max(0.2, float(q.get("dur") or 2.0)))
                    rot = round(min(45.0, max(-45.0, float(q.get("rot") or 0))), 1)   # motion.build's limits
                    fps = min(30, max(1, int(float(sh.get("fps") or 30))))
                except ValueError:
                    return self.send_json(400, {"error": "Invalid preset"})
                W, H = (sh.get("canvas") or styles.get(sh.get("style"))["canvas"])[:2]
                return self.send_json(200, preset_sheet(look, text, color, round(size, 4), round(dur, 4), rot, int(W), int(H), fps,
                                                        q.get("still") == "1", int(q.get("px") == "1"), int(q.get("py") == "1")))
            if p == "/api/clip/ending-title":   # the ending's title picture, drawn by the render's own text drawer
                if any(not q.get(k) or q[k] in (".", "..") or q[k] != Path(q[k]).name for k in ("run", "name")):
                    return self.send_json(400, {"error": "Invalid clip"})
                from sclip import motion
                sh = load_short(q["run"], q["name"])
                tt = {**wholesome.title_base(sh), **((render.punchline_spec(sh) or {}).get("title") or {})}
                text = re.sub(r"\s+", " ", str(q.get("text") or "")).strip()[:40]
                if not text or not guard.on_screen_ok(text):
                    return self.send_json(200, {"img": None})
                color = q["color"].upper() if re.fullmatch(r"[0-9A-Fa-f]{6}", q.get("color") or "") else tt["color"]
                W = styles.get(sh.get("style"))["canvas"][0]
                from sclip import pack
                if tt.get("look") in pack.PRESETS:   # a poori pack look: its settled frame (the render plays its animation)
                    from PIL import Image
                    bgra = pack.straight(pack.text_frame(tt["look"], text, 1.2, 2.0, float(tt["size"]), W, tt.get("look_color")))
                    im = Image.fromarray(bgra[..., [2, 1, 0, 3]], "RGBA")
                else:
                    im = motion._text_img(text, tt["font"], int(float(tt["size"]) * W), color, tt.get("outline", False), W,
                                          tt.get("glow"))
                if im is None:
                    return self.send_json(200, {"img": None})
                import io
                buf = io.BytesIO()
                im.save(buf, "PNG")
                return self.send_json(200, {"img": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
                                            "w": im.width / W, "h": im.height / W})
            if p == "/api/clip/prerender":   # how far the background export is
                return self.send_json(200, pipeline.prerender_status(str(q.get("key") or "")))
            if p == "/api/clip/punchline-heart":   # the ending's emoji (the clip's style mood; wholesome: the heart)
                png, shown = "2764-200d-1fa79.png", "\u2764\ufe0f\u200d\U0001fa79"
                if q.get("run") and q.get("name") and all(q[k] == Path(q[k]).name and q[k] not in (".", "..") for k in ("run", "name")):
                    emo = str(((render.punchline_spec(load_short(q["run"], q["name"])) or {}).get("heart") or {}).get("emoji") or "")
                    f = config.ROOT / "assets" / "emoji" / ("-".join(f"{ord(c):x}" for c in emo if c != "️") + ".png")
                    if emo:
                        png, shown = f.name, emo
                pic = config.ROOT / "assets" / "emoji" / png
                if not pic.is_file():   # no picture: draw it with the system's emoji font, once
                    from sclip.motion import _emoji_img
                    pic = config.WORKSPACE / "emoji" / png
                    if not pic.is_file() and (im := _emoji_img(shown, 128)):
                        pic.parent.mkdir(parents=True, exist_ok=True)
                        im.save(pic)
                return self.send_file(pic)
            if p == "/api/clip/punchline-music":
                from sclip import music
                track = next((f for f in music.tracks() if f.name == q.get("track")), None)
                return self.send_file(track) if track else self.send_json(404, {"error": "Track unavailable"})
            if p.startswith("/fonts/"):
                f = (config.FONTS / p[len("/fonts/"):]).resolve()
                return self.send_file(f) if config.FONTS.resolve() in f.parents and f.suffix == ".ttf" else self.send_json(404, {})
            if p in ("/landingpage", "/landing"):   # the SaaS landing page (landing/); relative links need the slash
                self.send_response(302)
                self.send_header("Location", "/landingpage/")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if p.startswith("/landingpage/"):
                f = (LANDING / (p[len("/landingpage/"):] or "index.html")).resolve()
                return self.send_file(f) if f == LANDING / "index.html" or LANDING in f.parents else self.send_json(404, {})
            if p.startswith("/static/"):
                f = (STATIC / p[len("/static/"):]).resolve()
                return self.send_file(f) if STATIC in f.parents else self.send_json(404, {})
            if p.startswith("/media/"):
                f = (config.RUNS / p[len("/media/"):]).resolve()
                return self.send_file(f) if config.RUNS.resolve() in f.parents else self.send_json(404, {})
            if p == "/api/summary":
                d = summary()
                if LAN and not LAN.remote(self):   # only the Acer itself sees the pairing code
                    d["lan"] = LAN.info()
                return self.send_json(200, d)
            if p == "/api/link":   # new-project card: title, length, quality, thumbnail + frame strip (no download)
                url = (q.get("url") or "").strip()
                if not re.match(r"^https?://", url):
                    return self.send_json(400, {"error": "not a link"})
                try:
                    return self.send_json(200, sources.link_preview(url))
                except Exception as ex:
                    return self.send_json(400, {"error": "Couldn't read that link: " + sources.ytdlp_error(ex)})
            if p.startswith("/api/link/img/"):
                f = (config.WORKSPACE / "previews" / "link" / p.rsplit("/", 1)[-1]).resolve()
                return self.send_file(f) if f.suffix == ".jpg" and f.is_file() and (config.WORKSPACE / "previews" / "link").resolve() in f.parents else self.send_json(404, {})
            if p == "/api/claude/status":
                return self.send_json(200, ai.claude_status(force=q.get("force") == "1"))
            if p == "/api/projects":
                return self.send_json(200, {"projects": projects()})
            if p.startswith("/api/project/"):
                rid = p.rsplit("/", 1)[-1]
                rd = config.RUNS / rid
                if not rd.is_dir() or "/" in rid or rid.startswith("."):
                    return self.send_json(404, {"error": "no such project"})
                sh = all_shorts(rid)
                return self.send_json(200, {"project": project_info(rd, sh), "clips": [s for s in sh if s["run"] == rid]})
            if p.startswith("/source-thumb/"):
                sid = p.rsplit("/", 1)[-1]
                f = (config.SRC / sid / "thumb.jpg").resolve()
                return self.send_file(f) if config.SRC.resolve() in f.parents else self.send_json(404, {})
            if p in ("/api/clip/source", "/api/clip/source-audio", "/api/clip/words", "/api/clip/raw-gain"):
                if any(not q.get(k) or q[k] in (".", "..") or q[k] != Path(q[k]).name for k in ("run", "name")):
                    return self.send_json(400, {"error": "Invalid clip"})
                sh = load_short(q["run"], q["name"])
                cached = sources.cached_section(sh, config.WORKSPACE / "cache")
                if p == "/api/clip/raw-gain":
                    raw = raw_gain_db(sh, cached, config.RUNS / q["run"])
                    main, end = stems_gain_db(sh, config.RUNS / q["run"], raw)
                    return self.send_json(200, {"db": raw, "stems_db": main, "stems_end_db": end})
                if p == "/api/clip/source-audio":
                    wav = source_audio(cached[0]) if cached else None
                    return self.send_file(wav) if wav else self.send_json(404, {"error": "Source sound unavailable"})
                if p == "/api/clip/source":   # the seek-friendly copy once it's made (same frames, same times)
                    return self.send_file(seek_copy(cached[0]) or cached[0]) if cached else self.send_json(404, {"error": "Source footage unavailable"})
                if cached:
                    seek_copy(cached[0])   # opening the editor: get the copy ready before you edit cuts
                pad = float(q.get("pad") or 0)
                words = cleanup.clip_words(sh["source"], sh["start"], sh["end"], pad, own=sh.get("words_src"))
                # the words just outside the clip (from the whole-video transcript), so you can extend it onto them
                tr = config.read_json(config.SRC / sh["source"] / "transcript.json", {"segments": []})
                allw = [w for g in tr["segments"] for w in g.get("words", [])]
                ctx_b = [{"w": w["w"], "s": w["s"], "e": w["e"]} for w in allw if sh["start"] - 90 <= w["s"] < sh["start"] - 0.1][-40:]
                ctx_a = [{"w": w["w"], "s": w["s"], "e": w["e"]} for w in allw if sh["end"] + 0.1 < w["s"] <= sh["end"] + 90][:40]
                punchline = render.punchline_spec(sh)
                body_motion = render.split_punchline(sh.get("plan") or {}, sh["start"])[1] if punchline else None
                body_plan = wholesome.body_plan(sh.get("plan"), sh["start"], sh["end"]) if styles.get(sh.get("style")).get("ending") else None
                from sclip import music
                songs = []   # the songs this clip's style may use, with their drops (the editor's song picker)
                for p_ in styles.music(sh.get("style"), music.tracks()):
                    try:
                        songs.append({"track": p_.name, "chorus": music.find_chorus(p_)})
                    except Exception:
                        pass
                return self.send_json(200, {"words": words, "punchline": punchline, "songs": songs,
                                            "body_plan": body_plan, "wholesome_repair": wholesome.needs_repair(sh),
                                            "punchline_at": (sh.get("punchline") or {}).get("at"),
                                            "punchline_shown": (sh.get("punchline") or {}).get("shown"),
                                            "body_motion": body_motion, "preview_source": source_preview(sh, cached, config.RUNS / q["run"]), "start": sh["start"], "end": sh["end"], "cuts": sh.get("cuts") or [],
                                            "before": ctx_b, "after": ctx_a, "caption_cues": [dict(c, at=render.cue_word_at(c, sh.get("words_src"))) if not c.get("at") and render.cue_word_at(c, sh.get("words_src")) else c
                                                                              for c in sh.get("caption_cues", [])], "caption_log": sh.get("caption_log") or [],
                                            "ending_at": (sh.get("music_used") or {}).get("at"), "words_fix": sh.get("words_fix") or [],
                                            "game_voice": (sh.get("plan") or {}).get("game_voice") or [],
                                            "pauses": cleanup.pauses([w for w in words if sh["start"] - 0.05 <= w["s"] <= sh["end"]], sh["start"], sh["end"]),
                                            "segments": sh.get("segments") or [], "duration": sh.get("duration"),
                                            "saved_draft": (saved_draft(q["run"], q["name"], sh) or {}).get("state")})
            if p == "/api/clip/caption":   # the editor's live caption picture (same drawer as the video)
                if any(not q.get(k) or q[k] in (".", "..") or q[k] != Path(q[k]).name for k in ("run", "name")):
                    return self.send_json(400, {"error": "Invalid clip"})
                sh = load_short(q["run"], q["name"])
                d = json.loads(q.get("d") or "{}")
                words = [{"w": str(w.get("w") or "")[:60], "s": float(w.get("s") or 0), "e": float(w.get("e") or 0),
                          **({"c": w["c"].upper()} if isinstance(w.get("c"), str) and re.fullmatch(r"(?:[0-9A-Fa-f]{6})?", w["c"]) else {})}
                         for w in (d.get("words") or [])[:40]]
                key = json.dumps([q["run"], q["name"], sh.get("made"), words, d.get("style"), d.get("changes")], sort_keys=True)
                res = CAPTION_CACHE.get(key)
                if res is None:   # one picture per caption + each word's box: the editor reveals the words itself
                    try:
                        r = render.caption_png(sh, words, None, d.get("style") if isinstance(d.get("style"), dict) else None,
                                               d.get("changes") if isinstance(d.get("changes"), dict) else None, with_cells=True)
                    except Exception as ex:   # say why in the log; the editor shows the reason too
                        log(f"  caption preview failed for {q['name']} ({self.client_address[0]}): {ex}")
                        return self.send_json(500, {"error": f"caption picture failed: {ex}"[:200]})
                    res = {"img": "data:image/png;base64," + base64.b64encode(r["png"]).decode(), "cells": r["cells"], "w": r["w"], "h": r["h"]} if r else {"img": None}
                    if len(CAPTION_CACHE) > 300:
                        CAPTION_CACHE.clear()
                    CAPTION_CACHE[key] = res
                return self.send_json(200, res)
            if p in ("/api/clip/filmstrip", "/api/clip/waveform") and q.get("footage") == "1":
                if any(not q.get(k) or q[k] in (".", "..") or q[k] != Path(q[k]).name for k in ("run", "name")):
                    return self.send_json(400, {"error": "Invalid clip"})
                sh = load_short(q["run"], q["name"])
                cached = sources.cached_section(sh, config.WORKSPACE / "cache")
                if not cached:
                    return self.send_json(404, {"error": "Original footage unavailable"})
                src = cached[0]
                span = sh["end"] - sh["start"]
                seek = sh["start"] - source_offset(sh, cached)
                wave = p.endswith("waveform")
                strip = config.RUNS / q["run"] / "_strips"
                # film: FILM_FRAMES thumbnails in the footage's own shape - the editor reads it from the picture and tiles them
                # (FilmCraft's timeline), never stretched; wave: sclip/waveform.py (FilmCraft's dB scale)
                strip = strip / (sh["name"] + (".source-wave3.png" if wave else f".source-film{FILM_FRAMES}.jpg"))
                with PREVIEW_LOCK:
                    if not strip.is_file():
                        strip.parent.mkdir(exist_ok=True)
                        if wave:
                            from sclip import waveform
                            waveform.picture(src, strip, seek=max(0., seek), span=span)
                        else:
                            run([config.need("ffmpeg"), "-y", "-v", "error", "-ss", str(max(0., seek)), "-t", str(span), "-i", src,
                                 "-vf", f"fps={FILM_FRAMES / span:.8f},scale=-2:54,tile={FILM_FRAMES}x1",
                                 "-frames:v", "1", strip], timeout=120)
                return self.send_file(strip)
            if p == "/api/clip/waveform":
                if any(not q.get(k) or q[k] in (".", "..") or q[k] != Path(q[k]).name for k in ("run", "name")):
                    return self.send_json(400, {"error": "Invalid clip"})
                sh = load_short(q["run"], q["name"])
                folder = config.RUNS / q["run"]
                stems = sh.get("audio_stems") or {}
                part = q.get("part") if q.get("part") in ("music", "sfx") and stems.get(q.get("part")) else "clip"
                # the clip audio's picture leaves the ending's music and the sound effects out (each has its own track)
                source = folder / Path(stems[part] if part != "clip" else (stems.get("stream") or sh.get("audio_original") or sh["file"])).name
                suffix = {"music": ".music-wave3.png", "sfx": ".sfx-wave3.png"}.get(part, ".wave3.png")
                wave = folder / "_strips" / (Path(sh["name"]).name + suffix)   # white: tinted by CSS
                with PREVIEW_LOCK:
                    if not wave.exists() or wave.stat().st_mtime < source.stat().st_mtime:
                        wave.parent.mkdir(exist_ok=True)
                        from sclip import waveform
                        waveform.picture(source, wave)
                return self.send_file(wave)
            if p == "/api/clip/sound-spans":   # where a stem actually has sound (the Sound effects row's blocks)
                if any(not q.get(k) or q[k] in (".", "..") or q[k] != Path(q[k]).name for k in ("run", "name")):
                    return self.send_json(400, {"error": "Invalid clip"})
                sh = load_short(q["run"], q["name"])
                stems = sh.get("audio_stems") or {}
                part = q.get("part") if q.get("part") in ("music", "sfx") else "sfx"
                if not stems.get(part):
                    return self.send_json(404, {"error": "no such track"})
                folder = config.RUNS / q["run"]
                source = folder / Path(stems[part]).name
                cache = folder / "_strips" / (Path(sh["name"]).name + f".{part}-spans.json")
                with PREVIEW_LOCK:
                    if not cache.exists() or cache.stat().st_mtime < source.stat().st_mtime:
                        from sclip import waveform
                        dur, found = waveform.spans(source)
                        cache.parent.mkdir(exist_ok=True)
                        cache.write_text(json.dumps({"duration": dur, "spans": found}))
                    return self.send_json(200, json.loads(cache.read_text()))
            if p == "/api/clip/filmstrip":
                sh = load_short(q["run"], q["name"])
                rd = config.RUNS / q["run"]
                strip = rd / "_strips" / f"{sh['name']}.film{FILM_FRAMES}.jpg"   # thumbs in the clip's own shape, tiled by the editor
                if not strip.exists() and (rd / sh["file"]).exists():
                    strip.parent.mkdir(exist_ok=True)
                    dur = max(1.0, float(sh.get("duration") or 10))
                    from sclip.util import run as run_cmd
                    run_cmd([config.need("ffmpeg"), "-y", "-v", "error", "-i", rd / sh["file"], "-vf",
                             f"fps={FILM_FRAMES / dur:.4f},scale=64:-2,tile={FILM_FRAMES}x1", "-frames:v", "1", strip], check=False, timeout=120)
                return self.send_file(strip)
            if p == "/api/shorts":
                return self.send_json(200, {"shorts": all_shorts()})
            if p == "/api/settings":
                return self.send_json(200, {"settings": config.load_settings(), "ai": ai.available(), "styles": styles.public(),
                                            "fonts": list(__import__("sclip.captions", fromlist=["fonts"]).fonts())})
            if p == "/api/jobs":
                return self.send_json(200, {"jobs": [job_view(j) for j in sorted(JOBS.values(), key=lambda j: -j["started"])],
                                            "ai_active": ai.active(), "now": time.time()})
            if p.startswith("/api/jobs/"):
                j = JOBS.get(p.rsplit("/", 1)[-1])
                return self.send_json(200, job_view(j, True)) if j else self.send_json(404, {"error": "no such job"})
            if p == "/api/posttext":
                which = q.get("which", "approved")
                sh = [x for x in all_shorts() if (which == "all" or x["decision"] == "approved")]
                txt = "\n\n------\n\n".join((config.RUNS / x["run"] / f"{x['name']}.txt").read_text(encoding="utf-8") for x in sh
                                              if (config.RUNS / x["run"] / f"{x['name']}.txt").exists())
                return self.send_json(200, {"text": txt, "count": len(sh)})
            if p == "/api/candidates":
                return self.send_json(200, {"candidates": config.read_json(config.RUNS / q["run"] / "candidates.json", [])})
            return self.send_json(404, {"error": "not found"})
        except Exception as e:
            traceback.print_exc()
            return self.send_json(500, {"error": str(e)[:300]})

    def upload(self):
        """Raw file body (any size) streamed to workspace/uploads/<time>_<name>. Returns the saved path."""
        n = int(self.headers.get("Content-Length") or 0)
        name = re.sub(r"[^\w.\- ]", "_", unquote(self.headers.get("X-Filename") or "video.mp4"))[-120:].strip() or "video.mp4"
        if not re.search(r"\.(mp4|mov|mkv|webm|m4v|avi|flv|ts)$", name, re.I):
            return self.send_json(400, {"error": "that doesn't look like a video file"})
        if n <= 0 or n > config.disk_free_gb() * 2 ** 30 - 3 * 2 ** 30:
            return self.send_json(413, {"error": "not enough free disk space for this file"})
        up = config.WORKSPACE / "uploads"
        up.mkdir(parents=True, exist_ok=True)
        dest = up / f"{int(time.time())}_{name}"
        left = n
        with open(dest, "wb") as fh:
            while left > 0:
                chunk = self.rfile.read(min(4 << 20, left))
                if not chunk:
                    break
                fh.write(chunk)
                left -= len(chunk)
        if left:
            dest.unlink(missing_ok=True)
            return self.send_json(400, {"error": "upload interrupted"})
        return self.send_json(200, {"path": str(dest), "name": name, "size": n})

    def media_upload(self):
        """A video / audio file or a picture you add to a track (upload button or dropped from File Explorer): raw
        body streamed to workspace/media/<name>."""
        n = int(self.headers.get("Content-Length") or 0)
        name = tracks.safe_name(unquote(self.headers.get("X-Filename") or ""))
        if not name:
            return self.send_json(400, {"error": "Add a video (mp4, mov, webm), a picture (png, jpg, webp) or audio (mp3, wav, m4a)"})
        if n <= 0 or n > min(4 * 2 ** 30, config.disk_free_gb() * 2 ** 30 - 3 * 2 ** 30):
            return self.send_json(413, {"error": "that file is too big"})
        folder = tracks.FOLDERS["media"]
        folder.mkdir(parents=True, exist_ok=True)
        dest, k = folder / name, 1
        while dest.exists():
            dest, k = folder / f"{Path(name).stem} ({k}){Path(name).suffix}", k + 1
        part, left = dest.with_name(dest.name + ".part"), n
        with open(part, "wb") as fh:
            while left > 0:
                chunk = self.rfile.read(min(4 << 20, left))
                if not chunk:
                    break
                fh.write(chunk)
                left -= len(chunk)
        if left:
            part.unlink(missing_ok=True)
            return self.send_json(400, {"error": "upload interrupted"})
        part.replace(dest)
        return self.send_json(200, tracks.info(dest, "media"))

    def do_POST(self):
        if LAN and LAN.handle(self, "POST"):
            return
        if self._bad_origin():
            return self.send_json(403, {"error": "forbidden"})
        if urlparse(self.path).path == "/api/upload":
            return self.upload()
        if urlparse(self.path).path == "/api/media/upload":
            return self.media_upload()
        n = int(self.headers.get("Content-Length") or 0)
        if n > 60 * 1024 * 1024:
            return self.send_json(413, {"error": "too big"})
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.send_json(400, {"error": "bad json"})
        p = urlparse(self.path).path
        try:
            if p == "/api/clip/export":
                return self.export_clip(d)
            return self.send_json(200, self.route(p, d))
        except (ValueError, KeyError, RuntimeError) as e:
            return self.send_json(400, {"error": str(e)[:300]})
        except Exception as e:
            traceback.print_exc()
            return self.send_json(500, {"error": str(e)[:300]})

    def export_clip(self, d):
        folder = (config.RUNS / d["run"]).resolve()
        if folder.parent != config.RUNS.resolve() or Path(d["name"]).name != d["name"]:
            raise ValueError("Invalid clip")
        short = load_short(d["run"], d["name"])
        movie = folder / Path(short["file"]).name
        fmt = d["format"]
        if fmt not in ("mp4", "mov", "mp3", "gif"):
            raise ValueError("Unsupported export format")
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / ("export." + fmt)
            exporting.export_movie(movie, output, d)
            return self.send_file(output)

    def route(self, p, d):
        if p == "/api/decide":
            set_meta(d["key"], decision=d.get("decision"))
            return {"ok": True}
        if p == "/api/settings":
            s = config.load_settings()
            new = d.get("settings") or {}
            for k, v in new.items():
                if k in config.DEFAULTS:
                    s[k] = {**s[k], **v} if isinstance(s.get(k), dict) and isinstance(v, dict) else v
            if s["look"]["style"] not in styles.AVAILABLE:
                raise ValueError("Choose one of the editing styles")
            config.save_settings(s)
            return {"settings": s}
        if p == "/api/make":
            if any(j["status"] == "running" and j["kind"] == "make" for j in JOBS.values()):
                raise RuntimeError("a project is already processing - wait for it to finish or stop it")
            raw = str(d.get("links") or "").strip()
            links = [x.strip() for x in re.split(r"[\s,]+", raw) if x.strip().startswith("http")]
            if raw and not links:
                raise ValueError("that doesn't look like a link - it should start with https://")
            upload = str(d.get("file") or "")
            if upload:
                f = Path(upload).resolve()
                if (config.WORKSPACE / "uploads").resolve() not in f.parents or not f.is_file():
                    raise ValueError("uploaded file not found")
                links = [str(f)]
            count = max(1, min(40, int(d.get("count") or config.load_settings()["shorts_per_run"])))
            length = d.get("length") if d.get("length") in pick.LENGTHS else "auto"
            focus = str(d.get("focus") or "")[:300]
            window = str(d.get("window") or "").strip() or None
            if window and not re.fullmatch(r"[\d:.]+-[\d:.]+", window):
                raise ValueError("timeframe must look like 0:10:00-1:00:00")
            title = "Uploading" if upload else ("New project" if links else f"Newest: {d.get('query') or config.load_settings()['query']}")
            style = d.get("style")
            if style is not None and style not in styles.AVAILABLE:
                raise ValueError("Choose one of the editing styles")
            rid, _, _ = pipeline.new_run(slug(Path(upload).stem if upload else (title if not links else "project"), 20),
                                         {"count": count, "length": length, "focus": focus, "window": window or ""})
            try:   # the editor's time estimate (measured on this PC): the project card counts it down
                eta = max(0.0, min(86400.0, float(d.get("eta") or 0)))
            except (TypeError, ValueError):
                eta = 0.0
            pipeline.Project(rid).update(title=Path(upload).name.split("_", 1)[-1] if upload else title, eta=eta)
            j = start_job("make", lambda: {"run": pipeline.make(count, links or None, window, d.get("query") or None,
                                                                length=length, focus=focus, rid=rid, style=style,
                                                                captions=d.get("captions") is not False)[0]},
                          label=f"{count} clips" + (" from your file" if upload else " from a link" if links else ""), run=rid)
            return {"job": j["id"], "run": rid}
        if p == "/api/clip/cleanup":
            sh = load_short(d["run"], d["name"])
            return {"cuts": cleanup.speech_cleanup(sh["source"], sh["start"], sh["end"], own=[w for w in sh.get("words_src") or [] if not w.get("other")] or None)}
        if p == "/api/clip/save":
            sh, changes = prepare_save(d)
            key = pre_key(d)
            def save_job():
                # the draft was already exported in the background (CapCut's silent export): publish that
                done = pipeline.prerender_take(d["run"], d["name"], key)
                if not done:
                    pipeline.prerender_cancel(d["run"], d["name"])
                    done = pipeline.rerender(d["run"], d["name"], changes)
                drop_draft(d["run"], d["name"], d.get("changes"))
                return {"name": done["name"]}
            j = start_job("look", save_job, label=f"Exporting {sh.get('hook', '')[:30] or 'clip'}", run=d["run"])
            return {"job": j["id"]}
        if p == "/api/clip/draft":   # Save: keep the edit (instant); Export renders it
            f = draft_file(d["run"], d["name"])
            state = d.get("state")
            if not isinstance(state, str) or len(state) > 4_000_000:
                raise ValueError("Invalid draft")
            sh = load_short(d["run"], d["name"])
            if d.get("clear"):   # saved back to exactly the rendered version
                f.unlink(missing_ok=True)
                pipeline.prerender_cancel(d["run"], d["name"])
                return {"ok": True}
            _, changes = prepare_save(d)   # the same checks as before: a bad edit is refused when you save it
            config.write_json(f, {"state": state, "changes": d.get("changes") or {}, "made": sh.get("made"), "saved": time.time()})
            if (d.get("changes") or {}).get("plan_redo"):
                return {"ok": True, "skipped": "AI re-edit runs on Export"}
            # you saved: finish the background export at full speed so Export is ready (FilmCraft's export queue)
            key = pre_key(d)
            e = pipeline.prerender_start(d["run"], d["name"], key, changes)
            e["prio"].boost()
            return {"ok": True, "key": key, **pipeline.prerender_status(key)}
        if p == "/api/clip/prerender":   # render the draft in the background while you edit
            if d.get("cancel"):
                pipeline.prerender_cancel(d["run"], d["name"])
                return {"ok": True}
            if (d.get("changes") or {}).get("plan_redo"):
                return {"skipped": "AI re-edit runs on Save"}
            sh, changes = prepare_save(d)
            key = pre_key(d)
            pipeline.prerender_start(d["run"], d["name"], key, changes)
            return {"key": key, **pipeline.prerender_status(key)}
        if p == "/api/project/rename":
            rd = config.RUNS / d["run"]
            if not rd.is_dir():
                raise ValueError("no such project")
            pipeline.Project(d["run"]).update(title=str(d.get("title") or "")[:120])
            return {"ok": True}
        if p == "/api/project/delete":
            rid = str(d["run"])
            rd = (config.RUNS / rid).resolve()
            if config.RUNS.resolve() not in rd.parents or not rd.is_dir():
                raise ValueError("no such project")
            if any(j["status"] == "running" and j.get("run") == rid for j in JOBS.values()):
                raise RuntimeError("stop this project first")
            shutil.rmtree(rd)
            with STATE_LOCK:
                st = config.load_state()
                st["shorts"] = {k: v for k, v in st["shorts"].items() if not k.startswith(rid + "/")}
                config.save_state(st)
            return {"ok": True}
        if p == "/api/edit":
            sh = load_short(d["run"], d["name"])
            ask = str(d.get("ask") or "").strip()
            if not ask:
                raise ValueError("say what to change")
            def work():
                from sclip.util import log
                log(f"asking {config.load_settings()['ai']}: {ask}")
                ch = pick.edit(sh, ask, context_for({"run": d["run"], "name": d["name"], **sh}))
                if not ch:
                    raise RuntimeError("the AI suggested no change")
                log("changes: " + json.dumps(ch, ensure_ascii=False))
                if "layout" in ch:
                    ch["layout_choice"] = ch.pop("layout")
                r = pipeline.rerender(d["run"], d["name"], ch)
                set_meta(f"{d['run']}/{r['name']}", note=ask[:200])
                return {"name": r["name"]}
            j = start_job("edit", work, label=f"Change: {ask[:40]}")
            return {"job": j["id"]}
        if p == "/api/look":
            changes = {k: v for k, v in (d.get("changes") or {}).items()
                       if k in ("caption_style", "caption_size", "flip", "layout", "watermark", "font", "highlight_color",
                                "caption_color", "hook", "title", "hashtags", "start", "end", "keywords")}
            if "layout" in changes:
                changes["layout_choice"] = changes.pop("layout")
            j = start_job("look", lambda: {"name": pipeline.rerender(d["run"], d["name"], changes)["name"]}, label="New look version")
            return {"job": j["id"]}
        if p == "/api/voice":
            sh = load_short(d["run"], d["name"])
            m = re.fullmatch(r"data:([\w/+.-]+)(?:;[^,]*)?;base64,(.+)", d.get("audio") or "", re.S)
            if not m:
                raise ValueError("no recording received")
            ext = {"audio/webm": "webm", "audio/mp4": "m4a", "audio/ogg": "ogg", "audio/wav": "wav", "audio/mpeg": "mp3"}.get(m[1].split(";")[0], "webm")
            rd = config.RUNS / d["run"]
            rec = rd / "_voice" / f"{d['name']}_{uuid.uuid4().hex}.{ext}"
            rec.parent.mkdir(parents=True, exist_ok=True)
            rec.write_bytes(base64.b64decode(m[2]))
            def work():
                root = sh.get("root") or sh["name"]
                with pipeline.next_version(rd, root) as (staging, name, v):
                    voice.add_voice(rd / sh["file"], rec, float(d.get("at") or 0), staging / f"{name}.mp4")
                    shutil.copy(rd / sh["cover"], staging / f"{name}_cover.jpg") if sh.get("cover") and (rd / sh["cover"]).exists() else None
                    shutil.copy(rd / f"{sh['name']}.txt", staging / f"{name}.txt") if (rd / f"{sh['name']}.txt").exists() else None
                    config.write_json(staging / f"{name}.json", dict(sh, name=name, file=f"{name}.mp4", cover=f"{name}_cover.jpg", root=root,
                                                               version=v, parent=sh["name"], voice={"at": float(d.get("at") or 0), "file": rec.name}))
                return {"name": name}
            j = start_job("voice", work, label="Add your voice")
            return {"job": j["id"]}
        if p == "/api/streamers":
            s = config.load_settings()
            clean = []
            for x in d.get("streamers", []):
                h = re.sub(r"[^\w.-]", "", str(x.get("handle", "")))
                if h:
                    clean.append({"platform": x.get("platform", "twitch"), "handle": h, "name": str(x.get("name") or h)[:40],
                                  "permission": x.get("permission", "unknown")})
            s["streamers"] = clean
            config.save_settings(s)
            return {"streamers": clean}
        if p == "/api/autopilot":
            return autopilot.enable(d.get("time", "09:00"), int(d.get("count", 10))) if d.get("enabled") else autopilot.disable()
        if p == "/api/schedule/preview":
            s = config.load_settings()
            s["schedule"] = {"every_minutes": int(d.get("every_minutes", 90)), "start": d.get("start", "10:00")}
            config.save_settings(s)
            return {"plan": schedule_plan(s["schedule"]["every_minutes"], s["schedule"]["start"])}
        if p == "/api/schedule/apply":
            plan = d.get("plan") or []
            for x in plan:
                set_meta(x["key"], scheduled=x["at"])
            return {"ok": True, "count": len(plan)}
        if p == "/api/schedule/clear":
            set_meta(d["key"], scheduled=None)
            return {"ok": True}
        if p == "/api/posted":
            set_meta(d["key"], posted=datetime.datetime.now().strftime("%Y-%m-%d %H:%M") if d.get("posted") else None)
            return {"ok": True}
        if p == "/api/delete":
            rd = config.RUNS / d["run"]
            sh = load_short(d["run"], d["name"])
            for f in (sh.get("file"), sh.get("cover"), sh.get("caption_preview"), f"{d['name']}.txt", f"{d['name']}.json",
                      f"{d['name']}.caption-preview.mp4"):
                if f and (rd / f).exists():
                    (rd / f).unlink()
            set_meta(f"{d['run']}/{d['name']}", decision=None, scheduled=None)
            return {"ok": True}
        if p == "/api/cleanup":
            freed = 0
            for d_ in (config.WORKSPACE / "cache",):
                if d_.exists():
                    freed += sum(f.stat().st_size for f in d_.rglob("*") if f.is_file())
                    shutil.rmtree(d_)
            for f in config.SRC.glob("*/audio.m4a"):
                freed += f.stat().st_size
                f.unlink()
            return {"freed_gb": round(freed / 2 ** 30, 2)}
        if p == "/api/claude/login":
            ai.open_claude_login()
            return {"ok": True}
        if p == "/api/claude/logout":
            if any(j["status"] == "running" for j in JOBS.values()) and ai.active():
                raise RuntimeError("Claude is working right now - wait for it to finish or press Stop all first")
            return ai.claude_logout()
        if p == "/api/stop-all":
            return stop_everything()
        if p == "/api/lan/reset":   # "Sign out all devices": new code, every paired device forgotten (Acer only)
            if not LAN or LAN.remote(self):
                raise ValueError("only on this computer")
            LAN.reset()
            return LAN.info()
        if p == "/api/restart":   # the dashboard's Restart button: load the newest code (never while something runs)
            busy = any(j["status"] == "running" for j in JOBS.values())
            if busy:
                return {"ok": False, "error": "Something is still running - restart when it's done"}
            import os
            import sys
            argv = [sys.executable] + sys.argv + ([] if "--no-open" in sys.argv else ["--no-open"])
            def again():
                print("Restarting with the newest version…", flush=True)
                if SERVER:
                    SERVER.server_close()
                os.execv(sys.executable, argv)
            threading.Timer(0.4, again).start()
            return {"ok": True}
        if p == "/api/quit":   # a newer copy of the app is starting: hand over the port (never while something runs)
            busy = any(j["status"] == "running" for j in JOBS.values())
            if busy:
                return {"ok": False, "busy": True}
            threading.Timer(0.3, lambda: SERVER and SERVER.shutdown()).start()
            return {"ok": True}
        if p == "/api/ai/test":
            which = config.load_settings().get("ai", "none")
            if which == "none":
                return {"ok": False, "detail": "AI is set to 'No AI'. Pick one above first."}
            t0 = time.time()
            try:
                r = ai.ask_json('Reply with ONLY this JSON, filled in: {"ok": true, "model": "<your model name>", '
                                '"tools": "<every tool or connector you could call right now, or none>"}', timeout=120,
                                what="Testing the connection")
            except Exception as e:
                return {"ok": False, "detail": str(e)[:300]}
            return {"ok": bool(isinstance(r, dict) and r.get("ok")), "provider": which, "seconds": round(time.time() - t0, 1),
                    "model": str(r.get("model", "")) if isinstance(r, dict) else "", "tools": str(r.get("tools", "")) if isinstance(r, dict) else ""}
        if p == "/api/open-folder":
            from sclip.plat import open_path
            target = config.RUNS / d["run"] if d.get("run") else config.RUNS
            open_path(target)
            return {"ok": True}
        raise ValueError("unknown action")


class _Server(ThreadingHTTPServer):
    """The port belongs to ONE Stream Clipper. On Windows, without this a Mac-access copy (0.0.0.0) and a local copy
    (127.0.0.1) could both hold 8765 - the Mac then kept talking to old code."""
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def _replace_running(port, host="127.0.0.1"):
    """Running `clipper.py app` again = a restart, not a second copy: an older Stream Clipper on this port is asked
    to step aside (it refuses while it is making clips - then that one stays and is opened instead).
    Returns "free", "busy" or None (the port is used by something else)."""
    import urllib.request
    host = f"localhost:{port}"
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/quit", data=b"{}", method="POST",
                                 headers={"Host": host, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            if "StreamClipper" not in (r.headers.get("Server") or ""):
                return None
            ans = json.loads(r.read() or b"{}")
    except Exception:
        return None
    if not ans.get("ok"):
        return "busy" if ans.get("busy") else None
    for _ in range(100):   # wait for it to let go of the port - tried on the address we will listen on: on the Mac
        time.sleep(0.1)    # 0.0.0.0 could be taken while the old copy still held 127.0.0.1 (it then moved to 8766)
        try:
            _Server((host, port), Handler).server_close()
            return "free"
        except OSError:
            continue
    return None


SERVER = None
LAN = None   # Mac access (Windows only, --lan): see app/lan.py


def serve(port=8765, open_browser=True, lan=False):
    global PORT, SERVER, LAN
    import os
    if lan and os.name != "nt" and os.environ.get("SCLIP_LAN_TEST") != "1":
        raise SystemExit("--lan (Mac access) is only for the Windows version")
    config.ensure_dirs()
    state = _replace_running(port, "0.0.0.0" if lan else "127.0.0.1")   # always ask a running copy (local or Mac access) to step aside first
    if state:
        if state == "busy":
            url = f"http://localhost:{port}"
            print(f"Framova is already running at {url} and is busy making clips - opened that one.\n"
                  "Run this again when it's done to restart it with the newest version.", flush=True)
            webbrowser.open(url)
            return
        if state == "free":
            print("Restarted: the older copy of Framova was closed.", flush=True)
    for p in range(port, port + 20):
        try:
            srv = _Server(("0.0.0.0" if lan else "127.0.0.1", p), Handler)
            PORT = p
            SERVER = srv
            break
        except OSError:
            continue
    else:
        raise SystemExit("no free port")
    def warm_previews():   # draw the style cards ahead of time so the picker never shows empty boxes
        from sclip import render as render_mod
        newest = max(styles.newest(), (config.ROOT / "sclip" / "captions.py").stat().st_mtime)
        for sid in styles.AVAILABLE:
            f = config.WORKSPACE / "previews" / f"{sid}.jpg"
            if not f.exists() or f.stat().st_mtime < newest:
                try:
                    with PREVIEW_LOCK:
                        render_mod.style_preview(sid, f)
                except Exception:
                    traceback.print_exc()
    threading.Thread(target=warm_previews, daemon=True).start()
    url = f"http://localhost:{PORT}"
    print(f"Framova is running at {url}  (Ctrl+C to stop)", flush=True)
    if lan:
        from app.lan import Lan
        LAN = Lan(PORT)
        i = LAN.info()
        print(f"Mac access ON: open {i['url']} on your Mac, pairing code {i['code']}", flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
