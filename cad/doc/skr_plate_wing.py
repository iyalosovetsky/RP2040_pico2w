"""Rear view of the board plate with the wiring (cad/electronics.py), drawn by hand from its numbers: python3 cad/doc/skr_plate_wing.py"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon, FancyArrowPatch
fig, ax = plt.subplots(figsize=(13, 7.6), dpi=130)
X = lambda y: -y          # seen from behind: +y is on the left
def rect(y0, y1, z0, z1, **k):
    ax.add_patch(Rectangle((X(y1), z0), y1 - y0, z1 - z0, **k))
# table flange
rect(-64, 80, 0, 5, fc="#c9c4b8", ec="#8a857a", lw=1)
ax.text(X(44), 2.5, "фланець основи", fontsize=8, va="center", ha="left", color="#555", zorder=9)
# plate outline
pl = [(-25,24),(-25,94),(59,94),(59,80),(106,80),(106,10),(50,10),(50,24)]
ax.add_patch(Polygon([(X(y), z) for y, z in pl], closed=True, fc="#dfe6ee", ec="#3a6ea5", lw=2, zorder=1))
ax.text(X(106), 5.8, "пластина skr_plate з новим лівим крилом", fontsize=9, color="#3a6ea5", ha="left", va="top")
# SKR Pico
rect(-42.5, 42.5, 24, 80, fc="#2b3a33", ec="k", lw=1.2, zorder=2)
ax.text(0, 56, "BTT SKR Pico", color="w", fontsize=13, ha="center", va="center", zorder=3)
for lab, y0, y1 in (("E0: J4\nабо столик", 22, 37), ("X", 9, 22), ("Y", -4, 9), ("Z", -17, -4)):
    rect(y0 + 1, y1 - 1, 80, 84, fc="#f2f2f2", ec="k", lw=.8, zorder=3)
    ax.text(X((y0 + y1) / 2), 78.5, lab, fontsize=7.5, ha="center", va="top", color="w", zorder=4)
rect(42.5, 46, 55, 76, fc="#f2f2f2", ec="k", lw=.8, zorder=3); ax.text(X(41), 65, "UART\nIO1", color="w", fontsize=7.5, ha="left", va="center", zorder=4)
rect(-4, 4, 28, 33, fc="#f2f2f2", ec="k", lw=.8, zorder=3); ax.text(0, 36, "RGB (GPIO24)", color="w", fontsize=7.5, ha="center", zorder=4)
rect(-46, -35, 25, 38, fc="#5cae5c", ec="k", lw=.8, zorder=3); ax.text(X(-34), 31.5, "POWER\n12 В", color="w", fontsize=7.5, ha="right", va="center", zorder=4)
rect(-46, -38, 68, 78, fc="#bbb", ec="k", lw=.8, zorder=3); ax.text(X(-37), 73, "USB-C", color="w", fontsize=7.5, ha="right", va="center", zorder=4)
# adapter
rect(62, 104, 47, 80, fc="#1d1d1f", ec="k", lw=1.2, zorder=2)
ax.text(X(83), 62, "Waveshare\nBus Servo Adapter (A)", color="w", fontsize=9.5, ha="center", va="center", zorder=3)
for a0, a1 in ((5, 15), (17.5, 27.5)):
    rect(104 - a1, 104 - a0, 75, 80, fc="#f2f2f2", ec="k", lw=.8, zorder=3)
ax.text(X(88), 73, "порти серви", color="w", fontsize=7.5, ha="center", va="top", zorder=4)
rect(67, 75, 76, 79, fc="#444", ec="w", lw=.8, zorder=3); ax.text(X(71), 73.5, "TX RX GND", color="w", fontsize=6.5, ha="center", va="top", zorder=4)
rect(79.5, 87, 46.5, 54.5, fc="#5cae5c", ec="k", lw=.8, zorder=3); ax.text(X(83.2), 56, "12 В", color="w", fontsize=7.5, ha="center", va="bottom", zorder=4)
# sockets
ax.add_patch(Circle((X(68), 23), 9.8, fc="#b9bec6", ec="k", lw=1.2, zorder=3)); ax.add_patch(Circle((X(68), 23), 6, fc="#555", ec="k", zorder=4))
ax.text(X(75), 34.5, "GX16 «мама»\nстолик", fontsize=8.5, ha="center", va="bottom", zorder=5)
rect(90.3, 104.5, 16.5, 25.5, fc="#333", ec="k", lw=1.2, zorder=4)
for y0, y1, z0, z1 in ((100, 104.5, 25.65, 28.15), (100, 104.5, 13.85, 16.35), (87.4, 89.9, 13.85, 28.15), (104.5, 106, 13.85, 28.15)):
    rect(y0, y1, z0, z1, fc="#3a6ea5", ec="none", zorder=3)
ax.text(X(97), 30, "гніздо 12 В DC-005\nв ложементі, під стяжку", fontsize=8, ha="center", va="bottom", zorder=5)
ax.annotate("штекер\nблока", xy=(X(106), 21), xytext=(X(116), 21), fontsize=8, ha="right", va="center", zorder=7,
            arrowprops=dict(arrowstyle="->", color="k", lw=1.5))
# wire port + ties
rect(79.5, 86.5, 38, 43, fc="w", ec="#3a6ea5", lw=1, zorder=3)
for y, z in ((47.25, 86.5), (56.75, 86.5)):
    rect(y - .9, y + .9, z - 2, z + 2, fc="w", ec="#3a6ea5", lw=.8, zorder=3)
for y in (52, -19):
    for dz in (-2.5, 2.5):
        rect(y - 2, y + 2, 28.5 + dz - .9, 28.5 + dz + .9, fc="w", ec="#3a6ea5", lw=.8, zorder=5)
ax.text(X(56), 97, "стяжка джгута\nз башти", fontsize=8.5, ha="center", va="bottom", color="#3a6ea5")
for y in (36.5, 22.9, 9.7, -3.4, -18.0):
    rect(y - 2, y + 2, 81.1, 82.9, fc="w", ec="#3a6ea5", lw=.8, zorder=5)
    ax.plot([X(y), X(y)], [82, 95.2], color="#111", lw=2.6, zorder=7, solid_capstyle="butt")
ax.text(X(4), 97, "рейка за роз'ємами моторів: стяжка біля кожного", fontsize=8.5, ha="center", va="bottom", color="#3a6ea5")
def wire(pts, c, ls="-", lab=None, lw=2.2):
    ax.plot([X(p[0]) for p in pts], [p[1] for p in pts], color=c, ls=ls, lw=lw, zorder=6, solid_capstyle="round", label=lab)
wire([(93, 21), (86, 24), (83, 34), (83, 40.5), (83, 47)], "#d62728", lab="12 В: гніздо → клема плати серви (через вікно)")
wire([(93, 21), (84, 10), (70, 9.5), (52, 14), (52, 28.5), (20, 26), (-19, 28.5), (-30, 22), (-40, 26)], "#d62728", "--", "12 В: гніздо → POWER, за пластиною, дві стяжки")
wire([(68, 23), (56, 40), (54, 80), (52, 87.5), (40, 87.5), (33, 87.5), (33, 84)], "#1f77b4", "--", "столик: GX16 → роз'єм E0 (замість мотора J4)")
wire([(73, 79), (73, 84), (60, 84), (48, 70), (46, 65)], "#2ca02c", lab="RX адаптера → IO1")
wire([(69, 79), (69, 82.5), (60.5, 82.5), (60.5, 40), (47, 17), (0, 17), (0, 28)], "#ff7f0e", lab="TX адаптера → RGB (GPIO24), + GND")
wire([(94, 80), (94, 92), (60, 99), (52, 104)], "#9467bd", lab="кабель серви → у джгут і вгору по руці")
wire([(52, 104), (50, 91), (44, 89.5), (-10, 89.5), (-10, 85)], "#7f7f7f", lab="дроти моторів J2, J3, J4: від джгута вздовж рейки")
for y in (3.2, 29.5):
    wire([(y, 89.5), (y, 85)], "#7f7f7f")
wire([(-34, 22), (-34, 86), (-25, 91.5), (16.3, 91.5), (16.3, 85)], "#8c564b", lab="дріт мотора J1: знизу за правим краєм плати")
ax.annotate("", xy=(X(52), 112), xytext=(X(52), 104), arrowprops=dict(arrowstyle="->", color="#9467bd", lw=2))
ax.set_xlim(X(132), X(-64)); ax.set_ylim(-30, 118); ax.set_aspect("equal")
ax.set_title("Плати на задній стінці основи, вигляд ззаду (мм)", fontsize=12)
ax.set_xlabel("ліворуч — бік послідовного порту                                   праворуч — USB і живлення")
ax.legend(loc="lower right", bbox_to_anchor=(1.0, 0.02), fontsize=8, framealpha=.95)
ax.set_xticks([]); ax.set_yticks([])
ax.plot([X(-60), X(-40)], [108, 108], color="k", lw=2); ax.text(X(-50), 109.5, "20 мм", fontsize=8, ha="center")
fig.tight_layout()
import os
fig.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "skr_plate_wing.png"))
