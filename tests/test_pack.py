"""The poori am Alight Motion pack in the engine (sclip/pack.py, numbers in assets/pack/poori.json): 8 text presets,
2 colour looks, 2 payoff cards - moved in from the approved sample (checked then: every preset layer and both looks and
payoff cards identical to the sample's pixels). On the Deagzzz style's list only."""
import unittest

import numpy as np

from sclip import director, ending, motion, pack, render, styles
from sclip.styles import effects


class Data(unittest.TestCase):
    def test_everything_is_there(self):
        d = pack.data()
        self.assertEqual(tuple(d["presets"]), pack.PRESETS)
        self.assertEqual(set(d["payoffs"]), set(pack.PAYOFFS))
        self.assertTrue(all(1.5 < p["dur"] < 2.5 for p in d["presets"].values()))

    def test_your_changes_are_baked_in(self):
        d = pack.data()["presets"]
        self.assertTrue(np.allclose(d["blue_glow"]["tf"]["scale"], [0.92, 0.92]))   # "remove the pop animation at blue"
        self.assertIsNone(d["red_neon"]["stroke"])                                 # "this white outline thing"

    def test_no_shake_in_the_payoff_cards(self):
        self.assertFalse(hasattr(pack, "camera"))

    def test_payoff_cards_are_punchlines_not_intros(self):
        from pathlib import Path
        js = (Path(__file__).resolve().parents[1] / "app" / "static" / "app.js").read_text(encoding="utf-8")
        line = next(x for x in js.splitlines() if '["Payoff card", "payoff"' in x)
        self.assertNotIn("at: now()", line)          # placed before the ending, not at the playhead
        self.assertIn("mainDuration()", line)
        self.assertIn("ON THE PAYOFF", effects.DOCS["payoff"][2])


class Drawing(unittest.TestCase):
    def test_text_frame_is_premultiplied_and_centred(self):
        img = pack.text_frame("red_neon", "NO WAY", 1.2, 2.0, pack.REF_SIZE)
        self.assertEqual(img.dtype, np.float32)
        self.assertEqual(img.shape[2], 4)
        self.assertTrue(np.all(img[..., :3] <= img[..., 3:4] + 0.6 + 1e-5))
        canvas = np.zeros((400, 1080, 3), np.uint8)
        pack.paste(canvas, img, 540, 200)
        ys, xs = np.nonzero(canvas.max(2) > 60)
        self.assertLess(abs((xs.min() + xs.max()) / 2 - 540), 12)
        self.assertGreater(int(canvas[..., 2].max()), 200)          # red

    def test_animation_plays_over_the_element(self):
        a = pack.text_frame("orange_glow", "NO WAY", 0.05, 2.0, pack.REF_SIZE)
        b = pack.text_frame("orange_glow", "NO WAY", 1.2, 2.0, pack.REF_SIZE)
        self.assertLess(a.shape[1], b.shape[1])                      # grows in (0.64 -> 1)

    def test_long_text_fits_the_frame(self):
        img = pack.text_frame("red_neon", "*GENERATIONAL FUMBLE OF THE CENTURY*", 1.2, 2.0, 0.06)
        ys, xs = np.nonzero(img[..., 3] > 0.5)
        self.assertLess(xs.max() - xs.min(), 1080 * 0.92)

    def test_big_presets_are_drawn_big_and_keep_the_look(self):
        """User: "the presets texts a bit to small". Default = plain text's size; drawn at that size (sharp, not the
        52 px picture blown up), and shrunk back it still matches the approved 52 px pixels."""
        import cv2
        self.assertEqual(pack.SIZE, 0.12)
        el = motion.check([{"type": "text", "at": 1.0, "text": "NO WAY", "look": "red_neon"}], 20.0, 100)[0]
        self.assertEqual(el["size"], pack.SIZE)
        for look in ("red_neon", "pink_wave"):   # pink_wave: its noise / wave stay on the same pattern when trimmed
            small = pack.text_frame(look, "NO WAY", 1.2, 2.0, pack.REF_SIZE)
            big = pack.text_frame(look, "NO WAY", 1.2, 2.0, pack.SIZE)
            self.assertGreater(big.shape[1], small.shape[1] * 2)
            gy, gx = np.gradient(big[..., 3])
            self.assertGreater(float(np.hypot(gx, gy).max()), 0.3)   # crisp letter edges (a 2.5x blow-up is ~0.2)
            back = cv2.resize(big, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_AREA)
            diff = np.abs(np.clip(back, 0, 1) - np.clip(small, 0, 1))[..., :3].mean() * 255
            self.assertLess(diff, 2.0, look)

    def test_looks_and_payoff_cards_keep_the_frame(self):
        fr = np.full((1440, 1080, 3), 90, np.uint8)
        for which in (1, 2):
            self.assertEqual(pack.grade(fr, 0.3, which, flicker=False).shape, fr.shape)
        out = pack.payoff_frame(fr, 0.6, "heart")
        self.assertEqual(out.shape, fr.shape)
        self.assertFalse(np.array_equal(out, fr))
        self.assertIs(pack.payoff_frame(fr, 5.0, "aura"), fr)        # over after its 1.75 s


