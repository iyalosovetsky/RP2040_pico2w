"""
forearm.py - parametric FreeCAD model of the forearm, the three rods, the elbow
levelling plate and the wrist fork (scheme C parallelogram).

Builds cad/forearm.FCStd plus print files laid flat:
  forearm.stl       - L3 link with the J3 tail (pin to the drive rod), elbow hub
                      clamped on the elbow axle, wrist 609Z seat. Two grubs, one near each
                      face, push the axle into a V along the whole hub: in a round bore one
                      grub in the middle let the forearm swing sideways on the axle (a few mm
                      at the wrist), and one grub over a V still lets the axle rock on it
                      end to end.
  rod_drive.stl     - J3 crank -> forearm tail, length L2, plane |y| 16.5..20.5 (-y)
  rod_lev_low.stl   - turret lug -> elbow plate, length L2, plane 16.5..21 (+y), 6.5 thick at the plate
  rod_lev_up.stl    - elbow plate -> wrist fork, length L3, plane 29.5..33.5 (+y)
  elbow_plate.stl   - solid triangle on the elbow axle, 7 thick, keeps its orientation; a 608 in its hub
  elbow_washer.stl  - print 2: fills the 1.5 mm between the forearm and each plate's bearing
  wrist_fork.stl    - fork on the wrist axle, keeps its orientation; its bottom bridge
                      takes the Z or Y tool bracket or the scanner mount on 4x M3 from below; their
                      nuts are pushed into the bridge from the fork's two sides. Two M3x12, one in a boss
                      outside each cheek, come in level from behind and push the axle forward into
                      a V that runs through both cheeks and both bosses. Each nut drops from above
                      into a pocket with 4.9 mm of wall behind it. (The screws used to stand upright:
                      the nut then pulled the 2.9 mm of plastic over it off its layers, and that
                      broke out when one was done up hard. Level, the wall is pulled along its layers.)
Bought: elbow axle D8 x 46.5 and wrist axle D8 x 40 - cut from an 8 mm linear rod. The elbow axle
is a plain pin: the forearm's grubs are all that holds it lengthways. A bolt with a nut does not fit
there - the upper levelling rod passes 4.5 mm from the axis at J3 = -71.5, right past the +y end
(a bolt's head would fit on the -y end, but an M8x55's thread starts inside the J2 plate's bearing).
The wrist axle may be an M8x45 bolt (DIN 931) put in from +y (x40 stops short of the -y screw).
Bearings: 609Z (9 mm bore) with an 8->9 sleeve on the axle (brass tube 9x0.5, or the printed
axle_sleeve_8x9.stl as a stop-gap), or 608ZZ (8x22x7) straight on the axle - the seats are
the same 22x7 for both. 2 in the upper arm plates, 1 in the forearm tip, 1 in the elbow plate.
The six rod pins are M4 screws that float in their holes, a nyloc nut sets the play (don't clamp).
Where an end has no room it is flush: a countersunk head in the rod, a nut sunk in the part.
A countersink takes 2.3 of the rod's thickness, so those ends get what room there is: a wider eye
(r 6.5) on all three; the lower rod is 4.5 thick (0.5 left to the upper arm's plate, the turret's
lug is fixed at 21) and has a 2 mm pad at the elbow plate, which is pocketed for it. The drive rod
stays 4: plate, rod, crank and cheek fill the 10 mm there.
  A turret ear / lower rod : M4x25 countersunk from the rod's inner face, nyloc outside the cheek
  B elbow plate / lower rod: M4x20 countersunk from the rod's inner face, nyloc on the plate's outer face
  C elbow plate / upper rod: M4x20 cap head + washer outside the rod, nyloc on the plate's inner face
  D wrist fork / upper rod : M4x25 cap head outside the rod (no washer), nyloc sunk in the post's inner end
  E crank / drive rod      : M4x8 countersunk from the rod's inner face, plain nut sunk in the crank (x10 would stand 1.2 proud)
  F forearm tail / drive rod: M4x35 cap head + washer outside the rod, nyloc on the tail's +y face
Needs upper_arm.FCStd (and the files it uses) in the same folder.

Run headless:
    <FreeCAD.AppImage> freecadcmd cad/forearm.py --pass cad/forearm.FCStd

Joint limits this geometry is checked for (sweep at the end):
J2 37.5..150.9 deg, J3 -70..29 deg, angle between the links 30..140 deg.
"""

import math
import os
import sys

import FreeCAD as App
import Part  # noqa: F401
import Import
import Mesh

out = os.path.abspath(next(a for a in sys.argv if a.endswith(".FCStd")))
here = os.path.dirname(out)
sys.path.insert(0, here)
import endstop_dims as ES  # noqa: E402
for f in ("pg27", "base", "turret", "upper_arm"):
    App.openDocument(os.path.join(here, f + ".FCStd"))
tur, uad = App.getDocument("turret"), App.getDocument("upper_arm")
doc = App.newDocument("Forearm")
doc.saveAs(out)

