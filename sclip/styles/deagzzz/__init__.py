"""Deagzzz: the deagzzzshorts iShowSpeed edits (the user's 3 reference Shorts in refs/: "Jamal is NOT surviving",
"iShowSpeed vs fastest woman alive", "I don't care how much it cost"; 38 of the channel's transcripts guided PICK).
A 1080x1440 frame; facecam + gameplay = cam on top, a thick white line, the rest below; big glowing uppercase captions
in the middle that build word by word, every line's key word in its own neon colour; typed *ACTION* captions; colour
hits ADDED over the picture; white flashes on scene cuts; a steady flashing light over the whole clip; the same freeze
ending as Wholesome (white flash + jolt, faded still frame, emoji, glowing *TITLE*, fade) with a mood-picked emoji.
Everything Deagzzz uses is listed here - nothing from another style reaches it."""
from ... import ending

# 1080x1440 (3:4) - the references' own frame. Split clips: the top picture fills 718 px, then an 18 px white line
# (rows 718-736 at 1440, a 1 px dark edge each side), the rest below. Captions sit on the middle (the seam).
LOOK = {
    "label": "Deagzzz", "ref": "deagzzzshorts iShowSpeed edits",
    "desc": "1080x1440: big glowing captions in the middle, neon key words, colour hits, a steady flashing light.",
    "canvas": (1080, 1440), "cam_frac": 718 / 1440, "cam_pos": "top", "divider": {"color": "FEFEFE", "px": 18},
    # measured on the references: Montserrat ExtraBold caps (fitted to "TITANIUM", cost 20.2 s: size 64, letter
    # spacing 0.05 - best of weights 700/800/900, sizes 56-79, spacing 0-0.15), 2 lines 75 px apart (leading 1.17);
    # the WHOLE block is centred on the white line (2 lines sit either side of it, 1 line on it: "anchor": "block");
    # plain words near-white with a soft white glow and a short dark shadow; the line's key word in a neon colour with
    # a strong same-colour glow; the full phrase is laid out centred and its words fade in as they are said (build)
    "caption": {"font": ("Montserrat", "ExtraBold"), "emph_font": ("Montserrat", "ExtraBold"),
                "size": 64, "case": "upper", "color": "F4F4F4", "emph": "3FFF3A",
                "stroke": 0, "words": 7, "max_chars": 28, "y": "seam", "keywords": True, "anchor": "block",
                "anim": "build", "wrap": 940, "leading": 1.17, "space": 0.28, "tracking": 0.05, "y_full": 0.5,
                "fx": [{"type": "glow", "per_word": True, "blur": 0.22, "alpha": 0.55},
                       {"type": "glow", "per_word": True, "blur": 0.06, "alpha": 0.6},
                       {"type": "shadow", "dx": 0.04, "dy": 0.07, "blur": 0.05, "color": "000000"}],
                "beat_color": "3FFF3A", "beat_type": True},
    "hook": {"mode": "none"}, "effects": {"flash": False, "punch": False}, "beats": True,
    "music": True,      # the song under the clip; its chorus drops on the payoff (sclip/music.py), like Wholesome
    "still_end": 2.0,   # from the drop the payoff frame holds still (refs: 2.4 s from the flash to black)
    "ending": True,     # the shared freeze ending (sclip/ending.py + render._wholesome_ending) ...
    "ending_look": {    # ... with this style's emoji, title and positions (refs: emoji ~0.2 of the width at 48 %,
        # the title in quotes-style *STARS*, glowing, at 61 %)
        "title": {"color": "FF2A2A", "size": 0.052, "pos": [0.5, 0.61], "glow": True},
        "emoji_pos": [0.5, 0.48], "emoji_size": 0.2, "wrap": "*{}*",
        # Claude picks the mood ("ending_mood"): its emoji and title colour, as in the references
        "moods": {"wholesome": {"emoji": "❤️‍\U0001fa79", "color": "3FFF3A"},   # *RARE W ADIN*
                  # the red titles use the poori pack's red_neon look (sclip/pack.py: red, deep red glow, grows in)
                  "funny": {"emoji": "\U0001f62d", "color": "FF2A2A", "look": "red_neon"},      # *GENERATIONAL FUMBLE*
                  "crazy": {"emoji": "☠️", "color": "FF2A2A", "look": "red_neon"}},   # *CASUALLY BROKE IT*
    },
    # the layout never changes (the user's rule for every style): Claude sees a facecam + gameplay -> the cam on top
    # and the rest below for the WHOLE clip; no facecam (or camera only) -> the clip on its own, one full picture
    "fixed_layout": True,
    "no_zoom": True,    # one fixed framing (no punch-ins): the references don't zoom
    "film": 0,          # no film-grain overlay (the references have none)
    "flicker": 1.0,     # the steady flashing light over the whole clip (motion.FLICKER, measured on the refs)
}

