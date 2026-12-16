"""
scanner.py - the 3D scanner on the arm: a Creality CR-Scan Raptor tilted by the ST3215 at the wrist.

The scanner takes the place of J4: its mount bolts under the wrist fork on the four screws the J4 brackets
use (nuts in the fork's side slots), and J4's driver is then free for the turntable (the GX16 socket on the base, electronics.py). The arm
carries the scanner round the object, the servo sets how steeply it looks down (M101 Q<angle>).

Two of the three parts are the user's own, made for his turntable rig (rotary-pico,
freecad/cr_servoSTS3215.FCStd) and already printed there:
  scan_clasp - the springy clasp round the scanner's waist, its two ears on the servo's two horns. Used as it
               is: cad/scan_clasp.step is that body, untouched. The jaws, the ears and the distances to the
               servo are the part he spent the most time on.
  the cup    - the servo's seat in his servoHolder: the tail of the servo in a cup open below, screws through
               the cup's walls into the servo's case. Copied here feature for feature (CUP_* below).
  scan_mount - new: that cup under a plate that fits the fork (4x M3 on 24 x 14) instead of the rig's
               carriage (4x M5). The servo lies under the fork, tail towards the arm.

Frames. The parts are built in the user's model frame, "u": Y along the scanner and along the servo axis,
the axis at x = 0, z = AX_Z, the servo's tail on +x, the scanner under the axis with its glass on -z.
to_arm() turns that half a turn about the vertical and puts the axis at (A_X, 0, A_Z) in the wrist fork's
frame (forearm.FCStd: origin on the wrist axle, X forward, Z up; the fork stays level).
Tilt: 0 = the scanner looks straight down, 90 = straight forward. Positive tilt swings it away from the
servo's tail, the only way the clasp can go round the servo.

Fitting:
  1. Four M3 nuts into the fork's side slots, pushed in with a screwdriver until they are over the holes.
     Mount under the fork: 4x M3x10 cap heads from below, through the cup, into those nuts.
  2. Servo into the clasp, as on the rig: the ears over the two horns, the horn screws.
  3. Servo with the clasp up into the cup from below, the screws through the cup's walls into its case.
  4. The servo's lead out through the window in the cup's wall (+y on the arm) and back along the forearm.

Run headless (needs the other models next to it):
    <FreeCAD.AppImage> freecadcmd cad/scanner.py --pass cad/scanner.FCStd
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
import raptor_dims as RD   # noqa: E402

for f in ("pg27", "base", "turret", "upper_arm", "forearm", "limits", "electronics"):
    App.openDocument(os.path.join(here, f + ".FCStd"))
pgd, tur, uad, fad, eld = (App.getDocument(n) for n in ("pg27", "turret", "upper_arm", "forearm", "electronics"))
doc = App.newDocument("Scanner")
doc.saveAs(out)
V = App.Vector
fp = fad.getObject("Params")

# ---- the user's frame ----
AX_Z = RD.AXIS_Z                         # servo axis: 17 over the scanner's back
# ST3215 (Feetech's figures: 45.2 x 24.7 across the axis, 35 along it with both horns)
SV_L, SV_H = 45.2, 24.7
SV_NOSE = 10.2                           # from the axis to the short end of the case: not measured, from the usual
                                         # servo layout; the cup's pocket would let it be 8.2
SV_CASE_Y = 16.0                         # the case's two horn faces (the cup's pocket)
HORN_R, HORN_Y = 10.0, 17.7              # the horn discs, out to the ears' inner faces

# the cup of the user's servoHolder, feature for feature
CUP_X, CUP_Y, CUP_Z = (7.0, 39.0), 19.0, (43.0, 71.0)
POCKET_X1, POCKET_Z1 = 37.0, 68.0        # the servo pocket: open below and at the front, |y| < SV_CASE_Y
GROOVE = (14.5, 17.5, 48.0, 63.0)        # +y wall, the whole pocket's length: y0, y1, z0, z1
EAR_SLOT = (17.4, 17.0)                  # both walls thinned to |y| < 17.4 as far back as x = 17: the ears turn there
RECESS = (17.5, 32.5, 18.0, 45.0, 66.0)  # -y wall: x0, x1, out to |y|, z0, z1
SCREW_R = 1.15                           # the screws into the servo's case, through the walls
SCREWS_P = [(x, z) for x in (10.5, 31.5) for z in (45.15, 66.15)]     # +y wall
SCREWS_N = [(x, z) for x in (10.3, 34.8) for z in (45.15, 66.15)]     # -y wall
HORN_HOLE = (2.0, 55.65, 10.5)           # through both walls: x, z, r
WIRE = [(13.3, 45.0), (19.8, 45.0), (19.8, 64.0), (15.2, 64.0), (13.3, 62.9)]   # window in the -y wall (x, z)
FRONT_CUT = (20.0, 63.0)                 # nothing in front of x = 20 under z = 63: the horns and the ears

# ---- the new part of the mount ----
PL_T = 5.0                               # plate over the cup, as on the rig
PL_X = (0.0, 44.0)                       # = the fork's bridge; the rig's plate came 6 further forward and was 60 wide
M3_CLEAR, M3_HEAD_D, M3_HEAD_H = 3.4, 6.5, 3.2
SCR_IN = 3.0                             # the fork screws stand this far in from the pocket's two ends: 24 + 2 x 3 = its 30.
                                         # The 6.5 head recesses so run 0.25 out of the roof's front edge and into the back
                                         # wall's top. (At 6.0 they only touched the front face: 14 open edges in the STL.)
M3_LEN = 10.0

# ---- where it sits on the fork ----
ins = sorted({(round(o.Shape.BoundBox.Center.x, 2), round(o.Shape.BoundBox.Center.y, 2))
              for o in fad.Objects if o.Name.startswith("FK_ToolHole")})
INS_X = sorted({x for x, _ in ins})      # 10, 34
INS_Y = max(y for _, y in ins)           # 7
NUT_Z = (fp.tool_nut_z.Value, fp.tool_nut_z.Value + 2.4)   # the nuts in the fork's bridge, above its under face
BR_Z = -fp.fk_drop.Value                 # the bridge's under face
# The four fork screws have to come up inside the cup's pocket, 30 long: 24 between them and a head at each
# end. That fixes the axis: it ends up in line with the front of the fork.
A_X = INS_X[0] + (POCKET_X1 - SCR_IN)              # rear screws at x_u = 34, front ones at x_u = 10
A_Z = BR_Z - PL_T - (CUP_Z[1] - AX_Z)
POSE = 60.0                              # tilt the model is saved at
TILT_LIM = (-10.0, 110.0)                # the tilt to use: 5 deg inside what the mount and the servo's case leave free
                                         # at the low end (see the sweep at the end), well inside it at the high end
GLASS = AX_Z - RD.GLASS_Z                # the glass in the waist, from the axis along the line of sight

ss = doc.addObject("Spreadsheet::Sheet", "Params")
for i, (alias, value, note) in enumerate((
        ("axis_x", f"{A_X} mm", "servo (tilt) axis forward of the wrist axle"),
        ("axis_z", f"={A_Z} mm", "... and below it"),
        ("glass", f"{GLASS} mm", "from the tilt axis to the scanner's glass, along its line of sight"),
        ("tilt_lo", f"={TILT_LIM[0]} deg", "tilt to use: 0 looks down, 90 forward"),
        ("tilt_hi", f"{TILT_LIM[1]} deg", ""),
        ("mass", f"{RD.MASS + 0.055 + 0.055} kg", "scanner, servo and the two printed parts"),
        ("pose", f"{POSE} deg", "tilt the model is saved at")), start=1):
    ss.set(f"A{i}", alias)
    ss.set(f"B{i}", value)
    ss.setAlias(f"B{i}", alias)
    ss.set(f"C{i}", note)


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl_y(r, y0, y1, x, z):
    return Part.makeCylinder(r, y1 - y0, V(x, y0, z), V(0, 1, 0))


def cyl_z(r, z0, z1, x, y):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0), V(0, 0, 1))


def prism(pts, axis, a0, a1):
    """polygon in the plane across `axis` ('x': (y, z), 'y': (x, z), 'z': (x, y)), from a0 to a1 along it"""
    mk = {"x": lambda p, q: V(a0, p, q), "y": lambda p, q: V(p, a0, q), "z": lambda p, q: V(p, q, a0)}[axis]
    w = Part.makePolygon([mk(*p) for p in pts] + [mk(*pts[0])])
    d = {"x": V(1, 0, 0), "y": V(0, 1, 0), "z": V(0, 0, 1)}[axis]
    return Part.Face(w).extrude(d * (a1 - a0))


def tilt(s, phi):
    s = s.copy()
    s.rotate(V(0, 0, AX_Z), V(0, 1, 0), phi)
    return s


def to_arm(s):
    s = s.copy()
    s.rotate(V(0, 0, 0), V(0, 0, 1), 180)
    s.translate(V(A_X, 0, A_Z - AX_Z))
    return s


def show(name, shape, label, visible=True):
    o = doc.addObject("Part::Feature", name)
    o.Shape, o.Label, o.Visibility = shape, label, visible
    return o


# ---------------------------------------------------------------- the cup ---
cx0, cx1 = CUP_X
cz0, cz1 = CUP_Z
cup = box(cx0, cx1, -CUP_Y, CUP_Y, cz0, cz1)
cup = cup.cut(box(cx0, POCKET_X1, -SV_CASE_Y, SV_CASE_Y, cz0, POCKET_Z1))
cup = cup.cut(box(cx0, POCKET_X1, GROOVE[0], GROOVE[1], GROOVE[2], GROOVE[3]))
for s in (1, -1):
    cup = cup.cut(box(cx0, EAR_SLOT[1], min(s * EAR_SLOT[0], s * (CUP_Y + 1)), max(s * EAR_SLOT[0], s * (CUP_Y + 1)), cz0, cz1))
cup = cup.cut(box(RECESS[0], RECESS[1], -RECESS[2], -SV_CASE_Y, RECESS[3], RECESS[4]))
for x, z in SCREWS_P:
    cup = cup.cut(cyl_y(SCREW_R, SV_CASE_Y - 2, CUP_Y + 1, x, z))
for x, z in SCREWS_N:
    cup = cup.cut(cyl_y(SCREW_R, -CUP_Y - 2, -SV_CASE_Y, x, z))
cup = cup.cut(cyl_y(HORN_HOLE[2], -CUP_Y - 5, CUP_Y + 5, HORN_HOLE[0], HORN_HOLE[1]))
cup = cup.cut(prism(WIRE, "y", -CUP_Y, -SV_CASE_Y + 2))
cup = cup.cut(box(cx0, FRONT_CUT[0], -CUP_Y - 5, CUP_Y + 5, cz0, FRONT_CUT[1]))
# his chamfers: 2 on the walls' front lower corners, 1 round the cup's lower rim and down its two back corners
fx = FRONT_CUT[0]
for s in (1, -1):
    y0, y1 = sorted((s * SV_CASE_Y, s * CUP_Y))
    cup = cup.cut(prism([(fx - 1, cz0 - 1), (fx + 2, cz0 - 1), (fx + 2, cz0), (fx, cz0 + 2), (fx - 1, cz0 + 2)], "y", y0, y1))
    cup = cup.cut(prism([(s * CUP_Y, cz0 + 1), (s * (CUP_Y - 1), cz0), (s * (CUP_Y - 1), cz0 - 1), (s * (CUP_Y + 1), cz0 - 1),
                         (s * (CUP_Y + 1), cz0 + 1)], "x", fx + 2, cx1))
    cup = cup.cut(prism([(cx1 - 1, s * CUP_Y), (cx1, s * (CUP_Y - 1)), (cx1 + 1, s * (CUP_Y - 1)), (cx1 + 1, s * (CUP_Y + 1)),
                         (cx1 - 1, s * (CUP_Y + 1))], "z", cz0, cz1))
cup = cup.cut(prism([(cx1 - 1, cz0), (cx1, cz0 + 1), (cx1 + 1, cz0 + 1), (cx1 + 1, cz0 - 1), (cx1 - 1, cz0 - 1)], "y", -CUP_Y, CUP_Y))

# ---------------------------------------------------------------- the mount ---
SCR = [(A_X - x, s * INS_Y) for x in INS_X for s in (1, -1)]     # the fork's screws, in the u frame
mount_u = cup.fuse(box(PL_X[0], PL_X[1], -CUP_Y, CUP_Y, cz1, cz1 + PL_T)).removeSplitter()
for x, y in SCR:
    mount_u = mount_u.cut(cyl_z(M3_CLEAR / 2, POCKET_Z1 - 1, cz1 + PL_T + 1, x, y))
    mount_u = mount_u.cut(cyl_z(M3_HEAD_D / 2, POCKET_Z1 - 1, POCKET_Z1 + M3_HEAD_H, x, y))
UNDER_HEAD = cz1 + PL_T - (POCKET_Z1 + M3_HEAD_H)
screws_u = Part.makeCompound([cyl_z(2.75, POCKET_Z1 + M3_HEAD_H - 3.0, POCKET_Z1 + M3_HEAD_H, x, y)
                              .fuse(cyl_z(1.5, POCKET_Z1 + M3_HEAD_H - 0.01, POCKET_Z1 + M3_HEAD_H + M3_LEN, x, y)) for x, y in SCR])
keys_u = Part.makeCompound([cyl_z(1.6, cz0 - 60, POCKET_Z1 + M3_HEAD_H - 3.0, x, y) for x, y in SCR])   # 2.5 hex key from below

# ---------------------------------------------------------------- servo, clasp, scanner ---
servo_u = box(-SV_NOSE, SV_L - SV_NOSE, -SV_CASE_Y, SV_CASE_Y, AX_Z - SV_H / 2, AX_Z + SV_H / 2)
horns_u = cyl_y(HORN_R, SV_CASE_Y, HORN_Y, 0, AX_Z).fuse(cyl_y(HORN_R, -HORN_Y, -SV_CASE_Y, 0, AX_Z))
clasp_u = Part.read(os.path.join(here, "scan_clasp.step")).Solids[0]
scanner_u = Part.makeCompound([prism(pts, "y", y0, y1) for y0, y1, pts in RD.SLABS])

mount = to_arm(mount_u)
servo = to_arm(servo_u.fuse(horns_u))
screws = to_arm(screws_u)
mt = show("ScanMount", mount, "Scanner mount (print): the rig's servo cup under a plate for the wrist fork")
show("ScanServo", servo, "ST3215 with its two horns (bought)")
show("ScanScrews", screws, "4x M3x10 cap head: mount to the nuts in the fork's side slots, from below through the cup")
show("ScanClasp", to_arm(tilt(clasp_u, POSE)), "Scanner clasp (print): the user's, as on the turntable rig")
show("Scanner", to_arm(tilt(scanner_u, POSE)), "CR-Scan Raptor: outline in slabs (raptor_dims.py)")
# the same two at tilt 0, for the viewer: it turns them about the servo axis itself
show("ScanClasp0", to_arm(clasp_u), "clasp at tilt 0 (looking down)", False)
show("Scanner0", to_arm(scanner_u), "scanner outline at tilt 0 (looking down)", False)
ctx = doc.addObject("App::Link", "Ctx_WristFork")
ctx.LinkedObject = fad.getObject("WristFork")
doc.recompute()
doc.save()


def export(shape, stem, rot):
    s = shape.copy()
    s.rotate(V(0, 0, 0), rot[0], rot[1])
    s.translate(V(0, 0, -min(p.z for p in s.tessellate(0.05)[0])))
    Import.export([Part.show(s, stem)], os.path.join(here, stem + ".step"))
    m = Mesh.Mesh()
    m.addFacets(s.tessellate(0.05))
    m.write(os.path.join(here, stem + ".stl"))
    doc.removeObject(stem)
    print(f"{stem}.stl: {m.CountFacets} facets, closed {m.isSolid()}, self-intersecting {m.hasSelfIntersections()}, "
          f"volume {m.Volume / 1000:.2f} cm3 (the solid: {shape.Volume / 1000:.2f})")


export(mount_u, "scan_mount", (V(1, 0, 0), 180))     # the plate on the bed, the cup's walls up: no support
m = Mesh.Mesh()                                       # the clasp for a second copy: on its end, as it is extruded
cs = clasp_u.copy()
cs.rotate(V(0, 0, 0), V(1, 0, 0), 90)
cs.translate(V(0, 0, -cs.BoundBox.ZMin))
m.addFacets(cs.tessellate(0.05))
m.write(os.path.join(here, "scan_clasp.stl"))
print(f"ScanMount vol {mount.Volume / 1000:.2f} cm3 valid {mount.isValid()} solids {len(mount.Solids)}; "
      f"clasp vol {clasp_u.Volume / 1000:.2f} cm3")
print(f"servo axis in the fork's frame: x {A_X:.1f}, z {A_Z:.1f}")

# ---------------------------------------------------------------- checks ---
fork = fad.getObject("WristFork").Shape
print(f"mount on the fork: gap {mount.distToShape(fork)[0]:.2f} mm, common {mount.common(fork).Volume:.2f} mm3; "
      f"plate x {A_X - PL_X[1]:.0f}..{A_X - PL_X[0]:.0f} under the bridge 0..{fp.fk_len.Value:.0f}")
print(f"fork screws M3x{M3_LEN:.0f}: {UNDER_HEAD:.1f} mm of plate under the head, {M3_LEN - UNDER_HEAD:.1f} mm into the fork, "
      f"its nuts at {NUT_Z[0]:.1f}..{NUT_Z[1]:.1f}: {'right through them' if M3_LEN - UNDER_HEAD >= NUT_Z[1] else 'TOO SHORT'}, "
      f"{screws.common(fork).Volume:.2f} mm3 of the fork in their way; "
      f"heads to the mount {screws_u.common(mount_u).Volume:.2f} mm3, hex key from below to the mount "
      f"{keys_u.common(mount_u).Volume:.2f} mm3; the servo's top {screws_u.distToShape(servo_u)[0]:.2f} mm under the heads")
print(f"servo in the cup: common {servo_u.common(mount_u).Volume:.2f} mm3, horns to the cup {horns_u.distToShape(mount_u)[0]:.2f} mm")

# tilt: the clasp and the scanner round the servo, under the fork
fixed = {"mount": mount_u, "servo": servo_u, "fork": None, "fork screws": screws_u}
back = lambda s: (lambda t: (t.translate(V(-A_X, 0, AX_Z - A_Z)), t.rotate(V(0, 0, 0), V(0, 0, 1), 180), t)[2])(s.copy())  # noqa: E731
fixed["fork"] = back(fork)
servo_r = servo_u.makeFillet(2.0, [e for e in servo_u.Edges if abs(e.tangentAt(e.FirstParameter).y) > 0.99])
RUB = 100.0                              # mm3: less than this is the case's short end brushing the clasp, more is a stop
free, rub = [], {}
for phi in range(-40, 151, 5):
    c, sc = tilt(clasp_u, phi), tilt(scanner_u, phi)
    hit = [n for n, s in fixed.items() if n != "servo" and (c.common(s).Volume > 0.05 or sc.common(s).Volume > 0.05)]
    v_sharp = c.common(servo_u).Volume
    if v_sharp > RUB:
        hit.append("servo")
    elif v_sharp > 0.05 and not hit:
        rub[phi] = (v_sharp, c.common(servo_r).Volume)
    if hit:
        print(f"  tilt {phi:4d}: {', '.join(hit)}")
    else:
        free.append(phi)
print(f"tilt free of the mount, the servo, the fork and its screws: {min(free)}..{max(free)} deg (used: {TILT_LIM[0]:g}..{TILT_LIM[1]:g})" +
      ("" if free == list(range(min(free), max(free) + 1, 5)) else f" (blocked inside: {sorted(set(range(min(free), max(free) + 1, 5)) - set(free))})"))
if rub:
    w = max(rub, key=lambda k: rub[k][0])
    print(f"the case's lower corners over the clasp, at {sorted(rub)} deg: a square-cornered case {SV_NOSE} from the axis "
          f"cuts up to {rub[w][0]:.1f} mm3 (at {w} deg), one with 2 mm corners {max(v for _, v in rub.values()):.1f} mm3")

# loads
G = 9.81
arm_cog = AX_Z - RD.COG_Z
m_clasp, m_mount, m_servo = clasp_u.Volume * 1.27e-6, mount.Volume * 1.27e-6, 0.055
t_servo = (RD.MASS * arm_cog + m_clasp * (AX_Z - clasp_u.CenterOfMass.z)) * G / 1000
m_all = RD.MASS + m_clasp + m_mount + m_servo
t_fork = (RD.MASS * (A_X + arm_cog) + m_clasp * (A_X + AX_Z - clasp_u.CenterOfMass.z) + (m_servo + m_mount) * (A_X - 15)) * G / 1000
print(f"loads, scanner looking forward: {m_all * 1000:.0f} g at the wrist (scanner {RD.MASS * 1000:.0f}, servo 55, print "
      f"{(m_clasp + m_mount) * 1000:.0f} solid PETG); {t_servo:.2f} N*m on the servo, {t_fork:.2f} N*m about the wrist axle, "
      f"{(t_fork - m_all * G * INS_X[0] / 1000) / ((INS_X[1] - INS_X[0]) / 1000) / 2:.0f} N pulling on each front screw")

# the whole arm: where the scanner meets it
ZS, L2, L3, R = fp.shoulder_z.Value, fp.len_l2.Value, fp.len_l3.Value, fp.R.Value
LV, LW = fp.lev_v.Value, fp.lev_w.Value


def posed(shape, ang, at):
    s = shape.copy()
    s.rotate(V(0, 0, 0), V(0, 1, 0), -ang)
    s.translate(at)
    return s


static = {"turret": tur.getObject("TurretBody").Shape, "base": tur.getObject("Ctx_BaseHousing").Shape}
for n in ("J2_Motor", "J3_Motor"):
    b = pgd.getObject("Motor_NEMA17").Shape.fuse([pgd.getObject(k).Shape for k in ("Flange", "Gearbox")])
    b.Placement = tur.getObject(n).Placement.multiply(b.Placement)
    static[n.replace("_Motor", " motor")] = b
boards = Part.makeCompound([eld.getObject(n).Shape for n in ("SkrPlate", "ServoWing", "SkrKeepOut", "ServoAdapterKeepOut", "SocketKeepOut")])
static["boards (arm turned to J1 = 0)"] = boards
r_b = max(math.hypot(v.Point.x, v.Point.y) for v in boards.Vertexes)
z_b = boards.BoundBox.ZMax
static["boards (any J1)"] = Part.makeCylinder(r_b, z_b)
TILTS = (int(TILT_LIM[0]), 0, 30, 60, 90, int(TILT_LIM[1]))
module = {phi: Part.makeCompound([to_arm(tilt(clasp_u, phi)), to_arm(tilt(scanner_u, phi))]) for phi in TILTS}
hits, near, low, poses = {}, {}, (1e9, ""), 0
for j2 in (ES.J2_LIM[0], 50, 65, 80, 95, 110, 125, 140, ES.J2_LIM[1]):
    for j3 in (ES.J3_LIM[0], -55, -40, -25, -10, 5, 20, ES.J3_LIM[1]):
        if not -150 <= j3 - j2 <= -40:
            continue
        poses += 1
        a2, a3 = math.radians(j2), math.radians(j3)
        O = V(0, 0, ZS)
        E = O + V(math.cos(a2), 0, math.sin(a2)) * L2
        f = V(math.cos(a3), 0, math.sin(a3))
        W = E + f * L3
        obst = dict(static)
        obst["upper arm"] = Part.makeCompound([posed(uad.getObject(n).Shape, j2, O) for n in ("UpperArmJ2", "UpperArmJ3")])
        obst["J3 crank"] = posed(uad.getObject("J3Crank").Shape, j3 + 180, O)
        obst["forearm"] = posed(fad.getObject("Forearm").Shape, j3, E)
        obst["rods"] = Part.makeCompound([posed(fad.getObject("RodDrive").Shape, j2, O - f * R),
                                          posed(fad.getObject("RodLevLow").Shape, j2, O + V(-LV, 0, 0)),
                                          posed(fad.getObject("RodLevUp").Shape, j3, E + V(0, 0, LW)),
                                          posed(fad.getObject("ElbowPlate").Shape, 0, E)])
        for phi in TILTS:
            mv = module[phi].copy()
            mv.translate(W)
            bb = mv.BoundBox
            if bb.ZMin < low[0]:
                low = (bb.ZMin, f"J2={j2:g} J3={j3:g} tilt={phi}")
            for n, s in obst.items():
                sb = s.BoundBox
                if (bb.XMin > sb.XMax + 10 or bb.XMax < sb.XMin - 10 or bb.YMin > sb.YMax + 10 or bb.YMax < sb.YMin - 10 or
                        bb.ZMin > sb.ZMax + 10 or bb.ZMax < sb.ZMin - 10):
                    continue
                d = mv.distToShape(s)[0]
                tag = f"J2={j2:g} J3={j3:g} tilt={phi}"
                if d < 0.01:
                    hits.setdefault(n, []).append((j2, j3, phi, W.x, W.z))
                elif d < near.get(n, (1e9, ""))[0]:
                    near[n] = (d, tag)
print(f"scanner against the arm, {poses} poses (J2 {ES.J2_LIM[0]:g}..{ES.J2_LIM[1]:g}, J3 {ES.J3_LIM[0]:g}..{ES.J3_LIM[1]:g}, "
      f"links 30..140 deg) x tilts {TILTS}:")
for n in list(static) + ["upper arm", "J3 crank", "forearm", "rods"]:
    if n in hits:
        h = hits[n]
        ws = sorted({(round(x), round(z)) for _, _, _, x, z in h})
        print(f"  {n}: meets it in {len(h)} of {poses * len(TILTS)}; wrist x {min(x for x, _ in ws)}..{max(x for x, _ in ws)}, "
              f"z {min(z for _, z in ws)}..{max(z for _, z in ws)}; e.g. " +
              "; ".join(f"J2={a:g} J3={b:g} tilt={c}" for a, b, c, _, _ in h[:4]))
    elif n in near:
        print(f"  {n}: clear, nearest {near[n][0]:.1f} mm at {near[n][1]}")
    else:
        print(f"  {n}: never within 10 mm")
print(f"lowest point of the scanner over the table: {low[0]:.0f} mm at {low[1]}")
if hits:
    print("poses in which the scanner meets the arm (wrist x, z in the turret's frame):")
    allh = sorted({(j2, j3, phi, round(x), round(z)) for h in hits.values() for j2, j3, phi, x, z in h})
    by = {}
    for j2, j3, phi, x, z in allh:
        by.setdefault((j2, j3, x, z), []).append(phi)
    for (j2, j3, x, z), ph in by.items():
        print(f"  J2={j2:g} J3={j3:g} (wrist {x}, {z}): tilts {ph}")
