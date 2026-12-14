"""
upper_arm.py - parametric FreeCAD model of the upper arm (J2) and the J3 crank.

Builds cad/upper_arm.FCStd plus print files (already laid flat for printing):
  upper_arm_j2.stl     - J2-side plate: saddle that wraps the J2 shaft, elbow 609Z seat, two limit
                         switch cams, three open hooks for the cable bundle on its lower edge
                         (cable_dims.py). Print inner face down (the cams' bevels are 45 deg undersides).
  upper_arm_j3.stl     - J3-side plate, 6803 seat on the crank's journal + elbow 609Z seat
  upper_arm_tie.stl    - print 2 (ties 2 and 3): blocks across the gap between the plates; two ribs on
                         each face sit in two grooves in each plate, 2x M3x12 per plate into nuts
  upper_arm_tie1.stl   - print 1: tie 1, by the shoulder - the same block with no ribs
  j3_crank.stl         - crank: saddle that wraps the J3 shaft, round D17 journal for the J3-side
                         plate's 6803, 40 mm arm, both limit switch cams. Print outer face down,
                         with support under the journal's lower part (it hangs over the cap's slot).
  hub_cap.stl          - print 2 (or cut 2 from 3 mm steel / 4 mm aluminium): flat 25 x 9 plate with
                         two 3.4 holes 17 apart. One under each saddle, on the shaft's flat; 2x M3x16
                         (M3x12 with a 3 mm steel plate) into the nuts in the saddle.
  hub_cap_jig.stl      - tool, print 1: drill and marking jig for cutting the cap plates from a steel
                         sheet. Put its corner fences on a corner of the sheet, drill the two holes
                         (3.4) through it, draw along its two free edges, cut along the lines.
                         With 2 mm steel the screws are M3x12 or M3x14 (M3x16 bottoms out).
Limit switches (endstop_dims.py, limits.py): the J2-side plate and the crank carry two cams each
that run over the roller of a microswitch lying under the shoulder - one cam per end of travel.
Needs turret.FCStd (and through it base.FCStd, pg27.FCStd) in the same folder.

Run headless:
    <FreeCAD.AppImage> freecadcmd cad/upper_arm.py --pass cad/upper_arm.FCStd

Frames: turret frame as in turret.FCStd (shoulder axis along Y at z = shoulder_z).
Each part is modelled in its own link frame - X along the link, Y = joint axis -
and shown at the pose set by pose_j2 / pose_j3 (kinematic angles, as in the viewer:
J2 = upper arm above horizontal, J3 = forearm above horizontal, crank points opposite).

The PG27 shafts end 15.3 mm from the arm's middle, so a hub only has |y| 16..25.5 of shaft to hold.
Lateral stack (|y|): plates 9..16 (forearm |y| < 7.5); +y: J2 hub 16..25.5 inside the turret lug's gap;
-y: 6803 in the plate (16..11), crank collar 16..20.5, crank arm 21..25.5,
J3 drive rod 16.5..20.5 (outside the plate).
The crank-to-rod pin has 0.5 mm to spare at both ends (turret cheek outside the crank, J3 plate
inside the rod), so nothing may stand proud: an M4x8 countersunk screw goes in from the rod's
inner face and into a plain nut sunk in the crank's outer face (thread-lock it, leaving the rod
free to turn). A 609Z (7 mm wide) doesn't fit between the cheek, crank, rod and plate.
"""

import os
import sys

import FreeCAD as App
import Part  # noqa: F401
import Import
import Mesh

out = os.path.abspath(next(a for a in sys.argv if a.endswith(".FCStd")))
here = os.path.dirname(out)
sys.path.insert(0, here)
import endstop_dims as ES
import cable_dims as CB  # noqa: E402

for f in ("pg27", "base", "turret"):
    App.openDocument(os.path.join(here, f + ".FCStd"))
tur = App.getDocument("turret")
doc = App.newDocument("UpperArm")
doc.saveAs(out)