# what moments the clip finder looks for, and how long (s) - from the channel's 38 Shorts (9-60 s, most 18-55 s)
PICK = ("deagzzzshorts-style iShowSpeed moment: one self-contained story with a clear setup and a payoff - a funny "
        "fail or roast, a crazy feat (speed, strength, skill), a wholesome W moment (a fan, a gift, a dream come "
        "true) or an awkward / cheeky exchange. A stranger must get the situation in the first 5 s; the payoff "
        "(the punchline, the result, the reaction) lands at the very end.", (20, 60))
FAVOURITES = False   # the user's favourite Shorts (assets/clip_refs) are another kind of edit

# What Deagzzz can play at all: Claude's edit, the editor's + menu and the render (sclip/styles/effects.py).
# No zooms, punches, whips, shakes or glitches (the references have none); the ending draws its own jolt.
EFFECTS = ("text", "emoji", "beat", "tint", "flash", "grade", "blur", "fade", "particles", "sound",
           # the poori am pack: its 8 text presets, its 2 colour looks, its 2 payoff cards
           # (+999 AURA / W SPEED: punchlines at the end) - the looks and cards are yours to add in the editor
           "pack_text", "pack_look", "payoff")
# What Claude is told about and may write for Deagzzz. pack_text: the 8 text presets, only when a shouted line needs
# one - plain animated text stays off.
CLAUDE = ("beat", "flash", "sound", "pack_text")
# animated text (fonts = motion.FONTS names; in / out / loop = its animations; the first is the fallback)
TEXT = {"fonts": ("montserrat_xb", "anton", "bebas", "montserrat", "impact"),
        "in": ("blur_in", "pop", "fade", "type", "none"),
        "out": ("fade", "pop", "blur", "none"),
        "loop": ("none",)}
SOUNDS = ("boom", "boing", "typing", "awkward", "ding")   # names of your files in assets/sfx
OVERLAYS = ("dust",)   # names of your files in assets/overlays (dust = the ending's specks)
# clips with no song picked take these songs in turn (music.pick mix; user: "it uses paso bem solto please mix")
MIX_MUSIC = True
# ONLY these songs; their drops
# are the user's own times in assets/music/<song>.json: 1:57 (was 0:23: too little song before it), 1:27.5, 1:53
MUSIC = ("ATLXS - PASSO BEM SOLTO (EXTREME SLOWED)", "Chess Type Beat - joyful (slowed)",
         "HWUNGII - VOCE NA MIRA (SUPER SLOWED)")

# the reference shown in the one-message edit (refs/<file>) and what it is
SHEETS = [("deagzzz.jpg", "deagzzzshorts: \"Jamal is NOT surviving\" (27 s, every 0.5 s)")]
# an extra paragraph for the one-message edit (the clip-editor skill reads recipe.md instead)
NOTE = ("Deagzzz: keep ONE fixed \"split\" shot for the entire clip, zoom 1 and no changing focus. Never switch to "
        "\"game\" or \"cam\". For camera-only footage, keep the single full picture. Return an \"ending_title\" with "
        "2-4 words summing up the payoff and an \"ending_mood\" (wholesome | funny | crazy). The renderer supplies the "
        "frozen ending AFTER the footage (flash, emoji, title, fade, music). Mark one key word per caption line in a "
        "neon colour, varying the colour line to line. Put a white flash only on a real scene change (rare in a stream) and a colour hit "
        "(flash shape \"add\") on the 1-2 biggest lines - 0-3 flashes in all, 4 s apart. Text presets are part of this "
        "style: 2-4 per clip on his strongest reaction lines (his exact 1-3 words, UPPERCASE, pos [0.5, 0.5], 3 s+ "
        "apart, a different look each, matching the line's feeling).")


def shape(pl, start, end, **_):
    """One fixed framing for the whole clip, and the ending (emoji, title, grade, dust) kept apart from the body."""
    return ending.body_plan(pl, start, end)
