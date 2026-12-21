"""Hardware encoders shared by rendering and export, checked on this machine."""
from functools import lru_cache

from . import config
from .util import Stopped, run


@lru_cache(maxsize=4)
def _select(ffmpeg, codec):
    software = {"h264": "libx264", "hevc": "libx265"}[codec]
    available = run([ffmpeg, "-hide_banner", "-encoders"]).stdout
    for suffix in ("videotoolbox", "nvenc", "qsv", "amf"):
        name = f"{codec}_{suffix}"
        if name not in available:
            continue
        # Being listed only means FFmpeg was built with support. Test the driver too.
        args = ["-allow_sw", "0"] if suffix == "videotoolbox" else []
        try:
            result = run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.1",
                          "-frames:v", "1", "-pix_fmt", "yuv420p", "-c:v", name, *args,
                          "-f", "null", "-"], timeout=15, check=False)
        except Stopped:
            raise
        except RuntimeError:
            continue
        if result.returncode == 0:
            return name
    return software


def select_encoder(codec="h264"):
    return _select(config.need("ffmpeg"), codec)


def video_args(encoder, fps=30, rate="auto", quality=20, nvenc_preset="p4", software_preset="fast"):
    args = ["-c:v", encoder]
    bitrate = f"{rate}M" if rate != "auto" else None
    if encoder.endswith("_nvenc"):
        args += ["-preset", nvenc_preset, "-rc", "vbr"]
        args += ["-b:v", bitrate] if bitrate else ["-cq", str(quality), "-b:v", "0"]
    elif encoder.endswith("_qsv"):
        args += ["-b:v", bitrate] if bitrate else ["-global_quality", str(quality)]
    elif encoder.endswith("_amf"):
        args += ["-quality", "quality"]
        args += ["-rc", "vbr_peak", "-b:v", bitrate, "-maxrate", bitrate] if bitrate else [
            "-rc", "cqp", "-qp_i", str(quality), "-qp_p", str(quality + 2)]
    elif encoder.endswith("_videotoolbox"):
        args += ["-b:v", bitrate or ("10M" if fps >= 50 else "8M"), "-allow_sw", "0"]
    else:
        args += ["-preset", software_preset]
        args += ["-b:v", bitrate] if bitrate else ["-crf", str(quality)]
    return args
