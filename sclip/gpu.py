"""GPU drawing for the export (FilmCraft's GPU export rendering: the CPU compositor is the reference, the GPU path
repeats it and is tested against it - tests/test_gpu_parity.py).

The heavy per-frame picture work of render.py - cutting the panels out of the source frame and sizing them
(OpenCV's area / linear / Lanczos-4 resampling, resize and warpAffine), the facecam's unsharp mask, the build-up
blur, colour tints and the film-grain / dust screen blends - runs here on the graphics card with PyTorch (CUDA).
Every operation uses OpenCV's own weights (the same Lanczos coefficients, area cells, 1/32-pixel warp positions,
Gaussian kernels, reflect-101 / replicate borders) and rounds to 8 bits where OpenCV does, so a frame differs from
the CPU render by a few levels at most and ~0.02 on average (OpenCV works in fixed point, the GPU in float).
Captions, motion text and the ending stay on the CPU, so the editor's previews keep matching.

Pictures are float32 tensors (3, H, W) on the GPU holding 0-255 values; upload() / download() convert uint8 HxWx3.
Resampling one axis = one matrix multiply with OpenCV's weights (a GPU does that far faster than 8 gathers)."""
import math
import threading
from functools import lru_cache

import numpy as np

_torch = None
_lock = threading.Lock()
_state = {"ok": None, "why": ""}
WARP_STEPS = 32   # OpenCV quantises warpAffine source positions to 1/32 pixel (INTER_TAB_SIZE)


def torch():
    global _torch
    if _torch is None:
        import torch as t
        _torch = t
    return _torch


def available():
    """True when a CUDA graphics card is usable (checked once; PyTorch takes ~10-20 s to load the first time)."""
    with _lock:
        if _state["ok"] is None:
            try:
                t = torch()
                if not t.cuda.is_available():
                    raise RuntimeError("no CUDA graphics card")
                # the card does the maths: PyTorch's own CPU thread pool would only spin and take cores from
                # ffmpeg and the caption drawing
                t.set_num_threads(1)
                (t.zeros(1, device="cuda") + 1).item()
                t.backends.cuda.matmul.allow_tf32 = False   # full float32 maths: TF32 would cost ~3 levels
                _state["ok"] = True
            except Exception as ex:   # no torch, no CUDA, driver trouble: the CPU draws everything
                _state.update(ok=False, why=str(ex)[:200])
        return _state["ok"]


def why_not():
    return _state["why"]


# ---------------------------------------------------------------- transfer
_pins = threading.local()


def _pinned(shape):
    """A page-locked buffer per thread and shape: copies to and from the card go several times faster."""
    bufs = getattr(_pins, "bufs", None)
    if bufs is None:
        bufs = _pins.bufs = {}
    b = bufs.get(shape)
    if b is None:
        b = bufs[shape] = torch().empty(shape, dtype=torch().uint8, pin_memory=True)
    return b


def upload(img):
    """uint8 HxWx3 (or HxW grey) numpy -> float32 (C, H, W) on the GPU."""
    buf = _pinned(tuple(img.shape))
    buf.numpy()[...] = img
    a = buf.to("cuda")   # synchronous: the buffer is reused for the next picture
    a = a[None] if a.ndim == 2 else a.permute(2, 0, 1)
    return a.float()


def download(x):
    """float (C, H, W) on the GPU with values already rounded to 0-255 -> uint8 HxWx3 numpy."""
    t = torch()
    g = x.clamp(0, 255).to(t.uint8).permute(1, 2, 0).contiguous()
    buf = _pinned(tuple(g.shape))
    buf.copy_(g)
    return buf.numpy().copy()


def _u8(x):
    """Round to 8 bits like OpenCV's saturate_cast<uchar> (round half to even, clamp)."""
    return x.round_().clamp_(0, 255)


