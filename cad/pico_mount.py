"""
pico_mount.py - bracket for the WiFi bridge (Raspberry Pi Pico W, bridge/) on the back of the base.

Builds cad/pico_mount.FCStd and the print file
  pico_bracket.stl/.step - a foot on the upper ear of the wing (electronics.py), an arm, and a tray plate the
                           Pico W lies on, parallel to the SKR Pico and 12 mm outside its tallest parts.
Print it lying on the tray's outer face (the Pico's side), arm upright, the foot leaning at 45 deg: no supports.

Where it hangs (the user, 2027-01-01: on one or two of the four screws that join the two sections): on the two
M3 screws of the wing's upper ear. Nothing printed is changed; the two M3x10 there give way to 2x M3x12, which
go through the foot (2 mm under their heads, the heads sunk in it), the ear and into the same nuts in the board
plate's ramp. The nuts lie 1.2 and 3.8 deep in the ramp and the hole is 7 deep: an M3x12 goes 6.0 in.

The Pico W cannot stand upright there: 51 mm of board and about 35 of plug and cable relief do not fit between
the table and the turret. So it lies along the SKR Pico, USB end to the right seen from behind, where the SKR's
own USB-C plug is - the cable between the two makes its turn there, whatever its length.
It has pin headers soldered on, pins down. They go through two slots in the tray, which is all that sets the
board's place; the header strips rest on the tray. Component side out: LED and BOOTSEL stay reachable.
Power is a 2-pin Dupont housing on pins 39 (VSYS) and 38 (GND) from the SKR's SERVOS header (+5V, GND): a
window in the tray lets the housing through to the header, so it and its wires are between the tray and the SKR.
A zip tie round tray and board over the RP2040, in notches of the tray's edges, holds the board down; a
second pair of notches at the tray's free left end is for the spare length of the USB cable.

Fitting:
  1. On the table: Pico W onto the tray, pins through the slots; Dupont onto pins 39/38 from the tray's other
     side (red to 39, the second pin from the USB end; GND to 38); zip tie round both at the notches.
  2. Take out the two M3x10 of the wing's upper ear (the wing stays on its lower ear and its key), foot onto the
     ear, 2x M3x12 cap heads through the foot, screwdriver from behind and to the left as before.
  3. JST to SERVOS, micro-USB into the Pico W, USB-C into the SKR Pico, spare cable tied at the left notches.

Not measured, taken from the model or from photos: the SKR's parts near the Dupont (motor headers, capacitors),
the plug's length (35 with its relief), the cable's length. On the arm the board plate sits about 3 mm lower
than in the model (electronics.py), which only adds room under the turret.
Needs electronics, base, turret, limits and pg27 .FCStd in the same folder.

Run headless:
    <FreeCAD.AppImage> freecadcmd cad/pico_mount.py --pass cad/pico_mount.FCStd
"""

import math
import os
import sys

import FreeCAD as App
import Part
import Import
import Mesh

out = os.path.abspath(next(a for a in sys.argv if a.endswith(".FCStd")))
here = os.path.dirname(out)
sys.path.insert(0, here)
import endstop_dims as ES  # noqa: E402

for f in ("pg27", "base", "turret", "upper_arm", "limits", "electronics"):
    App.openDocument(os.path.join(here, f + ".FCStd"))
pgd, bas, tur, lim, ele = (App.getDocument(n) for n in ("pg27", "base", "turret", "limits", "electronics"))
doc = App.newDocument("PicoMount")
doc.saveAs(out)
V = App.Vector

# --- as in electronics.py (the parts there are printed: these are copies, checked below against its shapes) ---
PAD_X, PL_T = ES.SKR_PAD_X, 4.0
BEND_Y, BEND_A = 52.0, 45.0
LAP, LAP_T = 17.5, (4.5, 11.0)           # the ear's length back from the bend line, its two screws
EAR_Z = (80.5, 94.0)                     # the upper ear
N3_T, LAP_NUT_S, LAP_HOLE = 2.4, (1.2, 3.8), 7.0   # nuts in the ramp: depth under its face; the hole's depth
B_L, PCB_Z1 = 85.0, 80.0
x_f = -(PAD_X + PL_T + 5.0) - 1.6        # the SKR's component face, x = -72.6
xp0 = -PAD_X - PL_T                      # the board plate's back face, the wing's front face in the flat layout
wx0 = xp0 - PL_T                         # the wing's back face in the flat layout: the ear's outer face
EAR_SCR_Z = sum(EAR_Z) / 2

