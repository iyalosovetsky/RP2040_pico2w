"""The board plate and the wing from above (cad/electronics.py), drawn by hand from its numbers:
python3 cad/doc/skr_plate_bend.py. The rear view with the wiring is skr_plate_wing.py."""
import math
import os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, FancyArrowPatch
import numpy as np

TH = 45.0
th = math.radians(TH)
PAD, PLT, STH = 62.0, 4.0, 5.0
BY, LAP, L = 52.0, 17.5, 58.0              # bend line, the ears' length, the wing's length
B = np.array([-PAD - PLT, BY])             # the bend line: the board plate's back left edge
d = np.array([math.sin(th), math.cos(th)])     # along the wing
no = np.array([-math.cos(th), math.sin(th)])   # out of the wing's back face
P = lambda v: (-v[1], v[0])                # plot: +y to the left, forward up (seen from behind and above)
def poly(pts, **kw): ax.add_patch(Polygon([P(p) for p in pts], closed=True, **kw))
def wpt(t, o): return B + t * d + o * no    # t along the wing from the bend, o out of the wing's front face
def wrect(t0, t1, o0, o1, **kw): poly([wpt(t0, o0), wpt(t1, o0), wpt(t1, o1), wpt(t0, o1)], **kw)

fig, ax = plt.subplots(figsize=(11, 9.2), dpi=150)
ax.add_patch(Circle((0, 0), 80, fc="#eeeae0", ec="#998", lw=1))
ax.add_patch(Circle((0, 0), 56, fc="none", ec="#777", lw=1, ls="--"))
ax.add_patch(Circle((0, 0), 52, fc="#d8d8d8", ec="k", lw=1.2))
for a in (30, 90, 150, 210, 270, 330):
    r = math.radians(a); u = np.array([math.cos(r), math.sin(r)]); w = np.array([-u[1], u[0]])
    poly([51 * u - 2 * w, 75 * u - 2 * w, 75 * u + 2 * w, 51 * u + 2 * w], fc="#bbb", ec="#666", lw=.8)
for k in range(4):
    r = math.radians(45 + 90 * k); c = (70 * math.cos(r), 70 * math.sin(r))
    ax.add_patch(Circle(P(c), 4, fc="w", ec="k", lw=1)); ax.plot(*P(c), "k+", ms=6)
poly([(-PAD, -20), (-PAD, 20), (-54, 20), (-54, -20)], fc="#c8c8c8", ec="#666", lw=.8)
# SKR part of the plate, the board and its plugs
poly([(-PAD - PLT, -25), (-PAD - PLT, BY), (-PAD, BY + PLT), (-PAD, -25)], fc="#7fa6cf", ec="#234", lw=1)
h = LAP * math.sin(th)
poly([B, B - LAP * d, (B[0], BY - h)], fc="#7fa6cf", ec="#234", lw=1)          # the ramp under an ear
poly([(-73.6, -42.5), (-73.6, 42.5), (-72, 42.5), (-72, -42.5)], fc="#2c3a33", ec="k", lw=.8)
poly([(-90, -42.5), (-90, 42.5), (-73.6, 42.5), (-73.6, -42.5)], fc="#2c3a33", ec="none", alpha=.18)
ax.text(*P((-82, 0)), "SKR Pico і штекери", ha="center", va="center", fontsize=9)
# the flat wing as it is now
poly([(-PAD - PLT, BY), (-PAD - PLT, 106), (-PAD, 106), (-PAD, BY)], fc="none", ec="#888", lw=1.2, ls="--")
ax.text(*P((-71, 108)), "було: пласке крило", ha="right", va="center", fontsize=8.5, color="#666")
# the bent wing
wrect(-LAP, L, 0, PLT, fc="#d9b36a", ec="#5a3d0a", lw=1)
for t in (-5.0, -12.5):
    wrect(t - 1.5, t + 1.5, -8, PLT, fc="#444", ec="none"); wrect(t - 2.75, t + 2.75, PLT, PLT + 3, fc="#444", ec="k", lw=.6)
