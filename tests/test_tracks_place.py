"""Track items you add (CapCut-style): pictures with transparency, picture-in-picture placement, fades, a video's own
sound. Run: .venv/Scripts/python -m unittest tests.test_tracks_place"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from sclip import config, tracks


class TrackPlacement(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.media = self.tmp / "media"
        self.media.mkdir()
        p = patch.dict(tracks.FOLDERS, {"media": self.media})
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_default_item_is_the_old_full_frame_cover(self):
        it = {"src": "overlays/x.mp4", "opacity": 1, "blend": "normal"}
        self.assertTrue(tracks.is_default_place(it))
        w = 1920 * 1920 / 1080
        for got, want in zip(tracks.place(it, 1920, 1080, 1080, 1920), (540 - w / 2, 0, w, 1920)):
            self.assertAlmostEqual(got, want)

    def test_fit_centres_inside_the_frame(self):
        left, top, w, h = tracks.place({"fit": "fit"}, 1920, 1080, 1080, 1920)
        self.assertAlmostEqual(left, 0); self.assertAlmostEqual(w, 1080)
        self.assertAlmostEqual(h, 607.5); self.assertAlmostEqual(top, (1920 - 607.5) / 2)
        left, top, w, h = tracks.place({"fit": "fit", "scale": .5, "x": .25, "y": .1}, 1920, 1080, 1080, 1920)
        self.assertAlmostEqual(left + w / 2, 270); self.assertAlmostEqual(top + h / 2, 192); self.assertAlmostEqual(w, 540)

    def test_check_keeps_only_non_default_fields(self):
        cv2.imwrite(str(self.media / "a.png"), np.zeros((10, 10, 4), np.uint8))
        out = tracks.check([{"kind": "video", "items": [
            {"src": "media/a.png", "start": 1, "dur": 2, "fit": "fit", "x": .5, "y": .3, "scale": 1, "fade_in": .5,
             "fade_out": 0, "sound": True}]}])
        it = out[0]["items"][0]
        self.assertEqual((it["fit"], it["y"], it["fade_in"]), ("fit", .3, .5))
        for k in ("x", "scale", "fade_out", "sound"):   # defaults left out; a picture has no sound
            self.assertNotIn(k, it)

    def test_still_keeps_transparency_and_blends_over(self):
        img = np.zeros((100, 100, 4), np.uint8)
        img[:, :50] = (0, 0, 255, 255)    # left half opaque red
        img[:, 50:] = (0, 255, 0, 0)      # right half see-through
        cv2.imwrite(str(self.media / "logo.png"), img)
        it = {"src": "media/logo.png", "fit": "fit", "scale": .5, "opacity": 1, "blend": "normal"}
        layer = tracks.Still(it, 200, 200).next()
        bgr, alpha, x0, y0 = layer
        self.assertEqual((x0, y0, bgr.shape[:2]), (50, 50, (100, 100)))
        canvas = np.full((200, 200, 3), 40, np.uint8)
        out = tracks.apply(canvas, [(layer, it, 1.0)])
        self.assertEqual(tuple(out[100, 60]), (0, 0, 255))     # the opaque part
        self.assertEqual(tuple(out[100, 140]), (40, 40, 40))   # through the see-through part
        self.assertEqual(tuple(out[10, 10]), (40, 40, 40))     # outside its box
        half = tracks.apply(canvas, [(layer, it, .5)])          # half way through a fade
        self.assertLessEqual(abs(int(half[100, 60, 2]) - (40 + (255 - 40) / 2)), 1)
        self.assertEqual(canvas[100, 60, 2], 40)                # the input frame is never drawn on

    def test_fade_ramps(self):
        it = {"fade_in": 1.0, "fade_out": .5}
        self.assertEqual(tracks.fade(it, 0, 0, 4), 0); self.assertAlmostEqual(tracks.fade(it, .5, 0, 4), .5)
        self.assertEqual(tracks.fade(it, 2, 0, 4), 1); self.assertAlmostEqual(tracks.fade(it, 3.75, 0, 4), .5)

    def test_placed_video_and_its_sound(self):
        clip = self.media / "meme.mp4"
        subprocess.run([config.need("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "color=c=white:s=320x180:r=30:d=1",
                        "-f", "lavfi", "-i", "sine=f=440:d=1", "-shortest", "-pix_fmt", "yuv420p", "-c:v", "libx264",
                        "-c:a", "aac", str(clip)], check=True)
        it = {"id": "m", "src": "media/meme.mp4", "start": 0, "dur": 1, "in": 0, "fit": "fit", "opacity": 1,
              "blend": "normal", "sound": True, "volume_db": 0, "fade_in": .5}
        tr = [{"id": "v2", "kind": "video", "items": [it]}]
        fr = tracks.Frames(tr, 1.0, 180, 320, 30)
        (bgr, alpha, x0, y0), _, k = fr.next(0.6)[0]
        fr.close()
        self.assertEqual((x0, y0, bgr.shape[:2], k), (0, 109, (101, 180), 1))
        self.assertGreater(bgr.mean(), 240)
        wav = tracks.audio_mix(tr, 1.0, self.tmp / "t.wav")
        self.assertTrue(wav and Path(wav).stat().st_size > 48000)        # the clip's own tone is in the mix
        self.assertIsNone(tracks.audio_mix([dict(tr[0], hidden=True)], 1.0, self.tmp / "s.wav"))   # hidden = silent


class CapCutPanel(TrackPlacement):
    """The clip panel's Transform / Blend / Adjustment / Speed, drawn the way the browser's preview draws them."""

    def _pic(self, name, w, h, bgr=(0, 0, 255)):
        img = np.zeros((h, w, 4), np.uint8)
        img[...] = (*bgr, 255)
        cv2.imwrite(str(self.media / name), img)
        return f"media/{name}"

    def test_rotation_turns_about_the_centre(self):
        src = self._pic("bar.png", 100, 20)
        it = {"src": src, "fit": "fit", "scale": .5, "rot": 90, "opacity": 1, "blend": "normal"}
        bgr, alpha, x0, y0 = tracks.Still(it, 200, 200).next()   # 100 x 20 box turned upright: ~20 x 100
        ys, xs = np.nonzero(alpha > .5)
        self.assertLessEqual(abs((xs.max() - xs.min() + 1) - 20), 2)   # fit: 200 x 40, x .5 = 100 x 20
        self.assertLessEqual(abs((ys.max() - ys.min() + 1) - 100), 2)
        self.assertLessEqual(abs(x0 + (xs.min() + xs.max()) / 2 - 100), 1.5)   # still centred
        self.assertLessEqual(abs(y0 + (ys.min() + ys.max()) / 2 - 100), 1.5)

    def test_scale_y_stretches_only_the_height(self):
        left, top, w, h = tracks.place({"fit": "fit", "scale": 1, "scale_y": 2}, 100, 100, 200, 400)
        self.assertEqual((w, h), (200, 400))

    def test_adjust_matches_css_filters(self):
        px = np.array([[[40, 100, 200]]], np.uint8)   # BGR
        out = tracks.adjust(px, {"adj": {"brightness": 50}})
        self.assertEqual(tuple(out[0, 0]), (60, 150, 255))   # x1.5, clamped
        grey = tracks.adjust(px, {"adj": {"saturation": -100}})[0, 0]
        self.assertLessEqual(int(grey.max()) - int(grey.min()), 1)   # saturate(0): grey
        self.assertEqual(tuple(tracks.adjust(px, {"adj": {"brightness": 50}, "adj_off": True})[0, 0]), (40, 100, 200))

    def test_blend_off_draws_plainly(self):
        src = self._pic("w.png", 10, 10, (255, 255, 255))
        it = {"src": src, "fit": "fill", "scale": .5, "opacity": .2, "blend": "multiply", "blend_off": True}
        canvas = np.full((20, 20, 3), 50, np.uint8)
        out = tracks.apply(canvas, [(tracks.Still(it, 20, 20).next(), it, 1.0)])
        self.assertEqual(tuple(out[10, 10]), (255, 255, 255))

    def test_speed_plays_more_of_the_file(self):
        clip = self.media / "tone.wav"
        subprocess.run([config.need("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=4", str(clip)], check=True)
        it = {"id": "a", "src": "media/tone.wav", "start": 0, "dur": 1.5, "in": 0, "volume_db": 0, "speed": 2}
        out = tracks.check([{"kind": "audio", "items": [it]}])[0]["items"][0]
        self.assertEqual(out["speed"], 2)
        wav = tracks.audio_mix([{"kind": "audio", "items": [it]}], 2.0, self.tmp / "sp.wav")
        import wave
        with wave.open(str(wav)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels())[:, 0].astype(np.float32)
        loud = np.nonzero(np.abs(x) > 1000)[0]
        self.assertAlmostEqual(loud[-1] / tracks.SR, 1.5, delta=.05)   # 3 s of the file in 1.5 s
        zc = np.count_nonzero(np.diff((x[:tracks.SR] >= 0).astype(np.int8)) > 0)   # rising crossings: the pitch follows, ~880 Hz
        self.assertAlmostEqual(zc, 880, delta=20)


if __name__ == "__main__":
    unittest.main()
