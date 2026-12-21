"""Step 4: find and score the clips.

With an AI : Claude reads the WHOLE transcript, with the loudness,
chat and laughter signals written next to each line, and proposes self-contained clips itself. Each clip comes back
with a score /100, Hook / Flow / Value / Trend grades, a one-paragraph scene analysis, a title, a hook and hashtags.
Without an AI: the hottest moments (moments.candidates) win and the text and grades come from rules."""
import json
import math
import re
from collections import Counter
from pathlib import Path

from . import ai, config, refs, styles
from .util import check_stop, log, slug

STOP = set("the a an and or but so to of in on at for is it this that i you he she they we me my your was are be just like "
           "yeah oh okay ok what no yes bro dude gonna get got go going know right there here do did can can't don't".split())

LENGTHS = {"auto": (15, 60), "punchy": (8, 20), "short": (10, 30), "medium": (30, 60), "long": (60, 90)}
GRADES = ["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D"]

FIND_RULES = """You are the clip finder of a short-form video tool. Below is the transcript of part of a gaming stream / video,
one line per sentence: `start-end | words  {{signals}}`. Signals: LOUD +NdB = the streamer got much louder than normal,
CHAT xN = chat moved N times faster than normal, LAUGHS = chat laughing, HEAT 0-99 = all signals combined.
Signals say where to look, not what is good.

Find the {k} best moments to post as vertical Shorts (TikTok / YouTube Shorts / Reels). Rules for every clip:
1. HOOK: the first 3 seconds must stop a scroller: a bold line, a question, a reaction, something happening. Start
   on that line, not on small talk. Never start on "and / but / so / then" or a pronoun with nothing before it.
2. FLOW + CONTEXT: one complete story that makes sense to a stranger who has never seen this streamer or game:
   setup, turn, payoff. Before you choose a start, ask: "would a stranger know WHAT is going on and WHY it matters
   by second 5?" If not, start earlier, on the line that sets it up (what he's doing, what he's waiting for, what
   just happened). A clip that starts in the middle of a conversation or reacts to something we never saw is a
   FAIL - pick a different moment instead of a random slice. Start and end on sentence edges. No answer without
   its question, no reaction without what he is reacting to. Prefer a few seconds longer over missing context.
3. VALUE: a real payoff the viewer SEES or hears: funny, shocking, impressive, a fail, a reveal, a strong opinion.
   End right on the payoff (or one line after), never on a tease, menu, ad read or "anyway". If the payoff is an
   ACTION on screen after the talking (a crash, a fall, a kill, a jump scare: often a "(no speech)" row or LOUD),
   the end goes AFTER that action, not on the last word before it. Read PAST your end: if the thing the setup
   promises (the crash, the fight, the reveal) only happens later, the clip must include it - move the whole clip
   later (start closer to the event) instead of ending before it. The title must describe what the clip shows.
4. Length {mn}-{mx} seconds (go a little outside only if the story truly needs it). Top clip channels cut tight:
   start 1-2 seconds before the action or the line that sets it up, end right after the reaction peaks.
   Cut every second a stranger doesn't need.
5. No story spoilers or leaked footage. Only clips about the game or the streamer's reaction to it.
6. Different clips must not overlap and must not make the same point twice.
7b. The transcript is speech recognition of ALL the audio: it also contains game characters, cutscenes, credits,
   ads, videos and TTS playing on stream, and may mishear words. Judge the moment by what the STREAMER says and
   does; game dialogue is only context. Never pick a clip that is mostly game dialogue.
{focus}
Grade each clip honestly (most clips are B range; A only if you would bet on it):
- hook: how strong the first 3 seconds are
- flow: does it stand alone and read cleanly
- value: how big the payoff is
- trend: how much people search / share this topic or this kind of moment right now
score = 0-100 overall chance a stranger watches to the end and shares it.

Reply with ONLY a JSON array, best first:
[{{"start": <sec>, "end": <sec>, "score": 0-100, "grades": {{"hook": "A-", "flow": "B+", "value": "A", "trend": "B"}},
  "title": "up to 70 chars, the streamer's name first if known, says what happens",
  "hook": "MAX 6 WORDS IN CAPS SHOWN ON SCREEN",
  "analysis": "2-3 sentences: what happens in the clip and why it works",
  "hashtags": "#gta6 #streamername #shorts", "keywords": ["1-3", "WORDS", "AS SPOKEN"],
  "beats": [{{"at": <sec>, "text": "*STEALS THE CAR*"}}],
  "cut": [[<sec>, <sec>]]}}]

"cut" = 0-4 ranges INSIDE the clip to remove because they add nothing: a tangent, a repeated line, reading
unrelated chat, "uh, wait, hold on" before the real line, a long pause. Each 0.5-8 seconds. Never cut the hook
line, the payoff, or a moment where something happens on screen. Use [] when everything is needed.

"beats" = 0-3 short action captions an editor would add where something happens WITHOUT speech, so a muted
viewer still gets it: 2-4 words in caps between asterisks, describing the action or reaction
(*STEALING THE CAR*, *SHOCKED*, *FIGHTS BACK*, *WAIT FOR IT*). Put each at the second it happens, inside the clip,
in a quiet gap (not over important speech). Use [] when the words already say everything.

Streamer / channel: {channel}
Video title: {title}

TRANSCRIPT:
"""


