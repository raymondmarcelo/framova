"""Step 2: write down every word with its time, on this Mac (faster-whisper). Nothing is uploaded.

Runs as its own process (python -m sclip.transcribe <folder>) so the speech model's memory is freed after.
Writes <folder>/transcript.json: {"language", "segments": [{"start","end","text","words":[{"w","s","e"}]}]}
Times are full-video times (the download window offset is added)."""
import json
import sys
from pathlib import Path

from . import config


def model_name():
    s = config.load_settings()
    if s.get("whisper_model"):
        return s["whisper_model"]
    return "base.en" if config.light_mode() else "small.en"   # English only


def clip_model():
    """Chosen clips are short, so they get a bigger, more accurate English model than the whole-video pass."""
    s = config.load_settings()
    if s.get("whisper_clip_model"):
        return s["whisper_clip_model"]
    from huggingface_hub import try_to_load_from_cache
    turbo = try_to_load_from_cache("mobiuslabsgmbh/faster-whisper-large-v3-turbo", "model.bin")
    return "large-v3-turbo" if isinstance(turbo, str) else "small.en"   # turbo once it's downloaded


def transcribe(folder):
    from faster_whisper import WhisperModel
    folder = Path(folder)
    out = folder / "transcript.json"
    if out.exists():
        return out
    meta = config.read_json(folder / "meta.json", {})
    off = float(meta.get("offset") or 0)
    lang = config.load_settings().get("language") or "en"   # English only (auto-detect guessed Arabic on music)
    name = model_name()
    print(f"loading speech model '{name}' (first time downloads it)", flush=True)
    model = WhisperModel(name, device="cpu", compute_type="int8")
    hint = "GTA 6, Grand Theft Auto, Rockstar, Leonida, Vice City, Lucia, Jason, chat, bro."
    segs, info = model.transcribe(str(folder / "audio.m4a"), language=lang, word_timestamps=True, vad_filter=True,
                                  initial_prompt=hint, beam_size=1)
    result, last = [], 0
    for sg in segs:
        words = [{"w": w.word.strip(), "s": round(w.start + off, 2), "e": round(w.end + off, 2)} for w in (sg.words or []) if w.word.strip()]
        result.append({"start": round(sg.start + off, 2), "end": round(sg.end + off, 2), "text": sg.text.strip(), "words": words})
        if sg.end - last > 300:
            last = sg.end
            print(f"  transcribed {int(sg.end // 60)} min", flush=True)
    config.write_json(out, {"language": info.language, "model": name, "segments": result})
    return out


_MODELS = {}


def _clip_whisper(name):
    """The clip model, loaded once per process (the clip worker keeps it between clips)."""
    if name not in _MODELS:
        from faster_whisper import WhisperModel
        _MODELS.clear()   # a different model (turbo just downloaded): drop the old one's memory first
        _MODELS[name] = WhisperModel(name, device="cpu", compute_type="int8")
    return _MODELS[name]


def transcribe_clip(wav, out, offset, lang=None):
    """Exact word timings for one chosen clip (YouTube's transcript was only used to find it).
    Writes [{"w","s","e"}] with full-video times (offset = the clip's start in the video)."""
    model = _clip_whisper(clip_model())
    segs, _ = model.transcribe(str(wav), language="en", word_timestamps=True, vad_filter=True, beam_size=5, condition_on_previous_text=False,
                               initial_prompt="GTA 6, Grand Theft Auto, Rockstar, chat, bro.")
    words = []
    for sg in segs:
        # made-up words: Whisper "hears" speech in music / game noise with very low confidence - off the captions
        junk = sg.no_speech_prob > 0.6 and sg.avg_logprob < -0.8
        for w in sg.words or []:
            if not w.word.strip():
                continue
            x = {"w": w.word.strip(), "s": round(w.start + offset, 2), "e": round(w.end + offset, 2), "p": round(w.probability, 2)}
            if junk or sg.avg_logprob < -1.2 or w.probability < 0.12:
                x["hide"] = True
            if words and x["w"][0] in "'’" and x["s"] - words[-1]["e"] < 0.15:   # "y" + "'all" -> "y'all"
                words[-1].update(w=words[-1]["w"] + x["w"], e=x["e"])
                continue
            words.append(x)
    config.write_json(Path(out), words)
    return out


