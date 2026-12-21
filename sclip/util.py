"""Small helpers shared by every step: running commands, logging, time formatting."""
import datetime
import re
import subprocess
import sys
import threading

from . import config

_log_lock = threading.Lock()
_local = threading.local()   # the app binds a job's log function to the thread doing that job


def set_log_hook(fn):
    _local.hook = fn


def get_log_hook():
    return getattr(_local, "hook", None)


def bound(fn):
    """Wrap fn so it logs into the calling thread's job even when run in a worker thread."""
    hook = get_log_hook()
    def wrapper(*a, **k):
        set_log_hook(hook)
        return fn(*a, **k)
    return wrapper


def log(*parts):
    line = " ".join(str(p) for p in parts)
    stamp = datetime.datetime.now().strftime("%H:%M:%S")
    with _log_lock:
        print(f"[{stamp}] {line}", flush=True)
    hook = get_log_hook()
    if hook:
        try:
            hook(line)
        except Exception:
            pass


# ---- "Stop everything": every program the app starts is registered here so one button can end them all
CANCEL = threading.Event()
_procs = set()
_procs_lock = threading.Lock()
LOW = threading.local()   # LOW.job in a thread: helper programs it starts run at below-normal priority (background export)


class Lowered:
    """The priority of one background job (the editor's background export): its threads and the programs it starts
    run low so the editor stays smooth - until boost(), when Save takes the job over and waits for it (CapCut turns
    its silent export into the real export the same way). Threads and programs started after boost() run normally."""

    def __init__(self):
        self.low = True
        self.lock = threading.Lock()
        self.threads, self.procs = set(), []

    def enter(self):
        """Call on each thread doing this job's work."""
        LOW.job = self
        if sys.platform == "darwin":
            with self.lock:
                if self.low:   # this thread to the background (efficiency cores); tick() lifts it after boost()
                    _darwin_bg_thread(True)
            return
        if sys.platform != "win32":
            return
        import ctypes
        with self.lock:
            if not self.low:
                return
            self.threads.add(threading.get_native_id())
            ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(), -2)   # LOWEST

    def started(self, p):
        """A program this job started low: lifted now if the job was boosted meanwhile."""
        with self.lock:
            if self.low:
                self.procs.append(p)
                if sys.platform == "darwin":
                    _darwin_bg_proc(p, True)
                return
        _normal_priority(p)

    def tick(self):
        """Call often on this job's threads: on the Mac a thread can only lift itself, so after boost() each one
        leaves the background here (Windows lifts them all at once in boost)."""
        if not self.low and getattr(LOW, "bg", False):
            _darwin_bg_thread(False)

    def boost(self):
        with self.lock:
            if not self.low:
                return
            self.low = False
            threads, procs = list(self.threads), list(self.procs)
        if sys.platform == "darwin":
            for p in procs:
                _normal_priority(p)
            return
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        k32.OpenThread.restype = wintypes.HANDLE
        k32.OpenThread.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k32.SetThreadPriority.argtypes = (wintypes.HANDLE, ctypes.c_int)
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        for tid in threads:
            h = k32.OpenThread(0x0020, False, tid)   # THREAD_SET_INFORMATION
            if h:
                k32.SetThreadPriority(h, 0)          # NORMAL
                k32.CloseHandle(h)
        for p in procs:
            _normal_priority(p)


def _darwin_bg_thread(on):
    """macOS background state of the CALLING thread (PRIO_DARWIN_THREAD): efficiency cores, lowest priority."""
    import os
    try:
        os.setpriority(3, 0, 0x1000 if on else 0)   # PRIO_DARWIN_THREAD, who 0 = this thread, PRIO_DARWIN_BG
        LOW.bg = on
    except OSError:
        pass


def _darwin_bg_proc(p, on):
    """macOS background state of a program (PRIO_DARWIN_PROCESS); the same user may set and clear it."""
    import os
    if p.poll() is not None:
        return
    try:
        os.setpriority(4, p.pid, 0x1000 if on else 0)
    except OSError:
        pass


