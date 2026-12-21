"""Music for styles that end on a song (wholesome): the song's CHORUS lands on the clip's payoff.

Songs: the built-in ones in assets/music/ (in git) and any you add on a computer in workspace/music/ (yours win on
the same name). The chorus is found once per song and kept in <song>.json (next to the song; for a built-in song in
an installed app, in workspace/music/ - see config.asset_dirs): the song is split into sections by how its sound changes; the chorus is the first section after
the intro where the bass/drums come in loud after a thinner part, and its start is snapped to the exact hit
(often right after a short silence - the "drop")."""
import subprocess
from pathlib import Path

import numpy as np

from . import config
from .plat import NO_WINDOW
from .util import log

DIRS = config.asset_dirs("music")   # yours (workspace/music), then the built-in songs (assets/music, in git)
DIR = DIRS[-1]
EXTS = (".mp3", ".m4a", ".wav", ".aac", ".flac", ".ogg")


def tracks():
    seen = {}
    for d in DIRS:
        for p in (d.glob("*") if d.is_dir() else []):
            if p.suffix.lower() in EXTS and not p.name.startswith("."):
                seen.setdefault(p.name, p)
    return sorted(seen.values())


def path(name):
    """A song file by name (yours first, then the built-in one); None if there is none."""
    for d in DIRS:
        p = d / str(name)
        if p.name == str(name) and p.is_file():
            return p
    return None


def _meta(path):
    """(the song's info merged: built-in <song>.json, then your saved one over it; where to save changes)."""
    path = Path(path)
    own = DIRS[0] / f"{path.stem}.json"
    m = {}
    for f in dict.fromkeys((path.with_suffix(".json"), own)):
        if f.exists():
            m.update(config.read_json(f, {}) or {})
    built_in = path.parent.resolve() != DIRS[0].resolve()
    save = own if built_in and not config.assets_editable() else path.with_suffix(".json")
    return m, save


def _save(meta, **found):
    """Add what was just worked out to <song>.json, keeping what that file already says (and only what was found:
    a copy in workspace/ must not freeze a built-in song's drop time)."""
    meta.parent.mkdir(parents=True, exist_ok=True)
    m = (config.read_json(meta, {}) or {}) if meta.exists() else {}
    m.update(found)
    config.write_json(meta, m)


def pick(name=None, style=None, mix=None):
    """The song to use: the one named (editor / the song a clip was made with / Settings), else - out of the songs
    the clip's style lists (MUSIC in sclip/styles/<style>) - the first one, or with `mix` = (source, clip name) a
    spread one: the clips of a project take the songs in
    turn (by their number), starting at a song chosen by the stream, so projects don't all open on the same song.
    The same clip always gets the same song, so a re-render never swaps it."""
    import re
    import zlib
    from . import styles
    ts = styles.music(style, tracks()) if style else tracks()
    if name:
        for p in ts:
            if p.name == name or p.stem == name:
                return p
    if mix and len(ts) > 1:
        source, clip = (str(x or "") for x in mix)
        n = re.match(r"\d+", clip)
        k = int(n.group()) - 1 if n else zlib.crc32(clip.encode())
        return ts[(zlib.crc32(source.encode()) + k) % len(ts)]
    return ts[0] if ts else None