PARAMS = [
    ("shoulder_z", "155 mm",  "shoulder axis height (turret.FCStd)"),
    ("len_l2",     "140 mm",  "upper arm (upper_arm.FCStd)"),
    ("len_l3",     "140 mm",  "elbow -> wrist"),
    ("R",          "40 mm",   "forearm tail = J3 crank (upper_arm.FCStd R)"),
    ("lev_v",      "30 mm",   "levelling offset back (turret lug at x = -lev_v)"),
    ("lev_w",      "30 mm",   "levelling offset up (elbow plate / wrist fork pin)"),
    ("fa_t",       "15 mm",   "forearm thickness (|y| < 7.5, plates start at 9)"),
    ("fa_hw",      "12 mm",   "forearm half-width along the link"),
    ("fa_end_r",   "14 mm",   "forearm end radius at elbow and wrist"),
    ("fa_tail_r",  "9 mm",    "forearm tail end radius"),
    ("tail_boss_r", "6 mm",   "tail pin boss radius (reaches the drive rod plane)"),
    ("drv_y0",     "16.5 mm", "drive rod inner face |y| (-y side)"),
    ("low_y0",     "16.5 mm", "lower levelling rod inner face |y| (+y side): 0.5 off the upper arm's plate"),
    ("low_t",      "4.5 mm",  "lower levelling rod thickness: up to the turret lug's face at 21"),
    ("low_pad",    "2 mm",    "lower rod: pad round the elbow plate's pin, sits in a pocket in the plate"),
    ("low_relief", "3 mm",    "lower rod: its edge towards the shoulder is cut back this much where it passes over the J2 hub "
                              "saddle (the rod runs 30 sin(J2) off the link: 0.56 mm over the saddle at J2 33.5 without it); "
                              "the other edge is built out by the same, so the rod steps aside and stays 10 wide"),
    ("csk_eye_r",  "6.5 mm",  "rod end radius where a head is countersunk (recess is 8.4 across)"),
    ("up_y0",      "29.5 mm", "upper levelling rod inner face |y| (+y side): 1 mm outside the elbow plate's hub"),
    ("rod_t",      "4 mm",    "rod thickness"),
    ("rod_w",      "10 mm",   "rod width"),
    ("pin_d",      "4.2 mm",  "M4 pin hole"),
    ("csk_d",      "8.4 mm",  "M4 countersunk head recess (head 8.0, 90 deg)"),
    ("csk_sink",   "0.2 mm",  "countersunk head sits this far under the rod's face"),
    ("m4_nut_w",   "7.2 mm",  "M4 nut pocket across flats (nut 7.0)"),
    ("m4_nyl_h",   "5.2 mm",  "M4 nyloc nut pocket depth (nut 5.0)"),
    ("pl_y0",      "21.5 mm", "elbow plate inner face |y| (+y)"),
    ("pl_t",       "7 mm",    "elbow plate thickness (= 608 width, the bearing sits flush both sides); the upper rod pulls "
                              "8 mm off the plate's mid-plane, at 4 mm the neck between hub and pin bent ~5x more"),
    ("pl_hub_r",   "15 mm",   "elbow plate hub radius: 4 mm of wall round the 608, as in the upper arm plates"),
    ("wash_d",     "11.5 mm", "forearm washer OD: inside the 608's inner ring (12.1), clear of its shield"),
    ("wash_t",     "1.4 mm",  "forearm washer thickness: the gap is 1.5 a side"),
    ("pl_arm_r",   "6 mm",    "elbow plate pin ends radius"),
    ("pl_v_r",     "7.5 mm",  "elbow plate: radius of the end that holds the lower rod's pad"),
    ("axle_d",     "8 mm",    "elbow / wrist axle: 8 mm linear rod or M8 bolt shank (DIN 931)"),
    ("b_bore",     "9 mm",    "bearing bore: 9 = 609Z (needs the 8->9 sleeve), 8 = 608ZZ (no sleeve)"),
    ("axle_clr",   "0.1 mm",  "axle bore clearance where it is clamped"),
    ("v_room",     "0.2 mm",  "V-seats (forearm, wrist fork): the round part of the bore is this much wider than the V's flanks are off the axle"),
    ("b609_d",     "22 mm",   "609Z OD"),
    ("b609_w",     "7 mm",    "609Z width"),
    ("b609_fit",   "0 mm",    "608/609 seat radial clearance; press fit, 0.1 went in freely"),
    ("lip_hole_d", "13 mm",   "hole through the lip behind the wrist 609Z"),
    ("seat_roof",  "0.2 mm",  "wrist 609Z seat: its 45 deg roof starts this much short of the bearing's depth (the outer ring's corner radius lands on it)"),
    ("fk_in",      "8.5 mm",  "wrist fork cheek inner face |y|"),
    ("fk_t",       "5 mm",    "wrist fork cheek thickness"),
    ("fk_r",       "12 mm",   "wrist fork cheek radius around the axle"),
    ("fk_len",     "44 mm",   "wrist fork reach forward of the axle"),
    ("fk_drop",    "24 mm",   "wrist fork bridge bottom below the axle"),
    ("fk_bridge_t", "6 mm",   "wrist fork bridge thickness"),
    ("fk_post_r",  "6 mm",    "wrist fork post radius (upper rod pin)"),
    ("fk_gus_x",   "30 mm",   "wrist fork gusset: run along the cheek top, forward of the post"),
    ("fk_boss_r",  "11 mm",   "wrist fork clamp bosses: radius round the axle"),
    ("fk_boss_l",  "9 mm",    "... length outside the cheek: 3.15 of wall beyond the nut pocket (6 left 0.15); "
                              "they end 2.5 past the 40 mm axle"),
    ("fk_ear_x",   "13 mm",   "... rear face, behind the axle: 4.9 of wall behind the nut, and what an M3x12 reaches from"),
    ("fk_ear_top", "6 mm",    "... top of the block behind the axle: 2.8 over the nut's upper corner"),
    ("tool_scr_d", "3.4 mm",  "tool bracket screws up through the fork's bridge: M3 clearance"),
    ("tool_nut_z", "2.2 mm",  "... bridge under their nuts: an M3x10 with 4.8 mm under its head still goes right through the nut"),
    ("tool_nut_in", "3.45 mm", "... the nut slots end this far past the screw axis (a nut's corner is 3.18 out)"),
    ("tool_neck_w", "5.5 mm", "... the slots' mouths are the nut's own width: it is pushed past them and does not shake out"),
    ("tool_neck_l", "1.2 mm", "... and this long"),
    ("grub_d",     "3.2 mm",  "M3 grub"),
    ("fa_grub_y",  "4 mm",    "forearm's two elbow grubs at +-this along the axle (hub |y| < 7.5; each nut slot opens on its own face)"),
    ("nut_w",      "5.7 mm",  "M3 nut across flats"),
    ("nut_t",      "2.6 mm",  "M3 nut trap"),
    ("pose_j2",    "60 deg",  "display pose"),
    ("pose_j3",    "-30 deg", "display pose"),
]
ss = doc.addObject("Spreadsheet::Sheet", "Params")
for c, t in (("A1", "parameter"), ("B1", "value"), ("C1", "note")):
    ss.set(c, t)
for i, (alias, value, note) in enumerate(PARAMS, start=2):
    ss.set(f"A{i}", alias)
    ss.set(f"B{i}", value if not value.startswith("-") else "=" + value)
    ss.setAlias(f"B{i}", alias)
    ss.set(f"C{i}", note)
doc.recompute()
P = "Params."
YROT = App.Rotation(App.Vector(1, 0, 0), -90)


def expr(o, prop, e):
    o.setExpression(prop, e)


def place(o, x="0 mm", y="0 mm", z="0 mm"):
    expr(o, ".Placement.Base.x", x)
    expr(o, ".Placement.Base.y", y)
    expr(o, ".Placement.Base.z", z)


def cyl_y(name, r, y0, y1, x="0 mm", z="0 mm"):
    o = doc.addObject("Part::Cylinder", name)
    expr(o, "Radius", r)
    expr(o, "Height", f"({y1}) - ({y0})")
    o.Placement.Rotation = YROT
    place(o, x, y0, z)
    return o


def cyl_z(name, r, z0, z1, x="0 mm", y="0 mm"):
    o = doc.addObject("Part::Cylinder", name)
    expr(o, "Radius", r)
    expr(o, "Height", f"({z1}) - ({z0})")
    place(o, x, y, z0)
    return o


def box(name, x0, x1, y0, y1, z0, z1):
    o = doc.addObject("Part::Box", name)
    expr(o, "Length", f"({x1}) - ({x0})")
    expr(o, "Width", f"({y1}) - ({y0})")
    expr(o, "Height", f"({z1}) - ({z0})")
    place(o, x0, y0, z0)
    return o


def hide(*objs):
    for o in objs:
        o.Visibility = False


def fuse(name, objs):
    o = doc.addObject("Part::MultiFuse", name)
    o.Shapes = objs
    hide(*objs)
    return o


def cut(name, b, tools):
    t = fuse(name + "_Tools", tools) if isinstance(tools, list) else tools
    o = doc.addObject("Part::Cut", name)
    o.Base, o.Tool = b, t
    hide(b, t)
    return o


def grub_up(name, x, y, z0, z1, face_y, tilt=0):
    """M3 grub along +Z at (x, y) from the bore (z0) out through the hub (z1). The nut drops
    into a closed slot that opens only on the end face at face_y - nothing cut through the wall.
    tilt (deg) leans the grub and its slot about the Y axis through the origin, the top towards +X."""
    hole = box(name + "_H", f"{x} - {P}grub_d / 2", f"{x} + {P}grub_d / 2",
               f"{y} - {P}grub_d / 2", f"{y} + {P}grub_d / 2", z0, z1)
    zn = f"({z0}) + 2 mm"
    # the slot holds the nut by its flats, so a corner points at the slot's end: that end has to be a
    # corner radius (3.2) past the screw axis, not half the flats, or the nut stops off the axis
    lo, hi = ((f"{y} - {P}nut_w / 2 - 0.5 mm", f"{face_y} + 1 mm") if not face_y.startswith("-")
              else (f"{face_y} - 1 mm", f"{y} + {P}nut_w / 2 + 0.5 mm"))
    nut = box(name + "_N", f"{x} - {P}nut_w / 2", f"{x} + {P}nut_w / 2", lo, hi, zn, f"{zn} + {P}nut_t")
    if tilt:
        for o, bx, bz in ((hole, f"{x} - {P}grub_d / 2", z0), (nut, f"{x} - {P}nut_w / 2", zn)):
            o.Placement.Rotation = App.Rotation(App.Vector(0, 1, 0), tilt)
            expr(o, ".Placement.Base.x", f"({bx}) * cos({tilt} deg) + ({bz}) * sin({tilt} deg)")
            expr(o, ".Placement.Base.z", f"({bz}) * cos({tilt} deg) - ({bx}) * sin({tilt} deg)")
    return [hole, nut]


