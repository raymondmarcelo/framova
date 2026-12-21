"""The AI models the app runs on this computer, downloaded once from their official Hugging Face pages.

  Whisper base.en / small.en  Systran's faster-whisper conversions (speech to text, whole video)
  Whisper large-v3-turbo      the accurate model for each chosen clip
  Demucs htdemucs             "No game music" (only when torch + demucs are installed), safetensors only

Downloads go to the normal Hugging Face cache (~/.cache/huggingface); the hub checks every file's checksum."""
import sys

WHISPER = {"base.en": "Systran/faster-whisper-base.en", "small.en": "Systran/faster-whisper-small.en",
           "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}
DEMUCS = "adefossez/htdemucs"


def _cached(repo, filename):
    try:
        from huggingface_hub import try_to_load_from_cache
        return isinstance(try_to_load_from_cache(repo, filename), str)
    except Exception:
        return False


def music_remover_installed():
    try:
        import demucs  # noqa: F401
        import torch  # noqa: F401
        return True
    except Exception:
        return False


def status():
    out = {f"whisper {k}": _cached(v, "model.bin") for k, v in WHISPER.items()}
    if music_remover_installed():
        out["demucs htdemucs"] = any(_cached(r, "htdemucs.yaml") for r in (DEMUCS, "adefossez/HTDemucs"))
    return out


def download():
    """Fetch every model now (instead of on first use). Safe to run again: finished ones are skipped."""
    from faster_whisper import download_model
    for name in WHISPER:
        print(f"Whisper {name}…", flush=True)
        download_model(name)
    if music_remover_installed():
        print("Demucs (No game music)…", flush=True)
        from demucs.pretrained import get_model
        from .separate import MODEL
        get_model(MODEL)
    print("All models ready.", flush=True)


if __name__ == "__main__":
    download() if sys.argv[1:] == ["download"] else print(status())