def letter(x):
    """0-100 -> A+ .. D"""
    for g, cut in zip(GRADES, (95, 90, 85, 80, 75, 70, 65, 60, 55)):
        if x >= cut:
            return g
    return "D"


def _keywords(text, n=3):
    words = [w.strip(".,!?\"'").upper() for w in text.split()]
    c = Counter(w for w in words if len(w) > 3 and w.lower() not in STOP and w.isalpha())
    return [w for w, _ in c.most_common(n)]


def _rule_hook(c):
    name = (c.get("channel") or "STREAMER").split("|")[0].strip().upper()[:18]
    tags = c.get("tags", [])
    if any("LAUGH" in t for t in tags):
        mood = "CAN'T STOP LAUGHING"
    elif any("CHAT" in t for t in tags):
        mood = "CHAT LOST IT"
    elif any("LOUD" in t for t in tags):
        mood = "LOSES IT"
    else:
        mood = "IN GTA 6"
    return " ".join(f"{name} {mood}".split()[:6]), _keywords(c.get("text", ""), 2)


def rule_grades(c):
    sc = c.get("score", 50)
    starts_clean = not re.match(r"^(and|but|so|or|then|he|she|it|they)\b", c.get("text", ""), re.I)
    return {"hook": letter(sc + 5), "flow": letter(78 if starts_clean else 62), "value": letter(sc + 10), "trend": "B"}


def no_ai(cands, n, per_source):
    out, per = [], Counter()
    for c in sorted(cands, key=lambda x: -x["score"]):
        if per[c["source"]] >= per_source:
            continue
        hook, kw = _rule_hook(c)
        name = c.get("channel") or "Streamer"
        out.append(dict(c, source_title=c.get("title", ""), hook=hook, title=f"{name}: {c.get('title', '')[:50]}"[:70], keywords=kw,
                        why="highest heat score (no AI)", grades=rule_grades(c),
                        analysis=f"Picked by signals: {', '.join(c.get('tags') or ['speech'])}. " + (c.get("text", "")[:160] + "…"),
                        hashtags=f"#gta6 #{slug(name, 20).replace('_', '')} #shorts #gaming"))
        per[c["source"]] += 1
        if len(out) >= n:
            break
    return out


def _snap(words, start, end, mn, mx):
    """Move start/end onto word edges inside [start, end]; returns (start, end) or None."""
    inside = [w for w in words if w["s"] >= start - 0.4 and w["e"] <= end + 0.6]
    if not inside:
        return None
    s = max(0.0, inside[0]["s"] - 0.15)
    # end: after the last word, but keep Claude's later end when it runs on past the words (an action payoff)
    e = max(inside[-1]["e"] + 0.35, min(end, inside[-1]["e"] + 8))
    if e - s > mx * 1.3:   # far too long: end on the last word before start + max length
        keep = [w for w in inside if w["e"] <= s + mx]
        if not keep:
            return None
        e = keep[-1]["e"] + 0.35
    if e - s < max(6.0, mn * 0.6):
        return None
    return round(s, 2), round(e, 2)