def grub_back(name, y, x0, x1, top):
    """M3 screw along +X at (y, z = 0) from the rear face (x = -x1) to the bore (x = -x0). Its nut drops in
    from above (pocket open at z = top only) and is held by its flats. The screw pulls the nut back against
    the wall behind the pocket; printed z up, that wall is whole in every layer and is pulled along them."""
    hole = box(name + "_H", f"-({x1})", f"-({x0})", f"{y} - {P}grub_d / 2", f"{y} + {P}grub_d / 2",
               f"-{P}grub_d / 2", f"{P}grub_d / 2")
    xn = f"-({x0}) - 2 mm"
    # a corner of the nut points down: the floor is a corner radius (3.2) under the screw axis
    nut = box(name + "_N", f"{xn} - {P}nut_t", xn, f"{y} - {P}nut_w / 2", f"{y} + {P}nut_w / 2",
              f"-{P}nut_w / 2 - 0.5 mm", top)
    return [hole, nut]


def v_bore(name, r_flank, r_round, y0, y1, turn=0):
    """Bore along Y for an axle that a grub along +Z pushes down: a 90 deg V below (its flanks
    r_flank off the axis, at +-45 deg off -Z) inside a round bore r_round. The axle bears on
    the two flanks along the whole bore, so it cannot pivot on the grub's tip.
    turn (deg, about +Y): -90 puts the V in front (+X), for a screw that comes from behind."""
    v = doc.addObject("Part::Box", name + "_V")
    for k in ("Length", "Height"):
        expr(v, k, "30 mm")
    expr(v, "Width", f"({y1}) - ({y0})")
    v.Placement.Rotation = App.Rotation(App.Vector(0, 1, 0), -45 + turn)   # turn 0: local x -> up-right, z -> up-left
    if turn:
        place(v, f"-({r_flank}) * sqrt(2) * sin({turn} deg)", y0, f"-({r_flank}) * sqrt(2) * cos({turn} deg)")
    else:
        place(v, "0 mm", y0, f"-({r_flank}) * sqrt(2)")
    o = doc.addObject("Part::MultiCommon", name)
    o.Shapes = [v, cyl_y(name + "_R", r_round, y0, y1)]
    hide(*o.Shapes)
    return o


def gusset(name, rot, base, leg_a, leg_b, t):
    """Right-triangle plate: a Part::Wedge with its top edge collapsed. Wedge local frame:
    legs along +x (leg_a) and +y (leg_b), thickness along +z; rot/base put it in place."""
    o = doc.addObject("Part::Wedge", name)
    for p in ("Xmin", "Ymin", "Zmin", "X2min", "X2max", "Z2min"):
        setattr(o, p, 0)
    expr(o, "Xmax", leg_a)
    expr(o, "Ymax", leg_b)
    expr(o, "Zmax", t)
    expr(o, "Z2max", t)
    o.Placement.Rotation = rot
    place(o, *base)
    return o


def hex_y(name, flats, y0, y1, x="0 mm", z="0 mm"):
    """Hexagonal pocket along Y from y0 to y1, two flats square to Z."""
    o = doc.addObject("Part::Prism", name)
    o.Polygon = 6
    expr(o, "Circumradius", f"({flats}) / 2 / cos(30 deg)")
    expr(o, "Height", f"({y1}) - ({y0})")
    o.Placement.Rotation = YROT
    place(o, x, y0, z)
    return o


def csk(name, x, face, into):
    """Recess for an M4 countersunk head in the face at y = face; into = +1 / -1 is the way the
    screw goes. A 90 deg cone from csk_d down to the pin hole, csk_sink under the face."""
    h = f"({P}csk_d - {P}pin_d) / 2"
    c = doc.addObject("Part::Cone", name + "_C")
    expr(c, "Height", h)
    c.Placement.Rotation = YROT
    if into > 0:
        expr(c, "Radius1", f"{P}csk_d / 2")
        expr(c, "Radius2", f"{P}pin_d / 2")
        place(c, x, f"({face}) + {P}csk_sink")
        rim = cyl_y(name + "_R", f"{P}csk_d / 2", f"({face}) - 1 mm", f"({face}) + {P}csk_sink + 0.01 mm", x=x)
    else:
        expr(c, "Radius1", f"{P}pin_d / 2")
        expr(c, "Radius2", f"{P}csk_d / 2")
        place(c, x, f"({face}) - {P}csk_sink - {h}")
        rim = cyl_y(name + "_R", f"{P}csk_d / 2", f"({face}) - {P}csk_sink - 0.01 mm", f"({face}) + 1 mm", x=x)
    return [c, rim]


def rod(name, length, y0, t=None, sunk=(), pad=(), relief=None):
    """Flat bar along +X from pin to pin, between y0 and y0 + t (rod_t). sunk: (x, "lo" / "hi") for
    each end that takes a countersunk head, in the y0 face ("lo") or the other one ("hi"); those
    ends are csk_eye_r round. pad: x of each end that is low_pad thicker on the "hi" face.
    relief: (x0, x1, depth) - the -Z edge cut back by depth from x0 to x1, with 45 deg ramps outside that,
    and the +Z edge built out by as much over the same stretch: the bar steps aside there and keeps its width."""
    t = t or f"{P}rod_t"
    y1 = f"{y0} + {t}"
    wide = [x for x, _ in sunk]
    eye = lambda x: f"{P}csk_eye_r" if x in wide else f"{P}rod_w / 2"
    parts = [box(name + "_B", "0 mm", length, y0, y1, f"-{P}rod_w / 2", f"{P}rod_w / 2"),
             cyl_y(name + "_E0", eye("0 mm"), y0, y1),
             cyl_y(name + "_E1", eye(length), y0, y1, x=length)]
    parts += [cyl_y(f"{name}_P{k}", f"{P}rod_w / 2", f"{y1} - 0.01 mm", f"{y1} + {P}low_pad", x=x)
              for k, x in enumerate(pad)]
    if relief:
        x0, x1, dp = relief
        e = ss.rod_w.Value / 2
        w = Part.makePolygon([App.Vector(x0 - dp, 0, e - 0.01), App.Vector(x0, 0, e + dp), App.Vector(x1, 0, e + dp),
                              App.Vector(x1 + dp, 0, e - 0.01), App.Vector(x0 - dp, 0, e - 0.01)])
        b = doc.addObject("Part::Feature", name + "_Step")
        ya = doc.addObject("Part::Box", name + "_StepY")           # only to read y0 and the thickness as numbers
        expr(ya, "Length", "1 mm"); expr(ya, "Width", t); expr(ya, "Height", "1 mm"); place(ya, "0 mm", y0, "0 mm")
        doc.recompute()
        b.Shape = Part.Face(w).extrude(App.Vector(0, ya.Width.Value, 0)).translated(App.Vector(0, ya.Placement.Base.y, 0))
        doc.removeObject(ya.Name)
        parts.append(b)
    body = fuse(name + "_S", parts)
    holes = [cyl_y(name + "_H0", f"{P}pin_d / 2", f"{y0} - 1 mm", f"{y1} + 4 mm"),
             cyl_y(name + "_H1", f"{P}pin_d / 2", f"{y0} - 1 mm", f"{y1} + 4 mm", x=length)]
    for k, (x, side) in enumerate(sunk):
        holes += csk(f"{name}_K{k}", x, y0 if side == "lo" else y1, 1 if side == "lo" else -1)
    if relief:
        x0, x1, dp = relief
        e = -ss.rod_w.Value / 2
        w = Part.makePolygon([App.Vector(x0 - dp, 0, e - 0.01), App.Vector(x0, 0, e + dp), App.Vector(x1, 0, e + dp),
                              App.Vector(x1 + dp, 0, e - 0.01), App.Vector(x0 - dp, 0, e - 0.01)])
        r = doc.addObject("Part::Feature", name + "_Relief")
        r.Shape = Part.Face(w).extrude(App.Vector(0, 100, 0)).translated(App.Vector(0, -50, 0))   # right through, pad and all
        holes.append(r)
    return cut(name, body, holes)


