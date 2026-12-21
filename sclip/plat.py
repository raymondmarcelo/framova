"""Mac / Windows differences in one place: fonts, opening folders, process groups, file locks, tool folders.
Everything else in the app is the same on both."""
import os
import subprocess
import sys
from pathlib import Path

IS_WIN = os.name == "nt"
ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin"            # ffmpeg / ffprobe / yt-dlp the Windows installer puts next to the app
EXE = ".exe" if IS_WIN else ""
WIN_FONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"

# Mac system font file -> the same font's file on Windows (Microsoft ships these with Windows)
_WIN_FONT = {"Impact.ttf": "impact.ttf", "Arial Black.ttf": "ariblk.ttf", "Verdana Bold.ttf": "verdanab.ttf",
             "Arial Bold.ttf": "arialbd.ttf"}


def system_font(mac_path):
    """A system font's path on this computer, or None. Mac paths are translated to the Windows Fonts folder."""
    p = Path(mac_path)
    if p.exists():
        return str(p)
    if IS_WIN and p.name in _WIN_FONT and (WIN_FONTS / _WIN_FONT[p.name]).exists():
        return str(WIN_FONTS / _WIN_FONT[p.name])
    return None


def tool_dirs():
    """Extra places to look for ffmpeg / yt-dlp / claude besides PATH."""
    home = Path.home()
    if IS_WIN:
        appdata = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
        local = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
        return [BIN, Path(sys.executable).parent, home / ".local" / "bin", appdata / "npm",
                local / "Programs" / "claude", local / "AnthropicClaude", local / "Microsoft" / "WinGet" / "Links"]
    return [BIN, Path(sys.executable).parent, home / ".local/bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin"),
            home / ".npm-global/bin"]


def find_in_dirs(name):
    for d in tool_dirs():
        for ext in ((EXE, ".cmd", "") if IS_WIN else ("",)):
            f = d / (name + ext)
            if f.exists():
                return str(f)
    return None


# helper programs (ffmpeg, claude, streamlink) never flash a console window on Windows
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WIN else {}


def popen_group_kw():
    """Start a program in its own process group, so stopping it also stops what it started (yt-dlp's ffmpeg)."""
    if IS_WIN:
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
    return {"start_new_session": True}


def kill_tree(p, hard=False):
    if IS_WIN:   # taskkill /T stops the program and everything it started
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T"] + (["/F"] if hard else []),
                       capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return
    import signal
    os.killpg(p.pid, signal.SIGKILL if hard else signal.SIGTERM)


def lock_file(f):
    """Block until we hold an exclusive lock on the open file f (released when it is closed)."""
    if IS_WIN:
        import msvcrt
        import time
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                return
            except OSError:
                time.sleep(0.2)
    import fcntl
    fcntl.flock(f, fcntl.LOCK_EX)


def open_path(p):
    """Show a folder or file in Finder / Explorer."""
    if IS_WIN:
        os.startfile(str(p))   # noqa: S606 - opens the user's own folder in Explorer
    else:
        subprocess.run(["open", str(p)], check=False)


def permission_path(p):
    """An absolute path as Claude Code's permission rules write it: //Users/x/... on a Mac, //c/Users/x/... on Windows."""
    s = Path(p).as_posix()
    if IS_WIN and len(s) > 1 and s[1] == ":":
        s = "/" + s[0].lower() + s[2:]
    return "/" + s
