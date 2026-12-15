#!/usr/bin/env python3
"""
arm_bridge.py - the arm's web UI from this PC: a stand-in for the Pico W bridge.

Talks to grblHAL on the SKR Pico over its USB serial port and serves
  - cad/viewer/ (the 3D viewer, which switches to its live mode when it finds this API), and
  - the same small REST API as pico2w-grbl-bridge, so the page runs unchanged on the real bridge later:
      GET  /api/status     machine state as JSON (a superset of the bridge's: adds pins, sg, queue)
      POST /api/gcode      body: G-code / $-commands, one per line; queued, sent with the ok handshake
      POST /api/jog        body: one $J=... line; the jog that is running is cancelled first
      POST /api/jogcancel  cancel the jog that is running (real-time 0x85)
      POST /api/hold       feed hold (!)      POST /api/resume  cycle start (~)
      POST /api/reset      soft reset (Ctrl-X)

    python3 tools/arm_bridge.py [--port /dev/ttyACM1] [--http 8765] [--bind 127.0.0.1]
    python3 tools/arm_bridge.py --sim [--http 8766]      # no board: joints that move in memory only

Then open http://localhost:8765/ . Only one program can hold the serial port: close picocom first.
The page can move the arm, so the server listens on this PC only unless --bind says otherwise.
--sim answers like the board (jogs at their feed rate, $X, $H, limit inputs at the trip points) so the
page can be tried and tested with nothing connected.
"""
import argparse
import collections
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import serial

VIEWER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cad", "viewer")
TYPES = {".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css",
         ".png": "image/png", ".svg": "image/svg+xml", ".json": "application/json"}


class Link(threading.Thread):
    """Owns the serial port: polls '?', sends queued lines one at a time, keeps the last state."""

    def __init__(self, port, poll=0.1):
        super().__init__(daemon=True)
        self.port, self.poll = port, poll
        self.lock = threading.Lock()
        self.queue = collections.deque()          # lines waiting for their turn
        self.rt = collections.deque()             # real-time bytes, sent at once
        self.console = collections.deque(maxlen=200)
        self.state = dict(connected=False, status="", naxes=0, mpos=[], has_wpos=False, wpos=[], feed=0.0,
                          speed=0.0, alarm=None, wcs=None, pins="", sg=None, servo=None, grip=None)
        self.wco = None
        self.pending = None                       # (line, sent at)
        self.jog = None                           # a jog line waiting for the cancel before it to take

    # ---- called from the HTTP threads ----
    def push(self, lines):
        with self.lock:
            self.queue.extend(lines)
        return len(lines)

    def realtime(self, b):
        with self.lock:
            self.rt.append(b)

    def set_jog(self, line):
        with self.lock:
            self.jog = line
            self.rt.append(b"\x85")

    def snapshot(self):
        with self.lock:
            s = dict(self.state)
            s["console"] = list(self.console)[-150:]   # enough for a whole $$
            s["queue"] = len(self.queue) + (1 if self.pending else 0)
        return s

    # ---- the link itself ----
    def parse_status(self, text):
        f = text.strip("<>").split("|")
        st = dict(status=f[0], pins="", sg=None, servo=None)
        for part in f[1:]:
            k, _, v = part.partition(":")
            if k in ("MPos", "WPos"):
                vals = [float(x) for x in v.split(",")]
                st["naxes"] = len(vals)
                st["mpos" if k == "MPos" else "wpos_raw"] = vals
            elif k == "WCO":
                self.wco = [float(x) for x in v.split(",")]
            elif k in ("FS", "F"):
                fs = v.split(",")
                st["feed"] = float(fs[0])
                st["speed"] = float(fs[1]) if len(fs) > 1 else 0.0
            elif k == "Pn":
                st["pins"] = v
            elif k == "SG":
                st["sg"] = [None if x == "-" else int(x) for x in v.split(",")]
            elif k == "ST3215":
                try:
                    st["servo"] = float(v)
                except ValueError:
                    pass
        if "mpos" in st and self.wco:
            st["wpos"] = [round(m - w, 3) for m, w in zip(st["mpos"], self.wco)]
            st["has_wpos"] = True
        elif "wpos_raw" in st:
            st["wpos"] = st.pop("wpos_raw")
            st["has_wpos"] = True
            if self.wco:
                st["mpos"] = [round(p + w, 3) for p, w in zip(st["wpos"], self.wco)]
        st.pop("wpos_raw", None)
        if not st["status"].startswith("Alarm"):
            st["alarm"] = None
        with self.lock:
            self.state.update(st)

    def grip_setting(self, text):
        # $455 / $456: the gripper's open and close angles, for the page's gripper slider
        m = re.match(r"^\$45([56])=(-?[\d.]+)$", text.replace(" ", ""))
        if m:
            with self.lock:
                g = dict(self.state["grip"] or {})
                g["open" if m.group(1) == "5" else "close"] = float(m.group(2))
                self.state["grip"] = g

    def line(self, text):
        if text.startswith("<") and text.endswith(">"):
            self.parse_status(text)
            return
        if text == "ok" or text.startswith("error:"):
            if self.pending:
                if text == "ok":
                    self.grip_setting(self.pending[0])
                with self.lock:
                    self.console.append(f"{self.pending[0]}  ->  {text}")
                self.pending = None
            return
        if text.startswith("ALARM:"):
            with self.lock:
                self.state["alarm"] = text
        if text.startswith("$45"):
            self.grip_setting(text)
        if text:
            with self.lock:
                self.console.append(text)

    def run(self):
        while True:
            try:
                with serial.Serial(self.port, 115200, timeout=0.02) as p:
                    with self.lock:
                        self.state["connected"] = True
                        self.console.append(f"[bridge] {self.port} open")
                        self.queue.extend(x for x in ("$455", "$456") if x not in self.queue)
                    self.pending, buf, last_poll, jog_at = None, b"", 0.0, 0.0
                    while True:
                        now = time.time()
                        with self.lock:
                            rt = list(self.rt)
                            self.rt.clear()
                        for b in rt:
                            p.write(b)
                            if b == b"\x85":
                                jog_at = now + 0.04          # let the cancel take before the next jog goes
                            if b == b"\x18":
                                self.pending = None
                                with self.lock:
                                    self.queue.clear()
                        if self.jog and now >= jog_at and not self.pending:
                            with self.lock:
                                line, self.jog = self.jog, None
                            p.write(line.encode() + b"\n")
                            self.pending = (line, now)
                        if now - last_poll >= self.poll:
                            p.write(b"?")
                            last_poll = now
                        # $H answers when the cycle is over: J1 alone may need a full turn at 10 deg/s
                        if self.pending and now - self.pending[1] > (180 if self.pending[0].upper().startswith("$H") else 15):
                            with self.lock:
                                self.console.append(f"{self.pending[0]}  ->  no answer")
                            self.pending = None
                        if not self.pending and not self.jog:
                            with self.lock:
                                line = self.queue.popleft() if self.queue else None
                            if line:
                                p.write(line.encode() + b"\n")
                                self.pending = (line, now)
                        buf += p.read(1024)
                        while b"\n" in buf:
                            raw, buf = buf.split(b"\n", 1)
                            self.line(raw.decode(errors="replace").strip())
            except (serial.SerialException, OSError) as e:
                with self.lock:
                    if self.state["connected"] or not self.console or "[bridge] no port" not in self.console[-1]:
                        self.console.append(f"[bridge] no port: {e}")
                    self.state.update(connected=False, status="")
                time.sleep(1.0)


