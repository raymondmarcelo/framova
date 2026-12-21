"""Waveform pictures for the editor's timeline, drawn the way FilmCraft draws its audio clips
(crates/ui-egui/src/panels/timeline/waveforms.rs): the loudest sample of each pixel column, on a dB scale where
-48 dB is empty and 0 dB is full height ("Dynamic Audio Waveforms"), after normalising the source to full scale by
at most +12 dB (quiet talking stays readable, room tone doesn't look loud). ffmpeg's showwavespic averages the
samples and scales by sqrt, so talking filled ~25 % of the band - a few pixels in the editor.

White on transparent, mirrored around the middle: the editor uses it as a CSS mask and tints it."""
import numpy as np
from PIL import Image

from . import config

RATE = 8000        # samples a second read for the picture (peaks, not sound)
FLOOR_DB = -48.0   # empty
MAX_BOOST_DB = 12.0


def picture(src, out, width=2400, height=64, seek=None, span=None):
    """Write the waveform PNG of `src` (or `span` seconds from `seek`) to `out`."""
    cmd = [config.need("ffmpeg"), "-v", "error"]
    if seek is not None:
        cmd += ["-ss", f"{max(0.0, float(seek)):.3f}"]
    if span is not None:
        cmd += ["-t", f"{float(span):.3f}"]
    cmd += ["-i", str(src), "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    import subprocess
    from .plat import NO_WINDOW
    raw = subprocess.run(cmd, capture_output=True, timeout=120, **NO_WINDOW).stdout
    x = np.abs(np.frombuffer(raw, np.float32))
    img = np.zeros((height, width), np.uint8)
    if x.size:
        edges = np.linspace(0, x.size, width + 1).astype(np.int64)
        edges[1:] = np.maximum(edges[1:], edges[:-1] + 1)          # at least one sample a column
        edges = np.minimum(edges, x.size)
        peaks = np.maximum.reduceat(np.append(x, 0.0), edges[:-1])  # loudest sample of each column
        peaks[edges[:-1] >= x.size] = 0.0
        top = float(peaks.max())
        gain = 10 ** (min(MAX_BOOST_DB, max(0.0, -20 * np.log10(max(top, 1e-9)))) / 20) if top > 0 else 1.0
        db = 20 * np.log10(np.maximum(peaks * gain, 1e-5))
        frac = np.clip((db - FLOOR_DB) / -FLOOR_DB, 0.0, 1.0)
        half = frac * (height / 2)
        rows = np.abs(np.arange(height) + 0.5 - height / 2)[:, None]   # distance from the middle line
        img[rows <= np.maximum(half, 0.5)[None, :]] = 255
        img[:, frac <= 0] = 0
    rgba = np.zeros((height, width, 4), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = img
    Image.fromarray(rgba, "RGBA").save(out)
    return out


def spans(src, floor_db=-60.0, gap=0.3, pad=0.04, min_len=0.05):
    """Where `src` is not silent: (duration, [[start, end], ...] seconds). Pauses shorter than `gap` are joined.
    The sound-effects stem is silence (zeros) between effects, so the editor shows a block only where one plays
    (CapCut / FilmCraft: a clip is as long as its sound, not the whole timeline)."""
    import subprocess
    from .plat import NO_WINDOW
    raw = subprocess.run([config.need("ffmpeg"), "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", str(RATE),
                          "-f", "f32le", "-"], capture_output=True, timeout=120, **NO_WINDOW).stdout
    x = np.abs(np.frombuffer(raw, np.float32))
    dur = x.size / RATE
    win = RATE // 100   # 10 ms
    n = x.size // win
    if not n:
        return dur, []
    loud = x[:n * win].reshape(n, win).max(1) > 10 ** (floor_db / 20)
    out = []
    i = 0
    while i < n:
        if not loud[i]:
            i += 1
            continue
        j = i
        while j < n and loud[j]:
            j += 1
        a, b = i / 100, j / 100
        if out and a - out[-1][1] <= gap:
            out[-1][1] = b
        else:
            out.append([a, b])
        i = j
    return round(dur, 3), [[round(max(0.0, a - pad), 3), round(min(dur, b + pad), 3)] for a, b in out
                           if b - a >= min_len]


if __name__ == "__main__":   # python -m sclip.waveform <audio/video> <out.png>
    import sys
    picture(sys.argv[1], sys.argv[2])
