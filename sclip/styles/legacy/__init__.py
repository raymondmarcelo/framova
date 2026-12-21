"""Older looks (Clean, Punch, Hype, Glow, Classic 3:4): you can't pick them any more, they only render clips saved with
them. They keep the old rule that they may use every effect, and share this folder (refs/ = their reference frames,
recipe.md = what Claude was told about them)."""
from .. import effects as _effects

LOOKS = {
    # OpusClip sample (GTA 6 cloud physics)
    "clean": {
        "label": "Clean", "ref": "OpusClip", "desc": "Cam strip on top, white Montserrat hook box for 4 s, one white word at a time low on screen.",
        "canvas": (1080, 1920), "cam_frac": 0.30, "cam_pos": "top", "divider": None,
        "caption": {"font": ("Montserrat", "SemiBold"), "size": 76, "case": "as-spoken", "color": "FFFFFF", "emph": None, "emph2": None,
                    "stroke": 0.0, "shadow": "soft", "glow": None, "words": 1, "y": "low", "keywords": False,
                    "fx": [{"type": "shadow", "dx": 0.012, "dy": 0.045, "blur": 0.035, "color": "000000", "alpha": 0.5}]},
        "hook": {"mode": "intro", "fg": "000000", "bg": "FFFFFF", "font": ("Montserrat", "Bold"), "size": 58, "y": "seam"},
        "effects": {"flash": False, "punch": False}, "beats": False,
    },
    # Kai Cenat clips: Anton words, Bebas Neue *ACTION* captions, thick black outline, colour flash.
    "punch": {
        "label": "Punch", "ref": "Kai Cenat clips", "desc": "50/50 split, one big Anton word on the seam, Bebas Neue *ACTION* captions, colour flash on the big moment.",
        "canvas": (1080, 1920), "cam_frac": 0.50, "cam_pos": "top", "divider": None,
        "caption": {"font": ("Anton", "Regular"), "size": 104, "case": "upper", "color": "FBFBFC", "emph": "FFE14D", "emph2": None,
                    "stroke": 0.09, "shadow": "hard", "glow": None, "words": 1, "y": "seam", "keywords": True,
                    "fx": [{"type": "shadow", "dx": 0.0, "dy": 0.05, "w": 0.095, "color": "000000"},
                           {"type": "stroke", "w": 0.095, "color": "000000"}],
                    "beat_font": ("Bebas Neue", "Regular"), "beat_size": 92,
                    "beat_fx": [{"type": "stroke", "w": 0.2, "color": "000000", "join": "square"}]},
        "hook": {"mode": "none"},
        "effects": {"flash": True, "punch": False, "flash_colors": ["E8383D", "3DDC84"]}, "beats": True,
    },
    # iShowSpeed horror game clip: big yellow Bebas Neue words, black outline + hard shadow.
    "hype": {
        "label": "Hype", "ref": "iShowSpeed horror clip", "desc": "50/50 split, huge yellow Bebas Neue words with cyan accents, punch-in zoom and flash on peaks.",
        "canvas": (1080, 1920), "cam_frac": 0.50, "cam_pos": "top", "divider": None,
        "caption": {"font": ("Bebas Neue", "Regular"), "size": 200, "case": "upper", "color": "FAFD01", "emph": "5CE1FF", "emph2": None,
                    "stroke": 0.055, "shadow": "hard", "glow": None, "words": 1, "y": "seam", "keywords": True,
                    "fx": [{"type": "shadow", "dx": 0.04, "dy": 0.05, "w": 0.07, "color": "000000"},
                           {"type": "stroke", "w": 0.07, "color": "000000"}],
                    "beat_font": ("Bebas Neue", "Regular"), "beat_size": 130},
        "hook": {"mode": "none"},
        "effects": {"flash": True, "punch": True, "flash_colors": ["E8383D", "FF4FA3"]}, "beats": True,
    },
    # iShowSpeed backflip clip: glowing green Montserrat Black phrases, white divider.
    "glow": {
        "label": "Glow", "ref": "iShowSpeed backflip clip", "desc": "50/50 with a white divider, glowing Montserrat Black phrases in green and cyan, punch-in on peaks.",
        "canvas": (1080, 1920), "cam_frac": 0.50, "cam_pos": "top", "divider": {"color": "FFFFFF", "px": 12},
        "caption": {"font": ("Montserrat", "Black"), "size": 68, "case": "upper", "color": "62FB03", "emph": "5CE1FF", "emph2": "FFFFFF",
                    "stroke": 0.04, "shadow": "soft", "glow": "2EFF7A", "words": 3, "y": "seam", "keywords": True, "tracking": 0.12, "space": 0.45, "gradient": ["D4FF2A", "45F200"],
                    # hard 3D drop: a solid dark block down-right (no blur), like the reference
                    # light comes OFF the letters: tight bright bloom drawn over the hard shadow, then a bright rim
                    "fx": [{"type": "extrude", "dx": 0.11, "dy": 0.12, "steps": 14, "w": 0.028, "color": "031400"},
                           {"type": "glow", "spread": 0.03, "blur": 0.06, "color": "9CFF2E", "alpha": 0.85},
                           {"type": "glow", "spread": 0.0, "blur": 0.025, "color": "D8FF3A", "alpha": 0.9},
                           {"type": "stroke", "w": 0.018, "color": "C8FF24"}]},
        "hook": {"mode": "none"},
        "effects": {"flash": True, "punch": True, "flash_colors": ["FF4FA3"]}, "beats": True,
    },
    # iShowSpeed Roblox clip: 3:4, game above cam, yellow divider, Montserrat ExtraBold phrase with a green keyword.
    "classic": {
        "label": "Classic 3:4", "ref": "iShowSpeed Roblox clip", "desc": "3:4 frame, game on top and cam below, yellow divider, Montserrat ExtraBold phrases with a green keyword.",
        "canvas": (1080, 1440), "cam_frac": 0.50, "cam_pos": "bottom", "divider": {"color": "F5E10B", "px": 10},
        "caption": {"font": ("Montserrat", "Black"), "size": 58, "case": "upper", "color": "FFFFFF", "emph": "7EFD03", "emph2": None,
                    "stroke": 0.07, "shadow": "soft", "glow": None, "words": 5, "y": "seam", "keywords": True,
                    "fx": [{"type": "glow", "spread": 0.07, "blur": 0.05, "color": "000000", "alpha": 0.9},
                           {"type": "stroke", "w": 0.055, "color": "000000"}]},
        "hook": {"mode": "none"},
        "effects": {"flash": False, "punch": False}, "beats": True,
    },
}

