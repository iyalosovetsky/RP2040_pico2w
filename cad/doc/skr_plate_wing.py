"""Rear view of the board plate and the wing with the wiring (cad/electronics.py), the wing laid flat; drawn by hand
from its numbers: python3 cad/doc/skr_plate_wing.py. The view from above is skr_plate_bend.py."""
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
ax.text(X(78), 2.5, "фланець основи", fontsize=8, va="center", ha="left", color="#555", zorder=9)
# plate outline
pl = [(-25,24),(-25,94),(52,94),(52,10),(44,10),(44,13.5),(39.5,13.5),(39.5,24)]
ax.add_patch(Polygon([(X(y), z) for y, z in pl], closed=True, fc="#dfe6ee", ec="#3a6ea5", lw=2, zorder=1))
wg = [(52,10),(110,10),(110,80),(68,80),(68,94),(52,94)]
ax.add_patch(Polygon([(X(y), z) for y, z in wg], closed=True, fc="#e9e2d2", ec="#a0742a", lw=2, zorder=1))
for z0, z1 in ((13.5, 23), (80.5, 94)):          # the wing's ears over the ramps, two screws in each
    rect(34.5, 52, z0, z1, fc="#e9e2d2", ec="#a0742a", lw=1.5, hatch="///", zorder=2, alpha=.9)
    for y in (47, 39.5):
        ax.add_patch(Circle((X(y), (z0 + z1) / 2), 2.75, fc="#444", ec="k", lw=.8, zorder=8))
ax.plot([X(52), X(52)], [6, 100], color="#e6007e", lw=1.6, ls="--", zorder=8)
ax.text(X(52), 101, "згин 45°", fontsize=9, color="#e6007e", ha="center", va="bottom")
ax.text(X(138), 62, "крило servo_wing:\nокрема деталь,\nтут розгорнуте", fontsize=9, color="#a0742a", ha="left", va="center")
ax.text(X(-48), 12, "пластина\nskr_plate", fontsize=9, color="#3a6ea5", ha="left", va="center")
ax.annotate("вушка крила на скосах пластини:\n4×M3×12 у пластик", xy=(X(43), 13), xytext=(X(104), -14), fontsize=8.5, ha="center",
            color="#a0742a", arrowprops=dict(arrowstyle="->", color="#a0742a"), zorder=9)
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
rect(64, 106, 47, 80, fc="#1d1d1f", ec="k", lw=1.2, zorder=2)
ax.text(X(85), 62, "Waveshare\nBus Servo Adapter (A)", color="w", fontsize=9.5, ha="center", va="center", zorder=3)
for a0, a1 in ((5, 15), (17.5, 27.5)):
    rect(106 - a1, 106 - a0, 75, 80, fc="#f2f2f2", ec="k", lw=.8, zorder=3)
ax.text(X(90), 73, "порти серви", color="w", fontsize=7.5, ha="center", va="top", zorder=4)
rect(69, 77, 76, 79, fc="#444", ec="w", lw=.8, zorder=3); ax.text(X(73), 73.5, "TX RX GND", color="w", fontsize=6.5, ha="center", va="top", zorder=4)
rect(81.5, 89, 46.5, 54.5, fc="#5cae5c", ec="k", lw=.8, zorder=3); ax.text(X(85.2), 56, "12 В", color="w", fontsize=7.5, ha="center", va="bottom", zorder=4)
# sockets
ax.add_patch(Circle((X(78), 23), 9.8, fc="#b9bec6", ec="k", lw=1.2, zorder=3)); ax.add_patch(Circle((X(78), 23), 6, fc="#555", ec="k", zorder=4))
ax.text(X(78), 23, "GX16", fontsize=6.5, ha="center", va="center", color="w", zorder=9)
rect(94.3, 108.5, 16.5, 25.5, fc="#333", ec="k", lw=1.2, zorder=4)
for y0, y1, z0, z1 in ((104, 108.5, 25.65, 28.15), (104, 108.5, 13.85, 16.35), (91.4, 93.9, 13.85, 28.15), (108.5, 110, 13.85, 28.15)):
    rect(y0, y1, z0, z1, fc="#3a6ea5", ec="none", zorder=3)
ax.text(X(101), 30, "гніздо 12 В DC-005\nв ложементі, під стяжку", fontsize=8, ha="center", va="bottom", zorder=5)
ax.annotate("штекер\nблока", xy=(X(110), 21), xytext=(X(121), 21), fontsize=8, ha="right", va="center", zorder=7,
            arrowprops=dict(arrowstyle="->", color="k", lw=1.5))
