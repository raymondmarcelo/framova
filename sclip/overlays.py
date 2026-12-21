"""Video overlays laid over the edit with a screen blend (only their light parts show): an old-film grain/scratch
layer over the whole clip, drifting dust for the ending. The files: yours in workspace/overlays/, then the built-in ones
in assets/overlays/ (film_grain.mp4, dust.mp4 - white on black). Each plays on a loop, cover-cropped to the canvas, one frame per output frame."""
import subprocess

import numpy as np

from . import config
from .util import forget, popen

DIRS = config.asset_dirs("overlays")   # yours (workspace/overlays), then the built-in ones (assets/overlays, in git)
DIR = DIRS[-1]


def path(name):
    for d in DIRS:
        for ext in (".mp4", ".mov", ".webm"):
            p = d / f"{name}{ext}"
            if p.exists():
                return p
    return None


class Loop:
    """Frames of an overlay video, looped, sized to W x H, as float32 0-1 (grey)."""

    def __init__(self, p, W, H, fps):
        self.W, self.H = W, H
        vf = f"fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},format=gray"
        self.proc = popen([config.need("ffmpeg"), "-v", "error", "-stream_loop", "-1", "-i", str(p), "-vf", vf,
                           "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)

    def next(self):
        raw = self.proc.stdout.read(self.W * self.H)
        if len(raw) < self.W * self.H:
            return None
        return np.frombuffer(raw, np.uint8).reshape(self.H, self.W)

    def close(self):
        try:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait(timeout=5)
        except Exception:
            pass
        forget(self.proc)


def screen(canvas, layer, amount):
    """Screen blend a grey layer (uint8) onto the canvas: light specks brighten, black does nothing."""
    if layer is None or amount <= 0.01:
        return canvas
    # same maths as c + (255 - c) * layer/255 * amount, in OpenCV's uint8 routines (~10x faster than float numpy)
    import cv2
    canvas = np.ascontiguousarray(canvas, dtype=np.uint8)
    lay = cv2.cvtColor(np.ascontiguousarray(layer), cv2.COLOR_GRAY2BGR) if canvas.ndim == 3 else layer
    return cv2.add(canvas, cv2.multiply(cv2.bitwise_not(canvas), lay, scale=amount / 255.0))
