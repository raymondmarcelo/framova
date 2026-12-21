"""The GPU drawing (sclip/gpu.py) against the CPU reference (OpenCV, as render.py draws): every operation within a
level or two. FilmCraft keeps its CPU compositor as the oracle and tests the GPU path against it the same way.
Skipped on computers without a CUDA graphics card."""
import unittest

import cv2
import numpy as np

from sclip import gpu, overlays, regions, render

TOL_MAX = 4      # largest difference of any pixel (0-255): the sharpened facecam doubles rounding steps
TOL_MEAN = 0.35  # average difference over the picture


def picture(h, w, seed=0):
    """A stream-like test picture: smooth shapes, hard edges, fine noise."""
    rng = np.random.default_rng(seed)
    base = cv2.resize(rng.integers(0, 255, (max(2, h // 24), max(2, w // 24), 3), np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)
    cv2.rectangle(base, (w // 5, h // 4), (w // 2, h // 2), (250, 20, 40), -1)
    cv2.putText(base, "GTA 6", (w // 3, 2 * h // 3), cv2.FONT_HERSHEY_SIMPLEX, max(1, w // 400), (255, 255, 255), 3)
    noise = rng.integers(-12, 12, (h, w, 3))
    return np.clip(base.astype(np.int16) + noise, 0, 255).astype(np.uint8)


@unittest.skipUnless(gpu.available(), "no CUDA graphics card: " + gpu.why_not())
class GpuParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fr = picture(1080, 1920)
        cls.g = gpu.upload(cls.fr)

    def same(self, cpu, gpu_t, what):
        got = gpu.download(gpu_t) if not isinstance(gpu_t, np.ndarray) else gpu_t
        self.assertEqual(cpu.shape, got.shape, what)
        d = np.abs(cpu.astype(np.int16) - got.astype(np.int16))
        self.assertLessEqual(int(d.max()), TOL_MAX, f"{what}: max diff {d.max()}")
        self.assertLessEqual(float(d.mean()), TOL_MEAN, f"{what}: mean diff {d.mean():.3f}")

    def test_upload_download_roundtrip(self):
        self.assertTrue(np.array_equal(gpu.download(self.g), self.fr))

    def test_crops(self):
        cases = [
            ((0, 0, 640, 360), (1080, 760), True),          # small facecam, enlarged (Lanczos + sharpen)
            ((1300, 40, 520, 300), (1080, 640), True),
            ((300, 0, 1000, 1080), (1080, 1160), False),    # game panel, enlarged (linear)
            ((0, 0, 1920, 1080), (1080, 600), False),       # whole frame, shrunk (area)
            ((100.5, 20.25, 607.5, 1080.0), (1080, 1920), False),   # mid-zoom: fractional rect (warp, linear)
            ((50.3, 10.7, 600.2, 337.6), (1080, 760), True),        # mid-zoom facecam (warp, Lanczos + sharpen)
            ((10.5, 5.5, 1900.0, 1060.0), (608, 1080), False),      # shrinking a lot: pre-shrink then warp
            ((0, 0, 1890, 1063), (1080, 600), False),               # fractional area shrink
        ]
        for r, size, up in cases:
            with self.subTest(rect=r, size=size, up=up):
                self.same(render._crop(self.fr, r, size, up=up), gpu.crop(self.g, r, size, up=up), f"crop {r} -> {size}")

    def test_upscale(self):
        part = self.fr[100:400, 200:700]
        self.same(regions.upscale(part, (1080, 650)), gpu.upscale(gpu.upload(part), (1080, 650)), "upscale")

    def test_soften(self):
        img = picture(1160, 1080, 3)
        for k in (0.1, 0.5, 0.95):
            f = max(2, int(4 + 14 * k))
            hh, ww = img.shape[:2]
            cpu = cv2.resize(cv2.GaussianBlur(cv2.resize(img, (max(8, ww // f), max(8, hh // f))), (0, 0), 1.2), (ww, hh))
            self.same(cpu, gpu.soften(gpu.upload(img), k), f"soften {k}")

    def test_tint_and_screen(self):
        img = picture(1920, 1080, 5)
        grain = cv2.cvtColor(picture(1920, 1080, 7), cv2.COLOR_BGR2GRAY)
        al, col = 0.42 * 0.7, (255, 40, 30)
        cpu = (img.astype(np.float32) * (1 - al) + np.array((col[2], col[1], col[0]), np.float32) * al).astype(np.uint8)
        self.same(cpu, gpu.tint(gpu.upload(img), al, (col[2], col[1], col[0])), "tint")
        self.same(overlays.screen(img, grain, 0.35), gpu.screen(gpu.upload(img), gpu.upload(grain), 0.35), "screen")


if __name__ == "__main__":
    unittest.main()
