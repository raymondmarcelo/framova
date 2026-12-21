import copy
import unittest
from unittest.mock import patch

import numpy as np

from sclip import director, motion, render
from sclip import ending as wholesome


def legacy_plan():
    return {"range": [100, 130], "shots": [
        {"from": 0, "to": 10, "layout": "split", "zoom": 1.3, "focus": [0.2, 0.5]},
        {"from": 10, "to": 20, "layout": "game", "zoom": 1.1, "focus": [0.8, 0.5]},
        {"from": 20, "to": 30, "layout": "cam", "zoom": 1.5}],
        "punches": [{"at": 5, "dur": 0.6, "target": "cam", "amount": 1.2}], "motion": [
            {"type": "text", "at": 102, "dur": 1, "text": "HELLO", "out": "fade"},
            {"type": "sound", "at": 105, "dur": 0.5, "name": "ding"},
            {"type": "zoom", "from": 110, "to": 112, "scale": 1.3},
            {"type": "whip", "at": 126.8, "dur": 0.35},
            {"type": "grade", "from": 127, "to": 130, "look": "memory"},
            {"type": "emoji", "at": 127.2, "dur": 2.8, "emoji": wholesome.HEART, "out": "fade", "pos": [0.5, 0.58]},
            {"type": "particles", "from": 127.2, "to": 130, "kind": "dust", "amount": 0.5},
            {"type": "fade", "from": 129, "to": 130}]}


def clip():
    return {"name": "test", "style": "wholesome", "start": 100, "end": 130, "fps": 60,
            "keywords": ["MY GIRL", "WE GOT A SON"], "hook": "MY GIRL", "plan": legacy_plan(),
            "punchline": {"title": None, "heart": None, "particles": None}}


class WholesomeTests(unittest.TestCase):
    def test_all_shots_become_one_fixed_split_without_focus_or_zoom(self):
        plan = legacy_plan()
        original = copy.deepcopy(plan)
        body = wholesome.body_plan(plan, 100, 130)
        self.assertEqual(body["shots"], [{"from": 0.0, "to": 30, "layout": "split", "zoom": 1.0}])
        self.assertEqual(body["punches"], [])
        self.assertFalse(any(e["type"] in wholesome.CAMERA_EFFECTS for e in body["motion"]))
        self.assertEqual(plan, original)
        self.assertEqual(wholesome.body_plan(body, 100, 130), body)

    def test_fading_heart_without_music_marker_is_removed_from_body(self):
        content, body = wholesome.split_ending(legacy_plan(), 100)
        self.assertEqual(content["heart"]["emoji"], wholesome.HEART)
        self.assertEqual(content["particles"]["kind"], "dust")
        self.assertFalse(any(wholesome.is_heart(e) for e in body))
        self.assertFalse(any(e["type"] in ("grade", "particles", "fade", "whip") for e in body))
        self.assertEqual([e["type"] for e in body], ["text", "sound", "zoom"])

    def test_fading_title_is_recovered_and_saved_null_does_not_erase_it(self):
        short = clip()
        short["plan"]["motion"].append({"type": "text", "at": 127.3, "dur": 2.7, "text": "OUR SON", "out": "fade"})
        result = wholesome.ending_content(short, short["plan"])
        self.assertEqual(result["title"]["text"], "OUR SON")
        self.assertEqual(len([e for e in wholesome.split_ending(short["plan"], 100)[1] if e["type"] == "text"]), 1)

    def test_missing_title_uses_existing_clip_words_and_separate_position(self):
        short = clip()
        result = wholesome.ending_content(short, short["plan"])
        self.assertEqual(result["title"]["text"], "WE GOT A SON")
        self.assertNotEqual(result["title"]["pos"], result["heart"]["pos"])

    def test_explicit_title_disable_is_distinct_from_missing_title(self):
        short = clip()
        short["punchline"]["title_disabled"] = True
        self.assertIsNone(wholesome.ending_content(short, short["plan"])["title"])

    def test_saved_title_and_appearance_win_over_fallback(self):
        short = clip()
        short["punchline"]["title"] = {"text": "LUCIA'S SON", "color": "FF0000", "pos": [0.5, 0.7]}
        result = wholesome.ending_content(short, short["plan"])
        self.assertEqual(result["title"]["text"], "LUCIA'S SON")
        self.assertEqual(result["title"]["color"], "FF0000")
        self.assertEqual(result["title"]["pos"], [0.5, 0.7])

    def test_new_ai_title_is_validated_and_used(self):
        checked = director.check({"style": "wholesome", "ending_title": "OUR SON"}, 30, [], 100)
        self.assertEqual(checked["ending_title"], "OUR SON")
        self.assertEqual(wholesome.ending_content(clip(), checked)["title"]["text"], "OUR SON")
        unsafe = director.check({"ending_title": "https://spam.example"}, 30, [], 100)
        self.assertNotIn("ending_title", unsafe)

    def test_ending_timing_is_independent_of_source_range_and_cuts(self):
        # The builder receives the main duration AFTER cuts, and all its layers begin there.
        for duration in (7, 10, 15):
            short = clip() | {"end": 100 + duration, "cuts": [[101, 102]]}
            with patch.object(render.config, "load_settings", return_value={"music": False}):
                spec = render.punchline_spec(short)
            self.assertAlmostEqual(spec["duration"], 140 / 60)
            hit = duration - 1
            layers, transition = render._wholesome_ending(spec, hit, hit + spec["duration"], 540, 700)
            self.assertEqual(transition[0], hit)
            self.assertTrue(all(e["t0"] >= hit for e in layers))
            self.assertTrue(any(e["type"] == "text" for e in layers))
            self.assertEqual(len([e for e in layers if e["type"] == "emoji" and "ghost_of" not in e]), 1)
            black = np.zeros((700, 540, 3), np.uint8)
            self.assertFalse(motion.overlays(black.copy(), hit - 1/60, layers).any())
            self.assertTrue(motion.overlays(black.copy(), hit + 0.6, layers).any())

    def test_edited_ranges_get_one_complete_split_shot(self):
        for start, end in ((100, 107), (95, 135), (105, 130)):
            shifted = director.shift_plan(legacy_plan(), 100, 130, start, end)
            body = wholesome.body_plan(shifted, start, end)
            self.assertEqual(body["shots"][0]["to"], end - start)
            self.assertFalse(any(wholesome.is_heart(e) for e in body["motion"]))


if __name__ == "__main__":
    unittest.main()
