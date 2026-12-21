"""Each editing style lives in its own folder (sclip/styles/<style>) and only uses what it lists: an effect, sound,
overlay or song of one style never reaches the other - not in Claude's prompt, not in the editor, not in the render."""
import unittest
from unittest import mock

from sclip import director, motion, music, styles, tracks
from sclip.styles import effects


def other_style():
    """A second style beside wholesome (only wholesome can be picked now): zooms + sounds, no overlays, no music,
    no animated-text loops. Patched in with mock.patch.dict(styles.KITS / styles.STYLES)."""
    from types import SimpleNamespace
    look = dict(styles.wholesome.LOOK, label="Other", ending=False, music=False, no_zoom=False, film=0)
    return SimpleNamespace(LOOK=look, EFFECTS=("text", "emoji", "tint", "zoom", "sound"), CLAUDE=("tint", "zoom", "sound"),
                           TEXT={"fonts": ("anton", "bebas"), "in": ("pop", "fade"), "out": ("fade",), "loop": ("none",)},
                           SOUNDS=("boom",), OVERLAYS=(), MUSIC=(), NOTE="", SHEETS=[])


def with_other():
    k = other_style()
    return mock.patch.dict(styles.KITS, {"other": k}), mock.patch.dict(styles.STYLES, {"other": k.LOOK})


class StyleFolders(unittest.TestCase):
    def test_every_style_has_its_own_folder(self):
        for name in styles.AVAILABLE:
            d = styles.folder(name)
            self.assertEqual(d.name, name)
            self.assertTrue((d / "recipe.md").is_file(), name)
            self.assertTrue(styles.ref_files(name), name)
            for p, _ in styles.sheets(name):
                self.assertTrue(p.is_file(), p)

    def test_refs_are_not_shared(self):
        legacy = {p.name for p in styles.ref_files("punch")}
        wholesome = {p.name for p in styles.ref_files("wholesome")}
        self.assertFalse(legacy & wholesome)

    def test_simple_is_gone(self):
        self.assertNotIn("other", styles.AVAILABLE)
        self.assertNotIn("other", styles.STYLES)
        self.assertEqual(styles.DEFAULT, "wholesome")

    def test_lists_name_real_things(self):
        for name in (*styles.AVAILABLE, "punch"):
            k = styles.kit(name)
            self.assertLessEqual(set(k.CLAUDE), set(k.EFFECTS), name)
            self.assertLessEqual(set(k.EFFECTS), set(effects.ALL), name)
            self.assertLessEqual(set(k.TEXT["fonts"]), set(motion.FONTS), name)
            self.assertLessEqual(set(k.TEXT["in"]), set(motion.INS), name)
            self.assertLessEqual(set(k.TEXT["out"]), set(motion.OUTS), name)
            self.assertLessEqual(set(k.TEXT["loop"]), set(motion.LOOPS), name)