class Plan(unittest.TestCase):
    def test_check_keeps_the_pack(self):
        out = motion.check([{"type": "text", "at": 1, "text": "NO WAY", "look": "pink_wave", "in": "pop"},
                            {"type": "grade", "from": 2, "to": 4, "look": "warm_look"},
                            {"type": "payoff", "at": 26, "kind": "heart"}], 30, 100)
        t, g, i = out
        self.assertEqual((t["look"], t["in"], t["out"], t["loop"]), ("pink_wave", "none", "none", "none"))
        self.assertAlmostEqual(t["dur"], pack.native_dur("pink_wave"), places=1)
        self.assertEqual(g["look"], "warm_look")
        self.assertEqual((i["kind"], i["text"], i["dur"]), ("heart", pack.PAYOFFS["heart"]["text"], pack.payoff_dur("heart")))

    def test_only_deagzzz_and_only_from_you(self):
        pl = {"edited": True, "motion": [
            {"type": "text", "at": 1, "text": "HI", "look": "red_neon", "font": "anton", "in": "none", "out": "none", "loop": "none"},
            {"type": "grade", "from": 1, "to": 2, "look": "teal_look"},
            {"type": "payoff", "at": 0, "kind": "aura", "text": "X", "dur": 1.75}]}
        dz = styles.allowed_plan("deagzzz", pl)["motion"]
        self.assertEqual([(e["type"], e.get("look")) for e in dz], [("text", "red_neon"), ("grade", "teal_look"), ("payoff", None)])
        wh = styles.allowed_plan("wholesome", pl)["motion"]
        self.assertEqual([(e["type"], e.get("look")) for e in wh], [("text", None)])   # plain text there
        # Claude's own plan keeps a text preset (pack_text is on Deagzzz's CLAUDE), not the looks or the cards,
        # and never plain animated text
        ai = dict(pl, edited=False, motion=pl["motion"] + [{"type": "text", "at": 3, "text": "PLAIN", "font": "anton",
                                                            "in": "pop", "out": "fade", "loop": "none"}])
        self.assertEqual([(e["type"], e.get("look")) for e in styles.allowed_plan("deagzzz", ai)["motion"]], [("text", "red_neon")])
        self.assertEqual(styles.allowed_plan("wholesome", dict(pl, edited=False))["motion"], [])
        self.assertIn("pack_text", styles.kit("deagzzz").CLAUDE)
        self.assertNotIn("pack_text", styles.legacy.CLAUDE)
        for name in ("pack_text", "pack_look", "payoff"):
            self.assertIn(name, effects.ALL)
            self.assertNotIn(name, styles.kit("wholesome").EFFECTS)
        for name in ("pack_look", "payoff"):
            self.assertNotIn(name, styles.kit("deagzzz").CLAUDE)

    def test_build_and_draw(self):
        els = motion.build(motion.check([{"type": "text", "at": 1, "text": "NO WAY", "look": "blue_glow"},
                                         {"type": "payoff", "at": 0, "kind": "aura"}], 10, 0), lambda t: t, lambda t: False, 1080, 1440)
        canvas = np.zeros((1440, 1080, 3), np.uint8)
        self.assertGreater(int(motion.overlays(canvas.copy(), 2.0, els).max()), 100)
        self.assertGreater(int(motion.camera(canvas.copy() + 60, 0.5, els).max()), 60)


