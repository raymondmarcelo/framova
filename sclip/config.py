"""Paths and settings. Everything lives in one workspace folder (default: ./workspace)."""
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

from . import styles

ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = Path(os.environ.get("SCLIP_WORKSPACE", ROOT / "workspace")).resolve()
FONTS = ROOT / "assets" / "fonts"


def asset_dirs(kind):
    """Where songs / sound effects / overlays ("music" | "sfx" | "overlays") are found, first match wins: your own
    files in workspace/<kind> (kept on this computer), then the built-in ones in assets/<kind> (in git, shipped with
    the app). The Mac app replaces assets/ with its own copy on every start, so a file added or changed on that
    computer must live in workspace/."""
    return [WORKSPACE / kind, ROOT / "assets" / kind]


def assets_editable():
    """Can changes to the built-in assets be saved in assets/ itself? Only in a git checkout (your PC: they go to
    every computer with a push); an installed app keeps them in workspace/ instead."""
    return (ROOT / ".git").exists()

SRC = WORKSPACE / "sources"      # audio, transcripts, signals per source video
RUNS = WORKSPACE / "runs"        # one folder per "make" run, holding the finished Shorts
LIVE = WORKSPACE / "live"        # live hunt recordings
LOGS = WORKSPACE / "logs"
SETTINGS_FILE = WORKSPACE / "settings.json"
STATE_FILE = WORKSPACE / "state.json"   # review decisions, schedule, versions

DEFAULTS = {
    "setup_done": False,
    "language": "en",
    "query": "GTA 6",                 # what to look for when no link is given
    "title_filter": r"GTA ?(6|VI)",   # regex a video title must match
    "max_source_hours": 4,
    "shorts_per_run": 10,
    "max_per_source": 2,
    "ai": "claude",                   # claude | codex | gemini | ollama | custom | none
    "claude_model": "",               # "" = Claude Code's default | opus | sonnet | haiku | fable | a full model name
    "claude_effort": "",              # "" = default | low | medium | high | xhigh | max
    "claude_edit_model": "sonnet",    # the AI edit of each clip: faster than Opus; "" = same as claude_model
    "ai_custom_cmd": "",              # e.g. "llm -m gpt-4o" (prompt arrives on stdin)
    "ollama_model": "llama3.1",
    "youtube_transcript": True,       # YouTube's own English transcript for the whole video when there is one (fast); else Whisper
    "ai_editor": True,                # Claude watches each chosen clip and plans the edit (sclip/director.py)
    "gpu_render": "off",              # auto | off: draw export frames on a CUDA card (sclip/gpu.py). Off: measured no faster here (captions are the limit)
    "whisper_model": "",              # "" = automatic (base on <12 GB RAM, small otherwise)
    "min_len": 15,
    "max_len": 55,
    "look": {
        "style": styles.DEFAULT,
        "caption_style": "pop",       # pop | karaoke | boxed | bold | neon | outline | clean | minimal
        "caption_override": False,    # True = use caption_style instead of the editing style's captions
        "caption_size": 1.0,
        "words_per_page": 3,          # 1 = one word at a time
        "hook_mode": "always",        # always | intro (first 4 s)
        "caption_color": "FFFFFF",
        "highlight_color": "FFE14D",
        "hook_color": "FFFFFF",
        "hook_bg": "000000",
        "font": "Anton",
        "flip": False,                # True = game on top, cam below
        "layout": "auto",             # auto | stack | full
        "watermark": "",
        "watermark_opacity": 0.6,
    },
    "streamers": [],                  # [{"platform": "twitch", "handle": "xqc", "name": "xQc", "permission": "unknown", "live_hunt": False}]
    "autopilot": {"enabled": False, "time": "09:00", "count": 10},
    "schedule": {"every_minutes": 90, "start": "10:00"},
    "workers": 0,                     # 0 = automatic
}


def ensure_dirs():
    for d in (WORKSPACE, SRC, RUNS, LIVE, LOGS):
        d.mkdir(parents=True, exist_ok=True)


def _merge(base, extra):
    out = dict(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_settings():
    ensure_dirs()
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    settings = _merge(DEFAULTS, data)
    if settings["look"]["style"] not in styles.AVAILABLE:
        settings["look"]["style"] = styles.DEFAULT
    return settings


def save_settings(s):
    ensure_dirs()
    write_json(SETTINGS_FILE, s)


def load_state():
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"shorts": {}}


def save_state(st):
    write_json(STATE_FILE, st)


def write_json(path, data):
    """Write atomically so a crash never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # own temp name per writer: two threads saving the same file must not share one .tmp
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    # Windows refuses the swap (WinError 5/32) while anything has the old file open for a moment: the Home page
    # reading progress, Defender or Search scanning a new run folder. Wait and retry instead of failing the project.
    for i in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if i == 39:
                try:
                    tmp.unlink()
                except OSError:
                    pass
                raise
            time.sleep(0.025 * min(i + 1, 8))


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def ram_gb():
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30
    except (ValueError, OSError, AttributeError):
        return 16.0


def light_mode():
    """Machines under 12 GB RAM render one Short at a time and use a smaller speech model."""
    v = os.environ.get("SCLIP_LIGHT")
    if v in ("0", "1"):
        return v == "1"
    return ram_gb() < 12


def workers():
    w = load_settings().get("workers") or 0
    if w:
        return max(1, int(w))
    return 1 if light_mode() else 2


def tool(name):
    """Find ffmpeg/ffprobe/yt-dlp/streamlink: the venv first, then PATH, then Homebrew."""
    from .plat import BIN, EXE, find_in_dirs
    for d in (BIN, Path(sys.executable).parent):   # the app's own copy first (bin/ on Windows, the venv)
        if (d / (name + EXE)).exists():
            return str(d / (name + EXE))
    return shutil.which(name) or find_in_dirs(name)


def need(name):
    t = tool(name)
    if not t:
        hint = {"ffmpeg": "brew install ffmpeg", "ffprobe": "brew install ffmpeg"}.get(name, f"pip install {name}")
        raise SystemExit(f"{name} is missing. Install it with: {hint}")
    return t


def disk_free_gb(path=WORKSPACE):
    ensure_dirs()
    return shutil.disk_usage(path).free / 2 ** 30
