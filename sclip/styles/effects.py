"""Every effect the shared engine can play, and how Claude is told about it. A style uses an effect only when it is on
that style's lists (sclip/styles/<style>/__init__.py): describe() writes the part of Claude's prompt for exactly the
effects on a style's CLAUDE list, so Claude never hears about an effect another style uses.

Adding an effect: draw it in the engine (motion.py / render.py), add it to ALL + DOCS here, then put its name on the
style(s) that should have it."""

# effect name -> (where it goes in edit.json, what Claude is told)
DOCS = {
    "tint": ("tints", '{"at": 7.1, "color": "red | green | blue | white | purple | yellow", "dur": 0.5}',
             "0-3 quick colour hits ON the emotional beat (the scream, \"NO!\", the shock, the win): red = anger/shock/"
             "danger, green = win/hype, blue = sad/cold, white = flash/impact, purple = weird. Only on real peaks, on "
             "the exact frame."),
    "punch": ("punches", '{"at": 7.0, "dur": 0.6, "target": "cam | game", "amount": 1.2}',
              "0-4 quick zoom-ins (0.4-0.8 s): `cam` on a face reaction, `game` on the impact."),
    "blur": ("blur", '{"from": 12.0, "to": 13.8}',
             "0-1 build-up right before the payoff (\"wait for it\", the long jump in the air): the game blurs more and "
             "more; max 2.5 s, ends AT the payoff."),
    "beat": ("beats", '{"at": 9.0, "dur": 1.6, "text": "*SHOCKED*"}',
             "0-4 action captions that say what you SEE that nobody says, in *STARS*, 1-3 words, UPPERCASE, like "
             "*STEALING THE CAR*, *SHOCKED*, *HIDES*, *FINDS HIM*. dur 1.2-2.0 s. Not over speech that matters."),
    "text": ("motion", '{"type": "text", "at": 12.0, "dur": 1.5, "text": "COMIIIING", "font": "{fonts}", '
                       '"size": 0.05, "color": "white | yellow | red | green | cyan | orange | pink | purple | blue | '
                       'black | neon_green | neon_yellow | neon_cyan | neon_red (or hex)", "outline": true, "pos": [0.5, 0.3], '
                       '"rot": -8, "in": "{in}", "loop": "{loop}", "out": "{out}"}',
             "a shouted / stretched word (\"COMIIIING\", \"NOOO\", \"BRO WHAT\"), a quote callback, a number, a label. "
             "size 0.03-0.3 (letter height, share of screen width). Also: \"glow\": true (glows in its own colour, no "
             "outline), "
             "\"from_color\" (enters in this colour and turns into \"color\"). While it shows, the normal caption steps "
             "aside. Max 8."),
    "emoji": ("motion", '{"type": "emoji", "at": 3.0, "dur": 1.5, "emoji": "...", "size": 0.2, "pos": [0.5, 0.7], '
                        '"in": "{in}", "out": "{out}"}',
              "a reaction emoji. NO random emoji stickers (the user asked): only the ending heart is drawn from Claude's "
              "edit, any other emoji you write is dropped."),
    "flash": ("motion", '{"type": "flash", "at": 18.2, "dur": 0.8, "color": "white", "strength": 0.75, '
                        '"area": "full | game | cam", "shape": "hit | dip | decay"}',
              "the screen floods with a colour: hit = snap on, hold, fade (a white-out at an impact); dip = fade up to "
              "the colour and back (a dip-to-white transition); decay = snap on, then drain away over the whole dur "
              "(the yellow wash). area game = only the game panel (the face stays). strength 0.5-0.95. Max 4. No words on a flash."),
    "shake": ("motion", '{"type": "shake", "at": 20.0, "dur": 0.6, "amount": 0.6}',
              "the picture shakes on an impact. dur 0.3-0.8, amount 0.2-1.0."),
    "zoom": ("motion", '{"type": "zoom", "from": 10.0, "to": 13.0, "scale": 1.2, "center": [0.5, 0.3]}',
             "a slow push-in on a build-up, scale 1.05-1.4. Max 3."),
    "whip": ("motion", '{"type": "whip", "at": 26.4, "dur": 0.35, "direction": "left | right | up | down"}',
             "whip-blur transition between moments, dur 0.2-0.5."),
    "glitch": ("motion", '{"type": "glitch", "at": 11.6, "dur": 0.25}',
               "digital glitch transition (sliced, shifted, colour-split frames)."),
    "grade": ("motion", '{"type": "grade", "from": 26.8, "to": 28.1, "look": "bw | dark | faded | warm | cold | memory"}',
              "drain or tint the picture (memory = soft, warm, half-drained, dark corners)."),
    "fade": ("motion", '{"type": "fade", "from": 30.4, "to": 31.4}', "fade to black at the very end."),
    "particles": ("motion", '{"type": "particles", "from": 29.4, "to": 31.4, "kind": "sparkle | dust | hearts", '
                            '"color": "white", "amount": 0.5, "area": [0, 0, 1, 1]}',
                  "floating glints / dust / little hearts drifting up. amount 0.2-1.0. Max 3."),
    "sound": ("motion", '{"type": "sound", "at": 9.2, "name": "{sounds}"}',
              "one of the user's own sound files, max 3, only where it adds something. Red tints and red shouts already "
              "get the boom, typed captions already type: don't double them."),
    # the poori am Alight Motion pack, moved into the engine (sclip/pack.py; numbers in assets/pack/poori.json)
    "pack_text": ("motion", '{"type": "text", "at": 12.0, "text": "NO WAY", "look": "orange_glow | pink_wave | '
                            'gold_shine | lilac_type | pink_glow | red_burn | blue_glow | red_neon", "size": 0.12, '
                            '"pos": [0.5, 0.5], "look_color": "optional hex, e.g. 3FFF3A"}',
                  "a pack text preset: the look brings its own colours, glow, bevel and in / out animation (dur defaults "
                  "to the preset's own ~2 s). Need another colour? Keep the look and add \"look_color\": the whole "
                  "preset (glow and shine too) turns to that colour. Max 8 text elements."),
    "pack_look": ("motion", '{"type": "grade", "from": 4.0, "to": 6.0, "look": "teal_look | warm_look"}',
                  "the pack's colour looks: teal_look = muted cool teal with light leaks, warm_look = orange highlights "
                  "over teal shadows."),
    "payoff": ("motion", '{"type": "payoff", "at": 41.0, "kind": "aura | heart", "text": "+999 AURA"}',
              "the pack's punchline card ON THE PAYOFF at the end (1.75 / 2 s), never at the start: the picture drops in "
              "with a white flash, an emoji (cold face = a flex / aura moment, mending heart = a W / wholesome moment) "
              "pops over glowing gold / green words, snow, a fast strobe, the pack's colour look."),
}
ALL = tuple(DOCS)
# text / emoji animations that need a word of explanation (shown only when the style lists them)
LOOP_NOTES = {"wave": "the letters ride a slow travelling sine wave (Premiere's Wave Warp: width 1500, height 40, "
                      "speed 1); optional \"wave_width\" 0.1-3, \"wave_height\" 0.002-0.1 (shares of the screen width), "
                      "\"wave_speed\" 0-5 waves per second"}
