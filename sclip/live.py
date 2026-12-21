"""Live hunt: record a Twitch stream while it is live, read its public chat, and cut a Short when chat explodes.

Chat is read anonymously over Twitch's public IRC (no login). A spike = the last 10 s of chat is 3x faster than
the last 2 minutes' normal pace. Each spike becomes a clip of the 35 s before + 10 s after it, rendered by itself."""
import collections
import datetime
import socket
import subprocess
import threading
import time
from pathlib import Path

from . import config, render
from .plat import NO_WINDOW
from .util import log, run, slug

HUNTS = {}   # handle -> LiveHunt


class LiveHunt:
    def __init__(self, handle, name=None, ratio=3.0, cooldown=90):
        self.handle = handle.lower().lstrip("@")
        self.name = name or handle
        self.ratio, self.cooldown = ratio, cooldown
        self.dir = config.LIVE / f"{datetime.datetime.now():%Y%m%d}_{slug(self.handle)}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.stop_flag = threading.Event()
        self.chat_times = collections.deque()
        self.chat_texts = collections.deque(maxlen=400)
        self.status, self.clips, self.started = "starting", [], time.time()
        self.rec = None
        self.title = ""

    # --- recording: streamlink writes segments of 5 minutes so old ones can be read while new ones grow
    def _record(self):
        sl = config.tool("streamlink")
        if not sl:
            self.status = "streamlink missing"
            return
        idx = 0
        while not self.stop_flag.is_set():
            seg = self.dir / f"seg_{idx:04d}.ts"
            self.rec = subprocess.Popen(**NO_WINDOW, args=[sl, "--twitch-disable-ads", "-O", f"https://www.twitch.tv/{self.handle}", "720p60,720p,best"],
                                        stdout=open(seg, "wb"), stderr=subprocess.DEVNULL)
            t0 = time.time()
            (self.dir / f"seg_{idx:04d}.start").write_text(str(t0))
            while not self.stop_flag.is_set() and self.rec.poll() is None and time.time() - t0 < 300:
                time.sleep(1)
            if self.rec.poll() is None:
                self.rec.terminate()
            if seg.stat().st_size < 50000:
                self.status = "offline - checking again in 60 s"
                seg.unlink(missing_ok=True)
                if self.stop_flag.wait(60):
                    break
                continue
            self.status = "watching"
            idx += 1

    # --- chat: anonymous IRC
    def _chat(self):
        while not self.stop_flag.is_set():
            try:
                s = socket.create_connection(("irc.chat.twitch.tv", 6667), timeout=30)
                s.sendall(f"NICK justinfan{int(time.time()) % 100000}\r\nJOIN #{self.handle}\r\n".encode())
                buf = b""
                while not self.stop_flag.is_set():
                    try:
                        data = s.recv(4096)
                    except socket.timeout:
                        continue
                    if not data:
                        break
                    buf += data
                    while b"\r\n" in buf:
                        line, buf = buf.split(b"\r\n", 1)
                        txt = line.decode("utf-8", "replace")
                        if txt.startswith("PING"):
                            s.sendall(b"PONG :tmi.twitch.tv\r\n")
                        elif "PRIVMSG" in txt:
                            now = time.time()
                            self.chat_times.append(now)
                            self.chat_texts.append((now, txt.split(" :", 1)[-1][:200]))
                s.close()
            except OSError:
                if self.stop_flag.wait(10):
                    break

    def _watch(self):
        last_clip = 0
        while not self.stop_flag.wait(2):
            now = time.time()
            while self.chat_times and now - self.chat_times[0] > 120:
                self.chat_times.popleft()
            recent = sum(1 for t in self.chat_times if now - t <= 10)
            base = max(1.0, (len(self.chat_times) - recent) / 110 * 10)
            if recent >= 12 and recent / base >= self.ratio and now - last_clip > self.cooldown and self.status == "watching":
                last_clip = now
                log(f"live {self.handle}: chat spike {recent} msgs in 10 s ({recent / base:.1f}x) - clipping in 12 s")
                threading.Timer(12, self._cut, args=(now, recent / base)).start()

    def _cut(self, spike_t, ratio):
        try:
            segs = sorted(self.dir.glob("seg_*.ts"))
            starts = [(float(p.with_suffix(".start").read_text()), p) for p in segs if p.with_suffix(".start").exists()]
            a_wall, b_wall = spike_t - 35, spike_t + 10
            parts = [(t0, p) for t0, p in starts if t0 < b_wall and t0 + 310 > a_wall]
            if not parts:
                return
            t_first = parts[0][0]
            lst = self.dir / "concat.txt"
            lst.write_text("".join(f"file '{p.name}'\n" for _, p in parts))
            name = f"spike_{datetime.datetime.now():%H%M%S}"
            clip = self.dir / f"{name}_raw.mp4"
            # stream latency: what we see is ~6 s behind real time; shift so the reaction lands in frame
            ss = max(0.0, a_wall - t_first - 6)
            run([config.need("ffmpeg"), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-ss", f"{ss:.2f}", "-t", "45",
                 "-c", "copy", clip], timeout=300, cwd=str(self.dir))
            self._render(clip, name, ratio)
        except Exception as e:
            log(f"live {self.handle}: clip failed: {str(e)[:200]}")

    def _render(self, clip, name, ratio):
        """Transcribe the 45 s clip, then render it as a normal Short into runs/live_<handle>."""
        from . import pipeline
        src_id = f"live_{self.handle}_{name}"
        folder = config.SRC / src_id
        folder.mkdir(parents=True, exist_ok=True)
        run([config.need("ffmpeg"), "-y", "-v", "error", "-i", clip, "-vn", "-c:a", "aac", folder / "audio.m4a"], timeout=120)
        config.write_json(folder / "meta.json", {"id": src_id, "url": str(clip), "title": self.title or f"{self.name} live",
                                                 "channel": self.name, "platform": "twitch-live", "offset": 0})
        pipeline.transcribe(folder)
        rid = f"live_{datetime.datetime.now():%Y%m%d}_{slug(self.handle)}"
        run_dir = config.RUNS / rid
        run_dir.mkdir(parents=True, exist_ok=True)
        cache = config.WORKSPACE / "cache"
        cache.mkdir(parents=True, exist_ok=True)
        (cache / f"{src_id}_0_45.mp4").write_bytes(clip.read_bytes())
        (cache / f"{src_id}_0_45.json").write_text('{"offset": 0}')
        short = {"source": src_id, "url": str(clip), "start": 0, "end": 45, "peak": 37, "score": min(99, int(40 + ratio * 12)),
                 "channel": self.name, "title": f"{self.name}: chat exploded live", "hook": f"{self.name.upper()} CHAT EXPLODED",
                 "hashtags": "#gta6 #shorts #live", "keywords": [], "tags": [f"CHAT x{ratio:.1f}"], "name": name, "run": rid,
                 "why": f"live chat spike {ratio:.1f}x"}
        r = render.render(short, run_dir, cache)
        lst = config.read_json(run_dir / "shorts.json", []) or []
        lst.append(r)
        config.write_json(run_dir / "shorts.json", lst)
        self.clips.append(r["file"])
        log(f"live {self.handle}: new Short {r['file']} [{r['qc']['level']}]")

    def start(self):
        for fn in (self._record, self._chat, self._watch):
            threading.Thread(target=fn, daemon=True).start()
        return self

    def stop(self):
        self.stop_flag.set()
        if self.rec and self.rec.poll() is None:
            self.rec.terminate()
        self.status = "stopped"


def start(handle, name=None):
    h = handle.lower().lstrip("@")
    if h in HUNTS and HUNTS[h].status != "stopped":
        return HUNTS[h]
    HUNTS[h] = LiveHunt(h, name).start()
    return HUNTS[h]


def stop(handle):
    h = handle.lower().lstrip("@")
    if h in HUNTS:
        HUNTS[h].stop()


def status():
    return [{"handle": h, "name": x.name, "status": x.status, "clips": len(x.clips),
             "minutes": int((time.time() - x.started) / 60)} for h, x in HUNTS.items()]
