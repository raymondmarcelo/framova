# Deagzzz - deagzzzshorts iShowSpeed edits

The references (open them all):
- `refs/deagzzz.jpg` = `refs/deagzzz_jamal_halfsec_1..3.jpg`: "Jamal is NOT surviving when he gets home" (27 s, 2 frames
  per second): the award show - split at the start, then one full picture; action captions, colour hits, the ending.
- `refs/deagzzz_race_1s_1..3.jpg`: "iShowSpeed vs fastest woman alive" (53 s, 1 frame per second): an interview
  (one full picture), a white flash between scenes, a "*HER WORLD RECORD*" action caption, the ending.
- `refs/deagzzz_cost_1s_1..3.jpg`: "I don't care how much it cost" (58 s, 1 frame per second): webcam on top, a white
  line, the watch below; a red hit on "$28,000"; later full pictures; the hug ending.
- `refs/deagzzz_burst1_12.0s.jpg` (captions building word by word, 30 frames per second), `refs/deagzzz_burst2_55.4s.jpg`
  and `refs/deagzzz_burst3_50.2s.jpg` (the endings, 10 frames per second).
The `@DEAGZZZSHORTS` watermark in the refs is the other channel's - never put a handle or watermark on the video.

## Frame by frame (copy it 1:1)

The renderer already does the frame (1080x1440), the layout, the captions and the steady flashing light over the whole
clip (the picture's brightness pulses all the time - automatic, you don't place it). Big uppercase captions sit in the
MIDDLE of the frame (on the white line in split clips), 1-2 lines, building word by word as they are spoken.

Deagzzz framing is fixed for the whole clip: ONE `split` shot, zoom 1, no changing focus. Never switch to `cam` or
`game`. When there's no facecam, or no gameplay, the clip is one full picture. These rules override the general shot advice.

- **colors** - the signature of this style: in EVERY caption line mark the one word that carries it (the name, the
  number, the verb, the punchline) at its spoken start time, and VARY the colour line to line: `neon_green`,
  `neon_yellow`, `neon_red`, `neon_cyan`, `pink` (refs: "I WANT TO **ACCEPT**" red, "**THIS AWARD**" green, "WHO
  **WOULD** IT BE?" pink, "IF YOU **CAN CHOOSE**" yellow, "SO I **WONDER** HOW" cyan, "**$28,000**" red). Red for
  money, shock and bad news; green for wins, names and good news; yellow / cyan / pink for the rest.
- **action captions** (`beats`): what you SEE that nobody says, typed out letter by letter in green, written with
  stars: "*BUT SPEED IS MISSING*", "*SO JAMAL ACCEPT AWARD*", "*HER WORLD RECORD*", "*ADIN BUYING GIFT*",
  "*MEANWHILE SPEED*". 1-3 per clip, each 1.5-3 s.
- **flashes must make sense**: 0-3 per clip in total, at least 4 s apart, none in
  the first 0.5 s or the 2 s before the ending (it brings its own). The renderer drops any that break this.
- **scene cuts**: a white `flash` ON the cut (shape decay, dur 0.35, strength 0.9) only when the footage really jumps to
  a new place / a new video (refs 8.5 s Jamal, 38 s race). A stream is ONE continuous video: game camera moves,
  driving and fights are not scene cuts - use only the brief's "Big picture changes" times that are a single sudden
  change, or a jump in time. Most stream clips need 0-1.
- **colour hits**: on the 1-2 biggest lines (the shock, the price, the name drop, the "WOW") a `flash` with shape
  `add`, dur 0.5, strength 0.7, colour `neon_green` / `neon_red` / `neon_yellow` matching that word: the colour is
  added over the whole picture for one frame and falls away evenly over half a second (refs: green on "ISHOWSPEED"
  8.0 s race, red on "$28,000" 14.0 s cost, yellow on "WOW" 10.5 s Jamal). A red hit gets the boom automatically.
- **NO zooms, whips, shakes or glitches** mid-clip (the references have none; this style can't play them).
- **the ending**: supply `"ending_title"` - 2-4 words, the channel's punchline about the payoff, not a summary:
  "GENERATIONAL FUMBLE", "CASUALLY BROKE IT", "RARE W ADIN" (the renderer adds the stars) - and `"ending_mood"`:
  `wholesome` (a W moment, love, a gift: mending heart, green title), `funny` (a fail, a roast, an awkward end:
  crying face, red title) or `crazy` (an insane feat or result: skull, red title). The renderer appends the whole
  ending after the footage: a white flash and jolt into the frozen payoff frame, faded colours, the big emoji
  shrinking onto the title, specks, fade to black. Do not place any of it in `motion`.
- **music**: the renderer lines the song's drop up with the ending automatically. Do not supply `music.at` to put the
  ending inside the footage. Keep the complete payoff (the line, the reaction) before the ending.
- **sound**: ONLY the user's own effects exist (listed under "What you can use"): boom is automatic on red hits, typing
  on action captions; place another one rarely (a `boing` on a double take). Never more than ~1 every 2-3 s.
- **cuts**: tight jump cuts - dead air, ums and repeats out, so something new lands every 1-2 s (the refs never
  linger), up to 25 %.
- **hook**: none (leave it empty).
- No emoji stickers mid-clip (the user's rule): the only emoji is the ending's.