# what each of the user's sounds is for (shown next to the names Claude may use)
SOUND_NOTES = {"boom": "automatic on red hits", "typing": "automatic on typed captions",
               "boing": "a funny bounce / double take", "awkward": "an awkward silence / cringe beat",
               "ding": "a realisation / correct answer"}


def describe(names, sounds=(), text=None, numbered=False):
    """The effects in `names` as prompt text: one line each, grouped by where they go in edit.json."""
    from .. import motion
    text = text or {"fonts": tuple(motion.FONTS), "in": motion.INS, "out": motion.OUTS, "loop": motion.LOOPS}
    fill = {"{fonts}": " | ".join(text["fonts"]), "{in}": " | ".join(text["in"]), "{out}": " | ".join(text["out"]),
            "{loop}": " | ".join(text["loop"]),
            "{sounds}": " | ".join(sounds) or "(none)"}
    lines = []
    for i, name in enumerate(n for n in ALL if n in names):
        key, example, what = DOCS[name]
        for a, b in fill.items():
            example = example.replace(a, b)
        where = f'"{key}"' if key != "motion" else '"motion" list'
        lines.append(f"{f'{i + 1}. ' if numbered else '- '}**{name}** (in {where}): `{example}` - {what}")
        if name in ("text", "emoji"):
            lines += [f"  loop {k} = {v}" for k, v in LOOP_NOTES.items() if k in text["loop"]]
        if name == "sound" and sounds:
            lines.append("  sounds: " + "; ".join(f"{s} = {SOUND_NOTES[s]}" if s in SOUND_NOTES else s for s in sounds))
    if not lines:
        return "No effects: leave tints, punches, blur, beats and motion empty."
    return "\n".join(lines)