PARAMS = [
    ("shoulder_z", "155 mm",  "shoulder axis height (turret.FCStd shoulder_z)"),
    ("len_l2",     "140 mm",  "shoulder -> elbow"),
    ("R",          "40 mm",   "J3 crank length (= forearm tail); 40 keeps the tail pin clear of the plate at 140 deg"),
    ("pl_in",      "9 mm",    "plate inner face |y| (forearm is |y| < 7.5)"),
    ("pl_t",       "7 mm",    "plate thickness (= 609Z width, bearing sits flush)"),
    ("pl_r",       "18 mm",   "plate half-width / end radius"),
    ("j2_hub_out", "25.5 mm", "J2 hub outer end |y| (cheek inner face at 26)"),
    ("shaft_d",    "7.98 mm", "PG27 shaft"),
    ("flat_depth", "0.98 mm", "D-flat depth: 7.0 mm across the flat on the 7.98 shaft (measured)"),
    ("d_clr",      "0.05 mm", "D-bore clearance; fit test: 0.15 had play"),
    ("nut_w",      "5.7 mm",  "M3 nut across flats (trap)"),
    ("nut_t",      "2.6 mm",  "M3 nut trap thickness"),
    ("b6803_d",    "26 mm",   "6803 OD - J3-side shoulder bearing (17x26x5)"),
    ("b6803_bore", "17 mm",   "6803 bore = crank journal diameter"),
    ("b6803_w",    "5 mm",    "6803 width"),
    ("b6803_fit",  "0 mm",    "6803 seat radial clearance (also the temporary bushing's OD)"),
    ("tmp_clr",    "0.1 mm",  "temporary printed bushing: running clearance on the journal (radius); 0.25 rattled"),
    ("lip_d3",     "20 mm",   "hole through the lip behind the 6803 (journal 17 passes)"),
    ("collar_r",   "10.5 mm", "crank collar pressing the 6803 inner ring (outer ring starts at ~11.5)"),
    ("b609_d",     "22 mm",   "609Z OD"),
    ("b609_w",     "7 mm",    "609Z width"),
    ("b609_fit",   "0 mm",    "608/609 seat clearance (radius); press fit, 0.1 went in freely"),
    ("elb_boss_r", "15 mm",   "elbow boss radius"),
    ("elb_t",      "7 mm",    "plate thickness at the elbow: no boss, the levelling/drive rods pass right outside"),
    ("lip_hole_d", "13 mm",   "hole through the lip behind the 609Z"),
    ("sp_x0",      "25 mm",   "plate tie 1 centre along the link (clear of the J2 clamp jaw, r 18)"),
    ("sp_x1",      "55 mm",   "plate tie 2 centre"),
    ("sp_x2",      "90 mm",   "plate tie 3 centre (forearm folded to 30 deg still clears)"),
    ("web_len",    "16 mm",   "plate tie: length along the link"),
    ("web_hw",     "14 mm",   "plate tie: half-height across the link (plate half-width 18)"),
    ("web_key",    "1.5 mm",  "plate tie: rib height = groove depth in each plate"),
    ("web_fit",    "0.1 mm",  "plate tie: groove clearance per side"),
    ("web_rib_w",  "4 mm",    "plate tie: rib width - narrow, so the groove's roof bridges cleanly with the plate printed inner face down"),
    ("web_rib_x",  "5 mm",    "plate tie: the two ribs' centres either side of the tie's middle (the M3 holes are between them)"),
    ("web_scr_z",  "8 mm",    "plate tie: 2 M3 per plate at +-this across the link"),
    ("tie_end",    "0.3 mm",  "plate tie: shorter than the grooves by this at each end (first-layer flare, top skin)"),
    ("tie_rib_in", "0.4 mm",  "plate tie: ribs lower than the grooves are deep by this (the groove's roof is a bridge and sags)"),
    ("tie_rib_nw", "0.3 mm",  "plate tie: ribs narrower than nominal by this (printed standing they came out too wide for the grooves)"),
    ("m3_clear",   "3.4 mm",  "M3 clearance"),
    ("m3_head_h",  "3.2 mm",  "M3 head counterbore depth (heads flush: the rods pass outside the plates)"),
    ("hub_hw",     "12.5 mm", "cap plate: half-length across the clamp screws"),
    ("sad_hw",     "14 mm",   "saddle block half-width: 2.45 of wall outside each nut slot (the slot ends 11.55 out)"),
    ("hub_top",    "11 mm",   "hub saddle: height over the shaft axis (the lower levelling rod passes 12.2 above it)"),
    ("sad_low",    "2.2 mm",  "saddle reaches this far past the shaft axis: it wraps 244 deg of the shaft and stops 0.8 short of the flat (3.01)"),
    ("cap_t",      "6.5 mm",  "printed cap plate thickness (metal: 3 mm steel or 4 mm aluminium)"),
    ("cap_w",      "9 mm",    "cap plate width along the shaft"),
    ("cl_x",       "8.5 mm",  "clamp screws: distance from the shaft axis"),
    ("jig_h",      "12 mm",   "cap drill jig: height of the block over the sheet (drill guide length)"),
    ("jig_hole",   "3.5 mm",  "cap drill jig: guide hole for the 3.4 drill (a printed hole comes out a little small)"),
    ("jig_fence",  "4 mm",    "cap drill jig: corner fence thickness"),
    ("jig_lip",    "1.8 mm",  "cap drill jig: fences reach this far down the sheet's edges (less than the 2 mm sheet, so the jig sits on the sheet, not the bench)"),
    ("jig_reach",  "35 mm",   "cap drill jig: fences run this far along the sheet's edges from its corner"),
    ("cl_nut_x",   "5.6 mm",  "clamp nut slot: plastic between it and the saddle's under face. This high the slot's corner is 2.4 from the bore (1.6 at 3.6) and an M3x16 still passes the nut by 0.7"),
    ("cr_y0",      "25.5 mm", "crank hub outer end |y|"),
    ("cr_t",       "4.5 mm",  "crank arm thickness (|y| 21..25.5)"),
    ("cr_w",       "16 mm",   "crank arm width"),
    ("cr_tip_flat", "6.5 mm",  "crank tip: its corner towards the turret plate (forearm up) is cut back to this from the pin, "
                               "the drive rod eye's radius - the r 8 tip met the plate 2.2 deg past the high trip"),
    ("cr_boss_r",  "12 mm",   "crank root ring around the J3 shaft, |y| 20.5..25.5"),
    ("cl_bolt_d",  "3.4 mm",  "clamp screw M3"),
    ("cl_head_d",  "6.2 mm",  "M3 head counterbore"),
    ("pin_d",      "4.2 mm",  "M4 pin hole (crank-rod)"),
    ("m4_nut_w",   "7.2 mm",  "M4 nut pocket across flats (nut 7.0)"),
    ("m4_nut_h",   "3.3 mm",  "M4 plain nut pocket depth (nut 3.2): flush with the crank's outer face"),
    ("pose_j2",    "60 deg",  "display pose: upper arm above horizontal"),
    ("pose_j3",    "-30 deg", "display pose: forearm above horizontal"),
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
YROT = App.Rotation(App.Vector(1, 0, 0), -90)   # Part::Cylinder axis Z -> +Y


def expr(o, prop, e):
    o.setExpression(prop, e)


def place(o, x="0 mm", y="0 mm", z="0 mm"):
    expr(o, ".Placement.Base.x", x)
    expr(o, ".Placement.Base.y", y)
    expr(o, ".Placement.Base.z", z)


def cyl_y(name, r, y0, y1, x="0 mm", z="0 mm"):
    """Cylinder along Y from y0 to y1 (expressions, y1 > y0)."""
    o = doc.addObject("Part::Cylinder", name)
    expr(o, "Radius", r)
    expr(o, "Height", f"({y1}) - ({y0})")
    o.Placement.Rotation = YROT
    place(o, x, y0, z)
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


def box(name, lx, ly, lz, x, y, z):
    o = doc.addObject("Part::Box", name)
    for k, v in (("Length", lx), ("Width", ly), ("Height", lz)):
        expr(o, k, v)
    place(o, x, y, z)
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
    t = tools if not isinstance(tools, list) else fuse(name + "_Tools", tools)
    o = doc.addObject("Part::Cut", name)
    o.Base, o.Tool = b, t
    hide(b, t)
    return o


def cable_hook(name, x, sgn, y0, pl_r, ang=None):
    """Open hook for the cable bundle on the plate's lower edge (cable_dims.py): a post down from the edge, a
    foot along it and a lip back up that leaves CB.HOOK_GAP to the edge as the way in. In the plate's plane, so
    it prints flat with the plate. x = middle of the pocket along the link, sgn = +1 if it opens towards +x.
    With ang it is built under the shoulder axis instead and turned to that direction on the plate's round end."""
    t, w, h, g = CB.HOOK_T, CB.HOOK_W, CB.HOOK_H, CB.HOOK_GAP
    z0 = -pl_r
    if ang is not None:
        g -= 1.7                                    # the round end's edge is that much higher over the lip
    root = z0 + (6.0 if ang is not None else 2.0)   # into the plate (deeper under the round end, whose edge curves away)
    prof = [(0, root), (t, root), (t, z0 - h), (t + w, z0 - h), (t + w, z0 - g), (2 * t + w, z0 - g),
            (2 * t + w, z0 - h - t), (0, z0 - h - t)]
    xm = 0.0 if ang is not None else x
    pts = [App.Vector(xm + sgn * (u - t - w / 2), y0, z) for u, z in prof]
    s = Part.Face(Part.makePolygon(pts + pts[:1])).extrude(App.Vector(0, CB.HOOK_Y, 0))
    if ang is not None:
        s.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), -(ang - 270.0))
    o = doc.addObject("Part::Feature", name)
    o.Shape = s
    return o


