"""
check_nuts.py - puts an M3 nut (5.5 across flats, 2.4 thick; M2: 4.0 x 1.6 for the limit switches) on the screw axis of every nut pocket
and reports whether it fits there, whether it can get there from the pocket's opening, and whether
the pocket stops it turning. Run after the stage scripts:
    <FreeCAD.AppImage> freecadcmd cad/check_nuts.py
A line ending in <<<<< is a pocket to look at. The tie's four lines show 0.2 mm3: its slots stop
0.3 mm short of a nut corner; the ties are printed and work, so they stay as they are.
"""
import math, os, sys, FreeCAD as App, Part
C = os.path.dirname(os.path.abspath(next(a for a in sys.argv if a.endswith("check_nuts.py"))))
sys.path.insert(0, C)
import endstop_dims as ES
V = App.Vector
AX = {"x": V(1, 0, 0), "y": V(0, 1, 0), "z": V(0, 0, 1)}

def nut(c, axis, ang, af=5.5, t=2.4, tilt=0):
    R = af / 2 / math.cos(math.radians(30))
    pts = [V(R * math.cos(math.radians(60 * k + ang)), R * math.sin(math.radians(60 * k + ang)), -t / 2) for k in range(7)]
    n = Part.Face(Part.makePolygon(pts)).extrude(V(0, 0, t))
    if axis == "x":
        n.rotate(V(0, 0, 0), V(0, 1, 0), 90)
    elif axis == "y":
        n.rotate(V(0, 0, 0), V(1, 0, 0), 90)
    if tilt:
        n.rotate(V(0, 0, 0), V(0, 1, 0), tilt)
    n.translate(c)
    return n

def check(tag, part, c, axis, ins, travel=14, tilt=0, af=5.5, t=2.4):
    """nut on the screw axis at c (axis = thread direction), ins = direction it is pushed in from"""
    mk = lambda c, axis, a, tilt=0: nut(c, axis, a, af, t, tilt)   # noqa: E731
    vols = [(part.common(mk(c, axis, a, tilt=tilt)).Volume, a) for a in range(0, 60, 5)]
    vmin, abest = min(vols)
    spins = max(vols)[0] < 0.01
    path = 0.0
    if vmin < 0.01:
        d = V(*ins); d.normalize()
        path = max(part.common(mk(c + d * (-k * 0.5), axis, abest, tilt=tilt)).Volume for k in range(1, int(travel * 2)))
    ok = vmin < 0.01 and path < 0.01 and not spins
    print("NUT %-34s seat %s  way in %s  held %s   %s" % (
        tag, "ok" if vmin < 0.01 else "BLOCKED %.1f mm3" % vmin,
        "ok" if path < 0.01 else "BLOCKED %.1f mm3" % path, "no - SPINS" if spins else "yes", "" if ok else "<<<<<"))

def axis_point(doc, hole, pocket):
    b = doc.getObject(hole).Shape.common(doc.getObject(pocket).Shape).BoundBox
    return V((b.XMin + b.XMax) / 2, (b.YMin + b.YMax) / 2, (b.ZMin + b.ZMax) / 2), doc.getObject(pocket).Shape.BoundBox

docs = {n: App.openDocument("%s/%s.FCStd" % (C, n)) for n in ("pg27", "base", "turret", "upper_arm", "forearm", "tools", "limits")}
fa, tl, lim, ua = docs["forearm"], docs["tools"], docs["limits"], docs["upper_arm"]

# J1 hub: the grub nut and the 3 flange nuts all go in from below (thread along x / z)
tu = docs["turret"]; tq = tu.getObject("Params"); hub = tu.getObject("J1Hub").Shape
check("J1 hub grub", hub, V(tq.grub_nut_x.Value + tq.nut_t.Value / 2, 0, tq.grub_z.Value), "x", (0, 0, 1))
hz = tq.bear_top.Value - tq.hub_nut_top.Value - tq.nut_t.Value / 2
for k in range(3):
    a = math.radians(90 + 120 * k)
    check("J1 hub flange %d" % k, hub, V(tq.hub_scr_r.Value * math.cos(a), tq.hub_scr_r.Value * math.sin(a), hz), "z",
          (0, 0, 1), travel=8)

