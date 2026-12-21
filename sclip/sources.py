"""Step 1: find source videos (search, your streamer list, or one link) and download their audio."""
import threading
import json
import re
import urllib.parse
from pathlib import Path

from . import config
from .util import log, run, slug, parse_time

# YouTube adds AI-dubbed audio tracks (Hindi, Spanish...) to many videos. Only the original one matches the video:
# yt-dlp marks it language_preference 10 ("original"). Smallest original first (speech recognition needs little),
# then any original, then whatever exists (videos with one track).
ORIGINAL_AUDIO = ("wa[language_preference>=10][abr>=48]/ba[language_preference>=10]/"
                  "ba[format_note*=original]/wa[abr>=48]/ba/b")
AUDIO_V = 2   # bump when the audio choice changes, so cached audio is downloaded again


def _js_runtime():
    """YouTube needs a JavaScript runtime to solve its player challenges (yt-dlp-ejs scripts, installed locally -
    never --remote-components). Without one yt-dlp falls back to limited clients that YouTube answers with
    "Sign in to confirm you're not a bot". yt-dlp only looks for deno by itself, so name what is installed."""
    for name in ("deno", "node", "bun"):
        p = config.tool(name)
        if p:
            return [name + ":" + p]
    return []


def ytdlp_base():
    """Public downloads only: never signs in, never reads browser cookies or logins."""
    js = _js_runtime()
    return ([config.need("yt-dlp"), "--no-warnings", "--ignore-config", "--no-cookies-from-browser", "--no-cookies"]
            + (["--js-runtimes", js[0]] if js else []) + ["--no-playlist"])


def ytdlp_error(ex):
    """yt-dlp's own reason in plain words (its message ends in cookie-FAQ links we never use)."""
    s = str(ex)
    m = re.search(r"ERROR:\s*(?:\[[^\]]+\]\s*)?(?:[\w-]{6,}:\s*)?(.+?)(?:\s*Use --cookies|\s*See\s+https?://|\s*\||$)", s)
    why = (m.group(1) if m else s).strip()
    if "confirm you" in why and "bot" in why:
        why += " YouTube blocked this request for now (too many from this connection). Try again in a few minutes."
    elif "confirm your age" in why or "age" in why.lower() and "restricted" in why.lower():
        why += " Age-restricted videos need a sign-in, which Framova never uses."
    elif "members" in why.lower() or "private" in why.lower():
        why += " Only public videos can be clipped."
    return why[:300]


def source_id(info):
    ext = (info.get("extractor_key") or info.get("ie_key") or "web").lower()
    ext = {"youtubetab": "youtube", "twitchvod": "twitch", "twitchstream": "twitch"}.get(ext, ext)
    return slug(f"{ext}_{info.get('id')}", 60)


def _flat(url, limit=20, timeout=120):
    r = run(ytdlp_base()[:-1] + ["--flat-playlist", "-J", "--playlist-end", str(limit), url], timeout=timeout, check=False)
    try:
        data = json.loads(r.stdout or "{}")
    except ValueError:
        return []
    return data.get("entries") or ([data] if data.get("id") else [])


def info(url, timeout=120):
    r = run(ytdlp_base() + ["-J", "--skip-download", url], timeout=timeout)
    return json.loads(r.stdout)


_PREVIEWS = {}