def cam(name, ang, r0, face_y, back, bevel):
    """Limit switch cam: a bar along the radius at ang (deg, in the part's frame) from r0 out to
    ES.CAM_R, from its working face at face_y back to `back`. The working face is a flat
    ES.CAM_FLAT wide along the cam's path; both flanks are bevelled 45 deg from it for `bevel`
    of height, which is more than the free roller stands above the flat - so the roller meets a
    bevel, never a wall, from either side."""
    a, sg = ES.CAM_FLAT / 2, (1 if back > face_y else -1)
    w = a + bevel
    prof = [(-w, face_y + sg * bevel), (-a, face_y), (a, face_y), (w, face_y + sg * bevel), (w, back), (-w, back)]
    pts = [App.Vector(r0, y, t) for t, y in prof]
    s = Part.Face(Part.makePolygon(pts + pts[:1])).extrude(App.Vector(ES.CAM_R - r0, 0, 0))
    s.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), -ang)
    o = doc.addObject("Part::Feature", name)
    o.Shape = s
    return o


def plate(name, y0, y1):
    """Link outline (stadium) in the X/Z plane between y0 and y1."""
    parts = [box(name + "_B", f"{P}len_l2", f"({y1}) - ({y0})", f"2 * {P}pl_r", "0 mm", y0, f"-{P}pl_r"),
             cyl_y(name + "_S", f"{P}pl_r", y0, y1),
             cyl_y(name + "_E", f"{P}pl_r", y0, y1, x=f"{P}len_l2")]
    return fuse(name, parts)


