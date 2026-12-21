"""Export saved pictures without rebuilding their timeline or transcription."""
import json
from fractions import Fraction

from . import config, encoding
from .util import Stopped, log, run


def media_info(movie):
    result = run([config.need("ffprobe"), "-v", "error", "-show_entries",
                  "stream=codec_type,codec_name,width,height,avg_frame_rate", "-of", "json", movie])
    streams = json.loads(result.stdout)["streams"]
    return (next((s for s in streams if s["codec_type"] == "video"), {}),
            next((s for s in streams if s["codec_type"] == "audio"), {}))


def _fps(video):
    try:
        return float(Fraction(video.get("avg_frame_rate", "0")))
    except (ValueError, ZeroDivisionError):
        return 0.0


def export_movie(movie, output, options):
    """Copy compatible streams, otherwise encode once with tested hardware and a CPU fallback.

    Returns the path taken for diagnostics. The caller owns the output's lifetime.
    """
    fmt = options.get("format")
    if fmt not in ("mp4", "mov", "mp3", "gif"):
        raise ValueError("Unsupported export format")
    width, fps = options.get("width", "source"), options.get("fps", "source")
    if width not in ("source", "480", "720", "1080", "2160"):
        raise ValueError("Unsupported width")
    if fps not in ("source", "15", "24", "30", "60"):
        raise ValueError("Unsupported frame rate")
    codec, rate = options.get("codec", "h264"), options.get("rate", "auto")
    if codec not in ("h264", "hevc"):
        raise ValueError("Unsupported codec")
    if rate not in ("auto", "4", "8", "16"):
        raise ValueError("Unsupported bitrate")

    video, audio = media_info(movie)
    base = [config.need("ffmpeg"), "-nostdin", "-y", "-v", "error", "-i", movie]
    if fmt == "mp3":
        if not audio:
            raise ValueError("This clip has no audio to export")
        run(base + ["-map", "0:a:0", "-vn", "-c:a", "libmp3lame", "-b:a", "192k", output])
        return {"mode": "audio", "encoder": "libmp3lame"}
    if not video:
        raise ValueError("This clip has no video to export")

    filters = []
    if width != "source" and int(width) != video.get("width"):
        filters.append(f"scale={width}:-2")
    if fps != "source" and abs(float(fps) - _fps(video)) > 0.001:
        filters.append(f"fps={fps}")
    base += ["-map", "0:v:0"]
    if filters:
        base += ["-vf", ",".join(filters)]
    if fmt == "gif":
        run(base + ["-an", "-loop", "0", output])
        return {"mode": "gif", "encoder": "gif"}

    # A container change or removing audio does not require new video pixels.
    copy_video = not filters and rate == "auto" and video.get("codec_name") == codec
    tail = ["-sn", "-dn"]
    if options.get("audio", True) and audio:
        tail += ["-map", "0:a:0", "-c:a", "copy" if audio.get("codec_name") == "aac" else "aac"]
    else:
        tail += ["-an"]
    if codec == "hevc":
        tail += ["-tag:v", "hvc1"]
    tail += ["-movflags", "+faststart", output]
    if copy_video:
        log("  export: reusing finished video (no video re-encode)")
        run(base + ["-c:v", "copy"] + tail)
        return {"mode": "copy", "encoder": "copy"}

    selected = encoding.select_encoder(codec)
    output_fps = _fps(video) if fps == "source" else float(fps)

    def encode(encoder):
        log(f"  export: encoding with {encoder}")
        run(base + encoding.video_args(encoder, output_fps, rate) + ["-pix_fmt", "yuv420p"] + tail)

    try:
        encode(selected)
    except Stopped:
        raise
    except RuntimeError:
        software = {"h264": "libx264", "hevc": "libx265"}[codec]
        if selected == software:
            raise
        # The test can pass but the real encode can fail (busy GPU, dimensions, driver).
        log("  export: hardware encoding failed; retrying with the CPU")
        selected = software
        encode(selected)
    return {"mode": "encode", "encoder": selected}
