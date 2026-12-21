"""Remove the game's music from a clip's audio and keep only voices (Demucs, Meta's open-source splitter, on this Mac).

Runs as its own process (python -m sclip.separate in.wav out.wav) so torch's memory is freed after, and never in the
same process as OpenCV / av. The model is always loaded from Meta's official Hugging Face repo as safetensors
(data only, can't run code) - never the legacy pickle files. Used only when the clip's "music_off" switch is on."""
import subprocess
import sys
from pathlib import Path

import numpy as np

from . import config
from .plat import NO_WINDOW

MODEL = "hf://adefossez/htdemucs"   # = huggingface.co/adefossez/HTDemucs, official, safetensors
RATE = 44100


def available():
    try:
        import demucs  # noqa: F401
        import torch  # noqa: F401
        return True
    except Exception:
        return False


def _read(path):
    r = subprocess.run(**NO_WINDOW, args=[config.need("ffmpeg"), "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(RATE),
                        "-f", "f32le", "-"], capture_output=True, check=True, timeout=600)
    return np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).T.copy()


def _write(path, wav):
    data = np.clip(wav.T, -1, 1).astype(np.float32).tobytes()
    subprocess.run(**NO_WINDOW, args=[config.need("ffmpeg"), "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s16le", str(path)], input=data, check=True, timeout=600)


def voices_only(src, out):
    """Write out = src with the music / sound effects taken out (the 'vocals' stem)."""
    import torch
    from demucs.apply import apply_model
    from demucs.pretrained import get_model
    model = get_model(MODEL)
    wav = torch.from_numpy(_read(src))
    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    dev = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    try:
        stems = apply_model(model, ((wav - mean) / std)[None], device=dev, overlap=0.25, progress=False)[0]
    except Exception:   # some ops aren't on Apple's GPU in every torch version
        stems = apply_model(model, ((wav - mean) / std)[None], device="cpu", overlap=0.25, progress=False)[0]
    vocals = stems[model.sources.index("vocals")] * std + mean
    _write(out, vocals.cpu().numpy())
    return out


if __name__ == "__main__":
    voices_only(Path(sys.argv[1]), Path(sys.argv[2]))
    print("ok", sys.argv[2])