# ---------------------------------------------------------------- resampling weights (OpenCV's, cached)
_S45 = 0.70710678118654752440084436210485
_CS = np.array([(1, 0), (-_S45, -_S45), (0, 1), (_S45, -_S45), (-1, 0), (_S45, _S45), (0, -1), (-_S45, _S45)])


def _lanczos4(f):
    """OpenCV's interpolateLanczos4 for fractional offsets f (array in [0, 1)): weights (N, 8) of source pixels
    sx-3 .. sx+4, in float32 like OpenCV."""
    f = np.asarray(f, np.float64)
    y0 = -(f + 3) * math.pi * 0.25
    s0, c0 = np.sin(y0)[:, None], np.cos(y0)[:, None]
    y = -(f[:, None] + 3 - np.arange(8)) * math.pi * 0.25
    with np.errstate(divide="ignore", invalid="ignore"):   # f = 0 rows divide by 0: replaced just below
        w = ((_CS[:, 0] * s0 + _CS[:, 1] * c0) / (y * y)).astype(np.float32)
        w = w * (np.float32(1) / w.sum(axis=1, keepdims=True, dtype=np.float32))
    tiny = f < 1.1920929e-07
    w[tiny] = 0
    w[tiny, 3] = 1
    return w.astype(np.float32)


def _kernel_taps(fx, n_src, kind):
    """Taps for source positions fx (array): Lanczos-4 or linear, replicate border."""
    sx = np.floor(fx).astype(np.int64)
    f = fx - sx
    if kind == "lanczos":
        return np.clip(sx[:, None] - 3 + np.arange(8), 0, n_src - 1), _lanczos4(f)
    return np.clip(np.stack([sx, sx + 1], 1), 0, n_src - 1), np.stack([1 - f, f], 1).astype(np.float32)


@lru_cache(maxsize=512)
def _taps_resize(n_src, n_dst, kind):
    """cv2.resize along one axis: kind 'linear' | 'area' | 'lanczos' -> (index (N, T), weight (N, T))."""
    scale = n_src / n_dst
    d = np.arange(n_dst)
    if kind == "area" and scale >= 1:
        if float(scale).is_integer():   # whole-number shrink: the plain mean of each block
            k = int(scale)
            return d[:, None] * k + np.arange(k), np.full((n_dst, k), 1.0 / k, np.float32)
        rows = []
        for dd in range(n_dst):
            f1 = dd * scale
            f2 = f1 + scale
            cell = min(scale, n_src - f1)
            s1, s2 = math.ceil(f1), min(math.floor(f2), n_src - 1)
            s1 = min(s1, s2)
            i, w = [], []
            if s1 - f1 > 1e-3:
                i.append(s1 - 1)
                w.append((s1 - f1) / cell)
            i += list(range(s1, s2))
            w += [1.0 / cell] * (s2 - s1)
            if f2 - s2 > 1e-3:
                i.append(s2)
                w.append(min(f2 - s2, 1.0) / cell)
            rows.append((i, w))
        n = max(len(r[0]) for r in rows)
        idx = np.zeros((n_dst, n), np.int64)
        wt = np.zeros((n_dst, n), np.float32)
        for k, (i, w) in enumerate(rows):
            idx[k, :len(i)], wt[k, :len(w)] = i, w
        return idx, wt
    fx = (d + 0.5) * scale - 0.5
    if kind == "lanczos":
        return _kernel_taps(fx, n_src, "lanczos")
    fx = np.clip(fx, 0, n_src - 1)   # OpenCV's linear resize clamps at the edges (weight 0 beyond)
    return _kernel_taps(fx, n_src, "linear")


def _taps_warp(n_src, n_dst, scale, offset, kind):
    """warpAffine along one axis with a pure scale + shift (source = dst / scale + offset), replicate border,
    positions on OpenCV's 1/32-pixel grid."""
    q = np.round((np.arange(n_dst) / scale + offset) * WARP_STEPS)
    return _kernel_taps(q / WARP_STEPS, n_src, kind)


_mats = {}
_gk = {}


