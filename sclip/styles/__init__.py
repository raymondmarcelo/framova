"""Editing styles: one setting that decides the whole look of a clip. Each style lives in ITS OWN folder:

    sclip/styles/<style>/__init__.py   its look (canvas, cam split, caption font/size/colours/animation), what moments
                                       it picks, and the lists of what it may use: EFFECTS (what it can play at all:
                                       Claude's edit, the editor's + menu, the render), CLAUDE (the part of EFFECTS
                                       Claude is told about and may write), TEXT (fonts + animations for animated
                                       text), SOUNDS (assets/sfx names), OVERLAYS (assets/overlays names), MUSIC
    sclip/styles/<style>/recipe.md     what Claude is told for this style only (recipe.<effect>.md is added only
                                       while that effect is on the CLAUDE list)
    sclip/styles/<style>/refs/         its reference frames (the user's reference edit)

The engine that draws (render, motion, captions, the editor preview) is shared, and only plays what the clip's style
lists - so an effect, sound, overlay or song added for one style never shows up in the other. A NEW effect added to
the engine is off in every style until it is put on a style's list (sclip/styles/effects.py describes each one).
Old clips keep their old looks (legacy/). Per-clip edits in the editor override the style's look.
A NEW style: follow .claude/skills/new-style/SKILL.md (folder, lists, layout rule, tests)."""
from pathlib import Path

from . import deagzzz, legacy, wholesome
from .. import pack

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent.parent / "assets" / "fonts"
SYS = "/System/Library/Fonts"

# (family, weight) -> (file, index in a .ttc, variable-font weight or None)
FONTS = {
    ("Montserrat", "SemiBold"): (ASSETS / "Montserrat-VF.ttf", 0, 600),
    ("Montserrat", "Bold"): (ASSETS / "Montserrat-VF.ttf", 0, 700),
    ("Montserrat", "ExtraBold"): (ASSETS / "Montserrat-VF.ttf", 0, 800),
    ("Montserrat", "Black"): (ASSETS / "Montserrat-VF.ttf", 0, 900),
    ("Anton", "Regular"): (ASSETS / "Anton-Regular.ttf", 0, None),
    ("Bebas Neue", "Regular"): (ASSETS / "BebasNeue-Regular.ttf", 0, None),
    # macOS fonts (fallbacks / legacy caption presets)
    ("Avenir Next", "Bold"): (f"{SYS}/Avenir Next.ttc", 0, None),
    ("Avenir Next", "Heavy"): (f"{SYS}/Avenir Next.ttc", 8, None),
    ("Avenir Next", "Heavy Italic"): (f"{SYS}/Avenir Next.ttc", 9, None),
    ("Avenir Next Condensed", "Heavy"): (f"{SYS}/Avenir Next Condensed.ttc", 8, None),
    ("Impact", "Regular"): (f"{SYS}/Supplemental/Impact.ttf", 0, None),
}

KITS = {"wholesome": wholesome, "deagzzz": deagzzz}
# caption fields: font, size (px on a 1080-wide frame), case, color, emph/emph2 (emphasis colours), stroke (outline,
# share of size), shadow ("soft" blur | "hard" offset block | None), glow (colour or None), words per page, y (seam|low),
# keywords (colour Claude's keywords), beat_font/beat_size (action captions)
STYLES = {**legacy.LOOKS, "wholesome": wholesome.LOOK, "deagzzz": deagzzz.LOOK}
AVAILABLE = tuple(KITS)   # what you can pick; the legacy looks only render clips saved with them
DEFAULT = AVAILABLE[0]
# the plan's own lists and the effect each one is
PLAN_KEYS = {"tints": "tint", "punches": "punch", "blur": "blur", "beats": "beat"}


def get(name):
    return STYLES.get(name or DEFAULT, STYLES[DEFAULT])


def kit(name):
    """The style's folder module (legacy looks share one)."""
    return KITS.get(name) or (legacy if name in legacy.LOOKS else KITS[DEFAULT])


def folder(name):
    return Path(kit(name).__file__).resolve().parent


def newest():
    """Newest change to any style file (the style picker's preview pictures are redrawn after it)."""
    return max(p.stat().st_mtime for p in HERE.rglob("*.py"))


def pick_rule(name):
    """(what moments this style is for, (min s, max s)) or None."""
    return getattr(kit(name), "PICKS", {}).get(name) if kit(name) is legacy else kit(name).PICK


def favourites(name):
    """Do the user's favourite Shorts (assets/clip_refs) guide the picking for this style?"""
    return bool(getattr(kit(name), "FAVOURITES", True))


def sounds(name):
    """The sound names this style may play that exist as your files (assets/sfx)."""
    from .. import sfx
    return [s for s in kit(name).SOUNDS if sfx.has(s)]


def can(name, effect, edited=True):
    """May this style play `effect`? Claude's own plan (edited False) only gets what's on its CLAUDE list."""
    k = kit(name)
    return effect in k.EFFECTS and (edited or effect in k.CLAUDE)