def tie_tools(name, x, face, side):
    """Two grooves for a plate tie's ribs in the plate's inner face (y = side * face), plus 2 M3
    clearance holes with head counterbores in the outer face (y = side * (face + pl_t))."""
    y0 = f"{face} - 0.01 mm" if side > 0 else f"-{face} - {P}web_key"
    t = [box(f"{name}_Groove{k}", f"{P}web_rib_w + 2 * {P}web_fit", f"{P}web_key + 0.01 mm", f"2 * ({P}web_hw + {P}web_fit)",
             f"{x} + {sx} * {P}web_rib_x - {P}web_rib_w / 2 - {P}web_fit", y0, f"-{P}web_hw - {P}web_fit")
         for k, sx in enumerate((1, -1))]
    out = f"{face} + {P}pl_t"
    for k, z in enumerate((f"{P}web_scr_z", f"-{P}web_scr_z")):
        if side > 0:
            t += [cyl_y(f"{name}_H{k}", f"{P}m3_clear / 2", f"{face} - 1 mm", f"{out} + 1 mm", x=x, z=z),
                  cyl_y(f"{name}_CB{k}", f"{P}cl_head_d / 2", f"{out} - {P}m3_head_h", f"{out} + 1 mm", x=x, z=z)]
        else:
            t += [cyl_y(f"{name}_H{k}", f"{P}m3_clear / 2", f"-({out}) - 1 mm", f"-{face} + 1 mm", x=x, z=z),
                  cyl_y(f"{name}_CB{k}", f"{P}cl_head_d / 2", f"-({out}) - 1 mm", f"-({out}) + {P}m3_head_h", x=x, z=z)]
    return t


# ------------------------------------------------------- upper arm, J2 side ---
pj2 = plate("PlateJ2", f"{P}pl_in", f"{P}pl_in + {P}pl_t")
elb2 = cyl_y("ElbowBossJ2", f"{P}elb_boss_r", f"{P}pl_in", f"{P}pl_in + {P}elb_t", x=f"{P}len_l2")
# J2 hub. The shaft stops 0.7 mm inside the plate, so all that can grip it lies between the plate and
# the turret cheek (|y| 16..25.5), and a split ring of that size is far too stiff to close. So the hub
# is two parts. The saddle on the plate carries a round bore that wraps 244 deg of the shaft and is
# open underneath, where the shaft's flat looks out 0.8 mm past the saddle. A flat plate lies on
# that flat and 2x M3 pull it up: the flat bears on the plate, the plate's screws take the torque as
# a push on one and a pull on the other, and the shaft is pressed up into the bore - no play, and
# nothing has to bend. The screws' pull goes from each nut round its slot into the saddle's top, through
# the wall outside the slot and the neck between the slot and the bore: both are 2.4 (they were 0.95
# and 1.6, too thin). Being flat, the plate can be printed or cut from sheet metal. It is under
# the hub (arm frame -Z) because the lower levelling rod passes 12.2 mm above the axis.
hy0, hy1 = f"{P}pl_in + {P}pl_t", f"{P}j2_hub_out"
FLAT = f"({P}shaft_d / 2 - {P}flat_depth)"                # the shaft's flat, from its axis
hub2 = box("HubJ2", f"2 * {P}sad_hw", f"({hy1}) - ({hy0}) + 0.01 mm", f"{P}hub_top + {P}sad_low",
           f"-{P}sad_hw", f"({hy0}) - 0.01 mm", f"-{P}sad_low")
# limit switch cams on the shoulder end: 0.5 mm thinner than the plate, so they pass 1 mm from the lower
# levelling rod (y 16.5) and 1.2 mm inside the head of the M4 pin that holds it to the turret's ear
lim2 = [cam(f"LimCamJ2_{k}", a, 15, ES.J2_FACE, ES.J2_FACE + ES.J2_CAM_T, ES.J2_BEVEL)
        for k, a in enumerate(ES.J2_CAMS)]
# hooks for the cable bundle along the lower edge (cable_dims.py); the one by the shoulder opens forwards
PL_IN, PL_R = 9.0, 18.0     # = pl_in, pl_r
hooks2 = [cable_hook(f"CableHookJ2_{k}", x, sg, PL_IN, PL_R) for k, (x, sg) in enumerate(CB.HOOKS)]
hooks2.append(cable_hook("CableHookJ2_S", 0, 1, PL_IN, PL_R, CB.HOOK_SHOULDER))
j2_solid = fuse("J2Solid", [pj2, hub2, elb2] + lim2 + hooks2)
# the bore runs 1.5 mm into the plate as a closed pocket for the shaft's tip
j2_tools = [cyl_y("BoreJ2", f"{P}shaft_d / 2 + {P}d_clr", f"({hy0}) - 1.5 mm", f"({hy1}) + 1 mm")]
yc2 = f"({hy1}) - {P}cap_w / 2"


def clamp_tools(name, yc, y_open, sgn):
    """Nut slots and screw holes of a saddle whose cap plate is at -Z; yc = the screws' y,
    y_open = the end face the nut slots open on, sgn = +1 if that face is at the higher y."""
    t = []
    for k, sx in enumerate((1, -1)):
        xc = f"{sx} * {P}cl_x"
        ylen = f"abs(({y_open}) - ({yc})) + {P}nut_w / 2 + 1.2 mm"
        y0 = f"{yc} - {P}nut_w / 2 - 0.2 mm" if sgn > 0 else f"({y_open}) - 1 mm"
        t += [box(f"{name}Nut{k}", f"{P}nut_w + 0.4 mm", ylen, f"{P}nut_t",
                  f"{xc} - {P}nut_w / 2 - 0.2 mm", y0, f"{P}cl_nut_x - {P}sad_low"),
              box(f"{name}Bolt{k}", f"{P}cl_bolt_d", f"{P}cl_bolt_d", f"{P}hub_top + {P}sad_low - 0.5 mm",
                  f"{xc} - {P}cl_bolt_d / 2", f"{yc} - {P}cl_bolt_d / 2", f"-{P}sad_low - 1 mm")]
    return t


