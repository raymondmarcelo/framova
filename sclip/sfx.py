"""Sound effects - ONLY real files: yours in workspace/sfx/, then the built-in ones in assets/sfx/ (boom.mp3,
typing.mp3, boing.mp3, or any <name>.wav/.mp3).
Nothing is synthesized: an effect without a file is simply not played."""
import subprocess
from pathlib import Path

import numpy as np

from . import config
from .plat import NO_WINDOW

SR = 48000
DIRS = config.asset_dirs("sfx")   # yours (workspace/sfx), then the built-in sounds (assets/sfx, in git)
OWN = DIRS[-1]


def _files(name):
    return [d / f"{name}{ext}" for d in DIRS for ext in (".wav", ".mp3")]


def _read_wav(path):
    raw = subprocess.run(**NO_WINDOW, args=[config.need("ffmpeg"), "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, timeout=60, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def _write_wav(path, st):
    import wave
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(st, -1, 1) * 32767).astype("<i2").tobytes())


_CACHE = {}


def _trim(x, thr_db=-45):
    """Drop silence at the start (downloaded effects often have a second of nothing first)."""
    lvl = np.abs(x).max(1)
    on = np.nonzero(lvl > 10 ** (thr_db / 20))[0]
    return x[max(0, on[0] - int(0.005 * SR)):] if len(on) else x


def get(name):
    """Stereo float32 samples (48 kHz) of an effect: your own file if you added one (workspace/sfx/<name>.wav/.mp3),
    else the built-in one (assets/sfx: boom, typing, boing...), or None."""
    if name in _CACHE:
        return _CACHE[name]
    for p in _files(name):
        if p.exists():
            x = _trim(_read_wav(p))
            x = x / (np.abs(x).max() + 1e-9) * 0.9
            _CACHE[name] = x
            return x
    return None   # no made-up sounds: only real files (workspace/sfx, assets/sfx)


def has(name):
    """Is there a file for this effect (without decoding it)?"""
    return any(p.exists() for p in _files(name))


def write_wav(path, st):
    _write_wav(Path(path), st)
