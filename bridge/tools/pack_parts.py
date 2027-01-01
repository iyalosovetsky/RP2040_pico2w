#!/usr/bin/env python3
"""Packs the arm's 3D model (cad/viewer/parts.js) tighter, for the page in the bridge's flash.

parts.js holds every mesh as float32 points and uint32 indices; gzipped that is 1.8 MB,
which with the firmware does not fit the 2 MB of a Pico W. Here each mesh becomes:

  q    the step the points are rounded to, mm (0.01: a hundredth of a millimetre)
  p    its points as whole steps, sorted, equal ones merged; each number is the
       difference from the same coordinate of the point before
  i    the triangles' indices, each the difference from the index before
  pw, iw   bytes per number in p and i: 2 (int16) or 4 (int32), little-endian
  n    triangles (those that collapsed to a line after the rounding are dropped)

Small differences repeat, so gzip gets the model down to about 0.8 MB, and the picture
is the same: the page shades every triangle flat, so merged points change nothing.
cad/viewer/roboruka.html reads both this and the plain form (geo()).

Usage: pack_parts.py <parts.js> <out.js> [step, mm]
"""
import base64
import json
import struct
import sys


def ints(values):
    wide = any(v < -32768 or v > 32767 for v in values)
    return base64.b64encode(struct.pack("<%d%s" % (len(values), "i" if wide else "h"), *values)).decode(), 4 if wide else 2


def pack(mesh, step):
    raw_p, raw_i = base64.b64decode(mesh["p"]), base64.b64decode(mesh["i"])
    pts = struct.unpack("<%df" % (len(raw_p) // 4), raw_p)
    idx = struct.unpack("<%dI" % (len(raw_i) // 4), raw_i)
    q = [round(c / step) for c in pts]
    verts = list(zip(q[0::3], q[1::3], q[2::3]))
    uniq = sorted(set(verts))
    at = {v: k for k, v in enumerate(uniq)}
    tris = []
    for k in range(0, len(idx) - 2, 3):
        a, b, c = at[verts[idx[k]]], at[verts[idx[k + 1]]], at[verts[idx[k + 2]]]
        if a != b and b != c and a != c:
            tris += (a, b, c)
    dp, last = [], (0, 0, 0)
    for v in uniq:
        dp += (v[0] - last[0], v[1] - last[1], v[2] - last[2])
        last = v
    di = [t - (tris[k - 1] if k else 0) for k, t in enumerate(tris)]
    p, pw = ints(dp)
    i, iw = ints(di)
    return {"q": step, "p": p, "pw": pw, "i": i, "iw": iw, "n": len(tris) // 3}


def walk(node, step, count):
    if isinstance(node, dict):
        if isinstance(node.get("p"), str) and isinstance(node.get("i"), str) and "q" not in node:
            packed = pack(node, step)
            count[0] += 1
            count[1] += node.get("n", 0)
            count[2] += packed["n"]
            node.clear()
            node.update(packed)
            return
        for v in node.values():
            walk(v, step, count)
    elif isinstance(node, list):
        for v in node:
            walk(v, step, count)


def main():
    if len(sys.argv) not in (3, 4):
        print(__doc__, file=sys.stderr)
        return 1
    step = float(sys.argv[3]) if len(sys.argv) == 4 else 0.01
    text = open(sys.argv[1], encoding="utf-8").read()
    start = text.index("{")
    head, body = text[:start], text[start:].rstrip().rstrip(";")
    data = json.loads(body)
    count = [0, 0, 0]
    walk(data, step, count)
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        fh.write(head)
        json.dump(data, fh, separators=(",", ":"))
        fh.write(";\n")
    print(f"  model: {count[0]} meshes, {count[1]} -> {count[2]} triangles, step {step} mm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
