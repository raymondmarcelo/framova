"""The editor draws the pack's text presets live (app.js presetTexts) from server.preset_sheet: the render's own frames
laid on the caption preview's pixel grid. User: "it's not editing the correct thing" - the editor showed plain white
text over the old preset baked into the preview picture."""
import base64
import unittest
from pathlib import Path

import cv2
import numpy as np

from app import server
from sclip import pack

W, H = 1080, 1440


def dec(url):
    return cv2.imdecode(np.frombuffer(base64.b64decode(url.split(",")[1]), np.uint8), cv2.IMREAD_UNCHANGED)


def editor_frame(bg, sh, i, cx, cy):
    """What the browser shows: the cell's corner at the centre pixel + dx/dy, picture x (1 - alpha) + colour."""
    mask, col = dec(sh["mask"]), dec(sh["color"])
    cw, ch = mask.shape[1] // sh["cols"], mask.shape[0] // sh["rows"]
    r, c = divmod(i, sh["cols"])
    a = mask[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw, 3:4].astype(np.float32) / 255
    cc = col[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw].astype(np.float32)
    left, top = (cx / W + sh["dx"]) * 540, (cy / H + sh["dy"]) * 720
    assert abs(left - round(left)) < 1e-6 and abs(top - round(top)) < 1e-6   # on whole preview pixels
    out = np.zeros((720 + 2 * ch, 540 + 2 * cw, 3), np.float32)   # room for a cell past the frame's edges
    out[ch:ch + 720, cw:cw + 540] = cv2.resize(bg, (540, 720), interpolation=cv2.INTER_AREA)
    x, y = round(left) + cw, round(top) + ch
    out[y:y + ch, x:x + cw] = np.clip(out[y:y + ch, x:x + cw] * (1 - a) + cc, 0, 255)
    return out[ch:ch + 720, cw:cw + 540]


class PresetSheet(unittest.TestCase):
    def test_same_pixels_as_the_caption_preview(self):
        rng = np.random.default_rng(1)
        bg = cv2.resize(rng.integers(0, 255, (36, 27, 3), dtype=np.uint8), (W, H), interpolation=cv2.INTER_CUBIC)
        for look, pos, rot in (("red_burn", (0.5, 0.5), 0.0), ("pink_wave", (0.431, 0.377), 12.0)):
            x, y = pos[0] * W, pos[1] * H
            cx, cy = round(x), round(y)
            sh = server.preset_sheet(look, "WAY TOO HIGH BRO", None, 0.12, 2.17, rot, W, H, 30, True, cx % 2, cy % 2)
            full = pack.paste(bg.copy(), pack.text_frame(look, "WAY TOO HIGH BRO", 2.17 * 0.6, 2.17, 0.12, W), x, y, rot)
            want = cv2.resize(full, (540, 720), interpolation=cv2.INTER_AREA).astype(np.float32)
            d = np.abs(editor_frame(bg, sh, 0, cx, cy) - want)
            self.assertLessEqual(float(d.max()), 3, look)   # 8-bit rounding only

    def test_the_render_leaves_them_out_of_the_preview(self):
        src = (Path(__file__).resolve().parents[1] / "sclip" / "render.py").read_text(encoding="utf-8")
        self.assertIn('short["texts_live"] = True', src)
        self.assertIn("finish_frame(clean, t, mode, preview_els)", src)


if __name__ == "__main__":
    unittest.main()