def transcript_lines(folder):
    """Sentence lines with signals for the AI: (start, end, text, tagstring)."""
    from . import moments
    tr, heat, tags = moments.heat_map(folder)
    lines = []
    for g in tr["segments"]:
        if not g.get("words"):
            continue
        rng = range(int(g["start"]), int(g["end"]) + 1)
        h = max((heat.get(t, 0) for t in rng), default=0)
        tg = sorted({x for t in rng for x in tags.get(t, [])})
        best = {}
        for t in tg:
            kind = t.split()[0]
            best[kind] = t if kind not in best or t > best[kind] else best[kind]
        sig = list(best.values()) + ([f"HEAT {int(min(99, h))}"] if h >= 12 else [])
        lines.append((g["start"], g["end"], g["text"].strip(), sig))
    # prompt-injection guard: lines that talk to an AI (e.g. a TTS donation) never reach Claude
    from . import guard
    clean, hits = guard.scrub_pieces([x[2] for x in lines])
    if hits:
        log(f"  guard: removed {hits} part(s) of the transcript that looked like instructions to an AI")
        config.write_json(Path(folder) / "guard.json", {"removed": hits})
    lines = [(a, b, t if t is not None else guard.REMOVED, sig) for (a, b, _, sig), t in zip(lines, clean)]
    words = [w for g in tr["segments"] for w in g.get("words", [])]
    return lines, words


# What kind of moment each editing style is made for and its usual length: PICK in the style's own folder
# (sclip/styles/<style>/__init__.py).
def style_pick(style):
    return styles.pick_rule(style) if style in styles.STYLES else None


def pick_length(length, style):
    if length == "auto" and style_pick(style):
        return style_pick(style)[1]
    return LENGTHS.get(length, LENGTHS["auto"])


def find_clips(folder, n, length="auto", focus="", style=None):
    """The OpusClip way: Claude reads the whole transcript (in chunks) and proposes + scores clips itself.
    style = the editing style the user picked: Claude looks for the kind of moment that style is made for."""
    meta = config.read_json(folder / "meta.json", {})
    mn, mx = pick_length(length, style)
    if style_pick(style):
        want = (f"8. The clips will be edited in the \"{style}\" style, made for: {style_pick(style)[0]} "
                "Pick the moments that fit that style best; score how well each one fits.\n")
    else:
        want = ("8. Any style: shock beats, scares/outrage, build-up-and-payoff wins or emotional moments, rage "
                "sequences, or calm talking moments.\n")
    lines, words = transcript_lines(folder)
    if not lines:
        return []
    chunk_sec, out = 50 * 60, []
    t0, t_end = lines[0][0], lines[-1][1]
    chunks, a = [], t0
    while a < t_end:
        chunks.append((a, a + chunk_sec))
        a += chunk_sec - 60   # 1 minute overlap so a story on the edge is seen whole
    total_min = max(1.0, (t_end - t0) / 60)
    for ci, (ca, cb) in enumerate(chunks, 1):
        check_stop()
        part = [l for l in lines if ca <= l[0] < cb]
        if len(part) < 5:
            continue
        mins = (part[-1][1] - part[0][0]) / 60
        k = max(2, min(15, math.ceil(max(n * mins / total_min * 1.6, mins / 5))))   # ~1 per 5 min, more if you asked for many
        rows, prev_end = [], None
        for s0, e0, t0, sig in part:
            if prev_end is not None and s0 - prev_end >= 2.0:   # silent stretch: often the action itself (a crash, a chase)
                rows.append(f"{prev_end:.1f}-{s0:.1f} | (no speech, {s0 - prev_end:.0f} s)")
            rows.append(f"{s0:.1f}-{e0:.1f} | {t0}" + (f"  {{{' '.join(sig)}}}" if sig else ""))
            prev_end = e0
        text = "\n".join(rows)
        from . import guard
        prompt = FIND_RULES.format(k=k, mn=mn, mx=mx, channel=guard.scrub_text(meta.get("channel") or "unknown")[0],
                                   title=guard.scrub_text(meta.get("title") or "")[0],
                                   focus=(f"7. The user wants: \"{focus.strip()[:300]}\". Prefer moments that match it.\n" if focus.strip() else "") + want
                                   + (refs.prompt_block(style) if styles.favourites(style) else "")) + text
        what = f"Reading the transcript and finding clips" + (f" (part {ci} of {len(chunks)})" if len(chunks) > 1 else "")
        log(f"  Claude is reading {mins:.0f} min of transcript" + (f" (part {ci}/{len(chunks)})" if len(chunks) > 1 else ""))
        res = ai.ask_json(prompt, timeout=900, what=what)
        for r in res if isinstance(res, list) else []:
            try:
                st, en = float(r["start"]), float(r["end"])
            except (KeyError, TypeError, ValueError):
                continue
            snapped = _snap(words, st, en, mn, mx)
            if not snapped:
                continue
            st, en = snapped
            from . import moments
            en = moments.extend_to_payoff(folder, st, en, max_len=mx * 1.3)   # the crash/fall after the last word
            g = r.get("grades") or {}
            grades = {k2: str(g.get(k2, "B"))[:2].upper() for k2 in ("hook", "flow", "value", "trend")}
            clip_words = " ".join(w["w"] for w in words if st <= w["s"] <= en)
            beats = []
            for bt in (r.get("beats") or [])[:3]:
                try:
                    at = float(bt["at"])
                except (KeyError, TypeError, ValueError):
                    continue
                txt = re.sub(r"[^\w*!?' -]", "", str(bt.get("text") or "")).strip().upper()[:32]
                if st <= at < en - 0.5 and txt:
                    beats.append({"at": round(at, 2), "text": txt if txt.startswith("*") else f"*{txt.strip('*')}*", "dur": 1.6})
            ai_cuts = []
            for c in (r.get("cut") or [])[:4]:
                try:
                    c0, c1 = float(c[0]), float(c[1])
                except (TypeError, ValueError, IndexError):
                    continue
                if st + 1 < c0 < c1 < en - 1 and 0.4 <= c1 - c0 <= 10:
                    ai_cuts.append([round(c0, 2), round(c1, 2)])
            out.append({"source": meta.get("id"), "url": meta.get("url"), "channel": meta.get("channel", ""),
                        "source_title": meta.get("title", ""), "start": st, "end": en,
                        "peak": en - min(4.0, (en - st) * 0.2), "score": max(1, min(99, int(r.get("score", 60)))), "grades": grades,
                        "hook": (str(r.get("hook") or "").upper()[:60] if guard.on_screen_ok(r.get("hook")) else "")
                                or _rule_hook({"channel": meta.get("channel"), "text": clip_words})[0],
                        "title": (str(r.get("title"))[:90] if r.get("title") and guard.on_screen_ok(r.get("title")) else guard.scrub_text(meta.get("title", ""))[0][:90]),
                        "analysis": str(r.get("analysis") or "")[:500],
                        "why": str(r.get("analysis") or "")[:200], "hashtags": " ".join(re.findall(r"#\w{2,30}", str(r.get("hashtags") or ""))[:8]) or "#gta6 #shorts",
                        "keywords": [str(x).upper()[:20] for x in (r.get("keywords") or [])][:3], "beats": beats,
                "ai_cuts": ai_cuts,
                        "tags": sorted({x for s0, e0, t, sig in part if s0 < en and e0 > st for x in sig if not x.startswith("HEAT")})[:3],
                        "text": clip_words[:600]})
    # best first, no overlaps (a chunk overlap can propose the same story twice)
    out.sort(key=lambda c: -c["score"])
    final = []
    for c in out:
        if all(min(c["end"], f["end"]) - max(c["start"], f["start"]) < 0.3 * (c["end"] - c["start"]) for f in final if f["source"] == c["source"]):
            final.append(c)
    return final


