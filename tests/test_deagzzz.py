"""Deagzzz (sclip/styles/deagzzz): the deagzzzshorts look measured on the user's 3 reference Shorts - 1080x1440, the
steady flashing light, colour hits ADDED over the picture, and the shared freeze ending with a mood-picked emoji."""
import math
import unittest

import numpy as np

from sclip import director, ending, motion, render, styles

DZ = styles.get("deagzzz")


def clip(**kw):
    return dict({"name": "c", "run": "r", "start": 100.0, "end": 130.0, "style": "deagzzz", "plan": {}}, **kw)


class Look(unittest.TestCase):
    def test_measured_frame(self):
        self.assertEqual(DZ["canvas"], (1080, 1440))
        self.assertEqual(round(DZ["cam_frac"] * 1440), 718)
        self.assertEqual(DZ["divider"]["px"], 18)
        self.assertEqual(DZ["caption"]["y"], "seam")

    def test_caption_block_centred_on_the_line(self):
        from sclip import captions
        cs = DZ["caption"]
        words = ["FULL", "WITH", "TITANIUM", "AND", "DIAMONDS", "IS"]
        one, two = {}, {}
        captions.draw_styled(words[:2], -1, cs, 1080, info=one)
        captions.draw_styled(words, -1, cs, 1080, info=two)
        lh = int(cs["size"] * cs["leading"])
        self.assertEqual(two["cap_mid"] - one["cap_mid"], lh / 2)   # 2 lines: the middle of both rows on the line
        first = {}
        captions.draw_styled(words, -1, dict(cs, anchor=None), 1080, info=first)
        self.assertEqual(first["cap_mid"], one["cap_mid"])           # other styles: the first row on the line
        self.assertEqual((cs["size"], cs["tracking"], cs["leading"]), (64, 0.05, 1.17))   # fitted on the refs

    def test_only_its_own_overlays(self):
        self.assertFalse(styles.overlay_ok("deagzzz", "film_grain"))
        self.assertTrue(styles.overlay_ok("deagzzz", "dust"))
        self.assertTrue(styles.overlay_ok("wholesome", "film_grain"))

    def test_refs_are_its_own(self):
        mine = {p.name for p in styles.ref_files("deagzzz")}
        self.assertTrue(mine)
        self.assertFalse(mine & {p.name for p in styles.ref_files("wholesome")})


class Flicker(unittest.TestCase):
    def test_measured_strength(self):
        g = np.array([motion.flicker_gain(i / 60) for i in range(60 * 30)])
        self.assertTrue(0.06 < float(np.std(g)) < 0.10, np.std(g))   # refs: 7.4-9.6 % brightness std
        self.assertLess(abs(float(np.mean(g)) - 1), 0.02)
        peaks = [i for i in range(1, len(g) - 1) if g[i] > g[i - 1] and g[i] >= g[i + 1]]
        gap = np.diff(peaks).mean() / 60
        self.assertTrue(0.15 < gap < 0.35, gap)   # refs: peaks ~0.26 s apart

    def test_deagzzz_and_wholesome_flicker(self):
        # Wholesome got Deagzzz's flashing light too
        self.assertEqual(DZ["flicker"], 1.0)
        self.assertEqual(styles.get("wholesome").get("flicker"), 1.0)
        self.assertEqual(motion.flicker_gain(1.3, 0), 1.0)

    def test_the_editor_repeats_the_maths(self):
        from pathlib import Path
        js = (Path(__file__).resolve().parents[1] / "app" / "static" / "app.js").read_text(encoding="utf-8")
        want = "const FLICKER = [" + ", ".join(f"[{a}, {f}, {ph}]" for a, f, ph in motion.FLICKER) + "];"
        self.assertIn(want, js)


class ColourHit(unittest.TestCase):
    def test_added_over_the_picture(self):
        e = motion.check([{"type": "flash", "at": 1, "dur": 0.5, "color": "FF0000", "strength": 0.7, "shape": "add"}], 10, 0)[0]
        self.assertEqual(e["shape"], "add")
        el = dict(e, t0=1.0)
        black = np.zeros((4, 4, 3), np.uint8)
        grey = np.full((4, 4, 3), 100, np.uint8)
        b = motion.flashes(black.copy(), 1.0, [el])
        g = motion.flashes(grey.copy(), 1.0, [el])
        self.assertGreater(int(b[0, 0, 2]), 150)            # black turns red (refs: +174)
        self.assertEqual(int(b[0, 0, 0]), 0)
        self.assertEqual(int(g[0, 0, 0]), 100)              # the picture stays: blue untouched
        half = motion.flashes(black.copy(), 1.25, [el])
        self.assertAlmostEqual(int(half[0, 0, 2]), int(b[0, 0, 2]) / 2, delta=3)   # falls evenly
        self.assertEqual(int(motion.flashes(black.copy(), 1.499, [el])[0, 0, 2]) < 5, True)


