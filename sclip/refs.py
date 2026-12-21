"""Reference clips the user picked as GOOD Shorts (assets/clip_refs/refs.json), shown to the clip finder as examples.

The file is plain data so it works with any AI provider: this module only turns it into prompt text, and the prompt
goes through ai.ask_json like every other one (Claude today, GPT or others later). Add a reference by adding an entry
to the JSON: id, url, title, seconds, kind ("stream clip" / "narrated recap"), styles, transcript, why."""
import json

from . import config, guard

FILE = config.ROOT / "assets" / "clip_refs" / "refs.json"


def load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"refs": [], "patterns": []}


def for_style(style):
    """The stream-clip references that guide this editing style (all of them when no style is set)."""
    return [r for r in load().get("refs", [])
            if r.get("kind") == "stream clip" and (style is None or style in (r.get("styles") or []))]


def prompt_block(style, max_chars=600):
    """Text for the finder's prompt: what the user's favourite clips look like, and why they work. Empty when there
    are none for this style. Transcripts are cut to max_chars and pass the guard like all outside text."""
    doc, refs = load(), for_style(style)
    if not refs:
        return ""
    out = ["REFERENCE CLIPS the user picked as great Shorts. Find moments with the SAME shape (where they start, how "
           "fast something happens, where they end) - not the same topic:"]
    for r in refs:
        tx = guard.scrub_text(str(r.get("transcript") or ""))[0][:max_chars]
        out.append(f'- "{guard.scrub_text(str(r.get("title") or ""))[0]}" ({r.get("seconds")} s, '
                   f'{int(r.get("views") or 0):,} views)\n  transcript: {tx}\n  why it works: {r.get("why", "")}')
    pats = doc.get("patterns") or []
    if pats:
        out.append("What they have in common:\n" + "\n".join(f"- {p}" for p in pats))
    return "\n".join(out) + "\n"
