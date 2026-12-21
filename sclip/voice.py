"""Put your own voice line on a Short: the game audio dips under your voice and comes back after it."""
from pathlib import Path

from . import config
from .util import ffprobe_duration, has_stream, run


def add_voice(clip, line, at, out):
    clip, line, out = Path(clip), Path(line), Path(out)
    dur = ffprobe_duration(clip)
    at = max(0.0, float(at))
    if not has_stream(line, "audio"):
        raise RuntimeError("the recording has no sound")
    if dur and at > dur - 1:
        raise RuntimeError(f"the Short is only {dur:.1f} s long; start the voice earlier")
    ms = int(at * 1000)
    graph = (f"[1:a]loudnorm=I=-15:TP=-1.5,aresample=48000,aformat=channel_layouts=stereo,atrim=end={max(0.5, dur - at):.2f},"
             f"adelay={ms}|{ms},apad,asplit=2[v][key];"
             "[0:a]aresample=48000,aformat=channel_layouts=stereo[game];"
             "[game][key]sidechaincompress=threshold=0.02:ratio=16:attack=20:release=450[ducked];"
             "[ducked][v]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]")
    run([config.need("ffmpeg"), "-y", "-v", "error", "-i", clip, "-i", line, "-filter_complex", graph, "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.3f}", out], timeout=600)
    return out
