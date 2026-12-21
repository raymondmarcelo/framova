"""Step 3b: turn signals + transcript into a ranked list of candidate moments.

Every second gets a HEAT number from: how much louder than normal the streamer is, how much faster than normal
chat is moving, laughter/hype words in chat and in speech. The hottest seconds (spaced apart) become payoffs; each
candidate window starts a sentence or few before the payoff (the setup) and ends just after it, on sentence edges."""
import re
import statistics
from pathlib import Path

from . import config

HYPE_SPEECH = re.compile(r"\b(oh my (god|gosh)|no way|what the|holy|bro+|let'?s go+|are you kidding|crazy|insane|yo+|what\?!?|run|go go)\b|!", re.I)
LAUGH_SPEECH = re.compile(r"\b(ha(ha)+|lol|lmao|dying|i'?m dead|crying)\b", re.I)
BAD_START = re.compile(r"^(and|but|so|or|then|because|cause|it|he|she|they|that|this|which)\b", re.I)


def _series(d):
    return {int(k): float(v) for k, v in (d or {}).items()}


def heat_map(folder):
    from . import signals
    folder = Path(folder)
    tr = config.read_json(folder / "transcript.json", {"segments": []})
    loud = _series(signals.loudness(folder))
    ch = signals.chat(folder)
    cnt, laugh, hype = _series(ch.get("count")), _series(ch.get("laugh")), _series(ch.get("hype"))
    # only the part we have audio + words for (chat replays can cover the whole stream, not just our slice)
    segs_all = tr["segments"]
    if segs_all:
        lo, hi = int(segs_all[0]["start"]), int(segs_all[-1]["end"]) + 1
    else:
        secs = sorted(loud)
        lo, hi = (min(secs), max(secs)) if secs else (0, 0)
    cnt = {k: v for k, v in cnt.items() if lo - 120 <= k <= hi + 120}
    laugh = {k: v for k, v in laugh.items() if lo <= k <= hi}
    hype = {k: v for k, v in hype.items() if lo <= k <= hi}
    # loudness vs the 2 minutes around it (a sudden jump), scaled to this video's own range so heavily
    # compressed videos (everything loud) and quiet streams both produce usable peaks
    rel = {}
    keys = sorted(loud)
    for t in keys:
        w = [loud[x] for x in range(t - 60, t + 61, 3) if x in loud and loud[x] > -70]
        if w and loud[t] > -70:
            rel[t] = loud[t] - statistics.median(w)
    rv = sorted(rel.values())
    lo_q = rv[int(len(rv) * 0.75)] if rv else 3.0
    hi_q = max(lo_q + 2.0, rv[int(len(rv) * 0.995)] if rv else 12.0)
    def win(series, t, w):
        return sum(series.get(x, 0) for x in range(t - w // 2, t + w // 2 + 1))
    cov_hi = max(cnt) if cnt else lo - 1   # a chat replay cut short covers only part of the slice
    c10 = [win(cnt, t, 10) for t in range(lo, min(hi, cov_hi) + 1, 10)] if cnt else []
    base_chat = max(1.0, statistics.median(c10)) if len(c10) >= 12 else 0   # need ~2 min of chat to know "normal"
    speech = {}
    for sg in tr["segments"]:
        h = len(HYPE_SPEECH.findall(sg["text"])) + 2 * len(LAUGH_SPEECH.findall(sg["text"]))
        for t in range(int(sg["start"]), int(sg["end"]) + 1):
            speech[t] = max(speech.get(t, 0), h)
    heat, tags = {}, {}
    for t in range(lo, hi + 1):
        l = max((rel.get(x, -99) for x in range(t - 1, t + 2)), default=-99)
        loud_pts = max(0.0, min(40.0, (l - lo_q) / (hi_q - lo_q) * 40))   # top quarter starts counting, top 0.5% = full
        chat_ratio = (win(cnt, t, 10) / base_chat) if base_chat and t <= cov_hi else 0
        chat_pts = max(0.0, min(40.0, (chat_ratio - 1.3) * 16))  # 1.3x normal = start, 3.8x = full
        react_pts = min(10.0, win(laugh, t, 10) * 0.6 + win(hype, t, 10) * 0.4)
        talk_pts = min(10.0, speech.get(t, 0) * 3.0)
        heat[t] = loud_pts + chat_pts + react_pts + talk_pts
        tg = []
        if l >= max(6, hi_q * 0.8): tg.append(f"LOUD +{int(l)}dB")
        if chat_ratio >= 2.5: tg.append(f"CHAT x{chat_ratio:.1f}")
        if win(laugh, t, 10) >= 5: tg.append("LAUGHS")
        tags[t] = tg
    return tr, heat, tags


def _segment_at(segs, t):
    for i, s in enumerate(segs):
        if s["start"] <= t <= s["end"] + 0.5:
            return i
    return min(range(len(segs)), key=lambda i: abs(segs[i]["start"] - t)) if segs else None


def extend_to_payoff(folder, start, end, max_len=90, look=8.0):
    """Clips are cut on the last spoken word, but the payoff is often an ACTION after the talking (a crash, a fall).
    If a loud burst starts around the end or within `look` seconds after it, extend the clip until the burst is over
    plus a beat. Returns the new end (unchanged when there is no burst)."""
    loud = {int(k): v for k, v in (config.read_json(Path(folder) / "loudness.json", {}) or {}).items()}
    vals = [v for k, v in loud.items() if start - 60 <= k <= end + 60 and v > -70]
    if not vals:
        return end
    med = statistics.median(vals)
    hot = lambda t: loud.get(t, -99) >= med + 4
    t = int(end) - 1
    while t < end + look and not hot(t):
        t += 1
    if t >= end + look:
        return end
    while hot(t) and t - start < max_len:
        t += 1                                  # ride the burst until it calms down
    new_end = min(t + 1.2, start + max_len)
    return round(max(end, new_end), 2)


def candidates(folder, top=15, mn=None, mx=None, strict_max=False):
    folder = Path(folder)
    s = config.load_settings()
    mn, mx = float(mn or s.get("min_len") or 15), float(mx or s.get("max_len") or 55)
    tr, heat, tags = heat_map(folder)
    segs = [g for g in tr["segments"] if g.get("words")]
    meta = config.read_json(folder / "meta.json", {})
    if not segs:
        return []
    # smooth heat over 5 s and take the hottest seconds, at least 60 s apart
    sm = {t: sum(heat.get(x, 0) for x in range(t - 2, t + 3)) / 5 for t in heat}
    peaks = []
    for t in sorted(sm, key=lambda k: -sm[k]):
        if sm[t] < 3 or len(peaks) >= top * 2:
            break
        if all(abs(t - p) >= 60 for p in peaks):
            peaks.append(t)
    out = []
    for p in peaks:
        i = _segment_at(segs, p)
        if i is None:
            continue
        # payoff: the segment at the peak (+1 if it ends within 2 s, so the reaction lands)
        j = i
        while j + 1 < len(segs) and segs[j + 1]["start"] - segs[j]["end"] < 1.2 and segs[j + 1]["end"] - p < 7:
            j += 1
        end = segs[j]["end"] + 0.6
        # setup: walk back until ~18 s before the peak, never past max length, never start on a dangling word
        k = i
        while k > 0 and (p - segs[k]["start"] < 14 or BAD_START.match(segs[k]["text"])) and end - segs[k - 1]["start"] <= mx:
            k -= 1
        start = max(0.0, segs[k]["start"] - 0.2)
        if end - start < mn:
            while k > 0 and end - start < mn and end - segs[k - 1]["start"] <= mx:
                k -= 1
                start = segs[k]["start"] - 0.2
            while j + 1 < len(segs) and end - start < mn:
                j += 1
                end = segs[j]["end"] + 0.6
        if end - start < mn * 0.8 or end - start > (mx if strict_max else mx + 2):
            continue
        end = extend_to_payoff(folder, start, end, max_len=mx if strict_max else mx * 1.3)
        rng = range(int(start), int(end) + 1)
        peak_heat = max(sm.get(t, 0) for t in rng)
        tg = sorted({x for t in rng for x in tags.get(t, [])}, key=lambda x: x[:4])
        words = " ".join(g["text"] for g in segs[k:j + 1])
        talk = sum(g["end"] - g["start"] for g in segs[k:j + 1]) / max(1, end - start)
        score = min(99, int(peak_heat * 1.15 + min(10, talk * 10) + (6 if any("CHAT" in x for x in tg) and any("LOUD" in x for x in tg) else 0)))
        out.append({"source": meta.get("id"), "url": meta.get("url"), "channel": meta.get("channel", ""), "title": meta.get("title", ""),
                    "start": round(start, 2), "end": round(end, 2), "peak": p, "score": score, "tags": tg[:4], "text": words[:600]})
    for c in out:   # keep only the strongest tag of each kind
        best = {}
        for t in c["tags"]:
            kind = t.split()[0]
            num = float(re.sub(r"[^\d.]", "", t.split()[-1]) or 0)
            if kind not in best or num > best[kind][0]:
                best[kind] = (num, t)
        c["tags"] = [v[1] for v in best.values()]
    out.sort(key=lambda c: -c["score"])
    # one candidate per region; tags shown once each
    final = []
    for c in out:
        if all(c["end"] <= f["start"] or c["start"] >= f["end"] for f in final if f["source"] == c["source"]):
            final.append(c)
    return final[:top]
