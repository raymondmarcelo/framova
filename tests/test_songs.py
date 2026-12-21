"""Each style has ONLY its own songs, each drop is the user's own time (assets/music/<song>.json "chorus"), and a clip can pick its song in the
editor (clip field music_track, one of its style's songs)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sclip import music, render, styles

DEAG = ("ATLXS - PASSO BEM SOLTO (EXTREME SLOWED)", "Chess Type Beat - joyful (slowed)", "HWUNGII - VOCE NA MIRA (SUPER SLOWED)")
DROPS = {DEAG[0]: 117.0, DEAG[1]: 87.5, DEAG[2]: 113.0, "Whole som beach": 91.0, "blue (sped up)": 44.4}


class Songs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        for name, drop in DROPS.items():
            (d / f"{name}.mp3").write_bytes(b"")
            (d / f"{name}.json").write_text(json.dumps({"chorus": drop, "chorus_by": "you"}))
        self.dir = d
        self.patch = mock.patch.object(music, "DIRS", [d])
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_each_style_only_its_own(self):
        self.assertEqual(tuple(styles.kit("deagzzz").MUSIC), DEAG)
        self.assertEqual({p.stem for p in styles.music("deagzzz", music.tracks())}, set(DEAG))
        self.assertEqual({p.stem for p in styles.music("wholesome", music.tracks())}, {"Whole som beach", "blue (sped up)"})
        self.assertFalse(set(styles.kit("deagzzz").MUSIC) & set(styles.kit("wholesome").MUSIC))

    def test_your_drop_times(self):
        for name, drop in DROPS.items():
            self.assertEqual(music.find_chorus(self.dir / f"{name}.mp3"), drop)

    def test_a_clip_picks_its_song(self):
        short = {"name": "c", "run": "r", "start": 100.0, "end": 130.0, "style": "deagzzz", "plan": {}, "fps": 30,
                 "music_track": f"{DEAG[1]}.mp3"}
        with mock.patch("sclip.config.load_settings", return_value={"music": True, "music_track": "blue (sped up).mp3"}):
            spec = render.punchline_spec(short)
            self.assertEqual((spec["track"], spec["chorus"]), (f"{DEAG[1]}.mp3", 87.5))
            spec = render.punchline_spec(dict(short, music_track=None))
            self.assertIn(spec["track"][:-4], DEAG)          # Settings' wholesome song isn't one of Deagzzz's
            spec = render.punchline_spec(dict(short, style="wholesome", music_track=f"{DEAG[0]}.mp3"))
            self.assertIn(spec["track"][:-4], ("Whole som beach", "blue (sped up)"))   # never another style's song

    def test_a_typed_drop_for_that_song_only(self):
        short = {"name": "c", "run": "r", "start": 100.0, "end": 130.0, "style": "deagzzz", "plan": {}, "fps": 30,
                 "music_track": f"{DEAG[1]}.mp3", "music_cue": {"track": f"{DEAG[1]}.mp3", "at": 80.0}}
        with mock.patch("sclip.config.load_settings", return_value={"music": True}):
            self.assertEqual(render.punchline_spec(short)["chorus"], 80.0)          # your typed 1:20
            other = dict(short, music_track=f"{DEAG[2]}.mp3")
            self.assertEqual(render.punchline_spec(other)["chorus"], 113.0)        # another song: its own drop
        js = (Path(__file__).resolve().parents[1] / "app" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('setChange("music_cue"', js)
        self.assertIn('"Drop at (in the song)"', js)

    def test_the_drop_keyframe(self):
        self.assertEqual(render.music_drop_at({}, 30.0, 32.33), 30.0)                    # on the ending start
        self.assertEqual(render.music_drop_at({"music_drop": -10.1}, 30.0, 32.33), 19.9)  # dragged earlier
        self.assertEqual(render.music_drop_at({"music_drop": -99}, 30.0, 32.33), 1.0)     # never before 1 s
        self.assertAlmostEqual(render.music_drop_at({"music_drop": 5}, 30.0, 32.33), 31.83)   # never past the end
        js = (Path(__file__).resolve().parents[1] / "app" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('setChange("music_drop", shift)', js)
        self.assertIn("songDrop() - dropAt() + time", js)   # the preview lands the song's drop on the keyframe

    def test_the_editor_offers_the_songs(self):
        js = (Path(__file__).resolve().parents[1] / "app" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('setChange("music_track", v)', js)
        srv = (Path(__file__).resolve().parents[1] / "app" / "server.py").read_text(encoding="utf-8")
        allowed = srv.split("allowed = (", 1)[1].split(")", 1)[0]   # the fields an editor save may change
        for field in ("music_track", "music_drop", "music_cue", "sfx_off"):
            self.assertIn(f'"{field}"', allowed)


class Mix(unittest.TestCase):
    """Deagzzz clips with no song picked take its songs in turn."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for n in ("blue (sped up)", "Whole som beach", "ATLXS - PASSO BEM SOLTO (EXTREME SLOWED)",
                  "Chess Type Beat - joyful (slowed)", "HWUNGII - VOCE NA MIRA (SUPER SLOWED)"):
            (self.tmp / f"{n}.mp3").write_bytes(b"")
        p = mock.patch.object(music, "DIRS", [self.tmp])
        p.start()
        self.addCleanup(p.stop)

    def test_three_clips_get_three_songs_and_keep_them(self):
        got = [music.pick(None, "deagzzz", ("yt_a", f"0{i}_clip")).stem for i in (1, 2, 3)]
        self.assertEqual(len(set(got)), 3)
        self.assertEqual(got[0], music.pick(None, "deagzzz", ("yt_a", "01_clip")).stem)
        self.assertEqual(music.pick("Chess Type Beat - joyful (slowed)", "deagzzz", ("yt_a", "01_clip")).stem,
                         "Chess Type Beat - joyful (slowed)")

    def test_style_order_not_folder_order(self):
        self.assertEqual(music.pick(None, "wholesome").stem, "Whole som beach")
        self.assertFalse(getattr(styles.kit("wholesome"), "MIX_MUSIC", False))


if __name__ == "__main__":
    unittest.main()
