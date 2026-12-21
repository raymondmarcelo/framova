## Text presets (`pack_text`) - a signature of this style: use them

The 8 presets are animated title looks (glow, shine, wave, typing, neon). They are part of the Deagzzz look (user:
"why is it not using too much of the text presets" - they were too rare), so nearly every clip gets them.

- **How many**: 2-4 per clip (about one every 10-15 s of clip). Only a clip with no reaction at all gets fewer -
  never zero just to be safe.
- **When**: on his strongest REACTION lines - a shout or scream, a hype line ("LET'S GO"), a shocked "WHAT", a
  punchline, a roast, the number / name / word that is the point of the moment, a dramatic "bro..." pause. Not on
  plain explaining. At least 3 s apart, never in the last 2 s before the ending, never on the same moment as an
  action caption (`beats`).
- **Text**: exactly the words he says on that line (1-3 words, UPPERCASE) - those words then leave the captions, so
  nothing is shown twice. Never write "NO WAY" (or any example word from these notes) unless he says exactly that. `at` = when he starts saying them. Leave `dur` out (the preset's own ~2 s).
- **Where**: `"pos": [0.5, 0.5]`, on the caption line (it takes that line's place while it shows); `"size"` 0.11-0.14 (a big title: about twice the caption letters; a long line shrinks to fit by itself).
- **Which look** - match the feeling of THAT line, and never the same look twice in a clip:
  - hype / win / flex / money: `gold_shine`, `orange_glow`
  - funny / cute / wholesome / laughing: `pink_wave`, `pink_glow`
  - shock / fail / bad news: `red_burn` (`red_neon` is the plain red one and the ending's red title already uses it:
    only for pure anger, or as the second red line)
  - cold / sad / quiet disbelief / "bro...": `blue_glow`
  - a slow, typed-out line ("he really said that", a sarcastic "okay"): `lilac_type`
  Most moments in a stream are NOT bad news - a scream can be hype (gold / orange) or funny (pink). The brief lists the
  looks this project's other clips already used: pick a different one when another fits the feeling as well.
- No emoji with it (the user's rule).
