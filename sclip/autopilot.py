"""'Every day' mode: a macOS launchd job that runs `clipper.py make` at a set time. Only created when you turn it on.
Turning it off removes the job file. The Mac must be on and you logged in at that time."""
import plistlib
import sys
from pathlib import Path

from . import config
from .plat import IS_WIN
from .util import run

LABEL = "com.streamclipper.daily"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


TASK = "StreamClipperDaily"   # Windows: a Task Scheduler task instead of a launchd job


def _win_installed():
    import subprocess
    r = subprocess.run(["schtasks", "/Query", "/TN", TASK], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return r.returncode == 0


def status():
    s = config.load_settings()["autopilot"]
    if IS_WIN:
        return dict(s, installed=_win_installed(), plist=TASK)
    return dict(s, installed=PLIST.exists(), plist=str(PLIST))


def enable(time_str="09:00", count=10):
    hh, mm = [int(x) for x in time_str.split(":")]
    if IS_WIN:
        log = config.LOGS / "autopilot.log"
        cmd = (f'cmd /c cd /d "{config.ROOT}" && "{sys.executable}" clipper.py make --count {int(count)} '
               f'>> "{log}" 2>&1')
        run(["schtasks", "/Create", "/F", "/TN", TASK, "/SC", "DAILY", "/ST", f"{hh:02d}:{mm:02d}", "/TR", cmd], check=False)
        s = config.load_settings()
        s["autopilot"] = {"enabled": True, "time": f"{hh:02d}:{mm:02d}", "count": int(count)}
        config.save_settings(s)
        return status()
    log = config.LOGS / "autopilot.log"
    data = {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(config.ROOT / "clipper.py"), "make", "--count", str(int(count))],
        "WorkingDirectory": str(config.ROOT),
        "StartCalendarInterval": {"Hour": hh, "Minute": mm},
        "StandardOutPath": str(log), "StandardErrorPath": str(log),
        "EnvironmentVariables": {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:" + str(Path.home() / ".local/bin")},
    }
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    if PLIST.exists():
        run(["launchctl", "unload", PLIST], check=False)
    PLIST.write_bytes(plistlib.dumps(data))
    run(["launchctl", "load", "-w", PLIST], check=False)
    s = config.load_settings()
    s["autopilot"] = {"enabled": True, "time": f"{hh:02d}:{mm:02d}", "count": int(count)}
    config.save_settings(s)
    return status()


def disable():
    if IS_WIN:
        run(["schtasks", "/Delete", "/F", "/TN", TASK], check=False)
    elif PLIST.exists():
        run(["launchctl", "unload", "-w", PLIST], check=False)
        PLIST.unlink()
    s = config.load_settings()
    s["autopilot"]["enabled"] = False
    config.save_settings(s)
    return status()