REPLY = "@@clip "   # the worker's answers start with this (anything else a library prints is ignored)


def serve():
    """The clip worker: one job per stdin line {"wav","out","offset","lang"}, one REPLY line each. The speech model
    stays loaded between clips (it was loaded again for every clip: a new process each time)."""
    for line in sys.stdin:
        try:
            job = json.loads(line)
            transcribe_clip(job["wav"], job["out"], float(job["offset"]), job.get("lang"))
            ans = {"ok": True}
        except Exception as ex:   # noqa: BLE001 - reported to the app, the worker keeps going
            ans = {"ok": False, "error": f"{type(ex).__name__}: {ex}"[-300:]}
        sys.stdout.write(REPLY + json.dumps(ans) + "\n")
        sys.stdout.flush()


class ClipWorker:
    """The app's side of the clip worker (python -m sclip.transcribe --serve): started on the first clip, reused by
    the next ones, closed after IDLE seconds without work so the model's memory is freed. One clip at a time (two
    Whisper passes at once only fought over the same cores). Stop kills it like any helper; the next clip starts a
    fresh one."""
    IDLE = 300

    def __init__(self):
        import threading
        self.lock, self.p, self.timer = threading.Lock(), None, None

    def _start(self):
        import subprocess
        from .util import LOW, popen
        job = getattr(LOW, "job", None)
        LOW.job = None   # the worker outlives this render: never keep a background export's low priority
        try:
            self.p = popen([sys.executable, "-m", "sclip.transcribe", "--serve"], cwd=str(config.ROOT),
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           text=True, encoding="utf-8", errors="replace", bufsize=1)
        finally:
            LOW.job = job

    def run(self, wav, out, offset, lang=None, timeout=600):
        """Transcribe one clip; raises RuntimeError when it fails."""
        import queue
        import threading
        with self.lock:
            if self.timer is not None:
                self.timer.cancel()
            if self.p is None or self.p.poll() is not None:
                self._start()
            p = self.p
            got = queue.Queue()

            def read():
                try:
                    for line in p.stdout:
                        if line.startswith(REPLY):
                            got.put(json.loads(line[len(REPLY):]))
                            return
                except (OSError, ValueError):
                    pass
                got.put({"ok": False, "error": "the speech worker stopped"})
            try:
                p.stdin.write(json.dumps({"wav": str(wav), "out": str(out), "offset": offset, "lang": lang}) + "\n")
                p.stdin.flush()
            except OSError:
                self.close_now()
                raise RuntimeError("the speech worker stopped")
            threading.Thread(target=read, daemon=True).start()
            try:
                ans = got.get(timeout=timeout)
            except queue.Empty:
                self.close_now()
                raise RuntimeError("speech recognition took too long")
            if not ans.get("ok"):
                if p.poll() is not None:
                    self.close_now()
                raise RuntimeError(ans.get("error") or "speech recognition failed")
            self.timer = threading.Timer(self.IDLE, self._idle)
            self.timer.daemon = True
            self.timer.start()

    def _idle(self):
        if self.lock.acquire(blocking=False):
            try:
                self.close_now()
            finally:
                self.lock.release()

    def close_now(self):
        p, self.p = self.p, None
        if p is None:
            return
        from .util import forget
        try:
            p.stdin.close()
            p.wait(timeout=10)
        except Exception:   # noqa: BLE001
            p.kill()
        forget(p)


if __name__ == "__main__":
    if sys.argv[1] == "--serve":
        serve()
    elif sys.argv[1] == "--clip":   # python -m sclip.transcribe --clip audio.wav out.json offset [lang]
        transcribe_clip(sys.argv[2], sys.argv[3], float(sys.argv[4]), sys.argv[5] if len(sys.argv) > 5 else None)
        print("ok", sys.argv[3])
    else:
        p = transcribe(sys.argv[1])
        print("ok", p)
