"""The "wave" text animation = Premiere Pro's Wave Warp (sine, direction 90; the user's tutorial: Wave Width 1500, Wave
Height 40, Wave Speed 1 on a 1920-wide sequence). It is in the shared engine but on NO style's list until one asks."""
import math
import unittest
from unittest import mock

import numpy as np

from sclip import motion, styles


def bar(w=400, h=60):
    img = np.zeros((h, w, 4), np.uint8)
    img[:, :, :3] = 255
    img[:, :, 3] = 255
    return img


class Wave(unittest.TestCase):
    def test_premiere_numbers(self):
        self.assertAlmostEqual(motion.WAVE["wave_width"][0] * 1920, 1500)
        self.assertAlmostEqual(motion.WAVE["wave_height"][0] * 1920, 40)
        self.assertEqual(motion.WAVE["wave_speed"][0], 1.0)

    def test_columns_follow_the_sine(self):
        W = 1080
        out = motion.wave_warp(bar(), 340, 0.0, W)
        amp, lam = 40 / 1920 * W, 1500 / 1920 * W
        pad = (out.shape[0] - 60) // 2
        for x in (0, 100, 250, 399):
            top = np.argmax(out[:, x, 3] > 127)
            want = pad + amp * math.sin(2 * math.pi * (340 + x) / lam)
            self.assertLess(abs(top - want), 1.0, x)

    def test_it_travels_one_wave_per_second(self):
        a = motion.wave_warp(bar(), 300, 0.0, 1080)
        b = motion.wave_warp(bar(), 300, 1.0, 1080)
        self.assertTrue(np.array_equal(a, b))
        self.assertFalse(np.array_equal(a, motion.wave_warp(bar(), 300, 0.25, 1080)))

    def test_checked_with_own_numbers(self):
        e = motion.check([{"type": "text", "at": 0, "dur": 2, "text": "HI", "loop": "wave", "wave_height": 5,
                           "wave_speed": 2}], 5, 0)[0]
        self.assertEqual((e["loop"], e["wave_height"], e["wave_speed"]), ("wave", 0.1, 2.0))

    def test_off_in_every_style_until_listed(self):
        pl = {"edited": True, "motion": [{"type": "text", "at": 1, "text": "HI", "loop": "wave"}]}
        for name in styles.AVAILABLE:
            self.assertEqual(styles.allowed_plan(name, pl)["motion"][0]["loop"], "none", name)
            self.assertNotIn("loop wave", styles.claude_effects(name))
        from types import SimpleNamespace
        k = SimpleNamespace(LOOK=dict(styles.wholesome.LOOK, ending=False), EFFECTS=("text",), CLAUDE=("text",),
                            TEXT=dict(styles.wholesome.TEXT, loop=("none", "wave")), SOUNDS=(), OVERLAYS=(), MUSIC=(), NOTE="")
        with mock.patch.dict(styles.KITS, {"other": k}), mock.patch.dict(styles.STYLES, {"other": k.LOOK}):
            self.assertEqual(styles.allowed_plan("other", pl)["motion"][0]["loop"], "wave")
            self.assertIn("loop wave", styles.claude_effects("other"))
            self.assertEqual(styles.allowed_plan("wholesome", pl)["motion"][0]["loop"], "none")


if __name__ == "__main__":
    unittest.main()