class Sim(threading.Thread):
    """A board that is not there: the same calls as Link, joints that move in memory at the jog's feed rate."""
    TRIP = ((-171.65, 171.65), (35.0, 156.1), (-69.5, 40.4))    # cad/endstop_dims.py *_REAL
    PULLOFF = 6.0                                                # ... PULLOFF

    def __init__(self):
        super().__init__(daemon=True)
        self.lock = threading.Lock()
        self.j = [20.0, 78.0, -30.0, 0.0]          # the joints as they really are
        self.mpos = [0.0, 0.0, 0.0, 0.0]           # what the board reports: zero where it was switched on
        self.target, self.feed, self.status, self.alarm = None, 600.0, "Idle", None
        self.home = None
        self.console = collections.deque(["[bridge] simulation: no board"], maxlen=60)

    def push(self, lines):
        for ln in lines:
            self.cmd(ln)
        return len(lines)

    def realtime(self, b):
        with self.lock:
            if b in (b"\x85", b"\x18", b"!"):
                self.target, self.home = None, None
                self.status = "Idle"

    def set_jog(self, line):
        self.realtime(b"\x85")
        self.cmd(line)

    def cmd(self, line):
        up = line.upper().replace(" ", "")
        with self.lock:
            ans = "ok"
            if up == "$X":
                self.alarm = None
            elif up == "$H":
                self.home, self.target, self.status = [(1, 2), (0,)], None, "Home"
            elif up.startswith("$J="):
                if self.alarm:
                    ans = "error:9"
                else:
                    words = dict((k, float(v)) for k, v in re.findall(r"([XYZAF])(-?[0-9.]+)", up[3:]))
                    rel = "G91" in up
                    tgt = list(self.mpos)
                    for i, ax in enumerate("XYZA"):
                        if ax in words:
                            tgt[i] = self.mpos[i] + words[ax] if rel else words[ax]
                    self.target, self.feed, self.status = tgt, words.get("F", self.feed), "Jog"
            self.console.append(f"{line}  ->  {ans}")

    def snapshot(self):
        with self.lock:
            pins = "".join(ax for ax, jv, (lo, hi) in zip("XYZ", self.j, self.TRIP) if jv <= lo or jv >= hi)
            return dict(connected=True, status=self.status, naxes=4, mpos=[round(v, 3) for v in self.mpos], has_wpos=True,
                        wpos=[round(v, 3) for v in self.mpos], feed=self.feed if self.status != "Idle" else 0.0, speed=0.0,
                        alarm=self.alarm, wcs="G54", pins=pins, sg=None, console=list(self.console)[-20:], queue=0, sim=True)

    def run(self):
        dt = 0.02
        while True:
            time.sleep(dt)
            with self.lock:
                if self.home is not None:
                    axes = self.home[0] if self.home else ()
                    left = [i for i in axes if self.j[i] < self.TRIP[i][1]]
                    for i in left:
                        d = min(10.0 * dt, self.TRIP[i][1] - self.j[i])
                        self.j[i] += d
                        self.mpos[i] += d
                    if not left:
                        for i in axes:
                            self.j[i] -= self.PULLOFF             # the pull-off; machine zero is the trip point
                            self.mpos[i] = -self.PULLOFF
                        self.home = self.home[1:] if self.home else None
                        if not self.home:
                            self.home, self.status = None, "Idle"
                elif self.target is not None:
                    d = [t - m for t, m in zip(self.target, self.mpos)]
                    dist = max(1e-9, sum(x * x for x in d) ** 0.5)
                    step = self.feed / 60.0 * dt
                    k = min(1.0, step / dist)
                    for i in range(4):
                        self.mpos[i] += d[i] * k
                        self.j[i] += d[i] * k
                    if k >= 1.0:
                        self.target, self.status = None, "Idle"


