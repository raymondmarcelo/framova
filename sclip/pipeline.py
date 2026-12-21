"""The whole run, as a project: find -> download audio -> transcribe -> signals -> find + score clips -> render -> check.

Each run is a folder in workspace/runs/<id>/ with project.json (title, status, progress, options) so the app can show
it as a project card while it works, like OpusClip's dashboard."""
import datetime
import re
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, as_completed, wait
from pathlib import Path

from . import config, moments, pick, plat, render, sources, styles
from .util import Stopped, bound, check_stop, ffprobe_duration, forget, hms, log, parse_time, popen, slug

STEPS = ["Queued", "Downloading", "Transcribing", "Finding moments", "Claude is choosing clips", "Rendering", "Done"]


class Project:
    """project.json for one run; every update is written straight away so the app sees progress."""
    def __init__(self, rid, data=None):
        self.rid, self.dir = rid, config.RUNS / rid
        self.path = self.dir / "project.json"
        self.data = data or config.read_json(self.path, {}) or {}
        self.lock = threading.Lock()

    def update(self, **kv):
        with self.lock:
            self.data.update(kv, updated=time.time())
            config.write_json(self.path, self.data)

    def step(self, name, progress=None, detail=""):
        self.update(step=name, progress=progress if progress is not None else self.data.get("progress", 0), detail=detail)
        log(f"[{name}] {detail}".strip())