class Ending(unittest.TestCase):
    def test_mood_picks_emoji_and_colour(self):
        for mood, emoji, colour in (("wholesome", "\u2764\ufe0f\u200d\U0001fa79", "3FFF3A"),
                                    ("funny", "\U0001f62d", "FF2A2A"), ("crazy", "\u2620\ufe0f", "FF2A2A")):
            c = ending.ending_content(clip(), {"ending_title": "CASUALLY BROKE IT", "ending_mood": mood})
            self.assertEqual(c["heart"]["emoji"], emoji)
            self.assertEqual(c["title"]["color"], colour)
            self.assertEqual(c["title"]["text"], "*CASUALLY BROKE IT*")
            self.assertEqual(c["heart"]["size"], 0.2)
            self.assertEqual(c["title"]["pos"], [0.5, 0.61])

    def test_your_title_stays_as_typed(self):
        c = ending.ending_content(clip(punchline={"title": {"text": "W ADIN"}}), {"ending_mood": "wholesome"})
        self.assertEqual(c["title"]["text"], "W ADIN")

    def test_wholesome_ending_unchanged(self):
        c = ending.ending_content(clip(style="wholesome"), {"ending_title": "OUR SON", "ending_mood": "funny"})
        self.assertEqual(c["heart"]["emoji"], ending.HEART)
        self.assertEqual(c["title"]["text"], "OUR SON")
        self.assertEqual(c["title"]["color"], ending.TITLE["color"])
        self.assertNotIn("size", c["heart"])

    def test_render_draws_the_bigger_emoji(self):
        spec = dict(ending.ending_content(clip(), {"ending_title": "GENERATIONAL FUMBLE", "ending_mood": "funny"}))
        layers, _ = render._wholesome_ending(spec, 10.0, 12.33, 540, 720)
        small = next(e for e in layers if e["type"] == "emoji" and not e.get("ghost_of"))
        self.assertEqual(small["size"], 0.2)
        self.assertEqual(small["img"][0].shape[0], int(0.2 * 540))

    def test_claude_is_asked_for_the_mood(self):
        self.assertIn('"ending_mood": "wholesome | funny | crazy"', director.rules("deagzzz"))
        self.assertNotIn("ending_mood", director.rules("wholesome"))
        out = director.check({"ending_title": "RARE W ADIN", "ending_mood": "Wholesome"}, 30, [], 100, ai=True)
        self.assertEqual(out.get("ending_mood"), "wholesome")


if __name__ == "__main__":
    unittest.main()


class SensibleFlashes(unittest.TestCase):
    """User: "there are too many flashes make sure the flashes make sense" - every clip had 4, the white "scene cut"
    ones on no cut at all."""
    def fl(self, t, color="FFFFFF", shape="decay"):
        return {"type": "flash", "t0": t, "dur": 0.4, "color": color, "shape": shape, "strength": 0.8, "area": "full"}

    def test_white_only_on_a_real_jump_and_moved_onto_it(self):
        from sclip import render
        out = render.sensible_flashes([self.fl(6.4), self.fl(8.2), self.fl(20.0)], jumps=[8.0, 30.0], ending_at=40)
        self.assertEqual([e["t0"] for e in out if e["type"] == "flash"], [8.0])

    def test_colour_hits_win_spacing_and_limits(self):
        from sclip import render
        mels = [self.fl(5.0, "FF3B3B", "add"), self.fl(6.0), self.fl(9.5, "FF3B3B", "add"), self.fl(12.0, "3FFF3A", "add"),
                self.fl(20.0), self.fl(38.5), {"type": "text", "t0": 1, "dur": 1}]
        out = render.sensible_flashes(mels, jumps=[6.0, 20.0, 38.5], ending_at=40)
        self.assertEqual([(e["t0"], e["color"]) for e in out if e["type"] == "flash"],
                         [(5.0, "FF3B3B"), (9.5, "FF3B3B"), (20.0, "FFFFFF")])   # 2 hits max, 4 s apart, not before the ending
        self.assertEqual(sum(e["type"] == "text" for e in out), 1)

    def test_fast_motion_is_not_a_scene_cut(self):
        from sclip import render
        self.assertEqual(render.scene_jumps([3.0, 3.2, 3.4, 3.6, 8.0, 12.0, 12.2]), [8.0])