def link_preview(url, frames=16):
    """For the new-project card: title, length, best height, a thumbnail and a strip of `frames` frames spread over
    the whole video (from YouTube's storyboard tiles - no video download). Images saved under workspace/previews/link/.
    Returns a dict (cached per url while the app runs)."""
    if url in _PREVIEWS:
        return _PREVIEWS[url]
    import io
    import urllib.request
    from PIL import Image
    d = info(url, timeout=60)
    sid = source_id(d)
    out = config.WORKSPACE / "previews" / "link"
    out.mkdir(parents=True, exist_ok=True)
    fmts = d.get("formats") or []
    dur = float(d.get("duration") or 0)
    res = {"id": sid, "title": d.get("title") or "", "duration": dur, "uploader": d.get("uploader") or d.get("channel") or "",
           "height": max([f.get("height") or 0 for f in fmts if f.get("vcodec") not in (None, "none")] or [0]),
           "live": bool(d.get("is_live")), "thumb": None, "strip": None, "frames": 0}

    def get(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
            return Image.open(io.BytesIO(r.read())).convert("RGB")
    try:
        if d.get("thumbnail"):
            im = get(d["thumbnail"])
            im.thumbnail((640, 360))
            im.save(out / f"{sid}_thumb.jpg", quality=85)
            res["thumb"] = f"{sid}_thumb.jpg"
    except Exception:
        pass
    try:   # storyboard: grids of small frames; take the finest one with a manageable number of tiles
        sbs = [f for f in fmts if "storyboard" in (f.get("format_note") or "") and f.get("fragments")]
        sb = next((f for f in sorted(sbs, key=lambda f: -(f.get("width") or 0)) if len(f["fragments"]) <= 30), None)
        if sb and dur:
            cols, rows, w, h = sb["columns"], sb["rows"], sb["width"], sb["height"]
            per = float(sb["fragments"][0].get("duration") or dur) / (cols * rows)   # seconds per small frame
            strip, cache = Image.new("RGB", (w * frames, h)), {}
            for k in range(frames):
                t = (k + 0.5) * dur / frames
                cell = int(t // per)
                fi, ci = cell // (cols * rows), cell % (cols * rows)
                fi = min(fi, len(sb["fragments"]) - 1)
                if fi not in cache:
                    frag = sb["fragments"][fi]
                    cache[fi] = get(frag.get("url") or (sb.get("fragment_base_url", "") + frag.get("path", "")))
                g = cache[fi]
                x, y = (ci % cols) * w, (ci // cols) * h
                if y + h <= g.height and x + w <= g.width:
                    strip.paste(g.crop((x, y, x + w, y + h)), (k * w, 0))
            strip.save(out / f"{sid}_strip.jpg", quality=80)
            res.update(strip=f"{sid}_strip.jpg", frames=frames)
    except Exception:
        pass
    _PREVIEWS[url] = res
    return res


def streamer_urls(st):
    p, h = st.get("platform", "twitch"), st.get("handle", "").lstrip("@")
    if not h:
        return []
    if p == "twitch":
        return [f"https://www.twitch.tv/{h}/videos?filter=archives&sort=time"]
    if p == "youtube":
        return [f"https://www.youtube.com/@{h}/streams", f"https://www.youtube.com/@{h}/videos"]
    if p == "kick":
        return [f"https://kick.com/{h}/videos"]
    return []


def used_ids():
    return set(config.read_json(config.SRC / "used.json", []) or [])


def mark_used(sid):
    u = used_ids()
    u.add(sid)
    config.write_json(config.SRC / "used.json", sorted(u))


def find(count=5, query=None, links=None):
    """Return a list of candidate entries {url, title, channel, duration, id} - newest first."""
    s = config.load_settings()
    if links:
        return [{"url": u, "title": "", "given": True} for u in links]
    flt = re.compile(s.get("title_filter") or ".", re.I)
    max_sec = float(s.get("max_source_hours") or 4) * 3600
    seen, out = used_ids(), []
    pools = []
    for st in s.get("streamers", []):
        if st.get("permission") == "no":
            continue
        pools += streamer_urls(st)
    q = query or s.get("query") or "GTA 6"
    for extra in ("stream", "funny moments"):   # YouTube search, newest first (sp=CAI%3D = sort by upload date)
        pools.append("https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": f"{q} {extra}", "sp": "CAI="}))
    for url in pools:
        log("looking in", url)
        try:
            entries = _flat(url, 25)
        except Exception as e:
            log("  skipped:", str(e)[:120])
            continue
        for e in entries:
            title = e.get("title") or ""
            u = e.get("url") or e.get("webpage_url")
            if not u or not flt.search(title):
                continue
            if u and not u.startswith("http"):
                u = f"https://www.youtube.com/watch?v={u}"
            dur = float(e.get("duration") or 0)
            if not dur or dur < 120 or e.get("live_status") == "is_live":
                continue   # no length = live right now (that is the live hunt's job) or not a video
            key = slug(f"{(e.get('ie_key') or 'web').lower()}_{e.get('id')}", 60)
            if key in seen or any(o["url"] == u for o in out):
                continue
            out.append({"url": u, "title": title, "channel": e.get("channel") or e.get("uploader") or "", "duration": dur})
        if len(out) >= count * 2:
            break
    return out[:count]


def is_local(url):
    """A video file on this Mac (an upload or a path), not a web link."""
    u = str(url)
    return not u.startswith(("http://", "https://")) and Path(u).expanduser().is_file()


def local_meta(path):
    import hashlib
    from .util import ffprobe_duration, video_size
    p = Path(path).expanduser().resolve()
    h = hashlib.sha1(f"{p}|{p.stat().st_size}".encode()).hexdigest()[:8]
    w, hgt = video_size(p)
    title = re.sub(r"^\d{10,}_", "", p.stem).replace("_", " ")   # uploads are saved as <time>_<name>
    return {"id": slug(f"file_{p.stem}", 40) + "_" + h, "webpage_url": str(p), "title": title, "channel": "",
            "duration": ffprobe_duration(p), "extractor_key": "file", "width": w, "height": hgt}


def download_audio(url, window=None, given=False):
    """Download only the audio (or read it from a local file). Writes sources/<id>/audio.m4a + meta.json."""
    s = config.load_settings()
    local = is_local(url)
    meta = local_meta(url) if local else info(url)
    sid = meta["id"] if local else source_id(meta)
    folder = config.SRC / sid
    folder.mkdir(parents=True, exist_ok=True)
    dur = float(meta.get("duration") or 0)
    caps = {} if local else caption_track(meta)
    max_sec = float(s.get("max_source_hours") or 4) * 3600
    if caps and s.get("youtube_transcript", False):
        max_sec = max(max_sec, 30 * 3600)   # YouTube's transcript makes long streams cheap: no full transcription needed
    span = 2700 if config.light_mode() else 3600   # auto-found long streams: work on one slice (45 min on small Macs, else 1 h)
    if not window and not given and (dur > max_sec or (config.light_mode() and dur > span)):
        a = int(dur * 0.3)                              # found streams: skip the intro/setup part
        window = f"{a}-{int(min(dur, a + span))}"
        log(f"  long video ({dur / 3600:.1f} h): using {window.replace('-', ' to ')} s")
    elif not window and given and dur > max_sec:
        window = f"0-{int(max_sec)}"                    # your own link: the whole thing, up to the limit in Settings
        log(f"  long video ({dur / 3600:.1f} h): using the first {max_sec / 3600:.0f} h (change the timeframe to pick another part)")
    m = {
        "id": sid, "url": meta.get("webpage_url") or url, "title": meta.get("title") or "",
        "channel": meta.get("channel") or meta.get("uploader") or "", "duration": dur,
        "platform": (meta.get("extractor_key") or "").lower(), "upload_date": meta.get("upload_date") or "",
        "is_live": bool(meta.get("is_live")), "width": meta.get("width"), "height": meta.get("height"),
        "thumbnail": meta.get("thumbnail") or "", "local": local, "captions": caps,
        "window": window or "", "offset": parse_time(window.split("-")[0]) if window else 0.0,
    }
    old = config.read_json(folder / "meta.json", {}) or {}
    m["audio_v"] = AUDIO_V
    audio = folder / "audio.m4a"
    if audio.exists() and old.get("audio_v") != AUDIO_V and not local:
        # downloaded before the original-language fix: the audio may be an AI-dubbed track. Start over.
        for f in ("audio.m4a", "transcript.json", "loudness.json"):
            (folder / f).unlink(missing_ok=True)
        log("  re-downloading audio: the old copy may have been a dubbed track")
    elif old and (old.get("window") or "") != (m["window"] or ""):
        # another part of the video than last time: the old audio, words and signals don't cover it
        for f in ("audio.m4a", "transcript.json", "loudness.json", "chat.json"):
            (folder / f).unlink(missing_ok=True)
    config.write_json(folder / "meta.json", m)
    if audio.exists() and audio.stat().st_size > 10000:
        return folder
    cut = []
    if window:
        a, b = window.split("-")
        cut = ["-ss", f"{parse_time(a):.2f}", "-to", f"{parse_time(b):.2f}"]
    if local:
        log(f"reading audio from {Path(url).name}")
        run([config.need("ffmpeg"), "-y", "-v", "error", *cut, "-i", m["url"], "-vn", "-ac", "1", "-ar", "16000", "-c:a", "aac", "-b:a", "64k", audio], timeout=3600)
        run([config.need("ffmpeg"), "-y", "-v", "error", "-ss", f"{max(1, dur * 0.1):.1f}", "-i", m["url"], "-frames:v", "1",
             "-vf", "scale=640:-2", folder / "thumb.jpg"], check=False, timeout=60)
        return folder
    # Whole audio track with the fast native downloader (section downloads go through a slow ffmpeg stream),
    # then cut the window here. Smallest audio format first: speech recognition doesn't need more.
    log(f"downloading audio: {m['title'][:70]} ({m['channel']})")
    full = folder / "full_audio"
    run(ytdlp_base() + ["-f", ORIGINAL_AUDIO, "-N", "4", "-o", str(full) + ".%(ext)s", m["url"]], timeout=5400)
    got = sorted(p for p in folder.glob("full_audio.*") if not p.name.endswith(".part"))
    if not got:
        raise RuntimeError("audio download produced no file")
    run([config.need("ffmpeg"), "-y", "-v", "error", *cut, "-i", got[0], "-vn", "-ac", "1", "-ar", "16000", "-c:a", "aac", "-b:a", "64k", audio], timeout=1800)
    got[0].unlink()
    return folder


def caption_track(meta):
    """YouTube's own transcript in the video's ORIGINAL language, if it has one: {"key", "auto", "lang"} or {}.
    Auto captions: the '<lang>-orig' track (the others are machine translations). Manual subtitles: only when their
    language is the video's own language (manual tracks can also be translations)."""
    auto = meta.get("automatic_captions") or {}
    manual = meta.get("subtitles") or {}
    lang = (meta.get("language") or "").split("-")[0].lower()
    for k in auto:   # English only: a video spoken in another language is transcribed by Whisper instead
        if k.endswith("-orig") and k[:-5].split("-")[0].lower() == "en" and any(f.get("ext") == "json3" for f in auto[k]):
            return {"key": k, "auto": True, "lang": "en"}
    if lang == "en":
        for k in manual:
            if k.lower().split("-")[0] == lang and any(f.get("ext") == "json3" for f in manual[k]):
                return {"key": k, "auto": False, "lang": lang}
    return {}


def youtube_transcript(folder):
    """Download YouTube's transcript (seconds, even for 24 h) and convert it to transcript.json, so the slow local
    transcription of the whole audio is skipped. Returns True when it worked."""
    folder = Path(folder)
    m = config.read_json(folder / "meta.json", {}) or {}
    cap = m.get("captions") or {}
    if not cap or m.get("local"):
        return False
    for f in folder.glob("yt.*.json3"):
        f.unlink()
    flag = "--write-auto-subs" if cap.get("auto") else "--write-subs"
    run(ytdlp_base() + ["--skip-download", flag, "--sub-langs", cap["key"], "--sub-format", "json3",
                        "-o", str(folder / "yt.%(ext)s"), m["url"]], timeout=300)
    got = next(iter(folder.glob("yt.*.json3")), None)
    if not got:
        return False
    data = json.loads(got.read_text(encoding="utf-8"))
    w0, w1 = 0.0, 1e12
    if m.get("window"):
        a, b = m["window"].split("-")
        w0, w1 = parse_time(a), parse_time(b)
    words = []
    for ev in data.get("events") or []:
        segs = ev.get("segs") or []
        t0 = (ev.get("tStartMs") or 0) / 1000
        t_end = t0 + (ev.get("dDurationMs") or 0) / 1000
        for sg in segs:
            txt = (sg.get("utf8") or "").strip()
            if not txt or re.fullmatch(r"\[[^\]]*\]", txt):   # skip line breaks and [Music] / [Applause]
                continue
            s = t0 + (sg.get("tOffsetMs") or 0) / 1000
            for piece in txt.split():
                if piece.strip(">-") == "":   # '>>' = YouTube's speaker-change marker, not a word
                    continue
                words.append({"w": piece, "s": round(s, 2), "e": round(t_end, 2)})
    words.sort(key=lambda w: w["s"])
    for i in range(len(words) - 1):   # a word ends where the next one starts (YouTube gives starts only)
        words[i]["e"] = round(min(words[i]["e"], words[i + 1]["s"], words[i]["s"] + 1.5), 2)
        if words[i]["e"] <= words[i]["s"]:
            words[i]["e"] = round(words[i]["s"] + 0.15, 2)
    if words:
        words[-1]["e"] = round(min(words[-1]["e"], words[-1]["s"] + 1.5), 2)
    words = [w for w in words if w0 <= w["s"] <= w1]
    if len(words) < 20:
        return False
    # sentence-like lines: auto captions have no punctuation, so break on pauses and keep lines short
    segments, cur = [], []
    for w in words:
        if cur and (w["s"] - cur[-1]["e"] > 0.7 or w["s"] - cur[0]["s"] > 8 or len(cur) >= 24):
            segments.append(cur)
            cur = []
        cur.append(w)
    if cur:
        segments.append(cur)
    out = [{"start": seg[0]["s"], "end": seg[-1]["e"], "text": " ".join(x["w"] for x in seg), "words": seg} for seg in segments]
    config.write_json(folder / "transcript.json", {"language": cap.get("lang") or "", "model": "youtube", "track": cap["key"], "segments": out})
    got.unlink(missing_ok=True)
    log(f"  YouTube transcript: {len(words):,} words in a few seconds (no full transcription needed)")
    return True


PAD = 20.0   # seconds downloaded before and after each chosen moment


_DURATIONS = {}   # (path, size, mtime) -> seconds: the editor asks for the source on every timeline jump


def _duration(path):
    from .util import ffprobe_duration
    st = path.stat()
    key = (str(path), st.st_size, st.st_mtime_ns)
    if key not in _DURATIONS:
        if len(_DURATIONS) > 512:
            _DURATIONS.clear()
        _DURATIONS[key] = ffprobe_duration(path) or 0
    return _DURATIONS[key]


def cached_section(short, folder):
    """Locate the original media covering a saved clip, including padded downloads."""
    if is_local(short["url"]):
        return Path(short["url"]).expanduser().resolve(), 0.
    start, end, sid = short["start"], short["end"], short["source"]
    exact = folder / f"{sid}_{int(start)}_{int(end)}.mp4"
    for path in [exact, *sorted(folder.glob(f"{sid}_*_*.mp4"))]:
        meta = config.read_json(path.with_suffix(".json"), {}) or {}
        if not path.is_file() or "offset" not in meta:
            continue
        offset = float(meta["offset"])
        if path == exact or (offset <= start and offset + _duration(path) >= end):
            return path, offset
    return None


_FETCH_LOCKS = {}
_FETCH_LOCK = threading.Lock()


def fetch_moment(short, folder):
    """The video of one clip's moment: the cached copy, or a fresh download. One download per moment even when the
    early fetch (all chosen clips at once, right after picking) and the render ask for it at the same time.
    Returns (path, offset_seconds)."""
    folder = Path(folder)
    cached = cached_section(short, folder)
    if cached:
        return cached
    start, end = float(short["start"]), float(short["end"])
    src = folder / f"{short['source']}_{int(start)}_{int(end)}.mp4"
    with _FETCH_LOCK:
        lock = _FETCH_LOCKS.setdefault(str(src), threading.Lock())
    with lock:
        cached = cached_section(short, folder)
        if cached:
            return cached
        from .util import log
        log(f"  downloading moment {short.get('name', '')} ({end - start:.0f} s)")
        src, off = download_section(short["url"], start, end, src)
        src.with_suffix(".json").write_text(json.dumps({"offset": off}))
        return src, off


def download_section(url, start, end, out_path, height=1080):
    """Download just one moment as video, with 20 s of padding each side (nothing just before or after the moment is
    missed, and the clip can be stretched in the editor without downloading again). Returns (path, offset_seconds).
    A local file is used where it is (offset 0)."""
    if is_local(url):
        return Path(url).expanduser().resolve(), 0.0
    pad = PAD
    a, b = max(0.0, start - pad), end + pad
    out_path = Path(out_path)
    orig = "ba[language_preference>=10]"
    # no --force-keyframes-at-cuts: that re-encoded every moment on the CPU (~3 min for 88 s of 1080p60). The copied
    # section starts on the same frame (its edit list skips the lead-in): checked frame by frame and on the audio
    # -S: same height/fps first, then H.264 over AV1/VP9 - AV1 decodes ~20x slower in OpenCV (frame sheets, faces)
    cmd = ytdlp_base() + ["-f", f"bv*[height<={height}]+{orig}/bv*[height<={height}]+ba/b[height<={height}]/bv*+ba/b",
                          "-S", "res,fps,vcodec:h264", "--merge-output-format", "mp4",
                          "--download-sections", f"*{a:.2f}-{b:.2f}",
                          "-o", str(out_path.with_suffix(".%(ext)s")), url]
    run(cmd, timeout=1800)
    if not out_path.exists():
        got = sorted(out_path.parent.glob(out_path.stem + ".*"))
        if not got:
            raise RuntimeError("video download produced no file")
        got[0].rename(out_path)
    return out_path, a