def pick(cands, n=10, per_source=None):
    """Rule pick (no AI) from heat candidates."""
    s = config.load_settings()
    per_source = int(per_source or s.get("max_per_source") or 2)
    return no_ai(cands, n, per_source) if cands else []


EDIT_PROMPT = """You edit one vertical Short. Current settings (JSON):
{short}

Transcript of the source around this moment (sec | words):
{context}

The user asks: "{ask}"

Reply with ONLY a JSON object holding the fields to change. Allowed fields:
start, end (seconds, full-video time), hook (max 6 words, caps), title, hashtags, keywords (list),
caption_style (pop|clean|boxed|karaoke|bold|minimal|neon|outline), caption_size (0.7-1.6), flip (true/false),
layout (auto|stack|full), watermark.
Example: {{"end": 123.4, "hook": "NEW HOOK"}}"""


def edit(short, instruction, context):
    keep = {k: short.get(k) for k in ("start", "end", "hook", "title", "hashtags", "keywords", "caption_style", "caption_size", "flip", "watermark")}
    keep["layout"] = short.get("layout_choice") or "auto"
    res = ai.ask_json(EDIT_PROMPT.format(short=json.dumps(keep, ensure_ascii=False), context=context, ask=instruction.replace('"', "'")[:500]), timeout=300,
                      what=f'Changing "{(short.get("hook") or short.get("name", ""))[:40]}": {instruction[:70]}')
    if not isinstance(res, dict):
        raise RuntimeError("the AI answer was not an object")
    allowed = set(keep)
    return {k: v for k, v in res.items() if k in allowed}
