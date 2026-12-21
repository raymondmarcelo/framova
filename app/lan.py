"""Mac access (Windows only, for the user's own setup): `clipper.py app --lan` lets a browser on ANOTHER device in
the same home network use this app - the Acer renders, the Mac just shows the page.

Safety, all in this one file (delete it + the --lan flag to remove the feature):
- Only with the --lan flag (the "Stream Clipper (Mac access)" shortcut); never on by default, never in the UI.
- Only private home-network addresses (192.168.x.x, 10.x, 172.16-31.x); anything from the internet is refused.
- A device must pair once with the code shown on the Acer's own dashboard; 5 wrong codes = 10 minutes locked out.
- Paired devices get a random sign-in cookie (HttpOnly, SameSite=Strict); only its hash is stored.
- The Host / Origin of every request must be this computer's own address (blocks DNS-rebinding tricks).
- "Sign out all devices" on the Acer makes a new code and forgets every paired device.
Paired devices can use the app's features only - the same locked-down actions as on the Acer itself."""
import hashlib
import html
import ipaddress
import json
import secrets
import socket
import threading
import time
from urllib.parse import urlparse

from sclip import config

COOKIE = "sc_lan"
STATE = config.WORKSPACE / "lan.json"   # code + hashed sign-ins, on this computer only (never zipped)
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"   # no 0/O, 1/I/L mix-ups


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def local_ip():
    """This computer's address on the home network (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class Lan:
    def __init__(self, port):
        self.port = port
        self.lock = threading.Lock()
        self.fails = {}
        st = config.read_json(STATE, {}) or {}
        self.code = st.get("code") or self._new_code()
        self.tokens = set(st.get("tokens") or [])
        self._save()

    @staticmethod
    def _new_code():
        c = "".join(secrets.choice(ALPHABET) for _ in range(8))
        return c[:4] + "-" + c[4:]

    def _save(self):
        config.write_json(STATE, {"code": self.code, "tokens": sorted(self.tokens)})

    def reset(self):
        with self.lock:
            self.code, self.tokens = self._new_code(), set()
            self._save()

    def info(self):
        return {"on": True, "url": f"http://{local_ip()}:{self.port}", "code": self.code, "devices": len(self.tokens)}

    # ---- per request
    @staticmethod
    def remote(h):
        try:
            return not ipaddress.ip_address(h.client_address[0]).is_loopback
        except ValueError:
            return True

    def own_host(self, h):
        return f"{h.connection.getsockname()[0]}:{self.port}"

    def handle(self, h, method):
        """For a request from another device: True = answered here (refused, or the pairing page / pairing);
        False = a paired device - go on normally."""
        if not self.remote(h):
            return False
        ip = ipaddress.ip_address(h.client_address[0])
        if not ip.is_private or ip.is_loopback or ip.is_link_local:
            return self._send(h, 403, {"error": "not allowed"})
        host = self.own_host(h)
        origin = h.headers.get("Origin")
        if h.headers.get("Host") != host or (origin is not None and origin != f"http://{host}"):
            return self._send(h, 403, {"error": "forbidden"})
        path = urlparse(h.path).path
        if path == "/pair" and method == "GET":
            return self._page(h)
        if path == "/api/pair" and method == "POST":
            return self._pair(h, str(ip))
        if self._signed_in(h):
            return False
        if method == "GET" and path in ("/", "/index.html"):
            h.send_response(303)
            h.send_header("Location", "/pair")
            h.end_headers()
            return True
        return self._send(h, 401, {"error": "pair this device first"})

    def _signed_in(self, h):
        for part in (h.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE and v and _hash(v) in self.tokens:
                return True
        return False

    def _pair(self, h, ip):
        now = time.time()
        with self.lock:
            recent = [t for t in self.fails.get(ip, []) if now - t < 600]
            self.fails[ip] = recent
            if len(recent) >= 5:
                return self._send(h, 429, {"error": "Too many wrong codes. Wait 10 minutes."})
        try:
            n = int(h.headers.get("Content-Length") or 0)
            code = str(json.loads(h.rfile.read(min(n, 1000)) or b"{}").get("code", ""))
        except (ValueError, AttributeError):
            code = ""
        typed = code.upper().replace(" ", "").replace("-", "")
        if not secrets.compare_digest(typed, self.code.replace("-", "")):
            with self.lock:
                self.fails.setdefault(ip, []).append(now)
            return self._send(h, 401, {"error": "Wrong code"})
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.tokens.add(_hash(token))
            self._save()
        body = b'{"ok": true}'
        h.send_response(200)
        h.send_header("Content-Type", "application/json")
        h.send_header("Set-Cookie", f"{COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000")
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        h.wfile.write(body)
        return True

    @staticmethod
    def _send(h, code, data):
        body = json.dumps(data).encode()
        h.send_response(code)
        h.send_header("Content-Type", "application/json")
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        h.wfile.write(body)
        return True

    def _page(self, h):
        name = html.escape(socket.gethostname())
        page = f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pair with Framova</title><style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#08090a;color:#f7f8f8;font:15px/1.5 system-ui,sans-serif}}
.c{{width:min(380px,90vw);padding:28px;border-radius:12px;background:#0f1011;box-shadow:0 0 0 1px #23252a inset}}
h1{{font-size:20px;margin:0 0 6px}}p{{color:#8a8f98;margin:0 0 18px}}
input{{box-sizing:border-box;width:100%;padding:12px;font:600 20px ui-monospace,monospace;letter-spacing:.15em;text-align:center;
text-transform:uppercase;background:#08090a;color:#f7f8f8;border:1px solid #23252a;border-radius:8px}}
button{{width:100%;margin-top:12px;padding:12px;border:0;border-radius:8px;background:#e4f222;color:#08090a;font-weight:600;font-size:15px;cursor:pointer}}
#m{{margin-top:12px;min-height:20px;color:#ff8a8a}}</style></head><body><div class="c">
<h1>Pair with {name}</h1><p>Type the code shown on that computer's Framova dashboard.</p>
<input id="c" maxlength="9" placeholder="XXXX-XXXX" autocomplete="off" autofocus><button id="b">Pair this device</button><div id="m"></div></div>
<script>
const go=async()=>{{const r=await fetch('/api/pair',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{code:document.getElementById('c').value}})}});
const d=await r.json().catch(()=>({{}}));if(r.ok)location.href='/';else document.getElementById('m').textContent=d.error||'Could not pair';}};
document.getElementById('b').onclick=go;document.getElementById('c').onkeydown=e=>{{if(e.key==='Enter')go();}};
</script></body></html>"""
        body = page.encode()
        h.send_response(200)
        h.send_header("Content-Type", "text/html; charset=utf-8")
        h.send_header("Content-Length", str(len(body)))
        h.send_header("Cache-Control", "no-store")
        h.end_headers()
        h.wfile.write(body)
        return True
