# Wholesome - iShowSpeed finds his family name in GTA 6

The references:
- `refs/glow_b_overview.jpg` + `refs/glow_b_burst*.jpg` (31 s) and `refs/glow_b_halfsec_1..6.jpg` = the WHOLE clip at
  2 frames per second - open all six, they show every transition.
- `refs/wholesome_irl_halfsec_1..3.jpg` = iShowSpeed "W Speed for not telling" IRL edit (24 s, 2 frames per second -
  open all three): the model for CAMERA-ONLY clips (no gameplay), see the end.

## Frame by frame (copy it 1:1)

The renderer already does the layout (cam on top, thin white line, game below; the clip on its own - ONE full
picture - when there's no facecam or no gameplay; it never changes inside a clip) and the spoken captions. White uppercase words fade into fixed positions as they are spoken, with a soft
matching halo and a short black shadow. The emphasized word uses green italics. You write the timeline:

Wholesome framing is fixed for the whole clip: ONE `split` shot, zoom 1, no changing focus. Never switch to
`cam` or `game`. Camera-only footage stays one full picture. These rules override the general shot advice.

- **colors**: mark the stressed word or key name in a phrase at its spoken start time using `neon_green`.
  For example, in "LET'S PLAY FOOTBALL", mark FOOTBALL.
- **action caption** (12.0-13.6 s "*ENTERS THE GARAGE*"): a `beats` entry - it types out letter by letter in cyan
  on the white line. 0-2 per clip, only for what you SEE that nobody says.
- **flashes - the Deagzzz way**. The renderer already adds Deagzzz's steady flashing light over the whole clip. Your flashes must make
  sense: 0-3 per clip in total, at least 4 s apart, none in the first 0.5 s or the 2 s before the ending (the
  renderer drops any that break this).
  - **scene cuts**: a white `flash` ON the cut (shape decay, dur 0.35, strength 0.9) only when the footage really
    jumps to a new place / a cut-scene. Game camera moves, driving and fights are not scene cuts - use only the
    brief's "Big picture changes" times that are a single sudden change, or a jump in time. Most clips need 0-1.
  - **colour hits**: on the 1-2 biggest lines (the name drop, the realisation, the "WOW") a `flash` with shape
    `add`, dur 0.5, strength 0.7, colour `neon_green` / `neon_red` / `neon_yellow` matching that word: the colour is
    added over the whole picture and falls away evenly over half a second. A red hit gets the boom automatically -
    on a heartfelt clip green or yellow fits best.
  - No whips mid-clip: the only jolt is the automatic one into the ending.
- **NO zooms, whips or shakes** mid-clip (the user doesn't want them; this style can't play them).
- **the ending**: supply `"ending_title": "WATKINS LEGACY"` (a required 2-5 word summary of THIS clip's payoff). The
  renderer automatically appends one fixed ending after the main footage, with the frozen frame, transition, memory
  grade, heart, title, dust and fade. Do not place these ending elements in `motion`.
- **music**: the renderer aligns the chorus with that ending automatically. Do not supply `music.at` to put
  the ending inside the main footage. Keep the complete spoken payoff before the ending.
- **sound**: ONLY the user's own effects exist (listed under "What you can use"): boom is automatic on red hits,
  typing on typed captions; the others are yours to place, rarely. Transitions themselves are silent; the song
  carries them.
- **cuts**: gentle - dead air and repeats out, like the reference (31 s, something new every ~2 s), under 15 %.

## One picture (no gameplay: brief.md says "ONE full picture") - the IRL reference

Same captions and ending as above, plus, from `wholesome_irl_halfsec_*`:
- **red hits**: on the cheeky / shocking line ("ISHOWMEAT!" at 0.5 s and 13.0 s) a red `tints` hit lands (2.0 s,
  8.0 s, 13.5 s: the whole picture goes red for ~0.4 s). Each red hit gets the vine BOOM automatically - so use red
  only for 1-2 real punchlines.
- **colour hits** that aren't red: a yellow tint on the laugh (14.5 s), a white `flash` (shape hit) on a cut (4.0 s).
- **action captions** (`beats`): "*SPEED SPOTS THE KID*", "*KID STARTS RUNNING AWAY*", "*LAUGHING*" - they type out
  (with a quiet typing sound, automatic). 1-3 per clip, for what you SEE.
- **keyword colours** vary more: red, yellow, cyan, magenta (FF2BD6), green - one colour per line.
- **ending**: supply the same required `ending_title`. The renderer appends the complete heart/title/freeze
  sequence after the footage; do not add a separate heart or ending effects to `motion`.
- **sounds**: red hits (boom) and typing come automatically. Add a `sound` element only for something special - a
  `boing` on a funny double take / bounce (0-1 per clip). Never more than ~1 sound every 2-3 s overall.
- The film-grain overlay is automatic - you don't place it. No zooms.
- **hook**: none (leave it empty).
