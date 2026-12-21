"""Step 3a: the two signals a human uses to spot a great moment - the streamer gets LOUD and the CHAT goes wild.

loudness(folder)  -> per-second loudness (dB) from the audio, via ffmpeg's ebur128 meter
chat(folder)      -> per-second chat message counts (+ top emotes) for Twitch VODs and YouTube live replays
Both are best effort: a missing signal just means the moment score leans on the other ones."""
import json
import re
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

from . import config
from .util import CANCEL, Stopped, forget, log, parse_time, popen, run

TWITCH_GQL = "https://gql.twitch.tv/gql"
TWITCH_PUBLIC_CLIENT = "kimne78kx3ncx6brgo4mv6wki5h1ko"   # the public web client id twitch.tv itself uses for anonymous reads
LAUGH_EMOTES = re.compile(r"\b(LUL|KEKW|OMEGALUL|LMAO|ICANT|lol|lmao|xd|haha+|💀|😂)\b", re.I)
HYPE_EMOTES = re.compile(r"\b(POG|PogU|Pog|PogChamp|W+|LETS ?GO+|monkaS|OMG|WTF|holy|no way)\b", re.I)


def loudness(folder):
    folder = Path(folder)
    out = folder / "loudness.json"
    if out.exists():
        return config.read_json(out, {})
    meta = config.read_json(folder / "meta.json", {})
    off = float(meta.get("offset") or 0)
    r = run([config.need("ffmpeg"), "-hide_banner", "-nostats", "-i", folder / "audio.m4a", "-af", "ebur128=peak=none",
             "-f", "null", "-"], check=False, timeout=3600)
    per = defaultdict(list)
    for m in re.finditer(r"t:\s*([\d.]+)\s+TARGET.*?M:\s*(-?[\d.]+|-inf)", r.stderr or ""):
        t, v = float(m.group(1)), m.group(2)
        if v != "-inf":
            per[int(t + off)].append(float(v))
    data = {str(k): round(max(v), 1) for k, v in per.items()}
    config.write_json(out, data)
    return data


def _twitch_comments(video_id, duration):
    """Read the public chat replay of a Twitch VOD, 1 page per ~30 s of video. Returns [(sec, text)]."""
    msgs, cursor, offset, pages = [], None, 0, 0
    while pages < 2000:
        if CANCEL.is_set():
            raise Stopped("stopped by you")
        variables = {"videoID": str(video_id)}
        if cursor:
            variables["cursor"] = cursor
        else:
            variables["contentOffsetSeconds"] = offset
        body = json.dumps([{"operationName": "VideoCommentsByOffsetOrCursor", "variables": variables,
                            "extensions": {"persistedQuery": {"version": 1, "sha256Hash":
                                "b70a3591ff0f4e0313d126c6a1502d79a1c02baebb288227c582044aa76adf6a"}}}]).encode()
        req = urllib.request.Request(TWITCH_GQL, body, {"Client-Id": TWITCH_PUBLIC_CLIENT, "Content-Type": "text/plain"})
        data = json.load(urllib.request.urlopen(req, timeout=30))[0]
        video = (data.get("data") or {}).get("video") or {}
        comments = (video.get("comments") or {})
        edges = comments.get("edges") or []
        if not edges:
            break
        for e in edges:
            n = e.get("node") or {}
            frags = ((n.get("message") or {}).get("fragments")) or []
            msgs.append((int(n.get("contentOffsetSeconds") or 0), " ".join(f.get("text", "") for f in frags)))
        pages += 1
        if not (comments.get("pageInfo") or {}).get("hasNextPage"):
            break
        cursor = edges[-1].get("cursor")
        if not cursor:
            offset = msgs[-1][0] + 1
    return msgs


def _last_offset(path):
    """Video time (s) of the last chat line written so far, read from the file's tail."""
    try:
        with open(path, "rb") as fh:
            fh.seek(max(0, path.stat().st_size - 200_000))
            tail = fh.read().decode("utf-8", "replace")
        m = re.findall(r'"videoOffsetTimeMsec":\s*"(\d+)"', tail)
        return int(m[-1]) / 1000 if m else 0
    except OSError:
        return 0