# --- the Pico W (Raspberry Pi's drawing) and what is plugged into it ---
P_L, P_W, P_T = 51.0, 21.0, 1.6
ROW = 17.78 / 2                          # pin rows from the centre line
PIN0, PITCH, NPIN = 1.37, 2.54, 20       # first pin from the USB end
HDR_H, PIN_L = 2.5, 6.0                  # header strip under the PCB, pins past it
TOP_H = 3.5                              # tallest part over the PCB (margin over the USB socket's 2.7)
DUP_PINS = (1, 2)                        # pins 39 and 38: second and third of the lower row from the USB end
DUP_L, DUP_W = 14.0, 2.54                # Dupont housing
DUP_BEND = 5.0                           # its wires turn within this
PLUG_L, PLUG_W, PLUG_T = 35.0, 11.0, 7.5   # micro-USB plug with its relief (photo), straight

# --- placement (world = base frame; +y is left seen from behind, components of the SKR towards -x) ---
TR_T = 2.0
TR_X = -100.0                            # the tray's outer face: the Dupont's end is then at -86, outside the
                                         # 13 mm the SKR's tallest parts take (x -85.6) and 6.4 from the motor headers
P_ZC = 82.5                              # the Pico's centre line
P_YU = -16.0                             # its USB end
TR_Z = (69.0, 94.0)                      # top level with the wing's tab and the rail, 4 under the turret
ARM_Y = (43.0, 46.0)                     # the arm: left of the SKR's edge (y 42.5) and of the 13 mm its parts are
                                         # given, right of the far screw's head and the screwdriver on it
ARM_X1 = -81.5                           # ... 0.9 outside the plugs on the SKR's left edge, 0.6 off the ear's face
TR_Y = (P_YU - 2.0, ARM_Y[1])
RIB_H, RIB_Z = 4.0, ((TR_Z[0], TR_Z[0] + 2.0), (TR_Z[1] - 1.4, TR_Z[1]))   # ribs on the inner side; they also
                                                                            # cover the pins' ends
FOOT_T, SEAT = 4.0, 2.0                  # foot; plastic under the screws' heads
FOOT_EXT = 3.0                           # the foot goes this far past the ear's tip, into the arm
CB_D, SCR_CLR = 6.5, 3.4
SCR_L = 12.0
SLOT_W, SLOT_END = 1.6, 1.0              # pin slots: 0.64 pins, 0.47 of each strip's edge left to rest on
WIN_CLR = 0.35
TIE_W, TIE_D = 3.2, 1.0                  # notches for a 2.5 zip tie
TIE_Y = (P_YU + 25.0, 39.0)              # over the RP2040; on the free end for the spare cable


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl_x(r, x0, x1, y, z):
    return Part.makeCylinder(r, x1 - x0, V(x0, y, z), V(1, 0, 0))


def to_w(shape):
    """From the wing's flat layout into place, as in electronics.py."""
    s = shape.copy()
    s.rotate(V(xp0, BEND_Y, 0), V(0, 0, 1), -BEND_A)
    return s


def show(name, shape, label, vis=True):
    o = doc.addObject("Part::Feature", name)
    o.Shape, o.Label, o.Visibility = shape, label, vis
    return o


# ---------------------------------------------------------------- bracket ---
xi = TR_X + TR_T                                            # the tray's inner face
scr_y = [BEND_Y - t for t in LAP_T]
foot = to_w(box(wx0 - FOOT_T, wx0, BEND_Y - LAP - FOOT_EXT, BEND_Y - 0.5, *EAR_Z))
arm = box(xi - 0.01, ARM_X1, ARM_Y[0], ARM_Y[1], *TR_Z)
tray = box(TR_X, xi, TR_Y[0], TR_Y[1], *TR_Z)
ribs = [box(xi - 0.01, xi + RIB_H, TR_Y[0], TR_Y[1], z0, z1) for z0, z1 in RIB_Z]
bracket = tray.fuse([arm, foot] + ribs)
z_rows = (P_ZC - ROW, P_ZC + ROW)                           # lower row: pins 40..21, VSYS and GND at the USB end
cuts = [box(TR_X - 1, xi + 1, P_YU + PIN0 - SLOT_END, P_YU + PIN0 + (NPIN - 1) * PITCH + SLOT_END,
            z - SLOT_W / 2, z + SLOT_W / 2) for z in z_rows]