def cap_plate(name, y0):
    """The flat cap: lies on the shaft's flat, two clearance holes."""
    b = box(name + "_B", f"2 * {P}hub_hw", f"{P}cap_w", f"{P}cap_t", f"-{P}hub_hw", y0, f"-{FLAT} - {P}cap_t")
    holes = [box(f"{name}_H{k}", f"{P}cl_bolt_d", f"{P}cl_bolt_d", f"{P}cap_t + 2 mm", f"{sx} * {P}cl_x - {P}cl_bolt_d / 2",
                 f"({y0}) + {P}cap_w / 2 - {P}cl_bolt_d / 2", f"-{FLAT} - {P}cap_t - 1 mm") for k, sx in enumerate((1, -1))]
    return cut(name, b, holes)


j2_tools += clamp_tools("ClampJ2_", yc2, hy1, 1)
cap_j2 = cap_plate("UpperArmJ2Cap", f"({hy1}) - {P}cap_w")
cap_j2.Label = "J2 hub cap plate (print or sheet metal, 2x M3 + nuts)"
j2_tools += [cyl_y("Seat609J2", f"{P}b609_d / 2 + {P}b609_fit", f"{P}pl_in + {P}elb_t - {P}b609_w",
                   f"{P}pl_in + {P}elb_t + 1 mm", x=f"{P}len_l2"),
             cyl_y("LipJ2", f"{P}lip_hole_d / 2", f"{P}pl_in - 1 mm", f"{P}pl_in + {P}elb_t", x=f"{P}len_l2")]
TIES = (f"{P}sp_x0", f"{P}sp_x1", f"{P}sp_x2")
for k, x in enumerate(TIES):
    j2_tools += tie_tools(f"TieJ2_{k}", x, f"{P}pl_in", +1)
plate_j2 = cut("UpperArmJ2", j2_solid, j2_tools)
plate_j2.Label = "Upper arm, J2 side (print)"

# ------------------------------------------------------- upper arm, J3 side ---
pj3 = plate("PlateJ3", f"-{P}pl_in - {P}pl_t", f"-{P}pl_in")
elb3 = cyl_y("ElbowBossJ3", f"{P}elb_boss_r", f"-{P}pl_in - {P}elb_t", f"-{P}pl_in", x=f"{P}len_l2")
j3_solid = fuse("J3Solid", [pj3, elb3])
# shoulder: 6803 sits inside the plate (outer face flush), a lip on the inner side holds it;
# the crank's 17 mm journal runs through. Until the 6803 arrives, a printed bushing of the
# same size goes in the same seat (temp_bushing_6803.stl).
j3_tools = [cyl_y("Seat6803", f"{P}b6803_d / 2 + {P}b6803_fit", f"-{P}pl_in - {P}pl_t - 1 mm",
                  f"-{P}pl_in - {P}pl_t + {P}b6803_w"),
            cyl_y("Lip6803", f"{P}lip_d3 / 2", f"-{P}pl_in - {P}pl_t + {P}b6803_w - 0.01 mm", f"-{P}pl_in + 1 mm"),
            cyl_y("Seat609J3", f"{P}b609_d / 2 + {P}b609_fit", f"-{P}pl_in - {P}elb_t - 1 mm",
                  f"-{P}pl_in - {P}elb_t + {P}b609_w", x=f"{P}len_l2"),
            cyl_y("LipJ3", f"{P}lip_hole_d / 2", f"-{P}pl_in - {P}elb_t", f"-{P}pl_in + 1 mm", x=f"{P}len_l2")]
for k, x in enumerate(TIES):
    j3_tools += tie_tools(f"TieJ3_{k}", x, f"{P}pl_in", -1)
plate_j3 = cut("UpperArmJ3", j3_solid, j3_tools)
plate_j3.Label = "Upper arm, J3 side (print)"

# plate ties: a block across the gap with two ribs on each face sitting in two grooves in each plate
# (the form fit takes the racking, not the screws), 2 M3x12 from each plate into nuts in the tie.
# Ribs, not one wide tenon: the plates print inner face down, and a 4 mm groove bridges cleanly where
# a 13 mm pocket sags. They run the tie's whole height, so the tie prints standing with no overhang.
# The tie is a little smaller than the grooves all round (tie_end, tie_rib_in, tie_rib_nw): the plates
# are printed already, and the first tie did not go in.
# Tie 1 has no ribs. With the plates on the shafts they can only part by 1.0 mm (each saddle / the
# crank is 0.5 mm off its cheek), and the ribs need 2.2 to ride across the plate faces into the
# grooves, which stop short of the plates' edges. Ties 2 and 3 sit further out, where the plates
# flex apart enough to let the ribs in; at tie 1, 25 mm from the shafts, they don't.
spacers = []
TIE_HW = f"({P}web_hw - {P}tie_end)"
RIB_W = f"({P}web_rib_w - {P}tie_rib_nw)"
RIB_H = f"({P}web_key - {P}tie_rib_in)"
for k, x in enumerate(TIES):
    body = box(f"TieBody{k}", f"{P}web_len", f"2 * {P}pl_in", f"2 * {TIE_HW}",
               f"{x} - {P}web_len / 2", f"-{P}pl_in", f"-{TIE_HW}")
    keys = [box(f"TieKey{k}_{t}{j}", RIB_W, f"{RIB_H} + 0.01 mm", f"2 * {TIE_HW}",
                f"{x} + {sx} * {P}web_rib_x - {RIB_W} / 2", y0, f"-{TIE_HW}")
            for t, y0 in (("P", f"{P}pl_in - 0.01 mm"), ("N", f"-{P}pl_in - {RIB_H}"))
            for j, sx in enumerate((1, -1))] if k else []
    holes = []
    for j, (z, sz) in enumerate(((f"{P}web_scr_z", 1), (f"-{P}web_scr_z", -1))):
        holes.append(cyl_y(f"TieHole{k}_{j}", f"{P}m3_clear / 2", f"-{P}pl_in - {P}web_key - 1 mm",
                           f"{P}pl_in + {P}web_key + 1 mm", x=x, z=z))
        # nut slots 3 mm inside each face, open to the tie's top/bottom edge and deep enough for the
        # nut to sit on the slot's end with its thread on the screw's axis
        for t, yn in (("P", f"{P}pl_in - 3 mm - {P}nut_t"), ("N", f"-{P}pl_in + 3 mm")):
            holes.append(box(f"TieNut{k}_{j}{t}", f"{P}nut_w + 0.3 mm", f"{P}nut_t", f"{P}web_hw",
                             f"{x} - ({P}nut_w + 0.3 mm) / 2", yn,
                             f"{z} - {P}nut_w / 2" if sz > 0 else f"{z} + {P}nut_w / 2 - {P}web_hw"))
    s = cut(f"Spacer{k}", fuse(f"TieSolid{k}", [body] + keys) if keys else body, holes)
    s.Label = f"Plate tie {k + 1}{'' if keys else ', no ribs'} (print, 4x M3x12 + nuts)"
    spacers.append(s)

