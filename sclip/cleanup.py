"""Speech cleanup (like OpusClip's): remove filler words and trim long pauses, as cuts the renderer leaves out.
Also gives the editor its word list: every word of a clip with its time, plus the pauses between words."""
import re

from . import config

FILLERS = re.compile(r"^(um+|uh+|erm+|hmm+|uhh+|umm+|ah+|er|mm+)$", re.I)
PAUSE = 0.6     # a gap longer than this between words is "dead air"
KEEP = 0.15     # how much silence to keep on each side of a trimmed pause


def clip_words(source, start, end, pad=0.0, own=None):
    """Words between start-pad and end+pad: [{"i","w","s","e"}] in source time.
    own = the clip's exact words from its own audio (render stores them as words_src); used when they cover the range."""
    if own and pad == 0:
        return [dict(w, i=i) for i, w in enumerate(x for x in own if start - 0.05 <= x["s"] <= end)]
    tr = config.read_json(config.SRC / source / "transcript.json", {"segments": []})
    out = []
    for g in tr["segments"]:
        if g["end"] < start - pad or g["start"] > end + pad:
            continue
        for w in g.get("words", []):
            if start - pad - 0.05 <= w["s"] <= end + pad:
                out.append({"i": len(out), "w": w["w"], "s": w["s"], "e": w["e"]})
    return out


def pauses(words, start, end):
    """Gaps between words longer than PAUSE: [{"after": word index or -1, "s", "e", "len"}]."""
    out, prev_e, prev_i = [], start, -1
    for w in words:
        if w["s"] - prev_e > PAUSE:
            out.append({"after": prev_i, "s": round(prev_e, 2), "e": round(w["s"], 2), "len": round(w["s"] - prev_e, 2)})
        prev_e, prev_i = max(prev_e, w["e"]), w["i"]
    if end - prev_e > PAUSE:
        out.append({"after": prev_i, "s": round(prev_e, 2), "e": round(end, 2), "len": round(end - prev_e, 2)})
    return out


LONGEST = 3.0   # a silence longer than this in a game stream is usually the action itself: keep it
MAX_SHARE = 0.3 # never remove more than 30% of a clip


def auto_cuts(words, start, end, keep_at=(), ai_cuts=(), max_share=0.2, gap=0.6, keep=0.2):
    """Automatic tightening for every clip (like the reference edits):
    - parts Claude marked as unnecessary (tangents, repeated lines, reading off-topic chat),
    - filler words (um, uh),
    - dead air / background noise between words: gaps over 0.6 s are trimmed to 0.2 s on each side,
    but never a gap where the big moment or an action caption happens (that silence is the action),
    and never more than max_share of the clip, and never the first or last 1.5 s (hook and payoff)."""
    words = sorted(({"w": w["w"], "s": float(w["s"]), "e": float(w["e"])} for w in words), key=lambda w: w["s"])
    lo, hi = start + 1.5, end - 1.5
    cand = []
    for a, b in ai_cuts or []:
        a, b = max(lo, float(a)), min(hi, float(b))
        if b - a >= 0.4:
            cand.append((a, b, 3))                 # priority 3: Claude said it's unneeded
    for w in words:
        if FILLERS.match(re.sub(r"[^\w]", "", w["w"])) and lo <= w["s"] and w["e"] <= hi \
                and not any(w["s"] - 0.5 <= k <= w["e"] + 0.5 for k in keep_at):   # never jump-cut the action
            cand.append((w["s"] - 0.03, w["e"] + 0.03, 2))
    prev = start
    for w in words:                      # gaps BETWEEN words only: the quiet after the last word is the action payoff
        gap_a, gap_b = prev, w["s"]
        if gap_b - gap_a > gap:
            a, b = max(lo, gap_a + keep), min(hi, gap_b - keep)
            if b - a > 0.15 and not any(a - 0.5 <= k <= b + 0.5 for k in keep_at):
                cand.append((a, b, 1))
        prev = max(prev, w["e"])
    budget = (end - start) * max_share
    out = []
    for a, b, _ in sorted(cand, key=lambda c: (-c[2], -(c[1] - c[0]))):
        if b - a <= budget:
            out.append([round(a, 2), round(b, 2)])
            budget -= b - a
    return sorted(out)


def speech_cleanup(source, start, end, own=None):
    """Cuts for fillers + dead air inside [start, end]. Fillers first, then pauses longest first, capped."""
    words = clip_words(source, start, end, own=own)
    cuts = [[w["s"] - 0.02, w["e"] + 0.02] for w in words if FILLERS.match(re.sub(r"[^\w]", "", w["w"]))]
    budget = (end - start) * MAX_SHARE - sum(b - a for a, b in cuts)
    for p in sorted(pauses(words, start, end), key=lambda p: -p["len"]):
        gain = p["len"] - 2 * KEEP
        if p["len"] > LONGEST or gain <= 0:
            continue
        if gain > budget:
            continue
        cuts.append([p["s"] + KEEP, p["e"] - KEEP])
        budget -= gain
    return sorted(cuts)