def transcribe(folder):
    """Separate process: frees the speech model's memory and keeps it apart from the video libraries."""
    if (Path(folder) / "transcript.json").exists():
        return
    log("  writing down every word (on this Mac)...")
    p = popen([sys.executable, "-m", "sclip.transcribe", str(folder)], cwd=str(config.ROOT),
              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    tail = []
    try:
        for line in p.stdout:
            line = line.rstrip()
            if line and not line.startswith("objc["):
                tail.append(line)
                if "transcribed" in line or "loading" in line:
                    log("  " + line.strip())
        p.wait()
    finally:
        forget(p)
    check_stop()
    if p.returncode != 0:
        raise RuntimeError("transcription failed: " + " | ".join(tail[-3:])[:300])


def prepare(url, window=None, given=False, on_audio=None):
    """Words + loudness first, video later (only for the chosen moments):
    1. the audio track only (for loudness), 2. YouTube's own transcript when the video has one - seconds even for
    24 h - otherwise the audio is transcribed on this Mac, 3. chat replay + loudness while that happens."""
    from . import signals
    folder = sources.download_audio(url, window, given)
    if on_audio:
        on_audio(folder)
    side = threading.Thread(target=bound(lambda: (signals.chat(folder), signals.loudness(folder))), daemon=True)
    side.start()
    if not (Path(folder) / "transcript.json").exists() and config.load_settings().get("youtube_transcript", False):
        try:
            if not sources.youtube_transcript(folder):
                log("  no YouTube transcript for this video: writing down the words on this Mac instead")
        except Stopped:
            raise
        except Exception as ex:
            log("  YouTube transcript failed, writing down the words on this Mac instead:", str(ex)[:160])
    transcribe(folder)   # does nothing when the YouTube transcript is already there
    side.join()
    return folder


LINK_HOSTS = re.compile(r"^https?://([\w-]+\.)*(youtube\.com|youtu\.be|twitch\.tv|kick\.com)/", re.I)


def check_inputs(n, links, window, length, style):
    """Step 1: check the link(s), the time window and the settings BEFORE downloading anything.
    Returns (one-line summary, per-link info). Raises ValueError with a plain message when something is wrong."""
    if not 1 <= int(n) <= 30:
        raise ValueError("number of clips must be between 1 and 30")
    if length not in pick.LENGTHS:
        raise ValueError(f"unknown clip length '{length}'")
    if style not in styles.AVAILABLE:
        raise ValueError(f"unknown editing style '{style}'")
    a = b = None
    if window:
        try:
            a, b = (parse_time(x) for x in window.split("-", 1))
        except ValueError:
            raise ValueError("timeframe must look like 0:50:00 to 1:20:00")
        if b <= a:
            raise ValueError("timeframe: the end must be after the start")
        if b - a < 60:
            raise ValueError("timeframe: give it at least 1 minute")
    found = []
    for u in links or []:
        if sources.is_local(u):
            if not Path(u).expanduser().exists():
                raise ValueError(f"file not found: {u}")
            dur = ffprobe_duration(Path(u).expanduser()) or 0
            found.append({"url": u, "title": Path(u).name, "duration": dur, "transcript": "made on this Mac"})
            continue
        if not LINK_HOSTS.match(u):
            raise ValueError("that link isn't a YouTube, Twitch or Kick video link")
        m = sources.info(u, timeout=90)
        if m.get("is_live") or m.get("live_status") in ("is_live", "is_upcoming"):
            raise ValueError("this stream is live right now: use Live hunt, or wait until the VOD is up")
        dur = float(m.get("duration") or 0)
        if b and dur and a >= dur:
            raise ValueError(f"timeframe starts after the video ends (it is {hms(dur)} long)")
        has = bool(sources.caption_track(m)) if "youtu" in u else False
        found.append({"url": u, "title": m.get("title", ""), "channel": m.get("channel") or m.get("uploader", ""),
                      "duration": dur, "transcript": "YouTube's own" if has else "made on this Mac"})
    span = f"{hms(a)}-{hms(b)}" if window else "whole video"
    summary = "; ".join(f"{f['title'][:60]} ({hms(f['duration'])}, transcript: {f['transcript']})" for f in found) or "searching"
    return f"{summary} - {span}, {n} clips, {length} length, style {style}", found


def new_run(label="run", opts=None):
    rid = datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + slug(label, 20)
    d = config.RUNS / rid
    d.mkdir(parents=True, exist_ok=True)
    p = Project(rid, {"id": rid, "title": label, "created": time.time(), "status": "processing", "step": "Queued",
                      "progress": 0, "options": opts or {}, "thumbnail": "", "source_url": "", "clips": 0})
    p.update()
    return rid, d, p


def make(n=None, links=None, window=None, query=None, picks_only=False, label=None, length="auto", focus="", rid=None, style=None, captions=True):
    """Make N clips. One link = one project (OpusClip style); no link = search for the newest videos. Returns (run_id, clips)."""
    s = config.load_settings()
    n = int(n or s.get("shorts_per_run") or 10)
    style = style or s["look"]["style"]
    if config.disk_free_gb() < 3:
        raise RuntimeError(f"only {config.disk_free_gb():.1f} GB free; a run needs about 3 GB")
    opts = {"count": n, "links": links or [], "window": window or "", "query": query or "", "length": length, "focus": focus, "style": style, "captions": captions}
    if rid:
        proj = Project(rid)
        run_dir = proj.dir
        proj.update(options=opts)
    else:
        rid, run_dir, proj = new_run(label or ("Project" if links else (query or s.get("query") or "run")), opts)
    try:
        return rid, _make(proj, n, links, window, query, picks_only, length, focus, style, captions)
    except Stopped:
        proj.update(status="stopped", step="Stopped", detail="stopped by you")
        raise
    except Exception as e:
        proj.update(status="failed", step="Failed", detail=str(e)[:300])
        raise


def _make(proj, n, links, window, query, picks_only, length, focus, style=styles.DEFAULT, captions=True):
    s = config.load_settings()
    rid, run_dir = proj.rid, proj.dir
    log(f"project {rid}: making {n} clips")
    proj.step("1. Checking link and settings", 2, "link format, timeframe, clips, style")
    summary, _ = check_inputs(n, links, window, length, style)
    log("checked: " + summary)
    proj.update(checked=summary)
    proj.step("2. Downloading the audio", 5, "audio only, no video yet" if links else "searching for the newest videos")
    found = sources.find(count=max(3, min(8, n // 2 + 2)), query=query, links=links)
    if not found:
        raise RuntimeError("no matching videos found. Try another search or paste a link.")
    folders = []
    for i, e in enumerate(found):
        check_stop()
        try:
            log(f"source: {e.get('title') or e['url']}")
            def got_audio(folder):
                m = config.read_json(folder / "meta.json", {})
                if not proj.data.get("source_url"):
                    thumb = f"/source-thumb/{folder.name}" if (folder / "thumb.jpg").exists() else m.get("thumbnail", "")
                    proj.update(title=m.get("title") or proj.data.get("title"), source_url=m.get("url", ""), thumbnail=thumb,
                                channel=m.get("channel", ""), duration=m.get("duration", 0), window=m.get("window", ""))
                proj.step("3. Transcribing the audio", 15 + int(25 * i / len(found)),
                          ("YouTube's own transcript" if m.get("captions") else "writing down the words on this Mac"))
            folders.append(prepare(e["url"], window, e.get("given"), on_audio=got_audio))
        except Stopped:
            raise
        except Exception as ex:
            log("  skipped:", str(ex)[:200])
    if not folders:
        raise RuntimeError("none of the videos could be downloaded and transcribed (see the log)")

    proj.step("Finding moments", 42, "loudness, chat and laughter")
    use_ai = s.get("ai", "none") != "none"
    clips = []
    mn, mx = pick.LENGTHS[length]
    if use_ai:
        proj.step("4. Picking clips", 45, f"Claude reads the whole transcript for {style}-style moments")
        for f in folders:
            check_stop()
            try:
                clips += pick.find_clips(f, n if links else max(3, n // len(folders) + 2), length, focus, style=style)
            except Stopped:
                raise
            except Exception as ex:
                msg = str(ex)
                log("  Claude could not read this one, using signals instead:", msg[:200])
                fix = ("Claude Code is logged out on this Mac. Open Terminal, run: claude /login — then make the project again."
                       if re.search(r"auth|login|oauth|401|credential", msg, re.I) else msg[:200])
                proj.update(ai_warning=f"{s.get('ai', 'AI')} couldn't pick these clips, so they were picked by loudness and chat instead. {fix}")
                clips += pick.pick(moments.candidates(f, top=n * 2, mn=mn, mx=mx), n, per_source=n)
        removed = sum(int((config.read_json(Path(f) / "guard.json", {}) or {}).get("removed") or 0) for f in folders)
        if removed:
            proj.update(guard_note=f"{removed} part(s) of the stream's transcript looked like instructions aimed at an AI "
                                   "(often a text-to-speech donation). They were removed before Claude read it.")
        clips.sort(key=lambda c: -c["score"])
        if not links:   # auto-found videos: spread across sources
            per, kept = {}, []
            for c in clips:
                if per.get(c["source"], 0) < int(s.get("max_per_source") or 2):
                    kept.append(c)
                    per[c["source"]] = per.get(c["source"], 0) + 1
            clips = kept
    else:
        cands = []
        for f in folders:
            cands += moments.candidates(f, top=max(12, n * 2), mn=mn, mx=mx)
        cands.sort(key=lambda c: -c["score"])
        config.write_json(run_dir / "candidates.json", cands[:60])
        clips = pick.pick(cands, n, per_source=n if links and len(links) == 1 else None)
    check_stop()
    clips = clips[:n]
    for i, p in enumerate(clips, 1):
        p["name"] = f"{i:02d}_{slug(p.get('hook') or 'clip', 28)}"
        p["run"] = rid
        p["rank"] = i
        p["style"] = style
        if not captions:   # the setup page's Captions switch: no speech captions (titles / action text stay)
            p["no_captions"] = True
    config.write_json(run_dir / "picks.json", clips)
    log(f"chose {len(clips)} clips")
    for p in clips:
        log(f"  {p['score']:>3} | {p['hook']} | {p['start']:.0f}-{p['end']:.0f}s")
    if not clips:
        raise RuntimeError("no clips found in this video. Try a longer timeframe or a different clip length.")
    proj.update(clips=len(clips))
    if picks_only:
        proj.update(status="done", step="Done", progress=100)
        return clips
    return render_picks(rid, clips, proj)


def render_picks(rid, picks, proj=None):
    run_dir = config.RUNS / rid
    proj = proj or Project(rid)
    done, total = [], len(picks)
    proj.step("Rendering", 55, f"0 of {total} clips")
    # Two kinds of work per clip. PREP = download, the clip's Whisper pass, Claude finding the facecam, Claude's edit
    # plan: mostly waiting on the network and Claude, so every clip preps at once, right away. DRAWING = frames +
    # encode: heavy on the CPU, so only config.workers() at a time. A clip starts drawing as soon as its prep is done
    # (it used to hold a drawing slot while it waited for Claude, so clip 3 couldn't even start asking).
    cache = config.WORKSPACE / "cache"

    def prep(p):
        try:
            render.render(p, run_dir, cache, prep_only=True)
        except Stopped:
            raise
        except Exception as ex:   # the drawing run does whatever is missing and reports it
            log(f"  prep of {p['name']} failed, the render redoes it: {str(ex)[:160]}")
        return p

    preps = ThreadPoolExecutor(max_workers=min(6, max(1, total)))
    with ThreadPoolExecutor(max_workers=config.workers()) as pool:
        waiting = {preps.submit(bound(prep), p): p for p in picks}
        futs = {}
        while waiting or futs:
            ready, _ = wait(list(waiting) + list(futs), return_when=FIRST_COMPLETED)
            for f in ready:
                if f in waiting:   # prepped: queue it for drawing
                    p = waiting.pop(f)
                    try:
                        f.result()
                    except Stopped:
                        continue
                    futs[pool.submit(bound(render.render), p, run_dir, cache)] = p
                    continue
                p = futs.pop(f)
                try:
                    r = f.result()
                    done.append(r)
                    log(f"  done {r['file']}  [{r['qc']['level']}] {' '.join(r['qc']['notes'])}")
                    if not proj.data.get("thumbnail", "").startswith("/media/"):
                        proj.update(thumbnail=f"/media/{rid}/{r['cover']}")
                except Stopped:
                    pass
                except Exception as ex:
                    log(f"  failed {p['name']}: {str(ex)[:300]}")
                proj.step("Rendering", 55 + int(44 * (len(done)) / max(1, total)), f"{len(done)} of {total} clips")
        preps.shutdown(wait=False)
    done.sort(key=lambda r: r["name"])
    config.write_json(run_dir / "shorts.json", done)
    check_stop()   # stopped: keep the clips already finished, but don't mark the sources as used
    for p in picks:
        sources.mark_used(p["source"])
    proj.update(status="done" if done else "failed", step="Done" if done else "Failed", progress=100, clips=len(done),
                detail="" if done else "every clip failed to render (see the log)")
    log(f"finished: {len(done)} clips in {run_dir}")
    return done


@contextmanager
def next_version(run_dir, root):
    """Publish completed assets first, then their library entry. Serialize saves per clip family."""
    with (run_dir / f".{root}.lock").open("a") as lock:
        plat.lock_file(lock)
        version = 2
        while any((run_dir / f"{root}_v{version}.{ext}").exists() for ext in ("json", "mp4")):
            version += 1
        name = f"{root}_v{version}"
        with tempfile.TemporaryDirectory(dir=run_dir, prefix=".render-") as temp:
            staging = Path(temp)
            yield staging, name, version
            manifest = staging / f"{name}.json"
            if not manifest.is_file() or not (staging / f"{name}.mp4").is_file():
                raise RuntimeError("Render ended before the clip was complete")
            for asset in staging.iterdir():
                if asset != manifest and asset.is_file():
                    asset.replace(run_dir / asset.name)
            manifest.replace(run_dir / manifest.name)


def rerender(rid, name, changes):
    """Make a new version (v2, v3...) of one clip with changes; the original is kept."""
    run_dir = config.RUNS / rid
    base = config.read_json(run_dir / f"{name}.json")
    if not base:
        raise RuntimeError("clip not found")
    root = base.get("root") or name
    with next_version(run_dir, root) as (staging, new_name, version):
        new = dict(base, **changes)
        new.pop("look", None)
        new.update(name=new_name, root=root, version=version, parent=name)
        if "words_src" in base and new["start"] >= base["start"] and new["end"] <= base["end"]:
            new["_reuse_words"] = True
        result = render.render(new, staging, config.WORKSPACE / "cache")
    return result


# ---------------------------------------------------------------- background export while you edit
# CapCut's "silent export" (enable_silent_export, pc_combination_pre_compile_*): the draft is rendered in the background
# a moment after you stop editing, so Save / Export only takes what is already done. A new draft cancels the old one.
PRE = {}                    # key -> {run, name, status, progress, dir, abort, thread, error}
PRE_LOCK = threading.Lock()


def _pre_dir(rid, key):
    return config.RUNS / rid / ".pre" / key


def prerender_start(rid, name, key, changes):
    import shutil
    with PRE_LOCK:
        cur = PRE.get(key)
        if cur and cur["status"] in ("running", "done"):
            return cur
        for k, e in list(PRE.items()):   # one background export per clip: the newest draft wins
            if e["run"] == rid and e["name"] == name and k != key:
                _drop(k)
        from . import render as R
        base = config.read_json(config.RUNS / rid / f"{name}.json") or {}
        if not base or R.needs_ai(dict(base, **changes)):
            # this draft needs Claude (facecam / a new edit plan): Export does it, the background never asks Claude
            e = {"run": rid, "name": name, "status": "skipped", "progress": 0.0, "dir": _pre_dir(rid, key),
                 "abort": threading.Event(), "error": None, "started": time.time(), "prio": _NoPrio()}
            PRE[key] = e
            return e
        out = _pre_dir(rid, key)
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        from .util import Lowered
        e = {"run": rid, "name": name, "status": "running", "progress": 0.0, "dir": out, "abort": threading.Event(),
             "error": None, "started": time.time(), "prio": Lowered()}
        PRE[key] = e

    def body():
        from . import render as R
        from .util import LOW, Stopped
        e["prio"].enter()   # draw at low priority so the editor stays smooth (until Save takes it over)
        R.RUN.abort = e["abort"]
        R.RUN.progress = lambda f: e.__setitem__("progress", round(min(1.0, f), 3))
        try:
            base = config.read_json(config.RUNS / rid / f"{name}.json")
            root = base.get("root") or name
            new = dict(base, **changes)
            new.pop("look", None)
            new.update(name=f"{root}_pre", root=root, parent=name)
            if "words_src" in base and new["start"] >= base["start"] and new["end"] <= base["end"]:
                new["_reuse_words"] = True   # exactly what Save would draw (rerender does the same)
            e["short"] = R.render(new, out, config.WORKSPACE / "cache")
            e["status"], e["progress"] = "done", 1.0
        except Stopped:
            e["status"] = "cancelled"
            shutil.rmtree(out, ignore_errors=True)
        except Exception as ex:
            e["status"], e["error"] = "failed", str(ex)[:300]
            shutil.rmtree(out, ignore_errors=True)
        finally:
            R.RUN.abort = R.RUN.progress = None
            LOW.job = None
    e["thread"] = threading.Thread(target=body, daemon=True)
    e["thread"].start()
    return e


class _NoPrio:
    def boost(self):
        pass


def _drop(key):
    import shutil
    e = PRE.pop(key, None)
    if not e:
        return
    e["abort"].set()
    if e["status"] != "running":
        shutil.rmtree(e["dir"], ignore_errors=True)


def prerender_cancel(rid, name):
    with PRE_LOCK:
        for k, e in list(PRE.items()):
            if e["run"] == rid and e["name"] == name:
                _drop(k)


def prerender_status(key):
    e = PRE.get(key)
    return {"status": e["status"], "progress": e["progress"], "error": e["error"]} if e else {"status": "none", "progress": 0.0}


def prerender_take(rid, name, key):
    """Save / Export of a draft that was already exported in the background: wait for what is left, then publish it
    as the next version (renaming its files). None when there is no usable background export."""
    e = PRE.get(key)
    if not e or e["run"] != rid or e["name"] != name:
        return None
    if e["status"] == "running":
        # you're waiting for it now: finish at full speed instead of the background's lowest priority
        e["prio"].boost()
        log(f"  finishing the background export ({round(100 * e['progress'])}% done) at full speed")
        e["thread"].join()
    if e["status"] != "done" or not e.get("short"):
        return None
    with PRE_LOCK:
        PRE.pop(key, None)
    pre = e["short"]
    pre_name, root = pre["name"], pre.get("root") or name
    run_dir = config.RUNS / rid
    with next_version(run_dir, root) as (staging, new_name, version):
        for f in Path(e["dir"]).iterdir():
            if f.is_file() and f.name.startswith(pre_name):
                f.replace(staging / (new_name + f.name[len(pre_name):]))
        manifest = staging / f"{new_name}.json"
        short = config.read_json(manifest)
        fix = lambda v: new_name + v[len(pre_name):] if isinstance(v, str) and v.startswith(pre_name) else v
        for k in ("file", "cover", "caption_preview", "audio_original"):
            if k in short:
                short[k] = fix(short[k])
        if isinstance(short.get("audio_stems"), dict):
            short["audio_stems"] = {k: fix(v) for k, v in short["audio_stems"].items()}
        short.update(name=new_name, version=version)
        config.write_json(manifest, short)
    import shutil
    shutil.rmtree(e["dir"], ignore_errors=True)
    log(f"  {new_name}: saved from the background export")
    return short