# ---------------------------------------------------------------- forearm ---
yt = f"{P}fa_t / 2"
fa_parts = [
    box("FA_Body", f"-{P}R", f"{P}len_l3", f"-{yt}", yt, f"-{P}fa_hw", f"{P}fa_hw"),
    cyl_y("FA_Elbow", f"{P}fa_end_r", f"-{yt}", yt),
    cyl_y("FA_Wrist", f"{P}fa_end_r", f"-{yt}", yt, x=f"{P}len_l3"),
    cyl_y("FA_Tail", f"{P}fa_tail_r", f"-{yt}", yt, x=f"-{P}R"),
    cyl_y("FA_TailBoss", f"{P}tail_boss_r", f"-{P}drv_y0 + 0.2 mm", f"-{yt} + 0.01 mm", x=f"-{P}R"),
]
# The forearm prints +y face down (the tail boss is on -y), so the wrist bearing's seat opens on the
# bed and its floor would be a flat ring hanging in the air. It is a 45 deg cone instead, from the seat's
# wall in to the lip hole: every layer rests on the one below, and the bearing's outer ring stops on it.
seat_roof = doc.addObject("Part::Cone", "FA_SeatRoof")
expr(seat_roof, "Radius1", f"{P}lip_hole_d / 2")
expr(seat_roof, "Radius2", f"{P}b609_d / 2 + {P}b609_fit")
expr(seat_roof, "Height", f"{P}b609_d / 2 + {P}b609_fit - {P}lip_hole_d / 2")
seat_roof.Placement.Rotation = YROT
place(seat_roof, f"{P}len_l3", f"{yt} - {P}b609_w + {P}seat_roof - ({P}b609_d / 2 + {P}b609_fit - {P}lip_hole_d / 2)")
fa_tools = [
    v_bore("FA_ElbowBore", f"{P}axle_d / 2 + {P}axle_clr", f"{P}axle_d / 2 + {P}axle_clr + {P}v_room",
           f"-{yt} - 1 mm", f"{yt} + 1 mm"),
    cyl_y("FA_Seat609", f"{P}b609_d / 2 + {P}b609_fit", f"{yt} - {P}b609_w + {P}seat_roof - 0.01 mm", f"{yt} + 1 mm", x=f"{P}len_l3"),
    cyl_y("FA_Lip", f"{P}lip_hole_d / 2", f"-{yt} - 1 mm", f"{yt} - {P}b609_w - 3 mm", x=f"{P}len_l3"),
    seat_roof,
    cyl_y("FA_TailPin", f"{P}pin_d / 2", f"-{P}drv_y0 - 1 mm", f"{yt} + 1 mm", x=f"-{P}R"),
] + grub_up("FA_Grub0", "0 mm", f"{P}fa_grub_y", f"{P}axle_d / 2 - 0.5 mm", f"{P}fa_end_r + 1 mm", f"{yt}") \
  + grub_up("FA_Grub1", "0 mm", f"-{P}fa_grub_y", f"{P}axle_d / 2 - 0.5 mm", f"{P}fa_end_r + 1 mm", f"-{yt}")
forearm = cut("Forearm", fuse("FA_Solid", fa_parts), fa_tools)
forearm.Label = "Forearm L3 (print)"

# ------------------------------------------------------------------- rods ---
# the drive rod's crank end and both ends of the lower rod have 0.5..1 mm to the upper arm's plates on
# their inner faces: the screws there are countersunk into the rod
rod_drive = rod("RodDrive", f"{P}len_l2", f"-{P}drv_y0 - {P}rod_t", sunk=(("0 mm", "hi"),))
# the J2 hub saddle (|y| 16..25.5, 11 over the shaft) sits under the lower rod's first 40 mm when the arm is low:
# the rod runs 30 sin(J2) off the link, so its edge clears the saddle by 30 sin(J2) - 16 - 0.56 mm at the low
# trip (33.5) - on the printed arm they touched before the cam reached the switch (2026-12-13). Relief there.
rod_low = rod("RodLevLow", f"{P}len_l2", f"{P}low_y0", t=f"{P}low_t",
              sunk=(("0 mm", "lo"), (f"{P}len_l2", "lo")), pad=(f"{P}len_l2",),
              relief=(10.0, 42.0, ss.low_relief.Value))
rod_up = rod("RodLevUp", f"{P}len_l3", f"{P}up_y0")
rod_drive.Label, rod_low.Label, rod_up.Label = ("Drive rod J3 (print)", "Lower levelling rod (print)",
                                                "Upper levelling rod (print)")

# ------------------------------------------------------------ elbow plate ---
py0, py1 = f"{P}pl_y0", f"{P}pl_y0 + {P}pl_t"
ep = fuse("EP_Solid", [
    cyl_y("EP_Hub", f"{P}pl_hub_r", py0, f"{P}pl_y0 + {P}pl_t"),
    # the upper rod's pin end sits on a pad that leaves the usual 0.5 to the rod
    cyl_y("EP_WBoss", f"{P}pl_arm_r", py0, f"{P}up_y0 - 0.5 mm", z=f"{P}lev_w"),
    # the lower rod's pad sits in a pocket here, so this end is wider (a rim round the pocket: the
    # pocket's roof is a bridge with the plate printed inner face down) and stands out by the pad
    cyl_y("EP_V", f"{P}pl_v_r", py0, f"{py1} + {P}low_pad", x=f"-{P}lev_v"),
    cyl_y("EP_W", f"{P}pl_arm_r", py0, py1, z=f"{P}lev_w"),
    box("EP_BarV", f"-{P}lev_v", "0 mm", py0, py1, f"-{P}pl_arm_r", f"{P}pl_arm_r"),
    box("EP_BarW", f"-{P}pl_arm_r", f"{P}pl_arm_r", py0, py1, "0 mm", f"{P}lev_w"),
    # web between the arms: local x -> -X, local y -> +Z, local z -> +Y
    gusset("EP_Web", App.Rotation(App.Vector(0, 1, 1), 180), (f"-{P}pl_arm_r", py0, f"{P}pl_arm_r"),
           f"{P}lev_v - {P}pl_arm_r", f"{P}lev_w - {P}pl_arm_r", f"{P}pl_t"),
])
elbow_plate = cut("ElbowPlate", ep, [
    cyl_y("EP_Seat608", f"{P}b609_d / 2 + {P}b609_fit", f"{py0} - 1 mm", f"{P}pl_y0 + {P}pl_t + 1 mm"),
    cyl_y("EP_PinV", f"{P}pin_d / 2", f"{py0} - 1 mm", f"{py1} + {P}low_pad + 1 mm", x=f"-{P}lev_v"),
    cyl_y("EP_PadV", f"{P}rod_w / 2 + 0.6 mm", f"{py0} - 1 mm", f"{py0} + {P}low_pad", x=f"-{P}lev_v"),
    cyl_y("EP_PinW", f"{P}pin_d / 2", f"{py0} - 1 mm", f"{P}up_y0 + 1 mm", z=f"{P}lev_w"),
])
elbow_plate.Label = "Elbow levelling plate (print)"

