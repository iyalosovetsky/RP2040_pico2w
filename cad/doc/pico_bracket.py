"""The Pico W bracket on the back of the base (cad/pico_mount.py), drawn from the models themselves: a view from
behind and a view from above. Writes cad/doc/pico_bracket.png.

    <FreeCAD.AppImage> freecadcmd cad/doc/pico_bracket.py
"""
import math
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import FreeCAD as App
import Part

HERE = os.path.dirname(os.path.abspath(__file__))
CAD = os.path.dirname(HERE)
for f in ("base", "limits", "electronics", "pico_mount"):
    App.openDocument(os.path.join(CAD, f + ".FCStd"))
D = {n: App.getDocument(n) for n in ("base", "limits", "electronics", "pico_mount")}


def shp(doc, name):
    return D[doc].getObject(name).Shape


# what is drawn: shape, colour
plugs = shp("pico_mount", "PicoPlugs")
SCENE = [
    (shp("base", "BaseHousing"), (0.80, 0.80, 0.82)),
    (shp("limits", "LimitCollarRear"), (0.86, 0.86, 0.88)),
    (shp("electronics", "SkrPlate"), (0.93, 0.93, 0.95)),
    (shp("electronics", "ServoWing"), (0.93, 0.93, 0.95)),
    (shp("electronics", "SkrPico"), (0.16, 0.22, 0.19)),
    (shp("electronics", "ServoAdapter"), (0.13, 0.13, 0.15)),
    (shp("electronics", "TableSocket"), (0.70, 0.72, 0.76)),
    (shp("electronics", "PowerSocket"), (0.20, 0.20, 0.20)),
    (shp("pico_mount", "PicoBracket"), (0.96, 0.58, 0.12)),
    (shp("pico_mount", "BracketScrews"), (0.10, 0.10, 0.10)),
    (shp("pico_mount", "PicoW"), (0.10, 0.50, 0.25)),
    (plugs.Solids[0], (0.85, 0.15, 0.15)),          # Dupont
    (plugs.Solids[1], (0.12, 0.12, 0.12)),          # micro-USB plug
]
# the two screws of the lower ear stay as they are
low = [s for s in shp("electronics", "WingScrews").Solids if s.BoundBox.ZMax < 40]
SCENE += [(s, (0.10, 0.10, 0.10)) for s in low]


def render(f, r, u, box, scale, light=(-0.45, 0.35, 0.82)):
    """Orthographic picture with a depth buffer. f: the way the viewer looks, r: right, u: up (unit vectors);
    box: (right0, right1, up0, up1) in mm; scale: pixels a mm."""
    f, r, u, light = (np.array(v, float) / np.linalg.norm(v) for v in (f, r, u, light))
    w, h = int((box[1] - box[0]) * scale), int((box[3] - box[2]) * scale)
    img = np.ones((h, w, 3))
    zb = np.full((h, w), 1e9)
    for shape, col in SCENE:
        pts, tris = shape.tessellate(0.15)
        p = np.array([(v.x, v.y, v.z) for v in pts])
        sx, sy, sz = (p @ r - box[0]) * scale, (box[3] - p @ u) * scale, p @ f
        for a, b, c in tris:
            n = np.cross(p[b] - p[a], p[c] - p[a])
            ln = np.linalg.norm(n)
            if ln < 1e-9:
                continue
            n /= ln
            if n @ f > 0:
                n = -n
            shade = 0.42 + 0.58 * max(0.0, n @ light)
            x0, x1 = int(max(0, math.floor(min(sx[a], sx[b], sx[c])))), int(min(w - 1, math.ceil(max(sx[a], sx[b], sx[c]))))
            y0, y1 = int(max(0, math.floor(min(sy[a], sy[b], sy[c])))), int(min(h - 1, math.ceil(max(sy[a], sy[b], sy[c]))))
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            den = (sy[b] - sy[c]) * (sx[a] - sx[c]) + (sx[c] - sx[b]) * (sy[a] - sy[c])
            if abs(den) < 1e-12:
                continue
            l1 = ((sy[b] - sy[c]) * (gx - sx[c]) + (sx[c] - sx[b]) * (gy - sy[c])) / den
            l2 = ((sy[c] - sy[a]) * (gx - sx[c]) + (sx[a] - sx[c]) * (gy - sy[c])) / den
            l3 = 1 - l1 - l2
            z = l1 * sz[a] + l2 * sz[b] + l3 * sz[c]
            sub = zb[y0:y1 + 1, x0:x1 + 1]
            m = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6) & (z < sub)
            sub[m] = z[m]
            img[y0:y1 + 1, x0:x1 + 1][m] = np.array(col) * shade
    return img, (lambda q: ((np.array(q, float) @ r - box[0]) * scale, (box[3] - np.array(q, float) @ u) * scale))


fig, axs = plt.subplots(1, 2, figsize=(17, 6.6), dpi=120, gridspec_kw={"width_ratios": [1.25, 1]})


def note(ax, P, text, at, to, color="k"):
    ax.annotate(text, xy=P(at), xytext=P(to), fontsize=10, ha="center", va="center", color=color,
                arrowprops=dict(arrowstyle="->", color=color, lw=1.3),
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.85))


# from behind, a little from the left and from above
a, b = 0.42, 0.40
f = np.array((1.0, -a, -b))
r = np.array((-a, -1.0, 0.0))
u = np.cross(r / np.linalg.norm(r), f / np.linalg.norm(f))
img, P = render(f, r, u, (-110, 100, -45, 80), 7)
ax = axs[0]
ax.imshow(img)
ax.set_title("Ззаду, трохи зліва і згори", fontsize=12)
note(ax, P, "кронштейн (друк)", (-90, 44.5, 75), (-150, 75, 62), "#b35c00")
note(ax, P, "2x M3x12 замість M3x10:\nчерез лапку й вухо крила\nв ті самі гайки", (-76, 49.5, 87.25), (-118, 112, 110))
note(ax, P, "Pico W: штирі в прорізах,\nстяжка поверх RP2040", (-105, 9, 88), (-150, 0, 128), "#0a5a2a")
note(ax, P, "micro-USB,\nкабель до USB-C плати", (-105.5, -40, 82.5), (-140, -78, 100))
note(ax, P, "SKR Pico: радіатори драйверів\nлишаються відкритими", (-84, -5, 60), (-130, -60, 20))
note(ax, P, "крило з платою серво", (-52, 84, 52), (-110, 120, 0))

# from above
img, P = render((0, 0, -1), (0, -1, 0), (1, 0, 0), (-115, 75, -125, -45), 9)
ax = axs[1]
ax.imshow(img)
ax.set_title("Згори (вперед руки - угору)", fontsize=12)
note(ax, P, "лапка на вусі крила", (-76.5, 50, 94), (-56, 20, 94))
note(ax, P, "стійка", (-90, 44.5, 94), (-90, 75, 94), "#b35c00")
note(ax, P, "лоток, Pico W зовні", (-100, 10, 94), (-116, 15, 94), "#0a5a2a")
note(ax, P, "Dupont", (-93, -10.8, 75), (-91, 18, 94), "#a01010")
note(ax, P, "штекер micro-USB", (-105.5, -40, 86), (-117, -45, 94))
note(ax, P, "SKR Pico,\nштекери моторів", (-76, -10, 94), (-56, -35, 94))
for ax in axs:
    ax.axis("off")
fig.tight_layout()
fig.savefig(os.path.join(HERE, "pico_bracket.png"))
print("written", os.path.join(HERE, "pico_bracket.png"))
