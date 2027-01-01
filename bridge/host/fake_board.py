#!/usr/bin/env python3
"""A board that is not there, on a serial port: for host/bridge_host (and anything else
that talks grblHAL's line protocol) when the SKR Pico is not at hand.

The joints are the simulator of tools/arm_bridge.py (jogs at their feed rate, $H, limit
inputs at the trip points, the table's M104); this wraps it in what the firmware sends
over the wire: "ok" / "error:N", '<...>' reports on '?', the real-time bytes.

    python3 host/fake_board.py            # prints the port to give to bridge_host
"""
import os
import pty
import sys
import tty

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from arm_bridge import Sim  # noqa: E402

REALTIME = {0x18, 0x85, 0x87, ord("?"), ord("!"), ord("~")}


def report(sim, full=False):
    """full: the answer to 0x87, with what grblHAL otherwise says only on a change - here the homed state."""
    s = sim.snapshot()
    f = [s["status"], "MPos:" + ",".join(f"{v:.3f}" for v in s["mpos"]), f"FS:{s['feed']:.0f},0"]
    if s["pins"]:
        f.append("Pn:" + s["pins"])
    f.append("WCO:0.000,0.000,0.000,0.000")
    f.append("SG:120,-,-,-" if s["status"] == "Jog" else "SG:-,-,-,-")
    f.append("ST3215:160.79")
    if s["table"]:
        f.append(f"TBL:{s['table']['angle']:.2f},{s['table']['rpm']:.2f}")
    if full:
        f.append("H:1" if s["homed"] else "H:0")
    return "<" + "|".join(f) + ">"


def main():
    sim = Sim()
    sim.start()
    grip = {"455": 180.0, "456": 90.0}          # the simulator has no gripper settings of its own
    master, slave = pty.openpty()
    tty.setraw(slave)
    print(os.ttyname(slave), flush=True)

    def send(text):
        os.write(master, (text + "\r\n").encode())

    buf = bytearray()
    while True:
        for b in os.read(master, 1024):
            if b in REALTIME:
                if b in (ord("?"), 0x87):
                    send(report(sim, b == 0x87))
                else:
                    sim.realtime(bytes([b]))
                    if b == 0x18:
                        buf.clear()
                        send("")
                        send("GrblHAL 1.1f ['$' or '$HELP' for help]")
            elif b in (10, 13):
                line = buf.decode(errors="replace").strip()
                buf.clear()
                if not line:
                    continue
                if line.upper() == "$G":
                    send("[GC:G0 G54 G17 G21 G90 G94 M5 M9 T0 F0 S0]")
                    send("ok")
                elif line[1:4] in grip and line[0] == "$" and line[4:5] in ("", "="):
                    if line[4:]:
                        grip[line[1:4]] = float(line[5:])
                    else:
                        send(f"${line[1:4]}={grip[line[1:4]]:g}")
                    send("ok")
                elif line == "$$":                       # a long answer, for the log's catching up
                    for n in range(150):
                        send(f"${n}={n * 1.5:g}")
                    send("ok")
                else:
                    with sim.lock:
                        sim.console.clear()
                    sim.cmd(line)
                    with sim.lock:
                        said = list(sim.console)
                    for text in said[:-1]:
                        send(text)
                    send(said[-1].rsplit("->", 1)[1].strip())
            else:
                buf.append(b)


if __name__ == "__main__":
    main()