tb_o = cyl_y("TmpBush_O", f"{P}b6803_d / 2", f"-{P}pl_in - {P}pl_t", f"-{P}pl_in - {P}pl_t + {P}b6803_w")
tb_i = cyl_y("TmpBush_I", f"{P}b6803_bore / 2 + {P}tmp_clr", f"-{P}pl_in - {P}pl_t - 1 mm", f"-{P}pl_in - {P}pl_t + {P}b6803_w + 1 mm")
temp_bush = cut("TempBushing6803", tb_o, tb_i)
temp_bush.Label = "Temporary bushing in place of the 6803 (print, PETG)"
b6_o = cyl_y("B6803_O", f"{P}b6803_d / 2", f"-{P}pl_in - {P}pl_t", f"-{P}pl_in - {P}pl_t + {P}b6803_w")
b6_i = cyl_y("B6803_I", f"{P}b6803_bore / 2", f"-{P}pl_in - {P}pl_t - 1 mm", f"-{P}pl_in - {P}pl_t + {P}b6803_w + 1 mm")
bearing6803 = cut("Bearing6803", b6_o, b6_i)
bearing6803.Label = "6803 (17x26x5), bought"
bearing6803.Visibility = False

ua = doc.addObject("App::Part", "UpperArm")
ua.Label = "Upper arm L2 (posed)"
for o in (plate_j2, cap_j2, plate_j3, *spacers, temp_bush, bearing6803):
    ua.addObject(o)
ua.Placement.Rotation.Axis = App.Vector(0, 1, 0)
expr(ua, ".Placement.Rotation.Angle", f"-{P}pose_j2")
expr(ua, ".Placement.Base.z", f"{P}shoulder_z")

# ------------------------------------------------------------- J3 crank ---
# journal for the 6803 inner ring, from the crank out to the plate's lip
cr_hub = cyl_y("CrankHub", f"{P}b6803_bore / 2", f"-{P}cr_y0", f"-{P}pl_in - {P}pl_t + {P}b6803_w")
cr_collar = cyl_y("CrankCollar", f"{P}collar_r", f"-{P}cr_y0", f"-{P}pl_in - {P}pl_t")
cr_arm = box("CrankArm", f"{P}R", f"{P}cr_t", f"{P}cr_w", "0 mm", f"-{P}cr_y0", f"-{P}cr_w / 2")
cr_tip = cyl_y("CrankTip", f"{P}cr_w / 2", f"-{P}cr_y0", f"-{P}cr_y0 + {P}cr_t", x=f"{P}R")
cr_ring = cyl_y("CrankRing", f"{P}cr_boss_r", f"-{P}cr_y0", f"-{P}cr_y0 + 5 mm")
# hub: the same saddle + flat plate as on J2, the plate under the root (crank frame -Z). There it stays
# in the upper half over the whole J3 range, clear of the limit switch under the shoulder. The plate
# sits in a notch: the arm's lower edge is cut back to the saddle on one side, and on the other an ear
# hangs down past the plate's end - that ear carries the low-limit cam. The journal and its
# collar are full circles, so their lower part hangs over the plate's place when the crank prints
# outer face down: that spot needs support. (Cut flat there it printed without, but the 6803 held
# the journal over 210 deg only, and the ends of that arc face just 15 deg off the flat's direction -
# a radial clearance c let the plate move 3.9 c that way.)
y3a, y3b = f"-{P}cr_y0", f"-{P}pl_in - {P}pl_t"
cr_blk = box("CrankBlock", f"2 * {P}sad_hw", f"({y3b}) - ({y3a}) - 0.5 mm", f"{P}hub_top + {P}sad_low",
             f"-{P}sad_hw", y3a, f"-{P}sad_low")