o0 = PLT
wrect(12, 54, o0 + STH, o0 + STH + 1.6, fc="#1d1d1f", ec="k", lw=.8)
wrect(12, 54, o0 + STH + 1.6, o0 + STH + 13.6, fc="#1d1d1f", ec="none", alpha=.2)
ax.annotate("плата серви\nна крилі", xy=P(wpt(42, o0 + 12)), xytext=P((-52, 146)), fontsize=9, ha="center", arrowprops=dict(arrowstyle="->", color="k"))
tg = 26.0
wrect(tg - 8, tg + 8, -14, o0 + 10, fc="#b9bec6", ec="k", lw=.9)
wrect(tg - 11, tg + 11, -3, 0, fc="#8d939c", ec="k", lw=.8)
wrect(tg - 7, tg + 7, -22, -14, fc="#b9bec6", ec="none", alpha=.45)
ax.annotate("GX16: штекер столика\nвходить ззаду", xy=P(wpt(tg, o0 + 10)), xytext=P((-108, 78)), fontsize=8.5,
            ha="center", arrowprops=dict(arrowstyle="->", color="#1f77b4", lw=1.6))
wrect(42.3, 56.5, o0, o0 + 11, fc="#333", ec="k", lw=.8)
e0, e1 = wpt(L + 30, o0 + 6.5), wpt(L + 2, o0 + 6.5)
ax.add_patch(FancyArrowPatch(P(e0), P(e1), arrowstyle="->", mutation_scale=14, color="#d62728", lw=1.8))
ax.text(*P(wpt(L + 34, o0 + 6.5)), "штекер 12 В", ha="right", va="center", fontsize=8.5, color="#d62728")
ax.plot(*P(B), "o", color="#e6007e", ms=6, zorder=9)
ax.annotate(f"кут {TH:.0f}°", xy=P(B), xytext=P((-100, 36)), fontsize=10, color="#e6007e",
            ha="center", arrowprops=dict(arrowstyle="->", color="#e6007e"))
s = np.array([70 * math.cos(math.radians(135)), 70 * math.sin(math.radians(135))])
ax.annotate("гвинт основи до стола:\nвикрутка зверху проходить,\nдо хвостів GX16 2,6 мм", xy=P(s), xytext=P((38, 118)), fontsize=8.5, ha="center",
            arrowprops=dict(arrowstyle="->", color="k"))
ax.text(0, 0, "корпус основи\nØ104", ha="center", va="center", fontsize=9)
ax.text(*P((66, 0)), "фланець Ø160", ha="center", va="center", fontsize=8.5, color="#776")
ax.text(*P((-66, -50)), "ребро", fontsize=8, color="#555", ha="center")
ax.annotate("вушка крила на скосах пластини:\nодне над платою SKR, друге під нею,\nпо 2 гвинти M3×12 у пластик", xy=P(wpt(-9, PLT + 3)), xytext=P((-110, -14)),
            fontsize=8.5, ha="center", color="#5a3d0a", arrowprops=dict(arrowstyle="->", color="#5a3d0a"))
ax.text(*P((-58, -20)), "пластина SKR", fontsize=8.5, color="#234", ha="center", va="center")
ax.set_title(f"Вигляд зверху, задня сторона руки внизу: крило — окрема деталь під {TH:.0f}° до пластини SKR (мм)", fontsize=11)
ax.plot([95, 115], [-108, -108], "k", lw=2); ax.text(105, -106, "20 мм", ha="center", va="bottom", fontsize=8.5)
ax.set_aspect("equal"); ax.set_xlim(-160, 125); ax.set_ylim(-118, 92); ax.set_xticks([]); ax.set_yticks([])
ax.text(-150, -114, "ліворуч, якщо дивитись ззаду", fontsize=9); ax.text(118, 84, "перед руки ↑", fontsize=9, ha="right")
fig.tight_layout(); fig.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "skr_plate_bend.png"))
