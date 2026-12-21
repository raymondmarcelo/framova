"""Wholesome: iShowSpeed finds his family name in GTA 6. The whole webcam on top, a thin white line, the game below;
words build up one by one; scene flashes; the song rises and its chorus drops on the payoff, which freezes into the
fixed heart ending (ending.py + render._wholesome_ending). Everything Wholesome uses is listed here - nothing from
another style reaches it."""
from ... import ending

# 1080x1400, the webcam picture fills the top 697 px, a 12 px near-white divider, the game in the bottom 691 px
# (measured on the reference).
LOOK = {
    "label": "Wholesome", "ref": "iShowSpeed family-name clip", "desc": "1080x1400: the whole webcam on top, a thin white line, the game below.",
    "canvas": (1080, 1400), "cam_frac": 697 / 1400, "cam_pos": "top", "divider": {"color": "F5F5F5", "px": 12},
    # Keep the letter faces sharp over the soft, same-colour halo and short black drop shadow.
    "caption": {"font": ("Avenir Next", "Heavy"), "emph_font": ("Avenir Next", "Heavy Italic"),
                "size": 68, "case": "upper", "color": "FFFFFF", "emph": "39FF14",
                "stroke": 0, "words": 7, "max_chars": 30, "y": "seam", "keywords": True,
                "anim": "build", "wrap": 1000, "leading": 0.98, "space": 0.24, "y_full": 0.72,
                "fx": [{"type": "glow", "per_word": True, "blur": 0.21, "alpha": 0.48},
                       {"type": "glow", "per_word": True, "blur": 0.06, "alpha": 0.55},
                       {"type": "shadow", "dx": 0.075, "dy": 0.09, "blur": 0.035, "color": "000000"}],
                "beat_color": "54FFF5", "beat_type": True},
    "hook": {"mode": "none"}, "effects": {"flash": False, "punch": False}, "beats": True,
    "music": True,      # the song plays under the clip, rising; its chorus drops on the payoff (sclip/music.py)
    "still_end": 2.0,   # ... and from the drop the payoff frame holds still (the reference's ending)
    "ending": True,     # the reference's ending, frame by frame (render._wholesome_ending)
    # the layout never changes (user asked): Claude sees a facecam + gameplay -> the cam on top and the game below for
    # the WHOLE clip; no facecam (or camera only) -> the clip on its own, one full picture. Read by render.
    "fixed_layout": True,
    "no_zoom": True,    # no zooms of any kind (no punch-ins, push-ins, breathing or drift): the user's call
    "film": 0.85,       # the old-film grain / scratches overlay (assets/overlays/film_grain.mp4) over the clip
    # Deagzzz's steady flashing light over the whole clip (motion.FLICKER; user: "the flashing ... can it just be
    # used for wholesome so wholesome can be better"). The ending stays Wholesome's own.
    "flicker": 1.0,
}

# what moments the clip finder looks for, and how long (s)
PICK = ("iShowSpeed family-name clip: a heartfelt or emotional moment with a clear build-up - he sees, "
        "finds or realises something that means a lot to him, then a payoff the viewer feels (pride, joy, "
        "gratitude, disbelief). The setup that explains WHY it matters must be in the clip.", (25, 55))
FAVOURITES = False   # the user's favourite Shorts (assets/clip_refs) are hype clips: not for this one

# What Wholesome can play at all: Claude's edit, the editor's + menu and the render (sclip/styles/effects.py).
# No zooms, punches, whips, shakes or glitches (the user asked); the ending's own whip / grade / heart / dust are
# drawn by the ending itself.
EFFECTS = ("text", "emoji", "beat", "tint", "flash", "grade", "blur", "fade", "particles", "sound")
# What Claude is told about and may write for Wholesome. Add "text" to let Claude place the glowing shouts again
# (recipe.text.md is then added to its instructions).
CLAUDE = ("tint", "beat", "flash", "sound")
# animated text (fonts = motion.FONTS names; in / out / loop = its animations; the first is the fallback)
TEXT = {"fonts": ("montserrat_xb", "anton", "bebas", "montserrat", "impact"),
        "in": ("blur_in", "pop", "fade", "type", "none"),
        "out": ("fade", "pop", "blur", "none"),
        "loop": ("none",)}   # grow taken off (user asked); "wave" not on yet
SOUNDS = ("boom", "boing", "typing", "awkward", "ding")   # names of your files in assets/sfx
OVERLAYS = ("film_grain", "dust")   # names of your files in assets/overlays
# its own songs only (Whole som beach: "THIS IS ONLY FOR THE WHOLESOME STYLE", drop 1:31 = the user's time in
# assets/music/<song>.json), so Deagzzz's songs never land here and these never land there
MUSIC = ("Whole som beach", "blue (sped up)")

# the reference shown in the one-message edit (refs/<file>) and what it is
SHEETS = [("glow_b.jpg", "iShowSpeed finds his family name in GTA 6 (31 s)")]
# an extra paragraph for the one-message edit (the clip-editor skill reads recipe.md instead)
NOTE = ("Wholesome: keep ONE fixed \"split\" shot for the entire clip, zoom 1 and no changing focus. Never switch to "
        "\"game\" or \"cam\". For camera-only footage, keep the single full picture. Return an \"ending_title\" with "
        "2-5 words summing up the payoff. The renderer supplies the fixed-duration frozen ending AFTER the footage, "
        "including its heart, title, memory grade, dust, transition and music sync. Do not put those ending effects "
        "in \"motion\", and do not use music.at to place an early heart. Flashes like Deagzzz, 0-3 in all, 4 s apart: "
        "a white flash (shape decay, dur 0.35, strength 0.9) only ON a real scene change, and a colour hit (flash "
        "shape \"add\", dur 0.5, strength 0.7, neon_green / neon_red / neon_yellow) on the 1-2 biggest lines.")


def shape(pl, start, end, **_):
    """One fixed framing for the whole clip, and the ending (heart, title, grade, dust) kept apart from the body."""
    return ending.body_plan(pl, start, end)
