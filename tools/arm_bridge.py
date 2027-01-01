#!/usr/bin/env python3
"""
arm_bridge.py - the arm's web UI from this PC: what the Pico W bridge (bridge/) does over WiFi, over a USB cable.

Talks to grblHAL on the SKR Pico over its USB serial port and serves
  - cad/viewer/ (the 3D viewer, which switches to its live mode when it finds this API), and
  - the same small REST API as bridge/ (a change to it belongs in both), so the page is one and the same:
      GET  /api/status     machine state as JSON (a superset of the bridge's: adds pins, sg, queue)
      POST /api/gcode      body: G-code / $-commands, one per line; queued, sent with the ok handshake
      POST /api/jog        body: one $J=... line; the jog that is running is cancelled first
      POST /api/jogcancel  cancel the jog that is running (real-time 0x85)
      POST /api/hold       feed hold (!)      POST /api/resume  cycle start (~)
      POST /api/reset      soft reset (Ctrl-X)

    python3 tools/arm_bridge.py [--port /dev/ttyACM1] [--http 8765] [--bind 127.0.0.1]
    python3 tools/arm_bridge.py --sim [--http 8766]      # no board: joints that move in memory only
    python3 tools/arm_bridge.py --sim --no-m104          # ... and a firmware without the table's M104

Then open http://localhost:8765/ . Only one program can hold the serial port: close picocom first.
The page can move the arm, so the server listens on this PC only unless --bind says otherwise.
--sim answers like the board (jogs at their feed rate, $X, $H, limit inputs at the trip points) so the
page can be tried and tested with nothing connected.

The status also carries "axis_a": what the A driver (E0) is set up for - $103 steps/deg, $113 deg/min,
$123 deg/s^2, $143 mA - read when the port opens and kept current as those settings are written. A is J4
or, with the scanner on the wrist, the turntable; the page tells the two apart by the steps per degree.
"table" is the firmware's |TBL: field (arm_table.c): {"angle": degrees, "rpm": signed, 0 unless the table is
turning on its own}; null with a firmware that has no M104. Lines in square brackets ([M104 P0] ...) are
carried out by the board at once and in any state, so they go to the head of the line queue.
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
AXIS_A = {"103": "steps", "113": "rate", "123": "accel", "143": "current"}     # the A axis settings the page looks at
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
                          speed=0.0, alarm=None, wcs=None, pins="", sg=None, servo=None, grip=None, axis_a=None,
                          table=None, homed=None)
        self.wco = None
        self.pending = None                       # (line, sent at)
        self.jog = None                           # a jog line waiting for the cancel before it to take

    # ---- called from the HTTP threads ----
    def push(self, lines):
        with self.lock:
            now = [x for x in lines if x.startswith("[")]
            self.queue.extend(x for x in lines if not x.startswith("["))
            self.queue.extendleft(reversed(now))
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
        st = dict(status=f[0], pins="", sg=None, servo=None, table=None)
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
            elif k == "H":                # the board says it on a change and in a full report
                st["homed"] = v[:1] == "1"
            elif k == "SG":
                st["sg"] = [None if x == "-" else int(x) for x in v.split(",")]
            elif k == "ST3215":
                try:
                    st["servo"] = float(v)
                except ValueError:
                    pass
            elif k == "TBL":
                try:
                    a, r = (float(x) for x in v.split(","))
                    st["table"] = dict(angle=a, rpm=r)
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

    def setting(self, text):
        # $455 / $456: the gripper's open and close angles, for the page's gripper slider;
        # $103 / $113 / $123 / $143: what the A driver is set up for (J4 or the turntable)
        m = re.match(r"^\$(\d+)=(-?[\d.]+)$", text.replace(" ", ""))
        if not m:
            return
        n, v = m.group(1), float(m.group(2))
        with self.lock:
            if n in ("455", "456"):
                g = dict(self.state["grip"] or {})
                g["open" if n == "455" else "close"] = v
                self.state["grip"] = g
            elif n in AXIS_A:
                a = dict(self.state["axis_a"] or {})
                a[AXIS_A[n]] = v
                self.state["axis_a"] = a

    def line(self, text):
        if text.startswith("<") and text.endswith(">"):
            self.parse_status(text)
            return
        if text == "ok" or text.startswith("error:"):
            if self.pending:
                if text == "ok":
                    self.setting(self.pending[0])
                with self.lock:
                    self.console.append(f"{self.pending[0]}  ->  {text}")
                self.pending = None
            return
        if text.startswith("ALARM:"):
            with self.lock:
                self.state["alarm"] = text
        if text.startswith("$"):
            self.setting(text)
        if text.startswith("Grbl"):       # the board restarted: it says in its next full report whether it is homed
            with self.lock:
                self.state["homed"] = None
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
                        self.queue.extend(x for x in ("$455", "$456", "$103", "$113", "$123", "$143") if x not in self.queue)
                    self.pending, buf, last_poll, jog_at, polls = None, b"", 0.0, 0.0, 0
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
                            # every tenth report asked for is the full one: it repeats what the board
                            # otherwise says only on a change - whether it is homed, above all
                            polls += 1
                            p.write(b"\x87" if polls % 10 == 1 else b"?")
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

    def __init__(self, m104=True):
        super().__init__(daemon=True)
        self.lock = threading.Lock()
        self.m104 = m104                           # False: a firmware without arm_table.c
        # the table turning on its own (M104): pos is what it has turned that way, v its speed now, both in degrees
        self.tbl = dict(pos=0.0, v=0.0, dir=1, on=False, left=None, stop=False, rpm=3.0, then=None)
        self.j = [20.0, 78.0, -30.0, 0.0]          # the joints as they really are
        self.mpos = [0.0, 0.0, 0.0, 0.0]           # what the board reports: zero where it was switched on
        self.target, self.feed, self.status, self.alarm = None, 600.0, "Idle", None
        self.home, self.homed = None, False
        self.sets = {"103": 238.678, "113": 1800.0, "123": 60.0, "143": 700.0}     # A as J4, the firmware's defaults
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
            if b == b"\x18":
                self.tbl.update(on=False, v=0.0, then=None)

    def table(self, up, now):
        """M104 as arm_table.c does it; now: the bracketed form. Returns the answer."""
        if not self.m104:
            return "error:20"
        t, w = self.tbl, {}
        for k, v in re.findall(r"([A-Z])(-?[0-9.]*)", up[4:]):
            if k not in "PQS":
                return "error:20"
            if v in ("", "-", "."):
                return "error:2"
            if k in w:
                return "error:25"
            w[k] = float(v)
        if ("P" in w and w["P"] not in (0, 1, 2)) or ("P" in w and "Q" in w) or ("S" in w and w["S"] < 0.01):
            return "error:39"
        start = "Q" in w or w.get("P", 0) != 0
        if (not now and self.status != "Idle") or (start and self.alarm):
            return "error:9"
        if "S" in w:
            t["rpm"] = w["S"]
        if start:
            go = dict(dir=-1 if w.get("Q", 0) < 0 or w.get("P") == 2 else 1, left=abs(w["Q"]) if "Q" in w else None)
            if not t["on"]:
                if go["left"] != 0:
                    t.update(go, on=True, stop=False, v=0.0, then=None)
            elif go["dir"] == t["dir"] and not t["stop"] and (go["left"] is None) == (t["left"] is None):
                if go["left"] is not None:
                    t["left"] += go["left"]
            else:
                t.update(stop=True, then=go)
        elif "P" in w:
            t.update(stop=t["on"], then=None)
        elif "S" not in w:
            self.console.append(f"[TBL:{self.mpos[3] + t['pos']:.2f}|{t['dir'] * t['v'] / 6 if t['on'] else 0:.2f}|{self.sets['103']:g}]")
        return "ok"

    def set_jog(self, line):
        self.realtime(b"\x85")
        self.cmd(line)

    def cmd(self, line):
        up = line.upper().replace(" ", "")
        with self.lock:
            ans = "ok"
            if up.startswith("[M104") and up.endswith("]"):
                ans = self.table(up[1:-1], True)
            elif up.startswith("M104"):
                ans = self.table(up, False)
            elif up == "$X":
                self.alarm = None
            elif up == "$H":
                self.home, self.target, self.status, self.homed = [(1, 2), (0,)], None, "Home", False
            elif up.startswith("$J="):
                if self.alarm:
                    ans = "error:9"
                else:
                    words = dict((k, float(v)) for k, v in re.findall(r"([XYZAF])(-?[0-9.]+)", up[3:]))
                    rel = "G91" in up
                    # a jog sent while another runs is queued behind it: it starts from that one's end
                    tgt = list(self.target if self.target is not None else self.mpos)
                    for i, ax in enumerate("XYZA"):
                        if ax in words:
                            tgt[i] = tgt[i] + words[ax] if rel else words[ax]
                    feed = words.get("F", self.feed)
                    if not any(ax in words for ax in "XYZ"):
                        feed = min(feed, self.sets["113"])               # A alone: its own top rate ($113)
                    self.target, self.feed, self.status = tgt, feed, "Jog"
            elif re.match(r"^\$\d+(=-?[\d.]+)?$", up):
                n, _, v = up[1:].partition("=")
                if n not in self.sets:
                    ans = "error:3"
                elif v and self.status != "Idle":
                    ans = "error:8"
                elif v:
                    self.sets[n] = float(v)
                else:
                    self.console.append(f"${n}={self.sets[n]:g}")
            self.console.append(f"{line}  ->  {ans}")

    def snapshot(self):
        with self.lock:
            pins = "".join(ax for ax, jv, (lo, hi) in zip("XYZ", self.j, self.TRIP) if jv <= lo or jv >= hi)
            return dict(connected=True, status=self.status, naxes=4, mpos=[round(v, 3) for v in self.mpos], has_wpos=True,
                        wpos=[round(v, 3) for v in self.mpos], feed=self.feed if self.status != "Idle" else 0.0, speed=0.0,
                        alarm=self.alarm, wcs="G54", pins=pins, sg=None, homed=self.homed, console=list(self.console)[-20:], queue=0, sim=True,
                        axis_a={AXIS_A[k]: v for k, v in self.sets.items()},
                        table=dict(angle=round(self.mpos[3] + self.tbl["pos"], 2),
                                   rpm=round(self.tbl["dir"] * self.tbl["v"] / 6, 2) if self.tbl["on"] else 0.0) if self.m104 else None)

    def run(self):
        dt = 0.02
        while True:
            time.sleep(dt)
            with self.lock:
                t = self.tbl
                if t["on"]:                                 # the table on its own: ramps with $123, top rate $113
                    a, top = self.sets["123"], min(t["rpm"] * 6.0, self.sets["113"] / 60.0)
                    brake = t["stop"] or (t["left"] is not None and t["left"] <= t["v"] ** 2 / (2 * a))
                    t["v"] = max(0.0, t["v"] - a * dt) if brake or t["v"] > top + a * dt else min(top, t["v"] + a * dt)
                    d = max(t["v"], a * dt) * dt if t["left"] is not None else t["v"] * dt
                    if t["left"] is not None:
                        d = min(d, t["left"])
                        t["left"] -= d
                    t["pos"] += t["dir"] * d
                    if (t["left"] is not None and t["left"] <= 1e-9) or (t["stop"] and t["v"] <= 0.0):
                        t.update(on=False, v=0.0, stop=False)
                        if t["then"]:
                            go, t["then"] = t["then"], None
                            if go["left"] != 0:
                                t.update(go, on=True)
                if self.alarm and t["on"]:
                    t.update(on=False, v=0.0, then=None)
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
                            self.home, self.status, self.homed = None, "Idle", True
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
    ap.add_argument("--no-m104", action="store_true", help="with --sim: a firmware without the table's M104")
    a = ap.parse_args()
    link = Sim(m104=not a.no_m104) if a.sim else Link(a.port)
    link.start()
    srv = ThreadingHTTPServer((a.bind, a.http), make_handler(link))
    print(f"arm bridge: http://{a.bind}:{a.http}/  <->  {'simulation' if a.sim else a.port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