def make_handler(link):
    seen = {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def note(self, what):
            # who is talking to the bridge: one entry per browser, for "the page does nothing" questions
            c = seen.setdefault((self.client_address[0], self.headers.get("User-Agent", "?")), dict(polls=0, posts=[]))
            c["last"] = time.time()
            if what is None:
                c["polls"] += 1
            else:
                c["posts"] = (c["posts"] + [what])[-8:]

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/clients":
                now = time.time()
                return self.send(200, json.dumps([dict(ip=k[0], agent=k[1], idle=round(now - v["last"], 1), polls=v["polls"],
                                                       posts=v["posts"]) for k, v in seen.items()]))
            if path == "/api/status":
                self.note(None)
                return self.send(200, json.dumps(link.snapshot()))
            if path in ("/", "/index.html"):
                path = "/roboruka.html"
            full = os.path.normpath(os.path.join(VIEWER, path.lstrip("/")))
            if not full.startswith(VIEWER) or not os.path.isfile(full):
                return self.send(404, '{"error":"not found"}')
            with open(full, "rb") as f:
                self.send(200, f.read(), TYPES.get(os.path.splitext(full)[1], "application/octet-stream"))

        def do_POST(self):
            path = self.path.split("?")[0]
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode(errors="replace")
            lines = [x.strip() for x in body.splitlines() if x.strip()]
            self.note(time.strftime("%H:%M:%S ") + path[5:] + (" " + "; ".join(lines)[:60] if lines else ""))
            if path == "/api/gcode":
                return self.send(200, json.dumps({"queued": link.push(lines), "rejected": 0}))
            if path == "/api/jog":
                if len(lines) != 1 or not re.match(r"^\$J=", lines[0]):
                    return self.send(400, '{"error":"one $J= line"}')
                link.set_jog(lines[0])
                return self.send(200, '{"ok":true}')
            rt = {"/api/jogcancel": b"\x85", "/api/hold": b"!", "/api/resume": b"~", "/api/reset": b"\x18"}.get(path)
            if rt:
                link.realtime(rt)
                return self.send(200, '{"ok":true}')
            self.send(404, '{"error":"not found"}')
    return H


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", default="/dev/ttyACM1")
    ap.add_argument("--http", type=int, default=8765)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--sim", action="store_true", help="no board: simulated joints")
    a = ap.parse_args()
    link = Sim() if a.sim else Link(a.port)
    link.start()
    srv = ThreadingHTTPServer((a.bind, a.http), make_handler(link))
    print(f"arm bridge: http://{a.bind}:{a.http}/  <->  {'simulation' if a.sim else a.port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