dup_y = [P_YU + PIN0 + k * PITCH for k in DUP_PINS]
cuts.append(box(TR_X - 1, xi + 1, min(dup_y) - PITCH / 2 - WIN_CLR, max(dup_y) + PITCH / 2 + WIN_CLR,
                z_rows[0] - DUP_W / 2 - WIN_CLR, z_rows[0] + DUP_W / 2 + WIN_CLR))
for y in TIE_Y:
    cuts += [box(TR_X - 1, xi + RIB_H + 1, y - TIE_W / 2, y + TIE_W / 2, TR_Z[0] - 1, TR_Z[0] + TIE_D),
             box(TR_X - 1, xi + RIB_H + 1, y - TIE_W / 2, y + TIE_W / 2, TR_Z[1] - TIE_D, TR_Z[1] + 1)]
for y in scr_y:
    cuts += [to_w(cyl_x(SCR_CLR / 2, wx0 - FOOT_T - 1, wx0 + 1, y, EAR_SCR_Z)),
             to_w(cyl_x(CB_D / 2, wx0 - FOOT_T - 6, wx0 - SEAT, y, EAR_SCR_Z))]
bracket = bracket.cut(cuts[0].fuse(cuts[1:])).removeSplitter()
br = show("PicoBracket", bracket, "Pico W bracket (print): foot on the wing's upper ear, 2x M3x12 into the nuts in the board plate's ramp")

# the two screws: cap heads sunk in the foot, through the ear, into the ramp
screws = to_w(Part.makeCompound([cyl_x(2.75, wx0 - SEAT - 3.0, wx0 - SEAT, y, EAR_SCR_Z)
                                 .fuse(cyl_x(1.5, wx0 - SEAT - 0.01, wx0 - SEAT + SCR_L, y, EAR_SCR_Z)) for y in scr_y]))
show("BracketScrews", screws, "2x M3x12 cap head: bracket and wing to the board plate (in place of two M3x10)")
driver = to_w(Part.makeCompound([cyl_x(3.0, wx0 - SEAT - 80.0, wx0 - SEAT - 3.0, y, EAR_SCR_Z) for y in scr_y]))

# ---------------------------------------------------------------- the Pico W (dummy) ---
xh = TR_X                                                   # header strips lie on the tray's outer face
xb = xh - HDR_H                                             # the PCB's underside
xt = xb - P_T                                               # its top
py0, py1 = P_YU, P_YU + P_L


def pbox(u0, u1, w0, w1, h):
    """On the PCB's top: u from the USB end, w across from the centre line (+ up), h high."""
    return box(xt - h, xt, py0 + u0, py0 + u1, P_ZC + w0, P_ZC + w1)


pcb = box(xt, xb, py0, py1, P_ZC - P_W / 2, P_ZC + P_W / 2)
strips = [box(xb, xh, py0 + PIN0 - PITCH / 2, py0 + PIN0 + (NPIN - 0.5) * PITCH, z - PITCH / 2, z + PITCH / 2) for z in z_rows]
pins = [box(xh, xh + PIN_L, py0 + PIN0 + k * PITCH - 0.32, py0 + PIN0 + k * PITCH + 0.32, z - 0.32, z + 0.32)
        for z in z_rows for k in range(NPIN)]
parts = [pbox(-1.3, 4.5, -4.0, 4.0, 2.7),                   # micro-USB socket
         pbox(10.0, 14.5, -2.2, 2.2, 2.0),                  # BOOTSEL
         pbox(21.5, 28.5, -3.5, 3.5, 0.9),                  # RP2040
         pbox(33.0, 45.5, -5.0, 5.0, 2.2)]                  # radio can; the aerial is the board's last 5 mm