# forearm: grub nut slots (thread along z; pushed in along y from the open face)
for tag, part, h, p, tilt in (("forearm elbow grub +y", "Forearm", "FA_Grub0_H", "FA_Grub0_N", 0),
                              ("forearm elbow grub -y", "Forearm", "FA_Grub1_H", "FA_Grub1_N", 0)):
    c, pb = axis_point(fa, h, p)
    sh = fa.getObject(part).Shape
    opn = 1 if abs(pb.YMax - c.y) > abs(pb.YMin - c.y) else -1
    print("    %s: slot x %.2f wide, z %.2f thick, y %.2f..%.2f, screw axis y %.2f" % (tag, pb.XLength, pb.ZLength, pb.YMin, pb.YMax, c.y))
    check(tag, sh, c, "z", (0, -opn, 0), tilt=tilt)
# wrist fork: the two clamp screws' nut pockets (thread along x; dropped in from above). Also how much plastic is
# left round each pocket: behind the nut (what the screw pulls on), under it, beyond it at the boss's end, and
# between it and the bore.
fk = fa.getObject("WristFork").Shape
for tag, h, p in (("wrist fork clamp -y", "FK_Grub0_H", "FK_Grub0_N"), ("wrist fork clamp +y", "FK_Grub1_H", "FK_Grub1_N")):
    c, pb = axis_point(fa, h, p)
    def solid(a, d, far=40.0):
        """length of plastic from point a along d before the first gap"""
        ray = Part.makeLine(a, a + d * far).common(fk)
        ends = sorted((e.valueAt(e.FirstParameter) - a).Length for e in ray.Edges) and \
            sorted(((e.valueAt(e.FirstParameter) - a).Length, (e.valueAt(e.LastParameter) - a).Length) for e in ray.Edges)
        return ends[0][1] if ends and ends[0][0] < 0.02 else 0.0
    out = 1 if c.y > 0 else -1
    walls = (solid(V(pb.XMin, c.y, 0.0 + 2.0), V(-1, 0, 0)), solid(V(c.x, c.y, pb.ZMin), V(0, 0, -1)),
             solid(V(c.x, pb.YMax if out > 0 else pb.YMin, 0), V(0, out, 0)), solid(V(pb.XMax, c.y, 2.0), V(1, 0, 0)))
    print("    %s: pocket x %.2f thick, y %.2f wide, floor %.2f under the screw axis; walls: behind %.2f, under %.2f, "
          "boss end %.2f, to the bore %.2f" % (tag, pb.XLength, pb.YLength, -pb.ZMin, *walls))
    check(tag, fk, c, "x", (0, 0, -1))
# wrist fork: the four tool screws' nuts in the bridge (thread along z; pushed in from the fork's two sides, under the cheeks)
fq = fa.getObject("Params")
for k in range(4):
    c, pb = axis_point(fa, "FK_ToolHole%d" % k, "FK_ToolNut%d" % k)
    out = 1 if c.y > 0 else -1
    if k == 0:
        print("    fork tool nut: slot x %.2f wide, z %.2f high, |y| %.2f..%.2f; bridge under it %.2f, over it %.2f" % (
            pb.XLength, pb.ZLength, pb.YMin, fq.fk_in.Value + fq.fk_t.Value, pb.ZMin + fq.fk_drop.Value,
            -fq.fk_drop.Value + fq.fk_bridge_t.Value - pb.ZMax))
    check("wrist fork tool nut %d (x %.0f, y %+.0f)" % (k, c.x, c.y), fk, V(c.x, c.y, pb.ZMin + 1.2 + 0.05), "z", (0, -out, 0), travel=12)
# tool flanges
for tag, part, h, p, ax in (("flange_z grub", "FlangeZ", "FZ_Grub", "FZ_Nut", "x"), ("flange_y grub", "FlangeY", "FY_Grub", "FY_Nut", "x")):
    c, pb = axis_point(tl, h, p)
    sh = tl.getObject(part).Shape
    ext = {"y": (pb.YMin, pb.YMax, c.y), "z": (pb.ZMin, pb.ZMax, c.z)}
    k, (lo, hi, cc) = max(ext.items(), key=lambda kv: kv[1][1] - kv[1][0])
    opn = 1 if hi - cc > cc - lo else -1
    d = (0, -opn, 0) if k == "y" else (0, 0, -opn)
    print("    %s: slot %.2f x %.2f x %.2f, opens along %s%s" % (tag, pb.XLength, pb.YLength, pb.ZLength, "+" if opn > 0 else "-", k))
    check(tag, sh, c, ax, d)
