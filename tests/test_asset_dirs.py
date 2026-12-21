"""Songs, sound effects and overlays: the built-in ones (assets/<kind>, in git) plus your own (workspace/<kind>).
The Mac app replaces assets/ on every start, so what a computer adds or works out must land in workspace/ there,
and a cached beat must not freeze a built-in song's drop time.

    python -m unittest tests.test_asset_dirs"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sclip import config, music, overlays, sfx, tracks


class AssetDirs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.own = {k: t / "workspace" / k for k in ("music", "sfx", "overlays")}
        self.built = {k: t / "assets" / k for k in ("music", "sfx", "overlays")}
        for d in (*self.own.values(), *self.built.values()):
            d.mkdir(parents=True)
        self.patches = [
            patch.object(music, "DIRS", [self.own["music"], self.built["music"]]),
            patch.object(sfx, "DIRS", [self.own["sfx"], self.built["sfx"]]),
            patch.object(overlays, "DIRS", [self.own["overlays"], self.built["overlays"]]),
            patch.dict(tracks.OWN, {k: self.own[k] for k in self.own}),
            patch.dict(tracks.FOLDERS, {k: self.built[k] for k in self.built}),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_both_folders_yours_win(self):
        (self.built["music"] / "a.mp3").write_bytes(b"built")
        (self.built["music"] / "b.mp3").write_bytes(b"built")
        (self.own["music"] / "b.mp3").write_bytes(b"yours")
        (self.own["music"] / "c.mp3").write_bytes(b"yours")
        self.assertEqual([p.name for p in music.tracks()], ["a.mp3", "b.mp3", "c.mp3"])
        self.assertEqual(music.path("b.mp3").read_bytes(), b"yours")
        self.assertEqual(music.path("a.mp3").parent, self.built["music"])
        self.assertIsNone(music.path("../x.mp3"))
        self.assertIsNone(music.path("none.mp3"))

        (self.built["sfx"] / "boom.mp3").write_bytes(b"")
        (self.own["sfx"] / "ding.wav").write_bytes(b"")
        self.assertTrue(sfx.has("boom") and sfx.has("ding"))
        self.assertFalse(sfx.has("boing"))

        (self.built["overlays"] / "dust.mp4").write_bytes(b"built")
        self.assertEqual(overlays.path("dust").parent, self.built["overlays"])
        (self.own["overlays"] / "dust.mp4").write_bytes(b"yours")
        self.assertEqual(overlays.path("dust").parent, self.own["overlays"])

    def test_tracks_library_and_resolve(self):
        (self.built["sfx"] / "boom.mp3").write_bytes(b"")
        (self.own["sfx"] / "boom.mp3").write_bytes(b"")
        (self.own["sfx"] / "mine.mp3").write_bytes(b"")
        self.assertEqual(tracks.resolve("sfx/boom.mp3").parent, self.own["sfx"])
        self.assertEqual(tracks.resolve("sfx/mine.mp3").parent, self.own["sfx"])
        self.assertIsNone(tracks.resolve("sfx/../boom.mp3"))
        with patch.object(tracks, "info", lambda p, folder: {"src": f"{folder}/{p.name}", "dir": p.parent}):
            sfx_items = [i for i in tracks.library() if i["src"].startswith("sfx/")]
        self.assertEqual([i["src"] for i in sfx_items], ["sfx/boom.mp3", "sfx/mine.mp3"])   # boom once: yours
        self.assertEqual(sfx_items[0]["dir"], self.own["sfx"])

    def test_song_info_installed_app(self):
        """Installed app (no git): a built-in song's cache goes to workspace/music, its drop time stays the built-in one."""
        song = self.built["music"] / "s.mp3"
        song.write_bytes(b"")
        song.with_suffix(".json").write_text(json.dumps({"chorus": 87.5, "chorus_by": "you"}))
        with patch.object(config, "assets_editable", lambda: False), \
                patch.object(music, "_load", side_effect=AssertionError("must not decode: the drop is known")):
            self.assertEqual(music.find_chorus(song), 87.5)
        with patch.object(config, "assets_editable", lambda: False):
            m, save = music._meta(song)
            self.assertEqual(save, self.own["music"] / "s.json")
            music._save(save, beat=0.5, beat_phase=0.1)
        self.assertEqual(json.loads(save.read_text()), {"beat": 0.5, "beat_phase": 0.1})   # no frozen chorus
        self.assertEqual(json.loads(song.with_suffix(".json").read_text())["chorus"], 87.5)  # built-in untouched
        with patch.object(config, "assets_editable", lambda: False):
            self.assertEqual(music.beats(song), (0.5, 0.1))
        # a newer app with a moved drop: the workspace copy doesn't hide it
        song.with_suffix(".json").write_text(json.dumps({"chorus": 90.0, "chorus_by": "you"}))
        with patch.object(config, "assets_editable", lambda: False):
            self.assertEqual(music.find_chorus(song), 90.0)

    def test_song_info_git_checkout(self):
        """Your PC (git checkout): a built-in song's info stays next to it in assets/music, so a push shares it."""
        song = self.built["music"] / "s.mp3"
        song.write_bytes(b"")
        with patch.object(config, "assets_editable", lambda: True):
            _, save = music._meta(song)
        self.assertEqual(save, song.with_suffix(".json"))

    def test_your_own_song_info_next_to_it(self):
        song = self.own["music"] / "mine.mp3"
        song.write_bytes(b"")
        for editable in (True, False):
            with patch.object(config, "assets_editable", lambda: editable):
                _, save = music._meta(song)
            self.assertEqual(save, song.with_suffix(".json"))


if __name__ == "__main__":
    unittest.main()
