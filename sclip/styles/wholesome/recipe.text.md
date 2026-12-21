## Animated text (only used while "text" is on Wholesome's CLAUDE list)

- **shouts** (5.2-6.3 s "WATKINS BRO!!!", 7.0-8.8 s "MY NAME IS IN THE GAME BRO", 10.4-11.5 s "WATKINS BABY",
  19.0-19.8 s "DAD!!!"): the shouted line becomes a `text` element over the white line - `font` montserrat_xb,
  `glow` true, ALL of it coloured (neon_green; neon_red for the hype one), `from_color` neon_yellow (it enters yellow, blurred and big, and turns green as it lands -
  exactly like 5.15-5.5 s), size 0.055-0.065, pos [0.5, <the white line's y>], `in` blur_in, `out` blur, dur = the
  shout + 0.3 s. The normal caption steps aside while it shows. 2-4 per clip. In camera-only clips the shout on a
  cheeky / shocking line is `neon_red` and lands with the red tint.
- **speaker label** (camera-only clips): when someone else talks, a small `text` "(MOM)" in purple (B04BFF), size
  0.03, just above the caption line, `in` fade, for as long as they talk.