def music(name, songs):
    """The songs (Paths in assets/music) this style may use."""
    allow = list(kit(name).MUSIC)
    ok = [p for p in songs if "*" in allow or p.name in allow or p.stem in allow]
    # in the order the style lists them (its first song = its main one). Not the folder's order: Windows sorts names
    # ignoring capitals, so "blue (sped up)" came before "Whole som beach" and Wholesome defaulted to blue there.
    rank = {s: i for i, s in enumerate(allow)}
    return sorted(ok, key=lambda p: rank.get(p.name, rank.get(p.stem, len(allow))))


def overlay_ok(name, overlay):
    return overlay in kit(name).OVERLAYS


def _text_ok(k, e):
    """Animated text / emoji: a font or animation the style doesn't list becomes the style's first one."""
    t = k.TEXT
    e = dict(e)
    if e["type"] == "text" and e.get("font") and e["font"] not in t["fonts"]:
        e["font"] = t["fonts"][0]
    for key in ("in", "out", "loop"):
        if e.get(key) and e[key] not in t[key]:
            e[key] = t[key][0]
    return e


def allowed_plan(name, pl):
    """The plan with only what this style uses: Claude's own plan keeps what's on CLAUDE, your edit what's on EFFECTS;
    sounds only from SOUNDS, dust only with the dust overlay on OVERLAYS."""
    if not pl:
        return pl
    k = kit(name)
    edited = bool(pl.get("edited"))
    out = dict(pl)
    for key, eff in PLAN_KEYS.items():
        if out.get(key) and not can(name, eff, edited):
            out[key] = []
    if "motion" in out:
        keep = []
        for e in out.get("motion") or []:
            typ = e.get("type")
            if typ == "text" and e.get("look") in pack.PRESETS and can(name, "pack_text", edited):
                keep.append(e)   # a pack preset brings its own font, colours and animation (Claude may place
                continue         # one where pack_text is on CLAUDE, without plain animated text being on it)
            if not can(name, typ, edited):
                continue
            if typ == "sound" and e.get("name") not in k.SOUNDS:
                continue
            if typ == "particles" and e.get("kind") == "dust" and "dust" not in k.OVERLAYS:
                continue
            if typ == "grade" and e.get("look") in pack.LOOKS and not can(name, "pack_look", edited):
                continue   # the pack's colour looks only where the style lists them
            if typ == "text" and e.get("look"):
                e = {k_: v for k_, v in e.items() if k_ != "look"}   # elsewhere it is plain animated text
            keep.append(_text_ok(k, e) if typ in ("text", "emoji") else e)
        out["motion"] = keep
    return out


def shape(name, pl, **kw):
    """The style's own touch on the plan (wholesome: one fixed shot and the ending kept apart), then only what the
    style uses."""
    fn = getattr(kit(name), "shape", None)
    return allowed_plan(name, fn(pl, **kw) if fn else pl)


def sheets(name):
    """[(path, label)] the reference sheets shown in the one-message edit."""
    k = kit(name)
    rows = k.SHEETS.get(name, []) if isinstance(k.SHEETS, dict) else k.SHEETS
    return [(folder(name) / "refs" / f, label) for f, label in rows]


def ref_files(name):
    """Every reference picture of this style (copied next to the clip for the clip-editor skill)."""
    k = kit(name)
    d = folder(name) / "refs"
    if not d.is_dir():
        return []
    prefixes = k.PREFIXES.get(name, ()) if hasattr(k, "PREFIXES") else None
    return sorted(p for p in d.iterdir() if p.suffix.lower() == ".jpg"
                  and (prefixes is None or p.name.startswith(tuple(prefixes))))


def recipe(name):
    """What Claude is told for this style: recipe.md + recipe.<effect>.md for each effect on its CLAUDE list."""
    k, d = kit(name), folder(name)
    parts = [(d / "recipe.md").read_text(encoding="utf-8")] if (d / "recipe.md").is_file() else []
    for eff in k.CLAUDE:
        p = d / f"recipe.{eff}.md"
        if p.is_file():
            parts.append(p.read_text(encoding="utf-8"))
    return "\n\n".join(x.strip() for x in parts)


def claude_effects(name, numbered=False):
    """The effects Claude may use in this style, described (sclip/styles/effects.py), for its prompt."""
    from . import effects
    return effects.describe(kit(name).CLAUDE, sounds(name), text=kit(name).TEXT, numbered=numbered)


def uses(name):
    """What the editor may offer for this style."""
    k = kit(name)
    return {"effects": list(k.EFFECTS), "claude": list(k.CLAUDE), "text": {key: list(v) for key, v in k.TEXT.items()},
            "sounds": sounds(name), "overlays": list(k.OVERLAYS), "music": list(k.MUSIC)}


def public():
    return [{"id": name, **{k: STYLES[name][k] for k in ("label", "ref", "desc", "canvas")}, "uses": uses(name)}
            for name in AVAILABLE]