# ------------------------------------------------------------- wrist fork ---
fk_parts = []
for tag, (a, b) in (("P", (f"{P}fk_in", f"{P}fk_in + {P}fk_t")), ("N", (f"-{P}fk_in - {P}fk_t", f"-{P}fk_in"))):
    fk_parts += [cyl_y(f"FK_Disk{tag}", f"{P}fk_r", a, b),
                 box(f"FK_Cheek{tag}", "0 mm", f"{P}fk_len", a, b, f"-{P}fk_drop", "0 mm")]
fk_parts += [
    box("FK_Bridge", "0 mm", f"{P}fk_len", f"-{P}fk_in - {P}fk_t", f"{P}fk_in + {P}fk_t",
        f"-{P}fk_drop", f"-{P}fk_drop + {P}fk_bridge_t"),
    box("FK_PostWeb", f"-{P}fk_post_r", f"{P}fk_post_r", f"{P}fk_in", f"{P}fk_in + {P}fk_t", "0 mm", f"{P}lev_w"),
    cyl_y("FK_Post", f"{P}fk_post_r", f"{P}fk_in", f"{P}up_y0 - 0.5 mm", z=f"{P}lev_w"),
    # gusset cheek -> post: local x -> +X, local y -> +Z, local z -> -Y
    gusset("FK_Gusset", App.Rotation(App.Vector(1, 0, 0), 90), (f"{P}fk_post_r", f"{P}fk_in + {P}fk_t", "0 mm"),
           f"{P}fk_gus_x", f"{P}lev_w - {P}fk_post_r", f"{P}fk_t"),
]
# The cheeks are 5 thick, too thin for an M3 nut: each clamp screw gets a boss outside its cheek, round the axle,
# with a block behind it for the nut. The block's underside runs at 45 deg into the round: nothing more to
# support than the round boss itself.
fk_out = f"({P}fk_in + {P}fk_t)"
for tag, (a, b) in (("N", (f"-{fk_out} - {P}fk_boss_l", f"-{fk_out} + 0.01 mm")),
                    ("P", (f"{fk_out} - 0.01 mm", f"{fk_out} + {P}fk_boss_l"))):
    under = box(f"FK_EarCut{tag}", "0 mm", "60 mm", a, b, "0 mm", "40 mm")   # the half-space x + z >= -r * sqrt(2)
    under.Placement.Rotation = App.Rotation(App.Vector(0, 1, 0), 45)        # local x -> down-forward, z -> up-forward
    place(under, f"-({P}fk_boss_r + 30 mm) / sqrt(2)", a, f"(30 mm - {P}fk_boss_r) / sqrt(2)")
    ear = doc.addObject("Part::MultiCommon", f"FK_Ear{tag}")
    ear.Shapes = [box(f"FK_EarBox{tag}", f"-{P}fk_ear_x", "0 mm", a, b, f"-{P}fk_boss_r", f"{P}fk_ear_top"), under]
    hide(*ear.Shapes)
    fk_parts += [cyl_y(f"FK_ClampBoss{tag}", f"{P}fk_boss_r", a, b), ear]
fk_tools = [
    # the same V-seat as the forearm's: the grub is near one end, and in a round bore the axle
    # could pivot on its tip, with only the far cheek's clearance to stop it
    v_bore("FK_Bore", f"{P}axle_d / 2 + {P}axle_clr", f"{P}axle_d / 2 + {P}axle_clr + {P}v_room",
           f"-{fk_out} - {P}fk_boss_l - 1 mm", f"{fk_out} + {P}fk_boss_l + 1 mm", turn=-90),
    cyl_y("FK_PostPin", f"{P}pin_d / 2", f"{P}fk_in - 1 mm", f"{P}up_y0 + 1 mm", z=f"{P}lev_w"),
    # the forearm passes 1 mm from the post's inner end: the nyloc nut sits inside it
    hex_y("FK_PostNut", f"{P}m4_nut_w", f"{P}fk_in - 1 mm", f"{P}fk_in + {P}m4_nyl_h", z=f"{P}lev_w"),
] + grub_back("FK_Grub0", f"-{fk_out} - 3 mm", f"{P}axle_d / 2 - 0.5 mm", f"{P}fk_ear_x + 1 mm", f"{P}fk_boss_r + 1 mm") \
  + grub_back("FK_Grub1", f"{fk_out} + 3 mm", f"{P}axle_d / 2 - 0.5 mm", f"{P}fk_ear_x + 1 mm", f"{P}fk_boss_r + 1 mm")
# one screw per end, so the axle cannot rock on either. Both come in level from behind (the key passes under
# the post, outside the forearm) and push the axle forward: that is also the way the load seats it, the
# upper rod holds the fork back by its post against the weight of the tool in front.
#
# The tool brackets hang on 4x M3 from below. The screws stand 1.5 mm from the cheeks (the pattern is kept: the
# brackets and the scanner mount are made for it), so neither a nut nor a screw head can lie on the bridge there.
# Each nut is pushed in from the fork's side instead, under the cheek, along a slot inside the bridge: the screw
# pulls it down onto tool_nut_z of solid bridge, and the roof over it keeps it down while the screw is started.
# The screw hole goes on through the roof, so a screw that is too long comes out into the fork and breaks nothing.
# Printed bridge down, the slots' roofs are 5.7 mm bridges.
FORK_SCREWS = ((10, 7), (10, -7), (34, 7), (34, -7))
nz0 = f"-{P}fk_drop + {P}tool_nut_z"
for k, (x, y) in enumerate(FORK_SCREWS):
    a, b = f"{abs(y)} mm - {P}tool_nut_in", f"{fk_out} - {P}tool_neck_l"          # the slot, |y| from .. to
    c, d = f"{fk_out} - {P}tool_neck_l - 0.01 mm", f"{fk_out} + 1 mm"              # its mouth
    ys, ym = ((a, b), (c, d)) if y > 0 else ((f"-({b})", f"-({a})"), (f"-({d})", f"-({c})"))
    fk_tools += [
        cyl_z(f"FK_ToolHole{k}", f"{P}tool_scr_d / 2", f"-{P}fk_drop - 1 mm", f"-{P}fk_drop + {P}fk_bridge_t + 1 mm",
              f"{x} mm", f"{y} mm"),
        box(f"FK_ToolNut{k}", f"{x} mm - {P}nut_w / 2", f"{x} mm + {P}nut_w / 2", *ys, nz0, f"{nz0} + {P}nut_t"),
        box(f"FK_ToolNeck{k}", f"{x} mm - {P}tool_neck_w / 2", f"{x} mm + {P}tool_neck_w / 2", *ym, nz0, f"{nz0} + {P}nut_t"),
    ]
wrist_fork = cut("WristFork", fuse("FK_Solid", fk_parts), fk_tools)
wrist_fork.Label = "Wrist fork (print), tool brackets bolt under it: 4x M3 nuts in its side slots"