def _youtube_live_chat(url, folder, until, budget=300):
    """YouTube live replays keep their chat; yt-dlp saves it as a 'live_chat' subtitle, from the start of the stream.
    Stop as soon as it passes `until` (end of our slice) or after `budget` seconds, then read what arrived."""
    import subprocess
    import time
    from .sources import ytdlp_base
    p = popen(ytdlp_base() + ["--skip-download", "--write-subs", "--sub-langs", "live_chat", "-o", str(folder / "chat.%(ext)s"), url],
              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    while p.poll() is None:
        time.sleep(3)
        part = next(iter(folder.glob("chat*.live_chat.json*")), None)
        if (part and _last_offset(part) > until + 30) or time.time() - t0 > budget:
            p.terminate()
            break
    p.wait()
    forget(p)
    if CANCEL.is_set():
        for f in folder.glob("chat*.live_chat.json*"):
            f.unlink(missing_ok=True)
        raise Stopped("stopped by you")
    f = next(iter(folder.glob("chat*.live_chat.json*")), None)
    if not f:
        return []
    msgs = []
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(line)
            act = d["replayChatItemAction"]
            ms = int(act.get("videoOffsetTimeMsec") or 0)
            for a in act.get("actions", []):
                item = (a.get("addChatItemAction") or {}).get("item", {}).get("liveChatTextMessageRenderer")
                if item:
                    txt = "".join(r.get("text", "") or ((r.get("emoji") or {}).get("shortcuts") or [""])[0] for r in item["message"]["runs"])
                    msgs.append((ms // 1000, txt))
        except (KeyError, ValueError, TypeError):
            continue
    f.unlink(missing_ok=True)   # can be hundreds of MB; the per-second counts are all we keep
    return msgs


def chat(folder):
    folder = Path(folder)
    out = folder / "chat.json"
    if out.exists():
        return config.read_json(out, {})
    meta = config.read_json(folder / "meta.json", {})
    msgs = []
    try:
        if "twitch" in meta.get("platform", ""):
            vid = re.sub(r"\D", "", meta["id"].split("_", 1)[-1])
            msgs = _twitch_comments(vid, meta.get("duration"))
        elif "youtube" in meta.get("platform", ""):
            # YouTube chat replays can only be read from the start: skip when the slice is far into a long stream
            win = meta.get("window") or ""
            span_end = parse_time(win.split("-")[1]) if "-" in win else float(meta.get("duration") or 0)
            if span_end <= 2 * 3600:
                # chat replays arrive at roughly 8x real time from the stream start: allow enough time to reach our slice
                msgs = _youtube_live_chat(meta["url"], folder, span_end, budget=min(900, span_end / 6 + 90))
            else:
                log("  chat replay skipped (slice is more than 2 h into the stream); using loudness + speech")
    except Stopped:
        raise   # don't save an empty chat file: next run should read it again
    except Exception as e:
        log("  chat replay not available:", str(e)[:120])
    per, laugh, hype, emotes = Counter(), Counter(), Counter(), defaultdict(Counter)
    for sec, txt in msgs:
        per[sec] += 1
        if LAUGH_EMOTES.search(txt):
            laugh[sec] += 1
        if HYPE_EMOTES.search(txt):
            hype[sec] += 1
        for tok in re.findall(r"\b[A-Z][A-Za-z]{2,}\b|💀|😂", txt):
            emotes[sec // 10][tok] += 1
    data = {"count": {str(k): v for k, v in per.items()}, "laugh": {str(k): v for k, v in laugh.items()},
            "hype": {str(k): v for k, v in hype.items()},
            "top": {str(k): c.most_common(1)[0][0] for k, c in emotes.items() if c}, "total": len(msgs)}
    config.write_json(out, data)
    if msgs:
        log(f"  chat replay: {len(msgs)} messages")
    return data
