"""The facecam is remembered per stream, so a clip rendered while Claude can't look (usage limit) still gets the
cam panel instead of gameplay only (a wholesome clip came out without the facecam)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sclip import config, regions

REG = {"cam": [0.0, 0.425, 0.202, 0.651], "game": [0.2, 0.0, 1.0, 1.0], "avoid": [], "people": 1, "notes": ""}


class RegionsMemory(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "sources" / "yt_a").mkdir(parents=True)
        (self.tmp / "runs" / "p1").mkdir(parents=True)
        patch.object(config, "SRC", self.tmp / "sources").start()
        patch.object(config, "RUNS", self.tmp / "runs").start()
        self.addCleanup(patch.stopall)

    def test_remembered_cam_is_recalled_for_the_same_stream(self):
        regions.remember("yt_a", REG)
        self.assertEqual(regions.recall("yt_a")["cam"], REG["cam"])

    def test_found_in_an_older_clip_of_the_stream(self):
        (self.tmp / "runs" / "p1" / "01_clip.json").write_text(json.dumps({"source": "yt_a", "regions": REG}))
        self.assertEqual(regions.recall("yt_a")["cam"], REG["cam"])
        self.assertTrue((self.tmp / "sources" / "yt_a" / "regions.json").is_file())   # kept for next time

    def test_unknown_stream_and_no_cam_give_nothing(self):
        (self.tmp / "runs" / "p1" / "01_clip.json").write_text(json.dumps({"source": "yt_a", "regions": {"cam": None}}))
        self.assertIsNone(regions.recall("yt_a"))
        self.assertIsNone(regions.recall("yt_other"))

    def test_bad_names_are_refused(self):
        for bad in ("..", "../x", "a/b", "", None):
            self.assertIsNone(regions.recall(bad))
            regions.remember(bad, REG)   # no file written anywhere


if __name__ == "__main__":
    unittest.main()


class ReuseInStream(unittest.TestCase):
    """Speed: the other clips of a stream reuse the cam box Claude found, but only a boxed webcam with a face in it."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "sources" / "yt_a").mkdir(parents=True)
        patch.object(config, "SRC", self.tmp / "sources").start()
        patch.object(regions, "screenshots", lambda *a, **k: ([b""], [object()] * 6)).start()
        self.addCleanup(patch.stopall)

    def test_first_clip_asks_then_others_reuse(self):
        with patch.object(regions, "_faces_in", return_value=2), \
             patch.object(regions, "find", return_value=dict(REG, cam_kind="box")) as find:
            a = regions.find_or_reuse("yt_a", "v.mp4", 0, 30, "c1")
            b = regions.find_or_reuse("yt_a", "v.mp4", 0, 30, "c2")
        self.assertEqual(find.call_count, 1)
        self.assertEqual(a["cam"], b["cam"])
        self.assertIn("reused", b["checked"])

    def test_no_face_in_box_asks_claude(self):
        regions.remember("yt_a", dict(REG, cam_kind="box"))
        with patch.object(regions, "_faces_in", return_value=0), \
             patch.object(regions, "find", return_value=dict(REG, cam_kind="box")) as find:
            regions.find_or_reuse("yt_a", "v.mp4", 0, 30, "c2")
        self.assertEqual(find.call_count, 1)

    def test_cutout_and_camera_only_are_never_reused(self):
        for reg in (dict(REG, cam_kind="cutout"), dict(REG, cam_kind="fullscreen", game=None)):
            regions.remember("yt_a", reg)
            with patch.object(regions, "_faces_in", return_value=3):
                self.assertIsNone(regions.reuse("yt_a", "v.mp4", 0, 30))