# ------------------------------------------------------------- axles ---
elbow_axle = cyl_y("ElbowAxle", f"{P}axle_d / 2", "-18 mm", f"{P}pl_y0 + {P}pl_t")
wrist_axle = cyl_y("WristAxle", f"{P}axle_d / 2", "-20 mm", "20 mm")
elbow_axle.Label, wrist_axle.Label = ("Elbow axle D8x46.5: 8 mm linear rod, held by the forearm's grub",
                                      "Wrist axle D8x40: 8 mm linear rod, held by the fork's two M3x12")
sl_o = cyl_y("Sleeve_O", f"{P}b_bore / 2 - 0.02 mm", "0 mm", f"{P}b609_w")
sl_i = cyl_y("Sleeve_I", f"{P}axle_d / 2 + 0.05 mm", "-1 mm", f"{P}b609_w + 1 mm")
sleeve = cut("AxleSleeve", sl_o, sl_i)
sleeve.Label = "Axle sleeve 8->9 for a 609Z (print in PETG as a stop-gap; brass tube 9x0.5 is better)"
sleeve.Visibility = False


def b609(name, x, y0):
    """609Z (9x22x7), bought: shown so it's clear what the axles turn in."""
    o = cyl_y(name + "_O", f"{P}b609_d / 2", y0, f"{y0} + {P}b609_w", x=x)
    i = cyl_y(name + "_I", f"{P}b_bore / 2", f"{y0} - 1 mm", f"{y0} + {P}b609_w + 1 mm", x=x)
    return cut(name, o, i)


# wrist: in the forearm tip's seat (forearm frame); elbow: in the two upper arm plates
# (|y| 9..16, they turn with the upper arm - drawn in the forearm frame, it's a ring either way)
b609_wrist = b609("B609_Wrist", f"{P}len_l3", f"{yt} - {P}b609_w")
b609_e1 = b609("B609_ElbowJ2", "0 mm", "9 mm")
b609_e2 = b609("B609_ElbowJ3", "0 mm", "-16 mm")
b609_ep = b609("B609_ElbowPlate", "0 mm", py0)
b609_ep.Label = "608 in the elbow plate's hub (bought): the plate turns on the elbow axle in it"
# washers on the elbow axle, one each side of the forearm: they keep it centred between the plates
# and touch only the bearings' inner rings, which turn with the axle anyway
washer = cut("ElbowWasher", cyl_y("EW_O", f"{P}wash_d / 2", "0 mm", f"{P}wash_t"),
             cyl_y("EW_I", f"{P}axle_d / 2 + 0.15 mm", "-1 mm", f"{P}wash_t + 1 mm"))
washer.Label = "Forearm washer 8.3x11.5x1.4 (print 2)"
b609_wrist.Label = "609Z wrist bearing (bought): the wrist axle turns in it"
b609_e1.Label = b609_e2.Label = "609Z elbow bearing in the upper arm plate (bought)"

doc.recompute()
bad = [o.Name for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
if bad:
    sys.exit(f"recompute failed: {bad}")

# ------------------------------------------------------ posed assembly ---
L2, L3, R = ss.len_l2.Value, ss.len_l3.Value, ss.R.Value
V, W_ = ss.lev_v.Value, ss.lev_w.Value
ZS = ss.shoulder_z.Value


def kin(j2, j3):
    a2, a3 = math.radians(j2), math.radians(j3)
    u2 = App.Vector(math.cos(a2), 0, math.sin(a2))
    f = App.Vector(math.cos(a3), 0, math.sin(a3))
    O = App.Vector(0, 0, ZS)
    E = O + u2 * L2
    Wp = E + f * L3
    return dict(O=O, E=E, W=Wp, u2=u2, f=f)


def posed(shape, ang_deg, at):
    s = shape.copy()
    s.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), -ang_deg)
    s.translate(at)
    return s


def washers():
    a, b = washer.Shape.copy(), washer.Shape.copy()
    a.translate(App.Vector(0, ss.fa_t.Value / 2 + 0.05, 0))
    b.translate(App.Vector(0, -ss.fa_t.Value / 2 - 0.05 - ss.wash_t.Value, 0))
    return Part.makeCompound([a, b])


# ------------------------------------------------------ pin hardware ---
# The six M4 pins with their heads, nuts and washers, as solids: bought parts, drawn so the sweep
# below sees them. Each in the frame of the printed part it goes through.
def m4_screw(x, z, face, way, length, sunk=False, washer=False):
    """face: the y its head sits on (or is sunk in), way: +1 / -1 the direction the screw goes."""
    at = lambda y: App.Vector(x, y, z)
    if sunk:
        top = face + way * ss.csk_sink.Value
        parts = [Part.makeCone(4.0, 2.0, 2.0, at(top), App.Vector(0, way, 0)),
                 Part.makeCylinder(2.0, length - 2.0, at(top + way * 2.0), App.Vector(0, way, 0))]
    else:
        under = face - way * (0.8 if washer else 0.0)
        parts = [Part.makeCylinder(3.5, 4.0, at(under), App.Vector(0, -way, 0)),
                 Part.makeCylinder(2.0, length, at(under), App.Vector(0, way, 0))]
        if washer:
            parts.append(Part.makeCylinder(4.5, 0.8, at(face), App.Vector(0, -way, 0)))
    return parts


def m4_nut(x, z, face, way, h):
    """Hex nut 7 across flats (two flats square to Z) from y = face, h thick towards way."""
    r = 3.5 / math.cos(math.radians(30))
    pts = [App.Vector(x + r * math.cos(math.radians(60 * i)), face, z + r * math.sin(math.radians(60 * i)))
           for i in range(7)]
    hexa = Part.Face(Part.makePolygon(pts)).extrude(App.Vector(0, way * h, 0))
    return [hexa.cut(Part.makeCylinder(2.0, h + 2, App.Vector(x, face - way, z), App.Vector(0, way, 0)))]


def pin_hardware():
    tp, up = tur.getObject("Params"), uad.getObject("Params")
    low, up_out = ss.low_y0.Value, ss.up_y0.Value + ss.rod_t.Value
    drv_in, drv_out = -ss.drv_y0.Value, -ss.drv_y0.Value - ss.rod_t.Value
    pl_in, pl_out = ss.pl_y0.Value, ss.pl_y0.Value + ss.pl_t.Value
    hw = {
        "PinA": m4_screw(-V, 0, low, 1, 25, sunk=True) + m4_nut(-V, 0, tp.cheek_in.Value + tp.cheek_t.Value, 1, 5),
        "PinB": m4_screw(-V, 0, low, 1, 20, sunk=True) + m4_nut(-V, 0, pl_out + ss.low_pad.Value, 1, 5),
        "PinC": m4_screw(0, W_, up_out, -1, 20, washer=True) + m4_nut(0, W_, pl_in, -1, 5),
        "PinD": m4_screw(0, W_, up_out, -1, 25) + m4_nut(0, W_, ss.fk_in.Value + 0.1, 1, 5),
        "PinE": m4_screw(R, 0, drv_in, -1, 8, sunk=True) + m4_nut(R, 0, -up.cr_y0.Value, 1, 3.2),
        "PinF": m4_screw(-R, 0, drv_out, 1, 35, washer=True) + m4_nut(-R, 0, ss.fa_t.Value / 2, 1, 5),
    }
    return {n: parts[0].fuse(parts[1:]) for n, parts in hw.items()}