EAR_X = f"-{P}hub_hw - 4.5 mm"
cr_ear = [box("CrankEar_U", "4.6 mm", f"({y3b}) - ({y3a}) - 0.5 mm", f"{P}sad_low + 3 mm", EAR_X, y3a, f"-{P}sad_low"),
          box("CrankEar_L", "4.2 mm", f"({y3b}) - ({y3a}) - 0.5 mm", f"{FLAT} + {P}cap_t - {P}sad_low + 0.01 mm",
              EAR_X, y3a, f"-{FLAT} - {P}cap_t")]
# limit switch cams in the crank arm's plane (the drive rod runs inside it): the high-limit one
# on the saddle, the low-limit one on the ear (it starts outside the cap plate's place)
lim3 = [cam("LimCamJ3_0", ES.J3_CAMS[0], 15.4, ES.J3_FACE, ES.J3_FACE - ES.J3_CAM_T, ES.J3_BEVEL),
        cam("LimCamJ3_1", ES.J3_CAMS[1], 10, ES.J3_FACE, ES.J3_FACE - ES.J3_CAM_T, ES.J3_BEVEL)]
cr_solid = fuse("CrankSolid", [cr_hub, cr_collar, cr_arm, cr_tip, cr_ring, cr_blk] + cr_ear + lim3)
yc3 = f"({y3a}) + {P}cap_w / 2"
cr_tools = [cyl_y("BoreJ3", f"{P}shaft_d / 2 + {P}d_clr", f"({y3a}) - 1 mm", f"({y3b}) + 1.5 mm"),
            cyl_y("CrankPin", f"{P}pin_d / 2", f"-{P}cr_y0 - 1 mm", f"-{P}cr_y0 + {P}cr_t + 1 mm", x=f"{P}R"),
            hex_y("CrankPinNut", f"{P}m4_nut_w", f"-{P}cr_y0 - 1 mm", f"-{P}cr_y0 + {P}m4_nut_h", x=f"{P}R"),
            # the plate's place: as far as the saddle goes, the collar and the journal stay round
            box("CrankCapRoom", f"2 * {P}hub_hw + 0.6 mm", f"({y3b}) - ({y3a}) + 0.5 mm", "30 mm",
                f"-{P}hub_hw - 0.3 mm", f"({y3a}) - 1 mm", f"-{P}sad_low - 30 mm")]
# The tip's corner that comes down on the turret plate when the forearm is up: with the crank at J3 + 180 the
# plate is TIP_FLAT_DEG off the arm's line, towards +Z of the crank's frame, when the tip gets there (J3 39..41).
# A flat there, as far from the pin as the drive rod's eye reaches, leaves 2.3 of wall round the nut's corners.
TIP_FLAT_DEG = 50.0
doc.recompute()
_tf = Part.makeBox(10, ss.cr_t.Value + 2, 40, App.Vector(ss.cr_tip_flat.Value, -ss.cr_y0.Value - 1, -20))
_tf.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), -TIP_FLAT_DEG)
_tf.translate(App.Vector(ss.R.Value, 0, 0))
tip_flat = doc.addObject("Part::Feature", "CrankTipFlat")
tip_flat.Shape = _tf
cr_tools.append(tip_flat)
g = clamp_tools("ClampCrank_", yc3, y3a, -1)
crank_cap = cap_plate("J3CrankCap", y3a)
crank_cap.Label = "J3 crank cap plate (print or sheet metal, 2x M3 + nuts)"
crank = cut("J3Crank", cr_solid, cr_tools + g)
crank.Label = "J3 crank (print)"
cp = doc.addObject("App::Part", "Crank")
cp.Label = "J3 crank (posed)"
cp.addObject(crank)
cp.addObject(crank_cap)
cp.Placement.Rotation.Axis = App.Vector(0, 1, 0)
expr(cp, ".Placement.Rotation.Angle", f"-({P}pose_j3 + 180 deg)")
expr(cp, ".Placement.Base.z", f"{P}shoulder_z")

# ---------------------------------------------------- cap drill jig ---
# A tool for cutting the cap plates from a steel sheet, in its own frame: the sheet's top face at
# z = 0, the sheet at x, y >= 0 with its corner on the origin. The block over the sheet is the cap's
# outline exactly (2 hub_hw x cap_w): its two free edges are the cut lines to draw. Two fences hang
# jig_lip down the sheet's edges and run along them past the block, which squares the jig on the
# corner; outside the sheet they cover nothing that has to be drawn.
JL, JW = f"2 * {P}hub_hw", f"{P}cap_w"
jig_solid = fuse("CapJigSolid", [
    box("CapJigBlock", JL, JW, f"{P}jig_h", "0 mm", "0 mm", "0 mm"),
    box("CapJigFenceX", f"{P}jig_fence", f"{P}jig_reach + {P}jig_fence", f"{P}jig_h + {P}jig_lip",
        f"-{P}jig_fence", f"-{P}jig_fence", f"-{P}jig_lip"),
    box("CapJigFenceY", f"{P}jig_reach + {P}jig_fence", f"{P}jig_fence", f"{P}jig_h + {P}jig_lip",
        f"-{P}jig_fence", f"-{P}jig_fence", f"-{P}jig_lip")])