class EndingLook(unittest.TestCase):
    def clip(self, **kw):
        return dict({"name": "c", "run": "r", "start": 100.0, "end": 130.0, "style": "deagzzz", "plan": {}}, **kw)

    def test_red_moods_use_red_neon(self):
        for mood, look in (("funny", "red_neon"), ("crazy", "red_neon"), ("wholesome", None)):
            c = ending.ending_content(self.clip(), {"ending_title": "CASUALLY BROKE IT", "ending_mood": mood})
            self.assertEqual(c["title"].get("look"), look, mood)

    def test_the_ending_draws_it(self):
        spec = ending.ending_content(self.clip(), {"ending_title": "CASUALLY BROKE IT", "ending_mood": "crazy"})
        layers, _ = render._wholesome_ending(spec, 10.0, 12.33, 1080, 1440)
        title = next(e for e in layers if e["type"] == "text")
        self.assertEqual(title["look"], "red_neon")
        frame = motion.overlays(np.zeros((1440, 1080, 3), np.uint8), 11.2, layers)
        self.assertGreater(int(frame[..., 2].max()), 200)

    def test_wholesome_ending_unchanged(self):
        c = ending.ending_content(self.clip(style="wholesome"), {"ending_title": "OUR SON", "ending_mood": "funny"})
        self.assertNotIn("look", c["title"])

    def test_claude_varies_the_presets(self):   # user: "vary them" (every clip got red_neon "NO WAY" up in the cam)
        raw = {"motion": [{"type": "text", "at": 2, "text": "LETS GO", "look": "red_neon"},
                          {"type": "text", "at": 9, "text": "WHAT", "look": "red_neon"}]}
        ai = director.check(raw, 20, [], 100, ai=True)["motion"]
        self.assertEqual([m["look"] for m in ai], ["red_neon", "red_burn"])     # never the same look twice
        self.assertEqual(ai[0]["pos"], [0.5, 0.5])                             # on the caption line, not in the cam
        yours = director.check(raw, 20, [], 100)["motion"]
        self.assertEqual([m["look"] for m in yours], ["red_neon", "red_neon"])  # what you place stays
        md = styles.recipe("deagzzz")
        self.assertIn('Never write "NO WAY"', md)
        self.assertIn("never the same look twice", md)

    def test_claude_is_told_what_other_clips_used(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "r1"
            run.mkdir()
            for n, look in (("01_a", "red_neon"), ("02_b", "red_neon"), ("03_c", "gold_shine")):
                (run / f"{n}.json").write_text(json.dumps({"name": n, "plan": {"motion": [
                    {"type": "text", "at": 1, "text": "X", "look": look}]}}), encoding="utf-8")
            with mock.patch.object(director.config, "RUNS", Path(tmp)):
                used = director.used_looks({"run": "r1", "name": "03_c"})
        self.assertEqual(dict(used), {"red_neon": 2})

    def test_claude_is_told_only_about_the_text_presets(self):
        self.assertIn("pack_text", director.rules("deagzzz"))
        self.assertIn("Text presets", styles.recipe("deagzzz"))
        self.assertNotIn("teal_look", director.rules("deagzzz"))
        self.assertNotIn("+999 AURA", director.rules("deagzzz"))
        self.assertNotIn("pack_text", director.rules("wholesome"))


class Deleted(unittest.TestCase):
    """The user deleted slam / slam_big / stretch / drop / spin / the slides, the shake / pulse / wobble / float loops
    and italic / gradient text: "if you're gonna use these use the presets pack"."""

    def test_old_clips_fall_back(self):
        e = motion.check([{"type": "text", "at": 1, "text": "HI", "in": "slam", "out": "slide_left", "loop": "wobble",
                           "italic": True, "color2": "FF0000"}], 10, 0)[0]
        self.assertEqual((e["in"], e["out"], e["loop"]), ("pop", "fade", "none"))
        self.assertNotIn("italic", e)
        self.assertNotIn("color2", e)
        for gone in ("slam", "slam_big", "stretch", "drop", "spin", "slide_up", "slide_down", "slide_left", "slide_right"):
            self.assertNotIn(gone, motion.INS + motion.OUTS)
            for name in ("wholesome", "deagzzz"):
                self.assertNotIn(gone, styles.kit(name).TEXT["in"] + styles.kit(name).TEXT["out"])
        self.assertEqual(motion.LOOPS, ("none", "grow", "wave"))
        self.assertNotIn("italic", director.rules("wholesome") + director.rules("deagzzz"))

    def test_wave_with_pop_starts_cleanly(self):   # pop's first frame is 0 px tall: the wave used to crash on it
        els = motion.build(motion.check([{"type": "text", "at": 0, "text": "HI", "in": "pop", "loop": "wave"}], 5, 0),
                           lambda t: t, lambda t: False, 1080, 1920)
        motion.overlays(np.zeros((1920, 1080, 3), np.uint8), 0.0, els)


class PresetColour(unittest.TestCase):
    def test_kept_and_drawn_in_that_colour(self):
        e = motion.check([{"type": "text", "at": 1, "text": "NO WAY", "look": "red_neon", "look_color": "3A7BFF"}], 10, 0)[0]
        self.assertEqual(e["look_color"], "3A7BFF")
        img = pack.text_frame("red_neon", "NO WAY", 1.2, 2.0, 0.05, 1080, "3A7BFF")
        b, g, r = ((img[..., i] * img[..., 3]).sum() for i in range(3))
        self.assertGreater(b, 2 * r)   # red turned blue
        self.assertTrue(np.array_equal(pack.text_frame("red_neon", "NO WAY", 1.2, 2.0, 0.05),
                                       pack.text_frame("red_neon", "NO WAY", 1.2, 2.0, 0.05, 1080, None)))   # no colour = the pack's pixels
        grey = pack.text_frame("orange_glow", "NO WAY", 1.2, 2.0, 0.05, 1080, "FFFFFF")
        self.assertLess(float(np.abs(grey[..., 0] - grey[..., 2]).max()), 1e-3)   # white takes the colour out


if __name__ == "__main__":
    unittest.main()