PIN_LABEL = {
    "PinA": "Pin A, turret ear / lower rod: M4x25 countersunk + nyloc (bought)",
    "PinB": "Pin B, elbow plate / lower rod: M4x20 countersunk + nyloc (bought)",
    "PinC": "Pin C, elbow plate / upper rod: M4x20 cap head, washer, nyloc (bought)",
    "PinD": "Pin D, wrist fork / upper rod: M4x25 cap head, nyloc in the post (bought)",
    "PinE": "Pin E, crank / drive rod: M4x8 countersunk + plain nut in the crank (bought)",
    "PinF": "Pin F, forearm tail / drive rod: M4x35 cap head, washer, nyloc (bought)",
}


def fork_nuts():
    """the four M3 nuts (5.5 across flats, 2.4) in the fork's side slots, flats along the slot, lying on its floor"""
    r, z = 2.75 / math.cos(math.radians(30)), -ss.fk_drop.Value + ss.tool_nut_z.Value
    out = []
    for x, y in FORK_SCREWS:
        pts = [App.Vector(x + r * math.cos(math.radians(60 * i + 30)), y + r * math.sin(math.radians(60 * i + 30)), z)
               for i in range(7)]
        out.append(Part.Face(Part.makePolygon(pts)).extrude(App.Vector(0, 0, 2.4))
                   .cut(Part.makeCylinder(1.5, 4, App.Vector(x, y, z - 1))))
    return Part.makeCompound(out)


fk_nuts = doc.addObject("Part::Feature", "ForkNuts")
fk_nuts.Shape, fk_nuts.Visibility = fork_nuts(), False
fk_nuts.Label = "4x M3 nut in the fork's side slots: the tool bracket's screws (bought)"
pins = {}
for n, shp_ in pin_hardware().items():
    o = doc.addObject("Part::Feature", n)
    o.Shape, o.Label, o.Visibility = shp_, PIN_LABEL[n], False
    pins[n] = o


def moving(j2, j3):
    k = kin(j2, j3)
    vv, ww = App.Vector(-V, 0, 0), App.Vector(0, 0, W_)
    return {
        "Forearm": posed(forearm.Shape, j3, k["E"]),
        "ElbowPlate": posed(elbow_plate.Shape, 0, k["E"]),
        "WristFork": posed(wrist_fork.Shape, 0, k["W"]),
        "RodDrive": posed(rod_drive.Shape, j2, k["O"] - k["f"] * R),
        "RodLevLow": posed(rod_low.Shape, j2, k["O"] + vv),
        "RodLevUp": posed(rod_up.Shape, j3, k["E"] + ww),
        "ElbowAxle": posed(elbow_axle.Shape, 0, k["E"]),
        "B609_ElbowPlate": posed(b609_ep.Shape, 0, k["E"]),
        "ElbowWashers": posed(washers(), j3, k["E"]),
        "PinA": posed(pins["PinA"].Shape, 0, k["O"]),
        "PinB": posed(pins["PinB"].Shape, 0, k["E"]),
        "PinC": posed(pins["PinC"].Shape, 0, k["E"]),
        "PinD": posed(pins["PinD"].Shape, 0, k["W"]),
        "PinE": posed(pins["PinE"].Shape, j3 + 180, k["O"]),
        "PinF": posed(pins["PinF"].Shape, j3, k["E"]),
        "B609_Wrist": posed(b609_wrist.Shape, j3, k["E"]),
        "B609_Elbow": posed(b609_e1.Shape.fuse(b609_e2.Shape), j2, k["E"]),
        "WristAxle": posed(wrist_axle.Shape, 0, k["W"]),
        "ForkNuts": posed(fk_nuts.Shape, 0, k["W"]),
        "UpperArmJ2": posed(uad.getObject("UpperArmJ2").Shape, j2, k["O"]),
        "UpperArmJ3": posed(uad.getObject("UpperArmJ3").Shape, j2, k["O"]),
        **{f"Spacer{i}": posed(uad.getObject(f"Spacer{i}").Shape, j2, k["O"]) for i in range(3)},
        "UpperArmJ2Cap": posed(uad.getObject("UpperArmJ2Cap").Shape, j2, k["O"]),
        "J3Crank": posed(uad.getObject("J3Crank").Shape, j3 + 180, k["O"]),
        "J3CrankCap": posed(uad.getObject("J3CrankCap").Shape, j3 + 180, k["O"]),
    }


asm = doc.addObject("App::DocumentObjectGroup", "Assembly_pose")
for n, s in moving(ss.pose_j2.Value, ss.pose_j3.Value).items():
    if n in ("Forearm", "ElbowPlate", "WristFork", "RodDrive", "RodLevLow", "RodLevUp", "ElbowAxle", "WristAxle",
             "B609_Wrist", "B609_Elbow", "B609_ElbowPlate", "ElbowWashers", "ForkNuts") or n.startswith("Pin"):
        o = doc.addObject("Part::Feature", "Posed_" + n)
        o.Shape = s
        asm.addObject(o)
for n in (forearm, rod_drive, rod_low, rod_up, elbow_plate, wrist_fork, elbow_axle, wrist_axle,
          b609_wrist, b609_e1, b609_e2, b609_ep, washer):
    n.Visibility = False
ctx = doc.addObject("App::DocumentObjectGroup", "Context")
for n in ("TurretBody", "J2_Motor", "J3_Motor", "Ctx_BaseHousing"):
    lk = doc.addObject("App::Link", "Ctx_" + n.replace("Ctx_", ""))
    lk.LinkedObject = tur.getObject(n)
    lk.LinkTransform = True
    ctx.addObject(lk)
doc.recompute()
doc.save()

# ----------------------------------------------------------- exports ---
def export(obj, stem, rot):
    s = obj.Shape.copy()
    s.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), rot)
    s.translate(App.Vector(0, 0, -s.BoundBox.ZMin))
    tmp = Part.show(s, "tmp_export")
    Import.export([tmp], os.path.join(here, stem + ".step"))
    m = Mesh.Mesh()
    m.addFacets(s.tessellate(0.05))
    m.write(os.path.join(here, stem + ".stl"))
    doc.removeObject(tmp.Name)


export(forearm, "forearm", -90)         # +y face on the bed; the tail boss on -y points up
export(rod_drive, "rod_drive", 90)
export(rod_low, "rod_lev_low", 90)      # pad up; the two countersinks open on the bed (45 deg, no support)
export(rod_up, "rod_lev_up", 90)
export(elbow_plate, "elbow_plate", 90)   # inner face on the bed, hub and rod boss up; the pad pocket bridges
export(washer, "elbow_washer", 90)      # print 2
export(sleeve, "axle_sleeve_8x9", 90)   # print 3 (only with 609Z)
export(wrist_fork, "wrist_fork", 0)     # bridge on the bed, cheeks up (support under the two clamp bosses)

for o in (forearm, rod_drive, rod_low, rod_up, elbow_plate, wrist_fork):
    s = o.Shape
    print(f"{o.Name:11s} vol {s.Volume / 1000:6.2f} cm3 valid {s.isValid()} solids {len(s.Solids)}")
# the tool nuts: nothing of the fork in them, plastic under and over them, the forearm's tip clear of a long screw
fkz, nzt = -ss.fk_drop.Value, -ss.fk_drop.Value + ss.tool_nut_z.Value + ss.nut_t.Value
print(f"fork tool nuts: in the fork {fk_nuts.Shape.common(wrist_fork.Shape).Volume:.2f} mm3; bridge under them "
      f"{ss.tool_nut_z.Value:.1f}, over them {fkz + ss.fk_bridge_t.Value - nzt:.1f} mm; slots "
      f"{ss.fk_in.Value + ss.fk_t.Value - FORK_SCREWS[0][1] + ss.tool_nut_in.Value:.1f} deep from the fork's sides; "
      f"over the rear screws {-math.sqrt(ss.fa_end_r.Value ** 2 - FORK_SCREWS[0][0] ** 2) - (fkz + ss.fk_bridge_t.Value):.1f} mm "
      "to the forearm's tip")