# what moments each one was for, and how long (s)
PICKS = {
    "punch": ("Kai Cenat GTA VI clips: one sharp game event + a big instant reaction (a fail, getting robbed, a shock). "
              "Very short and tight.", (9, 20)),
    "hype": ("iShowSpeed horror clip: scares, outrage, chases - loud reactions to what happens in the game, "
             "back-and-forth with chat.", (15, 30)),
    "glow": ("iShowSpeed backflip / family-name clips: a clear build-up and payoff - a first-ever, a win, a reveal, a "
             "wholesome or emotional moment.", (20, 35)),
    "classic": ("iShowSpeed Roblox ragebait: a rage sequence - repeated fails, yelling, then a callback.", (25, 35)),
    "clean": ("OpusClip GTA clouds: a talking moment - an opinion, a story, people explaining a reaction. Calm.", (20, 45)),
}
FAVOURITES = True

EFFECTS = _effects.ALL
CLAUDE = tuple(e for e in _effects.ALL if e not in ("text", "pack_text"))   # animated text was always left to the editor
TEXT = {"fonts": ("anton", "bebas", "montserrat", "montserrat_xb", "impact"),
        "in": ("pop", "fade", "type", "blur_in", "none"),
        "out": ("fade", "pop", "blur", "none"),
        "loop": ("none", "grow")}
SOUNDS = ("boom", "boing", "typing", "awkward", "ding")
OVERLAYS = ("film_grain", "dust")
MUSIC = ("*",)

SHEETS = {"punch": [("punch_a.jpg", "Kai Cenat GTA VI (9 s)"), ("punch_b.jpg", "Kai Cenat GTA VI #2 (9 s)")],
          "hype": [("hype.jpg", "iShowSpeed horror game (26 s)")],
          "glow": [("glow.jpg", "iShowSpeed first backflip in GTA 6 (28 s)")],
          "classic": [("classic.jpg", "iShowSpeed Roblox ragebait (32 s)")],
          "clean": [("clean.jpg", "OpusClip GTA 6 cloud physics (31 s)")]}
PREFIXES = {"punch": ("punch_",), "hype": ("hype",), "glow": ("glow_burst", "glow_overview", "glow.jpg"),
            "classic": ("classic",), "clean": ("clean",)}
NOTE = ""
