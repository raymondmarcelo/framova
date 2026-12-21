"""The freeze ending (shared engine, used by every style whose LOOK has "ending": True): steady framing and one
complete, end-anchored payoff - white flash + jolt into the frozen payoff frame, memory grade, a big see-through emoji
shrinking into a small one, a glowing title, dust, fade (drawn by render._wholesome_ending).

Each style can set its own ending look in LOOK["ending_look"]: "title" (fields over TITLE), "emoji_pos", "emoji_size",
"wrap" (e.g. "*{}*") and "moods" {mood: {"emoji", "color"}} - Claude's plan picks a mood with "ending_mood".
Without it the ending is Wholesome's, exactly as before."""
import copy
import re

from . import guard

VERSION = 1
HEART = "\u2764\ufe0f\u200d\U0001fa79"
TITLE = {"type": "text", "font": "montserrat_xb", "color": "3FFF3A", "glow": True,
         "outline": False, "italic": False, "size": 0.05, "pos": [0.5, 0.56],
         "rot": 0, "in": "blur_in", "out": "none", "loop": "none"}
CAMERA_EFFECTS = {"zoom", "glitch", "whip", "shake"}


def look_of(short):
    """The clip's style ending look ({} = Wholesome's)."""
    from . import styles
    return styles.get((short or {}).get("style")).get("ending_look") or {}


def title_base(short):
    """The title's look for this clip's style (fields over TITLE)."""
    return {**TITLE, **(look_of(short).get("title") or {})}


def mood(short, plan):
    """(emoji, title colour, title look or None) for the clip's mood, or None when the style has no moods. A look is a
    poori pack text preset (sclip/pack.py) - the title then brings that preset's colours, glow and animation."""
    moods = look_of(short).get("moods") or {}
    if not moods:
        return None
    name = str((plan or {}).get("ending_mood") or "").lower()
    m = moods.get(name) or next(iter(moods.values()))
    return m["emoji"], m["color"], m.get("look")


def is_heart(element):
    return element.get("type") == "emoji" and "\u2764" in str(element.get("emoji") or "")


def split_ending(plan, start):
    """Migrate source-timed endings, including plans without music.at and hearts that fade out.

    Heart overlays belong to the ending regardless of their old source timestamp. The
    surrounding memory grade, dust, fade and title migrate with that ending too.
    """
    elements = plan.get("motion") or []
    at = lambda e: float(e.get("at", e.get("from", start)))
    hearts = [e for e in elements if is_heart(e)]
    memories = [e for e in elements if e.get("type") == "grade" and e.get("look") == "memory"]
    hit = (plan.get("music") or {}).get("at")
    if hit is not None:
        boundary = start + float(hit) - 0.8
    elif hearts or memories:
        # Use the final ending group, leaving unrelated text/effects earlier in the body.
        last = max(at(e) for e in hearts + memories)
        boundary = min(at(e) for e in hearts + memories if at(e) >= last - 2) - 0.8
    else:
        boundary = float("inf")
    content = {"title": None, "heart": None, "particles": None}
    body = []
    for e in elements:
        typ, ending = e.get("type"), False
        if is_heart(e):
            content["heart"], ending = e, True
        elif at(e) >= boundary:
            if typ == "text" and str(e.get("text") or "").strip():
                content["title"], ending = e, True
            elif typ == "particles" and e.get("kind") == "dust":
                content["particles"], ending = e, True
            elif typ in ("whip", "glitch", "shake", "fade") or (typ == "grade" and e.get("look") == "memory"):
                ending = True
            elif hit is not None and typ == "emoji" and e.get("out") in (None, "none"):
                content["heart"], ending = e, True
        if not ending:
            body.append(e)
    return copy.deepcopy(content), copy.deepcopy(body)


def body_plan(plan, start, end):
    """Canonical framing is data shared by rendering and the browser, not just a zoom filter."""
    result = copy.deepcopy(plan or {})
    _, body = split_ending(result, start)
    result.update(shots=[{"from": 0.0, "to": round(end - start, 4), "layout": "split", "zoom": 1.0}],
                  punches=[], motion=[e for e in body if e.get("type") not in CAMERA_EFFECTS])
    result.pop("music", None)
    return result


def _text(value):
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    if not text or not guard.on_screen_ok(text):
        return None
    # Keep whole words when falling back to a long clip title.
    if len(text) > 40:
        text = text[:41].rsplit(" ", 1)[0][:40]
    return text


def ending_content(short, plan):
    recovered, _ = split_ending(plan, short["start"])
    saved = short.get("punchline") or {}
    content = {k: copy.deepcopy(saved.get(k) or recovered[k]) for k in recovered}
    title = content["title"] or {}
    missing_title = not _text(title.get("text"))
    disabled = saved.get("title_disabled") is True
    look, picked = look_of(short), mood(short, plan)
    if not disabled:
        candidates = [title.get("text"), plan.get("ending_title")]
        candidates += list(reversed(short.get("keywords") or []))
        candidates += [short.get("hook"), plan.get("hook"), short.get("title")]
        text = next((t for value in candidates if (t := _text(value))), "THIS MOMENT")
        wrap = look.get("wrap")
        if wrap and not title.get("text"):   # a fresh title gets the style's marks (*TITLE*); yours stays as typed
            text = wrap.format(text.strip("*\"' "))
        base = title_base(short)
        if picked:
            base["color"] = picked[1]
            if picked[2]:
                base["look"] = picked[2]
        content["title"] = {**copy.deepcopy(base), **title, "type": "text", "text": text}
    else:
        content["title"] = None
    # The two parts must not sit on the same baseline when a legacy title was missing.
    if not content["heart"]:
        content["heart"] = {"type": "emoji", "emoji": picked[0] if picked else HEART,
                            "pos": list(look.get("emoji_pos") or [0.5, 0.43])}
    elif missing_title and not disabled:
        content["heart"]["pos"] = list(look.get("emoji_pos") or [0.5, 0.43])
    if look.get("emoji_size"):
        content["heart"]["size"] = look["emoji_size"]
    if not content["particles"]:
        content["particles"] = {"type": "particles", "kind": "dust", "color": "FFFFFF",
                                "amount": 0.5, "area": [0, 0, 1, 1]}
    content["title_disabled"] = disabled
    return content


def needs_repair(short):
    return short.get("style") == "wholesome" and short.get("wholesome_version") != VERSION
