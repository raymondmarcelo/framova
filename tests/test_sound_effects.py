"""Sound effects: no boom on the drop, and the ones you remove
in the editor (right-click > Remove this sound, clip field sfx_off) stay out of the export."""
import inspect
import unittest
from pathlib import Path

from sclip import ending, render


class NoBoomOnTheDrop(unittest.TestCase):
    def test_the_ending_title_is_not_a_red_hit(self):
        clip = {"name": "c", "run": "r", "start": 100.0, "end": 130.0, "style": "deagzzz", "plan": {}}
        spec = ending.ending_content(clip, {"ending_title": "CASUALLY BROKE IT", "ending_mood": "crazy"})
        layers, _ = render._wholesome_ending(spec, 24.0, 26.33, 540, 720)
        self.assertTrue(any(e["type"] == "text" and e.get("ending") for e in layers))
        self.assertEqual(render.red_hits([], layers), [])
        shout = {"type": "text", "t0": 5.0, "color": "FF2A2A", "in": "pop"}
        self.assertEqual(render.red_hits([(9.0, 0.4, (255, 40, 40))], layers + [shout]), [9.0, 5.0])   # mid-clip reds still boom

    def test_no_sound_effect_on_the_drop(self):
        body = inspect.getsource(render._sound_bed)
        self.assertNotIn('events.append((song[2], "impact"', body)


class RemovedSounds(unittest.TestCase):
    def test_kept_by_source_time(self):
        to_out = lambda ts: ts - 100.0 - (2.0 if ts > 110 else 0.0)   # a 2 s cut at 110 s
        in_cut = lambda ts: 110 <= ts < 112
        short = {"sfx_off": [{"src": 105.0, "len": 0.9}, {"src": 115.0, "len": 0.5}, {"src": 111.0}, {"end": 0.1, "len": 1.4}]}
        self.assertEqual(render.sfx_muted(short, to_out, in_cut, 20.0),
                         [(5.0, 5.9), (13.0, 13.5), (20.1, 21.5)])   # the one inside the cut is gone with it

    def test_the_editor_offers_it(self):
        js = (Path(__file__).resolve().parents[1] / "app" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"Remove this sound"', js)
        css = (Path(__file__).resolve().parents[1] / "app" / "static" / "app.css").read_text(encoding="utf-8")
        rule = next(x for x in css.split("}") if x.strip().startswith(".sfx-clip {") and "position: absolute" in x)
        self.assertNotIn("pointer-events: none", rule)   # it was: right-click went straight through the blocks


if __name__ == "__main__":
    unittest.main()