pico = Part.makeCompound([pcb] + strips + pins + parts)
show("PicoW", pico, "Raspberry Pi Pico W with pin headers (bought), dummy")
dupont = box(xh, xh + DUP_L, min(dup_y) - PITCH / 2, max(dup_y) + PITCH / 2, z_rows[0] - DUP_W / 2, z_rows[0] + DUP_W / 2)
xu = xt - 1.4                                               # the USB socket's axis
plug = box(xu - PLUG_T / 2, xu + PLUG_T / 2, py0 - 1.3 - PLUG_L, py0 - 1.3, P_ZC - PLUG_W / 2, P_ZC + PLUG_W / 2)
show("PicoPlugs", Part.makeCompound([dupont, plug]), "Dupont 2-pin on VSYS/GND and the micro-USB plug, dummies")
pkeep = Part.makeCompound([
    box(xt - TOP_H, xt, py0, py1, P_ZC - P_W / 2, P_ZC + P_W / 2),                       # parts over the PCB
    plug,
])
show("PicoKeepOut", pkeep, "Pico W: room for its parts and the USB plug (check only)", vis=False)
# the Dupont's wires turning towards the SERVOS header. This is inside the 13 mm that electronics.py gives the
# SKR's parts over the whole board (its screw terminals are that tall, at the other end); here the parts are the
# motor headers, the capacitors and a heatsink, so it is checked against those
wires = box(xh + DUP_L, xh + DUP_L + DUP_BEND, dupont.BoundBox.YMin, dupont.BoundBox.YMax,
            dupont.BoundBox.ZMin, dupont.BoundBox.ZMax)
show("DupontWires", wires, "Dupont: room for its wires to turn (check only)", vis=False)

doc.recompute()
doc.save()


def export(shape, stem, rot=None):
    s = shape.copy()
    if rot:
        s.rotate(V(0, 0, 0), rot[0], rot[1])
    s.translate(V(0, 0, -min(p.z for p in s.tessellate(0.05)[0])))
    Import.export([Part.show(s, stem)], os.path.join(here, stem + ".step"))
    m = Mesh.Mesh()
    m.addFacets(s.tessellate(0.05))
    m.write(os.path.join(here, stem + ".stl"))
    doc.removeObject(stem)
    return s


printed = export(bracket, "pico_bracket", (V(0, 1, 0), -90))    # the tray's outer face on the bed, arm and foot up
print(f"{br.Name} vol {bracket.Volume / 1000:.2f} cm3 valid {bracket.isValid()} solids {len(bracket.Solids)} "
      f"print box {printed.BoundBox.XLength:.1f} x {printed.BoundBox.YLength:.1f} x {printed.BoundBox.ZLength:.1f}")

# ---------------------------------------------------------------- checks ---
E = {n: ele.getObject(n).Shape for n in ("SkrPlate", "ServoWing", "SkrPico", "SkrKeepOut", "ServoAdapter",
                                         "ServoAdapterKeepOut", "TableSocket", "PowerSocket", "SocketKeepOut",
                                         "WingNuts", "WingScrews")}
wing, plate = E["ServoWing"], E["SkrPlate"]
ear = to_w(box(wx0, xp0, BEND_Y - LAP, BEND_Y, *EAR_Z))
print(f"the copied numbers against electronics.FCStd: ear inside the wing {ear.common(wing).Volume / ear.Volume:.3f} (1 = all of it), "
      f"old screws' heads on the ear where the new ones go: {E['WingScrews'].common(screws).Volume:.0f} mm3 shared")
print(f"foot on the ear: {bracket.distToShape(wing)[0]:.2f} mm, common {bracket.common(wing).Volume:.2f} mm3; "
      f"to the board plate {bracket.distToShape(plate)[0]:.2f} mm")
nut_full = 2 * math.pi * 1.5 ** 2 * N3_T
print(f"screws: in the bracket {screws.common(bracket).Volume:.2f} mm3, in the wing and plate "
      f"{screws.common(wing).Volume + screws.common(plate).Volume:.2f} mm3, in their nuts {screws.common(E['WingNuts']).Volume:.0f} mm3 "
      f"(full: {nut_full:.0f}); {SCR_L - SEAT - PL_T:.1f} into a hole {LAP_HOLE:.1f} deep; nuts end {LAP_NUT_S[0] + N3_T:.1f} and {LAP_NUT_S[1] + N3_T:.1f} in")
print(f"screwdriver on the two screws: to the arm and the tray {driver.distToShape(arm.fuse(tray))[0]:.1f} mm, to the Pico and its plugs "
      f"{min(driver.distToShape(s)[0] for s in (pico, pkeep, dupont)):.1f} mm, to the wing {driver.distToShape(wing)[0]:.1f} mm")