def _matrix(taps, key):
    """The taps as a dense (n_dst, used source span) matrix on the GPU, and where that span starts."""
    hit = _mats.get(key) if key is not None else None
    if hit is not None:
        return hit
    t = torch()
    idx, wt = taps
    lo, hi = int(idx.min()), int(idx.max()) + 1
    m = t.zeros((idx.shape[0], hi - lo), device="cuda")   # built on the card: only the small tap lists travel
    m.scatter_add_(1, t.from_numpy(np.ascontiguousarray(idx - lo)).to("cuda"), t.from_numpy(np.ascontiguousarray(wt)).to("cuda"))
    out = (m, lo, hi)
    if key is not None:
        if len(_mats) > 256:
            _mats.clear()
        _mats[key] = out
    return out


_gathers = {}


def _gather(taps, key):
    hit = _gathers.get(key) if key is not None else None
    if hit is None:
        t = torch()
        idx, wt = taps
        lo = int(idx.min())
        hit = (t.from_numpy(np.ascontiguousarray((idx - lo).T)).to("cuda"), t.from_numpy(np.ascontiguousarray(wt.T)).to("cuda"), lo)
        if key is not None:
            if len(_gathers) > 256:
                _gathers.clear()
            _gathers[key] = hit
    return hit


def _apply(x, axis, taps, key):
    """Resample x (C, H, W) along axis 1 (rows) or 2 (columns), x starting at the taps' first source pixel.
    Few taps (linear, small area cells): a weighted sum of gathered rows. Many (Lanczos): one matrix multiply."""
    if taps[0].shape[1] <= 4:
        idx, wt, _ = _gather(taps, key)
        shape = [1, 1, 1]
        shape[axis] = -1
        out = None
        for k in range(idx.shape[0]):
            part = x.index_select(axis, idx[k]) * wt[k].view(shape)
            out = part if out is None else out.add_(part)
        return out
    m, _, _ = _matrix(taps, key)
    if axis == 1:
        return torch().matmul(m, x)
    return torch().matmul(x, m.T)


def _resample(x, ty, tx, ky, kx):
    """Both axes, after cutting x down to the source pixels the taps use (a zoomed crop uses a third of the frame)."""
    y0, y1 = int(ty[0].min()), int(ty[0].max()) + 1
    x0, x1 = int(tx[0].min()), int(tx[0].max()) + 1
    x = x[:, y0:y1, x0:x1]
    return _u8(_apply(_apply(x, 1, ty, ky), 2, tx, kx))


def resize(x, size, kind):
    """cv2.resize(img, size, interpolation) on (C, H, W): size = (width, height)."""
    _, h, w = x.shape
    W, H = size
    if (W, H) == (w, h):
        return x.clone()
    if kind == "area" and (w / W < 1 or h / H < 1):
        kind = "linear"   # OpenCV's area mode when enlarging is (near) bilinear
    return _resample(x, _taps_resize(h, H, kind), _taps_resize(w, W, kind), ("r", h, H, kind), ("r", w, W, kind))


def warp(x, sx, tx, sy, ty, size, kind):
    """cv2.warpAffine(img, [[sx, 0, tx], [0, sy, ty]], size, interpolation, BORDER_REPLICATE)."""
    _, h, w = x.shape
    W, H = size
    oy, ox = float(-ty / sy), float(-tx / sx)
    return _resample(x, _taps_warp(h, H, float(sy), oy, kind), _taps_warp(w, W, float(sx), ox, kind),
                     ("w", h, H, float(sy), oy, kind), ("w", w, W, float(sx), ox, kind))


@lru_cache(maxsize=64)
def _gauss(sigma):
    import cv2
    k = int(round(sigma * 3 * 2 + 1)) | 1   # OpenCV's kernel size for 8-bit pictures
    return cv2.getGaussianKernel(k, sigma, cv2.CV_32F).ravel().astype(np.float32)