jig_tools = []
for k, x in enumerate((f"{P}hub_hw - {P}cl_x", f"{P}hub_hw + {P}cl_x")):
    o = doc.addObject("Part::Cylinder", f"CapJigHole{k}")
    expr(o, "Radius", f"{P}jig_hole / 2"); expr(o, "Height", f"{P}jig_h + 2 mm")
    place(o, x, f"{P}cap_w / 2", "-1 mm")
    c = doc.addObject("Part::Cone", f"CapJigChamfer{k}")     # lead-in for the drill
    expr(c, "Radius1", f"{P}jig_hole / 2"); expr(c, "Radius2", f"{P}jig_hole / 2 + 1 mm"); expr(c, "Height", "1.01 mm")
    place(c, x, f"{P}cap_w / 2", f"{P}jig_h - 1 mm")
    jig_tools += [o, c]
# relief in the fences' inside corner for a burr or a rounded corner of the sheet
o = doc.addObject("Part::Cylinder", "CapJigCornerRelief")
expr(o, "Radius", "1 mm"); expr(o, "Height", f"{P}jig_lip + 1 mm")
place(o, "-0.3 mm", "-0.3 mm", f"-{P}jig_lip - 0.5 mm")
jig_tools.append(o)
cap_jig = cut("HubCapJig", jig_solid, jig_tools)
cap_jig.Label = "Hub cap drill / marking jig (tool, print)"
cap_jig.Visibility = False

# ----------------------------------------------------------- context ---
ctx = doc.addObject("App::DocumentObjectGroup", "Turret_context")
for n in ("TurretBody", "J1Hub", "J1HubScrews", "J2_Motor", "J3_Motor", "Ctx_BaseHousing", "Ctx_Bearing_51211", "Ctx_J1_Motor"):
    lk = doc.addObject("App::Link", "Ctx_" + n.replace("Ctx_", ""))
    lk.LinkedObject = tur.getObject(n)
    lk.LinkTransform = True
    ctx.addObject(lk)

doc.recompute()
bad = [o.Name for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
if bad:
    sys.exit(f"recompute failed: {bad}")
doc.save()

# ----------------------------------------------------------- exports ---
def export(part, stem, rot):
    s = part.Shape.copy()
    s.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), rot)
    s.translate(App.Vector(0, 0, -s.BoundBox.ZMin))
    Import.export([Part.show(s, stem)], os.path.join(here, stem + ".step"))
    m = Mesh.Mesh()
    m.addFacets(s.tessellate(0.05))
    m.write(os.path.join(here, stem + ".stl"))
    doc.removeObject(stem)


export(plate_j2, "upper_arm_j2", 90)      # inner face (y = +pl_in) on the bed
export(plate_j3, "upper_arm_j3", -90)     # inner face (y = -pl_in) on the bed
export(spacers[1], "upper_arm_tie", 0)   # print 2; standing on its edge, ribs upright on the two sides
export(spacers[0], "upper_arm_tie1", 0)  # print 1; the same, no ribs
export(crank, "j3_crank", 90)             # hub/arm outer face (y = -cr_y0) on the bed
export(cap_j2, "hub_cap", 0)               # print 2, flat (the crank's plate is the same part)
export(temp_bush, "temp_bushing_6803", 90)
export(cap_jig, "hub_cap_jig", 180)        # top face on the bed: the guide holes print round, the fences point up

for o in (plate_j2, cap_j2, plate_j3, *spacers, crank, crank_cap, temp_bush, cap_jig):
    s = o.Shape
    print(f"{o.Name:12s} vol {s.Volume / 1000:6.2f} cm3 valid {s.isValid()} solids {len(s.Solids)}")

# ------------------------------------------------- interference sweep ---
static = {o.LinkedObject.Name: o.Shape for o in ctx.Group}
# the J2/J3 shafts turn with the upper arm / crank, so leave the shaft + boss out of the static set
pgd = App.getDocument("pg27")
for n, lk in (("J2_Motor", "J2_Motor"), ("J3_Motor", "J3_Motor")):
    m = tur.getObject(lk)
    body = pgd.getObject("Motor_NEMA17").Shape.fuse([pgd.getObject(k).Shape for k in ("Flange", "Gearbox")])
    body.Placement = m.Placement.multiply(body.Placement)
    static[n] = body


def posed(shape, ang_deg):
    s = shape.copy()
    s.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), -ang_deg)
    s.translate(App.Vector(0, 0, ss.shoulder_z.Value))
    return s


arm_parts = {o.Name: o.Shape for o in (plate_j2, cap_j2, plate_j3, *spacers, temp_bush)}
crank_all = Part.makeCompound([crank.Shape, crank_cap.Shape])
worst = {}
for j2 in (35, 60, 90, 120, 150):
    for j3 in (-70, -48, -26, -4, 18, ES.J3_LIM[1]):
        rel = j3 - j2
        if not -150 <= rel <= -40:   # angle between the links = 180 + rel: 30..140 deg
            continue
        arm = {k: posed(v, j2) for k, v in arm_parts.items()}
        cr = posed(crank_all, j3 + 180)
        for an, a in list(arm.items()) + [("J3Crank", cr)]:
            for sn, s in static.items():
                v = a.common(s).Volume
                if v > 0.01:
                    worst[(an, sn)] = max(worst.get((an, sn), 0), v)
        for an, a in arm.items():
            v = a.common(cr).Volume
            if v > 0.01:
                worst[(an, "J3Crank")] = max(worst.get((an, "J3Crank"), 0), v)
print(f"interference sweep (J2 35..150, J3 -70..{ES.J3_LIM[1]:g}, links 30..140 deg apart):")
print("  none" if not worst else "\n".join(f"  {a} x {b}: {v:.1f} mm3" for (a, b), v in worst.items()))