# ------------------------------------------------- interference sweep ---
pgd = App.getDocument("pg27")
static = {"TurretBody": tur.getObject("TurretBody").Shape,
          "J1HubScrews": tur.getObject("J1HubScrews").Shape,
          "BaseHousing": tur.getObject("Ctx_BaseHousing").Shape}
for n in ("J2_Motor", "J3_Motor"):
    body = pgd.getObject("Motor_NEMA17").Shape.fuse([pgd.getObject(k).Shape for k in ("Flange", "Gearbox")])
    body.Placement = tur.getObject(n).Placement.multiply(body.Placement)
    static[n] = body
new = ("Forearm", "ElbowPlate", "WristFork", "RodDrive", "RodLevLow", "RodLevUp", "ElbowAxle", "WristAxle",
       "B609_Wrist", "B609_Elbow", "B609_ElbowPlate", "ElbowWashers",
       "PinA", "PinB", "PinC", "PinD", "PinE", "PinF")
# parts that are meant to touch: axles in their bores
ok_pairs = {("ElbowAxle", "Forearm"), ("ElbowAxle", "ElbowPlate"), ("ElbowAxle", "UpperArmJ2"),
            ("ElbowAxle", "UpperArmJ3"), ("WristAxle", "Forearm"), ("WristAxle", "WristFork"),
            ("B609_Wrist", "Forearm"), ("B609_Wrist", "WristAxle"), ("B609_Elbow", "ElbowAxle"),
            ("B609_Elbow", "UpperArmJ2"), ("B609_Elbow", "UpperArmJ3"),
            ("B609_ElbowPlate", "ElbowPlate"), ("B609_ElbowPlate", "ElbowAxle"), ("ElbowWashers", "ElbowAxle")}
worst = {}
poses = 0
# the working range, plus the limit switch trip points 1.5 deg outside it (endstop_dims.py)
for j2 in (ES.J2_LIM[0], 35, 50, 70, 90, 110, 130, 150, ES.J2_LIM[1]):
    for j3 in (ES.J3_LIM[0], -70, -50, -30, -10, 10, 29, ES.J3_LIM[1]):
        if not -150 <= j3 - j2 <= -40:   # angle between the links = 180 + (J3 - J2): 30..140 deg
            continue
        poses += 1
        mv = moving(j2, j3)
        names = list(mv)
        for a in new:
            for sn, s in static.items():
                v = mv[a].common(s).Volume
                if v > 0.01:
                    worst[(a, sn)] = max(worst.get((a, sn), (0, ""))[0], v), f"J2={j2} J3={j3}"
            for b in names:
                if b == a or (b in new and names.index(b) < names.index(a)):
                    continue
                if (a, b) in ok_pairs or (b, a) in ok_pairs:
                    continue
                v = mv[a].common(mv[b]).Volume
                if v > 0.01:
                    key = (a, b)
                    if v > worst.get(key, (0, ""))[0]:
                        worst[key] = (v, f"J2={j2} J3={j3}")
print(f"interference sweep over {poses} poses (J2 {ES.J2_LIM[0]}..{ES.J2_LIM[1]}, J3 {ES.J3_LIM[0]}..{ES.J3_LIM[1]}, "
      "links 30..140 deg):")
if not worst:
    print("  none")
for (a, b), (v, at) in sorted(worst.items(), key=lambda kv: -kv[1][0]):
    print(f"  {a} x {b}: {v:.1f} mm3 at {at}")
# the sweep only sees overlaps: the gap that let the rod lie on the J2 hub was 0.56 mm. Report the tight ones.
print("clearance lower rod / J2 hub saddle (the sweep above only sees overlaps):")
for j2 in (ES.J2_LIM[0] - 6, ES.J2_LIM[0], 35, 40, 50):
    mv = moving(j2, j2 - 100)
    hub = mv["UpperArmJ2"].common(Part.makeBox(200, 20, 200, App.Vector(-100, 16.2, 50)))   # beside the plate: the saddle
    print(f"  J2 {j2:5.1f}: lower rod {mv['RodLevLow'].distToShape(hub)[0]:.2f} mm off the J2 hub saddle")

# ------------------------------------------------ past the trip points ---
# A switch stops nothing by itself: a real one clicks a degree or two late, and a homing joint runs on while it
# brakes. So each joint has to be free for ES.OVERTRAVEL past each click before anything solid is in its way.
# (2026-12-15: the J3 crank's tip came down on the turret plate 2.2 deg past the high trip, and on the arm it got
# there first. The sweeps above stop at the trip points, so they never saw it.)
over_static = dict(static)
_lim = os.path.join(here, "limits.FCStd")      # the bracket and the switches, if that stage has been built
if os.path.exists(_lim):
    _ld = App.openDocument(_lim)
    over_static.update({n: _ld.getObject(n).Shape for n in ("LimitPlate", "EndstopJ2", "EndstopJ3")})
    App.setActiveDocument(doc.Name)
CAM_ON_LEVER = {("J3Crank", "EndstopJ3"), ("UpperArmJ2", "EndstopJ2")}     # what the cams are for


def meets(j2, j3):
    mv = moving(j2, j3)
    names, out = list(mv), {}
    for i, a in enumerate(names):
        for sn, s in over_static.items():
            if (a, sn) not in CAM_ON_LEVER and mv[a].BoundBox.intersect(s.BoundBox):
                v = mv[a].common(s).Volume
                if v > 0.01:
                    out[(a, sn)] = v
        for b in names[i + 1:]:
            if (a, b) in ok_pairs or (b, a) in ok_pairs or not mv[a].BoundBox.intersect(mv[b].BoundBox):
                continue
            v = mv[a].common(mv[b]).Volume
            if v > 0.01:
                out[(a, b)] = v
    return out


print(f"past the trip points (each joint needs {ES.OVERTRAVEL:g} deg free beyond the click):")
OVER_MAX = 15
# the other joint is held where the angle between the links stays inside 30..140 all the way
for label, joint, trip_at, sgn, other in (("J3 high", 3, ES.J3_LIM[1], 1, 120.0), ("J3 low", 3, ES.J3_LIM[0], -1, 60.0),
                                          ("J2 high", 2, ES.J2_LIM[1], 1, 20.0), ("J2 low", 2, ES.J2_LIM[0], -1, -40.0)):
    at = lambda v: (other, v) if joint == 3 else (v, other)   # noqa: E731
    base = meets(*at(trip_at))
    new_hits = lambda v: {k: x for k, x in meets(*at(v)).items() if x > base.get(k, 0) + 0.2}   # noqa: E731
    free, hits = None, {}
    for k in range(1, OVER_MAX + 1):
        hits = new_hits(trip_at + sgn * k)
        if hits:
            lo, hi = k - 1.0, float(k)
            for _ in range(4):
                m = (lo + hi) / 2
                h = new_hits(trip_at + sgn * m)
                lo, hi, hits = (lo, m, h) if h else (m, hi, hits)
            free = lo
            break
    if free is None:
        print(f"  {label} ({trip_at:g}): nothing in the way for {OVER_MAX} deg")
    else:
        print(f"  {label} ({trip_at:g}): free for {free:.1f} deg, then " + ", ".join(f"{a} x {b}" for a, b in hits)
              + ("" if free >= ES.OVERTRAVEL else f"   !! under {ES.OVERTRAVEL:g}"))