def _normal_priority(p):
    if sys.platform == "darwin":
        return _darwin_bg_proc(p, False)
    if sys.platform != "win32" or p.poll() is not None:
        return
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.SetPriorityClass.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    h = k32.OpenProcess(0x0200, False, p.pid)       # PROCESS_SET_INFORMATION
    if h:
        k32.SetPriorityClass(h, 0x20)               # NORMAL_PRIORITY_CLASS
        k32.CloseHandle(h)


class Stopped(RuntimeError):
    pass


def check_stop():
    if CANCEL.is_set():
        raise Stopped("stopped by you")


def popen(cmd, **kw):
    """subprocess.Popen in its own process group (so programs it starts, like yt-dlp's ffmpeg, stop too), registered."""
    check_stop()
    from .plat import popen_group_kw
    group = popen_group_kw()
    job = getattr(LOW, "job", None)
    low = job is not None and job.low
    if low and sys.platform == "win32":
        group = dict(group, creationflags=group.get("creationflags", 0) | 0x00004000)   # BELOW_NORMAL_PRIORITY_CLASS
    p = subprocess.Popen([str(c) for c in cmd], **group, **kw)
    with _procs_lock:
        _procs.add(p)
    if low:
        job.started(p)
    return p


def forget(p):
    with _procs_lock:
        _procs.discard(p)


def stop_all():
    """Kill every running program the app started. Returns how many were stopped."""
    import os
    import signal
    import time
    CANCEL.set()
    with _procs_lock:
        procs = [p for p in _procs if p.poll() is None]
    from .plat import kill_tree
    for p in procs:
        try:
            kill_tree(p)
        except (ProcessLookupError, PermissionError, OSError):
            pass
    time.sleep(1.5)
    for p in procs:
        if p.poll() is None:
            try:
                kill_tree(p, hard=True)
            except (ProcessLookupError, PermissionError, OSError):
                pass
    return len(procs)


def run(cmd, timeout=None, check=True, capture=True, input_text=None, cwd=None):
    """Run a command without a shell. Returns CompletedProcess. Never uses shell=True. Stoppable by stop_all()."""
    pipe = subprocess.PIPE if capture else None
    p = popen(cmd, stdout=pipe, stderr=pipe, stdin=subprocess.PIPE if input_text is not None else None,
              text=True, encoding="utf-8", errors="replace", cwd=cwd)
    try:
        out, err = p.communicate(input_text, timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
        raise RuntimeError(f"{Path_name(cmd[0])} took too long")
    finally:
        forget(p)
    if CANCEL.is_set():
        raise Stopped("stopped by you")
    r = subprocess.CompletedProcess(p.args, p.returncode, out, err)
    if check and r.returncode != 0:
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
        raise RuntimeError(f"{Path_name(cmd[0])} failed: " + " | ".join(tail)[:400])
    return r


def Path_name(p):
    return str(p).rsplit("/", 1)[-1]


def ffprobe_duration(path):
    r = run([config.need("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], check=False)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def has_stream(path, kind):
    sel = {"audio": "a", "video": "v"}[kind]
    r = run([config.need("ffprobe"), "-v", "error", "-select_streams", sel, "-show_entries", "stream=index", "-of", "csv=p=0", path], check=False)
    return bool(r.stdout.strip())


def video_size(path):
    r = run([config.need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
             "-of", "csv=p=0:s=x", path], check=False)
    try:
        w, h = r.stdout.strip().split("x")[:2]
        return int(w), int(h)
    except ValueError:
        return 0, 0


def slug(text, n=40):
    s = re.sub(r"[^a-zA-Z0-9]+", "_", str(text)).strip("_").lower()
    return (s[:n].strip("_")) or "clip"


def hms(sec):
    sec = max(0, int(sec))
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def parse_time(t):
    """'1:02:03' or '62:03' or '3723' -> seconds."""
    t = str(t).strip()
    if not t:
        return 0.0
    parts = [float(p) for p in t.split(":")]
    total = 0.0
    for p in parts:
        total = total * 60 + p
    return total


def py():
    return sys.executable