mine = {"PicoBracket": bracket, "PicoW": pico, "Dupont": dupont, "PicoKeepOut": pkeep, "DupontWires": wires}
print("static fit:")
bad = 0
pairs = [(a, b, s) for a in mine for b, s in E.items()
         if b not in ("WingNuts", "WingScrews") and (a, b) != ("DupontWires", "SkrKeepOut")]
pairs += [("PicoBracket", "PicoW", pico), ("PicoBracket", "Dupont", dupont), ("PicoBracket", "PicoKeepOut", pkeep)]
for a, b, s in pairs:
    v = mine[a].common(s).Volume
    if v > 0.01:
        bad += 1
        print(f"  overlap {a} x {b}: {v:.1f} mm3")
if not bad:
    print("  none")
print("gaps: " + ", ".join(f"{a} to {b} {mine[a].distToShape(E[b])[0]:.1f}" for a, b in (
    ("PicoBracket", "SkrPico"), ("PicoBracket", "SkrKeepOut"), ("Dupont", "SkrPico"), ("Dupont", "SkrKeepOut"),
    ("DupontWires", "SkrPico"), ("PicoKeepOut", "SkrKeepOut"), ("PicoBracket", "ServoAdapterKeepOut"),
    ("PicoBracket", "SocketKeepOut"))) + " mm")
print(f"Pico on the tray: strips to the tray {Part.makeCompound(strips).distToShape(bracket)[0]:.2f} mm, "
      f"pins in the slots: overlap {Part.makeCompound(pins).common(bracket).Volume:.2f} mm3, "
      f"side play {SLOT_W / 2 - 0.32:.2f}, end play {SLOT_END - 0.32:.2f} mm; "
      f"pins end {xh + PIN_L - xi:.1f} past the tray, ribs {RIB_H:.1f}")
far = {k: max(math.hypot(p.Point.x, p.Point.y) for p in s.Vertexes) for k, s in mine.items()}
print("farthest from the J1 axis: " + ", ".join(f"{k} {v:.0f}" for k, v in far.items()) + " mm (the wing with its adapter: 115)")
print(f"top of the bracket z {bracket.BoundBox.ZMax:.1f}, of the Pico {pico.BoundBox.ZMax:.1f}; the rail and the tab end at 94.0")

# overhangs as it is printed: faces that look down more steeply than 45 deg, off the bed
pts, tris = printed.tessellate(0.1)
over = flat = 0.0
for a, b, c in tris:
    n = (pts[b] - pts[a]).cross(pts[c] - pts[a])
    area = n.Length / 2
    if area < 1e-9:
        continue
    nz = n.z / n.Length
    zmin = min(pts[a].z, pts[b].z, pts[c].z)
    if zmin > 0.05 and nz < -0.72:
        over += area
        if nz < -0.99:
            flat += area
print(f"print: faces looking down steeper than 45 deg, off the bed: {over:.1f} mm2 (level ones: {flat:.1f} mm2)")

# the turret a full turn, as in electronics.py
onturret = [tur.getObject("TurretBody").Shape, tur.getObject("J1HubScrews").Shape] + \
    [lim.getObject(n).Shape for n in ("LimitPlate", "LimitFlag", "EndstopJ2", "EndstopJ3")]
for n in ("J2_Motor", "J3_Motor"):
    body = pgd.getObject("Motor_NEMA17").Shape.fuse([pgd.getObject(k).Shape for k in ("Flange", "Gearbox")])
    body.Placement = tur.getObject(n).Placement.multiply(body.Placement)
    onturret.append(body)
onturret = Part.makeCompound(onturret)
allmine = Part.makeCompound(list(mine.values()))
near = (99.0, None)
hit = {}
for i in range(72):
    ang = -180 + 5 * i
    mv = onturret.copy()
    mv.rotate(V(0, 0, 0), V(0, 0, 1), ang)
    for a, s in mine.items():
        v = mv.common(s).Volume
        if v > 0.01 and v > hit.get(a, (0, 0))[0]:
            hit[a] = (v, ang)
    d = mv.distToShape(allmine)[0]
    if d < near[0]:
        near = (d, ang)
print("J1 sweep (turret, its brackets, flag and motors a full turn):")
for a, (v, ang) in hit.items():
    print(f"  {a}: {v:.1f} mm3 at J1={ang}")
if not hit:
    print(f"  none; nearest {near[0]:.2f} mm at J1={near[1]}")