# upper arm: the ties (printed already - for reference)
for k in range(1):
    s = ua.getObject("Spacer%d" % k).Shape
    for j, z in enumerate((8, -8)):
        for t in ("P", "N"):
            c, pb = axis_point(ua, "TieHole%d_%d" % (k, j), "TieNut%d_%d%s" % (k, j, t))
            check("tie nut %s%d" % (t, j), s, c, "y", (0, 0, -1 if z > 0 else 1))
# limits: positions from the same numbers limits.py uses
tp = docs["turret"].getObject("Params"); bp = docs["base"].getObject("Params")
TOP, SH_Z = tp.plate_top.Value, tp.shoulder_z.Value
HR, BODY_H = bp.body_od.Value / 2, bp.body_h.Value
M2 = dict(af=ES.M2_NUT_AF, t=ES.M2_NUT_T)
M25 = dict(af=ES.PLATE_NUT_AF, t=ES.PLATE_NUT_T)   # J2/J3 seats
X0 = -(ES.ROLLER_XR + ES.ROLLER_X)
Y2, Y3 = ES.J2_FACE - ES.PRESS_TOP, ES.J3_FACE + ES.PRESS_TOP
MIR = Y2 + Y3
plate = lim.getObject("LimitPlate").Shape
# J2/J3: closed tracks in the floor (limits.py NUT_FLOOR / NUT_ROOF / NUT_BAY): the nut is dropped into the bay in
# front of the seat from above, then pushed back under the seat
zc = TOP + ES.PLATE_NUT_ROOF - ES.PLATE_NUT_T / 2     # the nut pulled up to the roof
YF, BAY = Y2 + 0.3, ES.PLATE_NUT_BAY              # the seat's front face (J2 frame) and the bay beyond it
for hx, hy in ES.SW_HOLES:
    x = hx + X0
    check("limit_plate J2 bay %g" % hx, plate, V(x + ES.J2_SW_DX, YF + BAY / 2, zc), "z", (0, 0, -1), travel=4, **M25)
    check("limit_plate J3 bay %g" % hx, plate, V(-x, MIR - (YF + BAY / 2), zc), "z", (0, 0, -1), travel=4, **M25)
    for adj in (-ES.ADJ_OUT, 0, ES.ADJ_IN):
        y = Y2 + hy + adj
        run = YF + BAY / 2 - y           # from the bay's middle back to here
        check("limit_plate J2 hole %g adj %+g" % (hx, adj), plate, V(x + ES.J2_SW_DX, y, zc), "z", (0, -1, 0), travel=run, **M25)
        check("limit_plate J3 hole %g adj %+g" % (hx, adj), plate, V(-x, MIR - y, zc), "z", (0, 1, 0), travel=run, **M25)
FX = -(ES.J1_FLAG_R[0] + ES.J1_FLAG_R[1]) / 2
check("limit_plate flag nut (under arm)", plate, V(FX, 0, TOP + 1.4), "z", (0, 0, 1))
cf, cr = lim.getObject("LimitCollarFront").Shape, lim.getObject("LimitCollarRear").Shape
WALL = ES.M2_LEN - ES.SW_T - ES.M2_NUT_T
Y0 = -ES.ROLLER_X + ES.J1_ROLLER_OFF
for hx, hy in ES.SW_HOLES:
    for adj in (-ES.ADJ, 0, ES.ADJ):
        check("collar front hole %g adj %+g" % (hx, adj), cf, V(ES.J1_SEAT_X - WALL - ES.M2_NUT_T / 2, Y0 + hx, ES.J1_EDGE + hy + adj),
              "x", (0, 0, -1), **M2)
CZ1 = BODY_H - 1.0; CZ0 = CZ1 - ES.J1_COLLAR_H
for sg in (1, -1):
    for z in ES.J1_COLLAR_SCR_Z:
        check("collar rear ear %+d z %g" % (sg, z), cr, V(-5.2 - 1.3, sg * (HR + 8.5), z), "x", (1, 0, 0), travel=6)
    check("collar rear SKR pad %+d" % sg, cr, V(-ES.SKR_PAD_X + 4.7, sg * ES.SKR_SCR_Y, ES.SKR_SCR_Z), "x", (0, 0, -1), travel=10)
