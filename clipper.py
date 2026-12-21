#!/usr/bin/env python3
"""Stream Clipper - command line.

  python clipper.py app                         open the review app in your browser
  python clipper.py make [--count 10]           find the newest videos and make Shorts
  python clipper.py make --link URL [--window 1:00:00-2:00:00] [--count 5]
  python clipper.py make --picks-only           stop after picking (to review the list first)
  python clipper.py render RUN_ID               render the picks of a run made with --picks-only
  python clipper.py live HANDLE                 hunt a live Twitch stream for chat spikes (Ctrl+C to stop)
  python clipper.py voice SHORT.mp4 LINE.m4a AT_SECONDS
  python clipper.py check                       check that everything is installed
"""
import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")
os.environ["PYTHONUTF8"] = "1"
if sys.stdout is None or sys.stderr is None:   # started without a console (pythonw / the Windows shortcut): log to a file
    _log = Path(__file__).resolve().parent / "workspace" / "logs" / "app.log"
    _log.parent.mkdir(parents=True, exist_ok=True)
    sys.stdout = sys.stderr = open(_log, "a", encoding="utf-8", buffering=1)   # every helper process reads/writes text as UTF-8 (emoji, names) - Windows defaults differ
if os.name == "nt" and not sys.flags.utf8_mode:   # Windows: run again in UTF-8 mode, same arguments
    import subprocess
    sys.exit(subprocess.call([sys.executable, "-X", "utf8"] + sys.argv))

from sclip import config  # noqa: E402


def cmd_check():
    ok = True
    for t in ("ffmpeg", "ffprobe", "yt-dlp", "streamlink"):
        p = config.tool(t)
        print(f"{'ok ' if p else 'MISSING'} {t:10} {p or ''}")
        ok &= bool(p) or t == "streamlink"
    for mod in ("faster_whisper", "cv2", "numpy", "PIL"):
        try:
            __import__(mod)
            print(f"ok  {mod}")
        except ImportError:
            print(f"MISSING {mod}  (run: .venv/bin/pip install -r requirements.txt)")
            ok = False
    from sclip import ai, captions
    print("AI tools:", ", ".join(f"{v['label']}{'' if v['installed'] else ' (not installed)'}" for v in ai.available().values()))
    print("fonts:", ", ".join(captions.fonts()))
    from sclip import models, render
    for name, ok_ in models.status().items():
        print(f"{'ok ' if ok_ else 'not yet'} model {name}" + ("" if ok_ else "  (downloads on first use, or: python clipper.py models)"))
    try:
        print("video encoder:", render._encoder())
    except SystemExit as e:
        print("video encoder: ", e)
    b = ai.find_bin("claude")
    print(f"{'ok ' if b else 'MISSING'} Claude Code  {b or '(install it from claude.com/claude-code, then sign in)'}")
    print(f"RAM {config.ram_gb():.0f} GB, light mode {'on' if config.light_mode() else 'off'}, free disk {config.disk_free_gb():.0f} GB")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description="Stream Clipper")
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("app")
    a.add_argument("--port", type=int, default=8765)
    a.add_argument("--no-open", action="store_true")
    a.add_argument("--lan", action="store_true", help=argparse.SUPPRESS)   # Windows: Mac access (app/lan.py)
    m = sub.add_parser("make")
    m.add_argument("--count", type=int)
    m.add_argument("--link", action="append")
    m.add_argument("--window")
    m.add_argument("--query")
    m.add_argument("--picks-only", action="store_true")
    r = sub.add_parser("render")
    r.add_argument("run_id")
    l = sub.add_parser("live")
    l.add_argument("handle")
    v = sub.add_parser("voice")
    v.add_argument("clip")
    v.add_argument("line")
    v.add_argument("at", type=float)
    sub.add_parser("check")
    sub.add_parser("models")
    args = ap.parse_args()
    config.ensure_dirs()
    if args.cmd == "app":
        from app import server
        server.serve(args.port, open_browser=not args.no_open, lan=args.lan)
    elif args.cmd == "make":
        from sclip import pipeline
        rid, shorts = pipeline.make(args.count, args.link, args.window, args.query, args.picks_only)
        print(f"\nrun {rid}: {len(shorts)} {'picks' if args.picks_only else 'Shorts'} in {config.RUNS / rid}")
    elif args.cmd == "render":
        from sclip import pipeline
        picks = config.read_json(config.RUNS / args.run_id / "picks.json", [])
        pipeline.render_picks(args.run_id, picks)
    elif args.cmd == "live":
        from sclip import live
        h = live.start(args.handle)
        print(f"hunting {args.handle}... Ctrl+C to stop")
        try:
            while True:
                time.sleep(10)
                print(f"  {h.status}, {len(h.chat_times)} chat msgs in last 2 min, {len(h.clips)} clips")
        except KeyboardInterrupt:
            h.stop()
    elif args.cmd == "voice":
        from sclip import voice
        out = Path(args.clip).with_name(Path(args.clip).stem + "_voice.mp4")
        print(voice.add_voice(args.clip, args.line, args.at, out))
    elif args.cmd == "check":
        sys.exit(cmd_check())
    elif args.cmd == "models":   # download every AI model now (the installer runs this once)
        from sclip import models
        models.download()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