def _load(path, sr=22050):
    raw = subprocess.run(**NO_WINDOW, args=[config.need("ffmpeg"), "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, timeout=120, check=True).stdout
    return np.frombuffer(raw, np.float32), sr


def _bands(x, sr, hop, n=2048, edges=None):
    win = np.hanning(n)
    idx = range(0, max(1, len(x) - n), hop)
    fr = np.stack([x[i:i + n] * win for i in idx])
    P = np.abs(np.fft.rfft(fr, axis=1)) ** 2
    f = np.fft.rfftfreq(n, 1 / sr)
    return np.stack([P[:, (f >= lo) & (f < hi)].sum(1) for lo, hi in zip(edges[:-1], edges[1:])], 1)


def find_chorus(path):
    """Seconds into the song where the chorus hits."""
    path = Path(path)
    m, meta = _meta(path)
    try:
        return float(m["chorus"])
    except (KeyError, TypeError, ValueError):
        pass
    x, sr = _load(path)
    edges = np.geomspace(40, 10000, 25)
    B = np.log10(_bands(x, sr, sr // 4, edges=edges) + 1e-9)
    F = B[:len(B) // 4 * 4].reshape(-1, 4, 24).mean(1)            # 1 s blocks
    N = len(F)
    Z = (F - F.mean(0)) / (F.std(0) + 1e-9)
    SS = np.corrcoef(Z)
    k = 8
    g = np.outer(np.r_[np.ones(k), -np.ones(k)], np.r_[np.ones(k), -np.ones(k)])
    nov = np.array([(SS[i - k:i + k, i - k:i + k] * g).sum() if k <= i < N - k else 0 for i in range(N)])
    thr = np.percentile(nov, 75)
    bounds = [i for i in range(1, N - 1) if nov[i] > nov[i - 1] and nov[i] >= nov[i + 1] and nov[i] > thr]
    bass = Z[:, :6].mean(1)
    loud = Z.mean(1)
    chorus = None
    for i, b in enumerate(bounds):
        if b < 10 or b > N * 0.7:
            continue
        after = slice(b, bounds[i + 1] if i + 1 < len(bounds) else N)
        before = slice(bounds[i - 1] if i else 0, b)
        if bass[after].mean() > 0.2 and loud[after].mean() > 0.1 and bass[after].mean() - bass[before].mean() > 0.4:
            chorus = float(b)
            break
    if chorus is None:   # no clear section change: the loudest stretch
        sm = np.convolve(loud + bass, np.ones(8) / 8, "same")
        chorus = float(np.argmax(sm[:int(N * 0.7)]))
    # snap to the hit: the biggest jump in bass energy within +-2.5 s
    hop = sr // 20
    lo = max(0.0, chorus - 2.5)
    seg = x[int(lo * sr):int((chorus + 2.5) * sr)]
    if len(seg) > 4096:
        bb = 10 * np.log10(_bands(seg, sr, hop, edges=[30, 150])[:, 0] + 1e-9)
        jump = np.array([bb[j + 2] - bb[max(0, j - 3):j].mean() if j >= 3 else 0 for j in range(len(bb) - 2)])
        if len(jump):
            chorus = lo + (int(np.argmax(jump)) + 2) * hop / sr
    chorus = round(chorus, 2)
    _save(meta, chorus=chorus, sections=bounds)
    log(f"  music: chorus of {path.name} hits at {chorus:.2f} s")
    return chorus


def beats(path):
    """(beat length s, time of the first beat s) of a song, from how its sound hits (spectral flux). Cached."""
    path = Path(path)
    m, meta = _meta(path)
    if m.get("beat"):
        return float(m["beat"]), float(m.get("beat_phase", 0.0))
    x, sr = _load(path)
    hop = 512
    seg = x[:sr * 90]
    fr = np.lib.stride_tricks.sliding_window_view(seg, 2048)[::hop] * np.hanning(2048)
    P = np.log1p(np.abs(np.fft.rfft(fr, axis=1)))
    flux = np.maximum(np.diff(P, axis=0), 0).sum(1)
    flux = flux - flux.mean()
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    lags = np.arange(len(ac)) * hop / sr
    ok = (lags > 0.3) & (lags < 1.0)
    beat = float(lags[ok][np.argmax(ac[ok])])
    # phase: the offset whose beat grid lands on the most hits
    best, phase = -1e18, 0.0
    for ph in np.arange(0, beat, 0.01):
        idx = ((np.arange(ph, len(flux) * hop / sr, beat)) * sr / hop).astype(int)
        idx = idx[idx < len(flux)]
        sc = flux[idx].sum()
        if sc > best:
            best, phase = sc, float(ph)
    _save(meta, beat=round(beat, 4), beat_phase=round(phase, 3))
    return beat, phase