class Separation(unittest.TestCase):
    def setUp(self):
        for patch in with_other():
            patch.start()
            self.addCleanup(patch.stop)
        self.other = styles.KITS["other"]

    def test_an_effect_added_to_one_style_stays_there(self):
        with mock.patch.object(self.other, "EFFECTS", self.other.EFFECTS + ("spin_zoom",)):
            self.assertTrue(styles.can("other", "spin_zoom"))
            self.assertFalse(styles.can("wholesome", "spin_zoom"))
            pl = {"edited": True, "motion": [{"type": "spin_zoom", "at": 1.0}]}
            self.assertEqual(len(styles.allowed_plan("other", pl)["motion"]), 1)
            self.assertEqual(styles.allowed_plan("wholesome", pl)["motion"], [])

    def test_wholesome_never_plays_zooms_even_from_the_editor(self):
        pl = {"edited": True, "punches": [{"at": 1, "dur": 0.5, "target": "cam", "amount": 1.2}],
              "motion": [{"type": t, "at": 1.0} for t in ("zoom", "whip", "shake", "glitch", "flash")]}
        out = styles.allowed_plan("wholesome", pl)
        self.assertEqual(out["punches"], [])
        self.assertEqual([e["type"] for e in out["motion"]], ["flash"])

    def test_claude_only_keeps_its_list(self):
        pl = {"tints": [{"at": 1}], "beats": [{"at": 2}], "blur": [{"from": 1, "to": 2}],
              "motion": [{"type": "text", "at": 1, "text": "HI"}, {"type": "flash", "at": 2}, {"type": "zoom", "from": 3}]}
        self.assertEqual([e["type"] for e in styles.allowed_plan("wholesome", pl)["motion"]], ["flash"])
        self.assertEqual(styles.allowed_plan("wholesome", pl)["blur"], [])
        other = styles.allowed_plan("other", pl)
        self.assertEqual([e["type"] for e in other["motion"]], ["zoom"])
        self.assertEqual(other["beats"], [])
        self.assertEqual(len(other["tints"]), 1)

    def test_sounds_follow_the_style(self):
        pl = {"edited": True, "motion": [{"type": "sound", "at": 1, "name": "boom"}, {"type": "sound", "at": 2, "name": "whoosh"}]}
        with mock.patch.object(styles.wholesome, "SOUNDS", ("boom", "whoosh")):
            self.assertEqual(len(styles.allowed_plan("wholesome", pl)["motion"]), 2)
            self.assertEqual([e["name"] for e in styles.allowed_plan("other", pl)["motion"]], ["boom"])

    def test_text_falls_back_to_the_styles_own_font_and_animation(self):
        e = {"type": "text", "at": 1, "text": "HI", "font": "impact", "in": "spin"}
        with mock.patch.dict(self.other.TEXT, {"fonts": ("bebas",), "in": ("pop",)}):
            out = styles.allowed_plan("other", {"edited": True, "motion": [e]})["motion"][0]
        self.assertEqual((out["font"], out["in"]), ("bebas", "pop"))

    def test_claude_is_only_told_about_its_styles_effects(self):
        wholesome, other = director.rules("wholesome"), director.rules("other")
        self.assertNotIn("**zoom**", wholesome)
        self.assertNotIn("**punch**", wholesome)
        self.assertIn("**flash**", wholesome)
        self.assertIn("**zoom**", other)
        self.assertNotIn("**beat**", other)
        self.assertIn("ending_title", wholesome)
        self.assertNotIn("ending_title", other)

    def test_recipe_parts_follow_the_claude_list(self):
        self.assertNotIn("WATKINS BRO", styles.recipe("wholesome"))
        with mock.patch.object(styles.wholesome, "CLAUDE", styles.wholesome.CLAUDE + ("text",)):
            self.assertIn("WATKINS BRO", styles.recipe("wholesome"))

    def test_skill_folder_gets_only_its_style(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            director.write_style(tmp, "wholesome")
            names = {p.name for p in (Path(tmp) / "refs").iterdir()}
            self.assertEqual(names, {p.name for p in styles.ref_files("wholesome")})
            md = (Path(tmp) / "style.md").read_text(encoding="utf-8")
            self.assertIn("WATKINS LEGACY", md)
            self.assertNotIn("Kai Cenat", md)

    def test_overlays_and_music_follow_the_style(self):
        grain = {"id": "v2", "kind": "video", "items": [{"id": "g", "src": "overlays/film_grain.mp4"},
                                                         {"id": "m", "src": "media/clip.mp4"}]}
        self.assertEqual([i["id"] for i in tracks.of({"style": "other", "tracks": [grain]}, {})[0]["items"]], ["m"])
        self.assertEqual(len(tracks.of({"style": "wholesome", "tracks": [grain]}, {})[0]["items"]), 2)
        self.assertEqual(tracks.default_tracks({"style": "other"}, {"film": 0.85}), [])
        self.assertFalse(any(m["folder"] == "overlays" for m in tracks.library("other")))
        self.assertIsNone(music.pick(None, "other"))


if __name__ == "__main__":
    unittest.main()