# wire port + ties
rect(81.5, 88.5, 38, 43, fc="w", ec="#3a6ea5", lw=1, zorder=3)
for y, z in ((55.25, 86.5), (64.75, 86.5)):
    rect(y - .9, y + .9, z - 2, z + 2, fc="w", ec="#3a6ea5", lw=.8, zorder=3)
for y, z in ((58, 36), (30, 28.5), (-19, 28.5)):
    for dz in (-2.5, 2.5):
        rect(y - 2, y + 2, z + dz - .9, z + dz + .9, fc="w", ec="#3a6ea5", lw=.8, zorder=5)
ax.text(X(72), 96, "стяжка джгута\nз башти", fontsize=8.5, ha="right", va="bottom", color="#a0742a")
for y in (36.5, 22.9, 9.7, -3.4, -18.0):
    rect(y - 2, y + 2, 81.1, 82.9, fc="w", ec="#3a6ea5", lw=.8, zorder=5)
    ax.plot([X(y), X(y)], [82, 95.2], color="#111", lw=2.6, zorder=7, solid_capstyle="butt")
ax.text(X(4), 97, "рейка за роз'ємами моторів: стяжка біля кожного", fontsize=8.5, ha="center", va="bottom", color="#3a6ea5")
def wire(pts, c, ls="-", lab=None, lw=2.2):
    ax.plot([X(p[0]) for p in pts], [p[1] for p in pts], color=c, ls=ls, lw=lw, zorder=6, solid_capstyle="round", label=lab)
wire([(97, 21), (91, 28), (85, 36), (85, 40.5), (85, 47)], "#d62728", lab="12 В: гніздо → клема плати серви (через вікно)")
wire([(97, 21), (92, 12), (66, 12), (58, 24), (58, 36), (46, 31), (30, 28.5), (-19, 28.5), (-30, 22), (-40, 26)], "#d62728", "--", "12 В: гніздо → POWER, перед крилом і за пластиною, три стяжки")
wire([(78, 23), (66, 42), (62, 78), (56, 97.5), (36, 97.5), (33, 90), (33, 84)], "#1f77b4", "--", "столик: GX16 → роз'єм E0 (замість мотора J4)")
wire([(75, 79), (75, 84), (62, 84), (52, 72), (46, 65)], "#2ca02c", lab="RX адаптера → IO1")
wire([(71, 79), (71, 82.5), (63.5, 82.5), (63.5, 46), (54, 27), (40, 19), (0, 19), (0, 28)], "#ff7f0e", lab="TX адаптера → RGB (GPIO24), + GND")
wire([(96, 80), (96, 92), (70, 99), (60, 104)], "#9467bd", lab="кабель серви → у джгут і вгору по руці")
wire([(60, 104), (56, 96.5), (36, 96.5), (30, 89.5), (-10, 89.5), (-10, 85)], "#7f7f7f", lab="дроти моторів J2, J3, J4: від джгута над верхнім вушком і вздовж рейки")
for y in (3.2, 29.5):
    wire([(y, 89.5), (y, 85)], "#7f7f7f")
wire([(-34, 22), (-34, 86), (-25, 91.5), (16.3, 91.5), (16.3, 85)], "#8c564b", lab="дріт мотора J1: знизу за правим краєм плати")
ax.annotate("", xy=(X(60), 112), xytext=(X(60), 104), arrowprops=dict(arrowstyle="->", color="#9467bd", lw=2))
ax.set_xlim(X(140), X(-64)); ax.set_ylim(-30, 118); ax.set_aspect("equal")
ax.set_title("Плати на задній стінці основи, вигляд ззаду; крило показано розгорнутим у площину пластини (мм)", fontsize=12)
ax.set_xlabel("ліворуч — бік послідовного порту                                   праворуч — USB і живлення")
ax.legend(loc="lower right", bbox_to_anchor=(1.0, 0.02), fontsize=8, framealpha=.95)
ax.set_xticks([]); ax.set_yticks([])
ax.plot([X(-60), X(-40)], [108, 108], color="k", lw=2); ax.text(X(-50), 109.5, "20 мм", fontsize=8, ha="center")
fig.tight_layout()
import os
fig.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "skr_plate_wing.png"))