def gaussian(x, sigma):
    """cv2.GaussianBlur(img, (0, 0), sigma) on an 8-bit picture: separable, reflect-101 border."""
    t = torch()
    F = t.nn.functional
    kern = _gauss(float(sigma))
    kt = _gk.get(float(sigma))
    if kt is None:
        kt = _gk[float(sigma)] = t.from_numpy(kern).to("cuda")
    r = len(kern) // 2
    c, h, w = x.shape
    y = F.pad(x[None], (r, r, r, r), mode="replicate" if (r >= h or r >= w) else "reflect")
    y = F.conv2d(y, kt.view(1, 1, 1, -1).expand(c, 1, 1, -1), groups=c)
    y = F.conv2d(y, kt.view(1, 1, -1, 1).expand(c, 1, -1, 1), groups=c)
    return _u8(y[0])


def add_weighted(a, wa, b, wb):
    return _u8(a * wa + b * wb)


# ---------------------------------------------------------------- the render's operations
def upscale(x, size):
    """regions.upscale: Lanczos + a light unsharp mask when enlarging, area when not."""
    w = x.shape[2]
    k = size[0] / max(1, w)
    if k <= 1.05:
        return resize(x, size, "area")
    up = resize(x, size, "lanczos")
    amt = min(0.9, 0.35 + 0.15 * k)
    return add_weighted(up, 1 + amt, gaussian(up, 1.0 + 0.25 * k), -amt)


def crop(fr, r, size, up=False):
    """render._crop on a GPU frame (C, H, W)."""
    x, y, w, h = r
    if all(float(v).is_integer() for v in r):
        x, y, w, h = int(x), int(y), int(w), int(h)
        part = fr[:, y:y + h, x:x + w]
        if up:
            return upscale(part, size)
        return resize(part, size, "area" if w > size[0] else "linear")
    sx, sy = size[0] / w, size[1] / h
    if sx < 0.9:   # shrinking a lot: pre-shrink so it doesn't shimmer, then place exactly
        k = max(1, int(1 / sx))
        x0, y0 = int(x), int(y)
        part = fr[:, y0:int(y + h) + 2, x0:int(x + w) + 2]
        part = resize(part, (max(2, part.shape[2] // k), max(2, part.shape[1] // k)), "area")
        return warp(part, np.float32(sx * k), np.float32(-(x - x0) / k * sx * k),
                    np.float32(sy * k), np.float32(-(y - y0) / k * sy * k), size, "linear")
    out = warp(fr, np.float32(sx), np.float32(-x * sx), np.float32(sy), np.float32(-y * sy), size,
               "lanczos" if up else "linear")
    if up and sx > 1.05:   # same light sharpening as regions.upscale
        amt = min(0.9, 0.35 + 0.15 * sx)
        out = add_weighted(out, 1 + amt, gaussian(out, 1.0 + 0.25 * sx), -amt)
    return out


def soften(img, blur_k):
    """The build-up blur: shrink, blur, enlarge (render's soften)."""
    if blur_k <= 0:
        return img
    f = max(2, int(4 + 14 * blur_k))
    _, hh, ww = img.shape
    small = resize(img, (max(8, ww // f), max(8, hh // f)), "linear")
    return resize(gaussian(small, 1.2), (ww, hh), "linear")


def tint(canvas, al, bgr):
    """(canvas * (1 - al) + colour * al).astype(uint8) - truncated like numpy's astype."""
    t = torch()
    col = t.tensor([float(np.float32(c)) for c in bgr], device="cuda").view(3, 1, 1)
    a = np.float32(al)
    return (canvas * float(np.float32(1) - a) + col * float(a)).floor_().clamp_(0, 255)


def screen(canvas, layer, amount):
    """overlays.screen: c + round((255 - c) * layer * amount / 255), saturated."""
    if layer is None or amount <= 0.01:
        return canvas
    m = _u8((255 - canvas) * layer * (amount / 255.0))
    return (canvas + m).clamp_(0, 255)
