"""
limits.py - limit switches for J1, J2 and J3: three bare roller-lever microswitches (KW11-3Z-5A,
the Omron SS-5GL2 case), the printed bracket that carries two of them on the turret, the collar
that carries the third on the base, the J1 flag - plus the checks that the cams work them.

Builds cad/limits.FCStd and the print files
  limit_plate.stl/.step  - bracket on the turret plate between the cheeks: a seat for the J2 switch
                           behind the J1 axis and one for the J3 switch in front, an arm out over
                           the plate's rear edge for the J1 flag, a rail along the J2-side cheek
                           for the cable bundle (cable_dims.py) and three tie blocks that take the J2/J3
                           switch leads to it. Print flat, no supports.
  limit_flag.stl/.step   - J1 flag: a saddle that slides onto the end of that arm, M3x12 + nut; its
                           underside is the J1 cam (flat + two 45 deg bevels). It hangs 25 mm under the
                           arm, so the roller used to bend the thin arm up and twist it: now the flag also
                           bears on the turret plate's rim and a lip reaches under the plate, so the
                           roller's push goes straight into the turret. Print on its outer face.
  limit_collar_front.stl - half collar round the base housing with the riser the J1 switch stands on,
  limit_collar_rear.stl  - the other half with the pad for the SKR Pico's plate (electronics.py);
                           4x M3x20 + nuts pull them together. Print both as modelled.
Hardware for the switches: J2/J3 4x M2.5x12 and 4 M2.5 nuts (the user has no M2 nuts); J1 2x M2x12 and 2 M2 nuts.
Needs upper_arm.FCStd (and the files it uses) in the same folder; endstop_dims.py holds the
switch's dimensions and the installation numbers, read that first.

Run headless:
    <FreeCAD.AppImage> freecadcmd cad/limits.py --pass cad/limits.FCStd

Layout (turret frame, shoulder axis along Y at z = shoulder_z): the J2 and J3 switches lie flat on
seats 6 mm above the turret plate, their rollers 23.8 mm under the shoulder axis and 3.35 mm either
side of the J1 axis. J2's is behind the axis, lever face to +y: the two cams on the J2-side plate
(y 9..15.5) pass over its roller. J3's is the same thing turned half a turn: in front, lever face
to -y, under the cams on the crank's root ring (y -25.5..-20.5). One switch per joint trips at both
ends of travel. J1's switch stands against a riser on a collar clamped round the base housing,
lever face up, roller on top; the flag hangs from the bracket's arm behind the turret and passes
over it from either side.
A cam's flat holds the roller 0.6 mm past the switch's click; each switch slides towards its cam on
two slotted M2 screws to get that right (J2/J3: 1.5 mm away from the nominal place, 4 mm towards the cam).

The J2/J3 switch screws go in from above with a screwdriver; their nuts lie in closed tracks in the
bracket's floor. A track is a channel 4.3 wide (the nut's flats: it cannot turn) with a 0.4 mm floor
under it (it cannot fall out, on the turret or off it) and the seat block for a roof (what the screw
pulls it up against). In front of each seat, under the lever, the channel comes out from under the block
as an open bay: the nut is dropped in there from above and pushed back under the seat, and can be
nudged along from there with a pin while the screw is started. (Until 2026-12-15 the slots were open
underneath and the turret plate was meant to hold the nuts in: on the arm they would not stay put, the
user ended up with the screws from below and the nuts on top, worked with two pairs of tweezers.)
Screwdriver from above (checked in the model, 3 mm shaft): J3's two screws are free with the upper arm
leant back (J2 120..150) and the crank on its high cam, 0.8 mm beside the J3-side plate's hub - the shaft
has to be 45 mm or longer; J2's two are free with the upper arm on its low cam (J2 36).

Fitting:
  1. Solder the leads to the switches first (COM and NC, or COM and NO - see the README).
  2. Take out the two hub screws at the front (x = +-13, y = -7.5). Bracket down between the
     cheeks, the two screws back as M3x25, their heads down the two wells in the seats.
  3. An M2.5 nut into each of the four bays in front of the seats, flats along the channel, pushed
     back under the seat. A switch on each seat, lever towards the nearer cheek, its hinge end
     against the fence; 2x M2.5x12 down through it into the nuts, from above. Loose.
  4. Arm on. Turn the joint by hand until a cam's flat is over the roller (J3: the high cam with the
     upper arm leant back; J2: the low cam). Slide the switch away from the cam until it clicks open,
     then towards it until it clicks, then 0.6 mm more; tighten from above. Turn the cam off the
     roller: the switch must click back (if not, it is too close). Then the other cam of that joint:
     it must click on its bevel too.
  4a. Leads: J3's straight across to the tie block in front of it, through the gap in the fence and onto
     the rail; J2's along under its terminals (tie block), round its hinge end, across the J1 arm (tie block)
     and onto the rail. All four ride the rail with the bundle and leave by the rear tie block. Small zip
     ties (up to 3.6 wide) through the blocks' slots.
  5. J1: flag onto the arm's end from behind, its lip under the turret plate's rim (M3x12 down into
     the nut under the arm). The two
     collar halves round the housing with their tops 1 mm under its top edge, 4x M3x20 + nuts.
     Two M2 nuts down the channels in the riser, the switch against the riser's face, roller up,
     2x M2x12. Turn the collar until the roller is under the middle of the flag with the arm
     pointing where "straight ahead" should be backwards, set the switch's height the same way as
     in 4, tighten everything. Its leads go down along the collar to the SKR at the back, two zip ties
     round the collar.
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
import cable_dims as CB  # noqa: E402

for f in ("pg27", "base", "turret", "upper_arm"):
    App.openDocument(os.path.join(here, f + ".FCStd"))
tur, ua, bas = App.getDocument("turret"), App.getDocument("upper_arm"), App.getDocument("base")
doc = App.newDocument("Limits")
doc.saveAs(out)
V = App.Vector

tp = tur.getObject("Params")
SH_Z = tp.shoulder_z.Value            # shoulder axis
TOP = tp.plate_top.Value              # turret plate top
CHEEK = tp.cheek_in.Value             # cheek inner faces |y|
HUB_R = tp.hub_scr_r.Value
HR = bas.getObject("Params").body_od.Value / 2   # base housing radius
BODY_H = bas.getObject("Params").body_h.Value    # its top
Z_SEAT = SH_Z - ES.ROLLER_DEPTH - ES.SW_T / 2   # the J2/J3 switches lie on this
BASE_T = 2.5                          # bracket floor
HUB_HEAD, HUB_OVER = 3.0, 2.5         # M3 cap head on the turret plate; room kept over it under anything that bridges its hole
HUB_SEAT = 3.6                        # the two hub screws' heads sit this high over the turret plate: above the
                                      # roofs of the nut tracks, which reach under them
NUT_W, NUT_C = ES.M2_NUT_AF + 0.3, 2.45   # J1, M2 nut channel: holds the nut by its flats; nut corner + clearance along it
# J2/J3 tracks, for M2.5 nuts (endstop_dims.py PLATE_*): width over the flats, corner + clearance along the track
PN_W, PN_C = ES.PLATE_NUT_AF + 0.3, ES.PLATE_NUT_AF / math.sqrt(3) + 0.15
NUT_FLOOR, NUT_ROOF = ES.PLATE_NUT_FLOOR, ES.PLATE_NUT_ROOF   # over the turret plate: floor under the nut, roof over it
NUT_BAY = ES.PLATE_NUT_BAY            # the open bay in front of a seat where a nut is dropped into its track
NUT_CH = 2.0                          # J1: the nut channels' width along the screw
SLOT_W = 2.4
WALL = ES.M2_LEN - ES.SW_T - ES.M2_NUT_T   # plastic between a switch and its nut: the screw ends flush with the nut
X0 = -(ES.ROLLER_XR + ES.ROLLER_X)    # J2 switch's hinge end, x
Y2 = ES.J2_FACE - ES.PRESS_TOP        # J2 switch's lever face
Y3 = ES.J3_FACE + ES.PRESS_TOP        # J3 switch's lever face
MIRROR_Y = Y2 + Y3                    # the J3 side is the J2 side turned half a turn about (0, MIRROR_Y / 2)
L, H, T = ES.SW_L, ES.SW_H, ES.SW_T


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(r, x, y, z0, z1):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0))


def show(name, shape, label):
    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    o.Label = label
    return o


# ----------------------------------------------------------- the switch ---
# switch frame: x along the body from the hinge end, lever face at y = 0 with the body at y < 0, z up from the
# face it lies on
def switch_body():
    b = box(0, L, -H, 0, 0, T).cut(box(ES.SW_STEP_X, L + 1, -ES.SW_STEP, 1, -1, T + 1))
    for hx, hy in ES.SW_HOLES:
        b = b.cut(cyl(ES.SW_HOLE_D / 2, hx, hy, -1, T + 1))
    hx, hy = ES.LEV_HINGE
    return b.fuse([box(ES.SW_PLUNGER_X - 0.9, ES.SW_PLUNGER_X + 0.9, -0.01, 0.5, T / 2 - 1.0, T / 2 + 1.0),   # plunger
                   box(hx - 1.5, hx + 1.5, -0.01, hy + 0.7, 0.4, ES.LEV_Z[0] - 0.05),                          # hinge
                   box(hx - 1.5, hx + 1.5, -0.01, hy + 0.7, ES.LEV_Z[1] + 0.05, T - 0.4)]).removeSplitter()    # bracket


def terminals():
    return Part.makeCompound([box(x - 0.25, x + 0.25, -H - ES.SW_TERM_L, -H, T / 2 - 1.6, T / 2 + 1.6)
                              for x in ES.SW_TERM_X])


def wires():
    """keep-out for the checks only: the soldered leads beyond the terminals"""
    return box(0.3, L - 0.3, -H - ES.SW_TERM_L - ES.SW_WIRE, -H - 0.5, 0.5, T - 0.5)


def lever(top):
    """the strip lever with its roller, the roller's top `top` above the lever face (ES.PRESS_TOP: on a cam's flat)"""
    hx, hy = ES.LEV_HINGE
    r = ES.ROLLER_D / 2
    cy = ES.PRESS_TOP - r                         # roller axis, on the flat
    z0, z1 = ES.LEV_Z
    s = box(hx - 1.0, ES.ROLLER_X + 1.3, hy - ES.LEV_T / 2, hy + ES.LEV_T / 2, z0, z1).fuse([
        box(ES.ROLLER_X - 1.3, ES.ROLLER_X + 1.3, hy, cy + 1.0, z0, z0 + ES.LEV_T),      # the fork that holds the roller
        box(ES.ROLLER_X - 1.3, ES.ROLLER_X + 1.3, hy, cy + 1.0, z1 - ES.LEV_T, z1),
        cyl(r, ES.ROLLER_X, cy, T / 2 - ES.ROLLER_W / 2, T / 2 + ES.ROLLER_W / 2)])
    s.rotate(V(hx, hy, 0), V(0, 0, 1), ES.lever_turn(top))
    return s


LOW = ES.PRESS_TOP - 0.2      # a cam that reaches a lever here has pushed the roller deeper than its flat should
SW = {"body": switch_body(), "term": terminals(), "wires": wires(), "lever": lever(ES.FREE_TOP),
      "lever_max": lever(ES.FREE_TOP_MAX), "lever_op": lever(ES.OP_TOP), "lever_low": lever(LOW)}


def place(shape, j3):
    s = shape.copy()
    if j3:   # half a turn about Z
        s.rotate(V(0, 0, 0), V(0, 0, 1), 180)
        s.translate(V(-X0, Y3, Z_SEAT))
    else:
        s.translate(V(X0 + ES.J2_SW_DX, Y2, Z_SEAT))
    return s


switches = {tag: {k: place(v, j3) for k, v in SW.items()} for tag, j3 in (("J2", False), ("J3", True))}
# J1: switch upright in front of the J1 axis - switch x -> +y, its lever face up, its thickness out along +x.
# The roller is over y = 0 at its click point.
Y0_J1 = -ES.ROLLER_X + ES.J1_ROLLER_OFF
M_J1 = App.Matrix(0, 0, 1, ES.J1_SEAT_X, 1, 0, 0, Y0_J1, 0, 1, 0, ES.J1_EDGE, 0, 0, 0, 1)
switches["J1"] = {k: v.transformGeometry(M_J1) for k, v in SW.items()}
for tag in ("J1", "J2", "J3"):
    # (the viewer's export takes the lever as child 2 of this compound)
    show(f"Endstop{tag}", Part.makeCompound([switches[tag][k] for k in ("body", "term", "lever")]),
         f"{tag} limit switch, KW11-3Z-5A roller lever (bought)")

# ---------------------------------------------------------- the bracket ---
# a seat, across the lever face (switch frame): behind, it covers the switch slid right back and the nut track's end
BLK_Y = (min(-H - ES.ADJ_OUT - 0.3, ES.SW_HOLES[0][1] - ES.ADJ_OUT - PN_C - 0.6), 0.3)


def half(sgn):
    """Seat, fence, nut tracks and screw slots of the J2 switch (sgn = 1); the J3 side is that turned half a
    turn. A nut is dropped into the bay in front of the seat and pushed back under it; the track's floor
    carries it, its walls stop it turning, and it slides along with the screw when the switch is set.
    M2.5x12 from above ends 0.4 mm over the turret plate, right through a nut pulled up to the roof; the
    screw slot goes on down through the floor so the tip never bottoms."""
    def bx(x0, x1, y0, y1, z0, z1):
        if sgn > 0:
            return box(x0, x1, y0, y1, z0, z1)
        return box(-x1, -x0, MIRROR_Y - y1, MIRROR_Y - y0, z0, z1)

    xs = lambda x: x + X0 + (ES.J2_SW_DX if sgn > 0 else 0)   # switch x -> turret x (J2's is moved forward)  # noqa: E731
    ys = lambda y: y + Y2                 # switch y -> turret y  # noqa: E731
    yf = ys(BLK_Y[1])                     # the seat's front face (the cam's side)
    solids = [bx(xs(-0.6), xs(L + 0.6), ys(BLK_Y[0]), yf, TOP + BASE_T - 0.01, Z_SEAT),
              # fence at the hinge end: the switch slides along it, so it stays square to the cam's path
              bx(xs(-2.2), xs(-0.2), ys(BLK_Y[0]), yf, TOP + BASE_T - 0.01, Z_SEAT + 3.0)]
    cuts = []
    for hx, hy in ES.SW_HOLES:
        ya, yb = ys(hy) - ES.ADJ_OUT, ys(hy) + ES.ADJ_IN     # the screw's travel: yb is towards the cam
        xa, xb = xs(hx) - PN_W / 2, xs(hx) + PN_W / 2
        solids.append(bx(xa - 1.2, xb + 1.2, yf - 0.01, yf + NUT_BAY + 1.2, TOP, TOP + BASE_T))   # floor round the bay
        cuts += [bx(xa, xb, ya - PN_C, yf + 0.01, TOP + NUT_FLOOR, TOP + NUT_ROOF),              # track under the seat
                 bx(xa, xb, yf, yf + NUT_BAY, TOP + NUT_FLOOR, TOP + BASE_T + 1),                  # bay, open on top
                 bx(xs(hx) - ES.PLATE_SLOT_W / 2, xs(hx) + ES.PLATE_SLOT_W / 2, ya - ES.PLATE_SLOT_W / 2, yb + ES.PLATE_SLOT_W / 2,
                    TOP - 1, Z_SEAT + 1)]                                                          # screw slot, right through
    return solids, cuts


z0, z1 = TOP, TOP + BASE_T
solids = [box(-20, 20, -CHEEK + 0.2, CHEEK - 0.2, z0, z1),                    # between the cheeks: locates it in y
          box(X0 - 2.8, -20 + 0.01, Y2 + BLK_Y[0] - 0.6, Y2 + BLK_Y[1] + 0.6, z0, z1),          # tongue under the J2 seat
          box(20 - 0.01, -X0 + 2.8, MIRROR_Y - Y2 - BLK_Y[1] - 0.6, MIRROR_Y - Y2 - BLK_Y[0] + 0.6, z0, z1)]  # ... the J3 seat
cuts = [cyl(4.5, 0, 0, z0 - 1, Z_SEAT + 4)]                                    # over the turret's centre hole (old wedge screw)
for k in range(3):
    a = math.radians(90 + 120 * k)
    x, y = HUB_R * math.cos(a), HUB_R * math.sin(a)
    if y > 0:
        # this hub screw stays on the turret: a hole round its head, and up through the cable rail's fence, which
        # crosses the head's edge - the fence bridges the hole HUB_OVER above the head
        cuts.append(cyl(4.5, x, y, z0 - 1, z0 + HUB_HEAD + HUB_OVER))
    else:
        cuts += [cyl(1.7, x, y, z0 - 1, Z_SEAT + 4), cyl(3.3, x, y, z0 + HUB_SEAT, Z_SEAT + 4)]   # head: a well down the seat
for sgn in (1, -1):
    s, c = half(sgn)
    solids += s
    cuts += c
# J1: arm out over the rear edge of the turret plate; its thick end carries the flag
FR0, FR1 = ES.J1_FLAG_R
# It was 10 x 2.5 with a 5 mm boss at the end, and too thin for a flag that hangs 25 mm under it: the roller's
# push twisted it (the user, on the printed part, 2026-12-14). Now a 16 x 6 beam all the way, run into the J2
# seat block's fence, so the load goes through the block to the hub screw in it.
ARM_W, BOSS_T = 16.0, 6.0
ARM_X1 = X0 + ES.J2_SW_DX - 2.2 + 0.01          # the rear face of the J2 seat's fence
solids += [box(-FR1, X0 - 2.8 + 0.01, -ARM_W / 2, ARM_W / 2, z0, z1), box(-FR1, ARM_X1, -ARM_W / 2, ARM_W / 2, z0, z0 + BOSS_T)]
FX = -(FR0 + FR1) / 2
cuts += [cyl(1.7, FX, 0, z0 - 1, z0 + BOSS_T + 1), box(FX - 2.85, FX + 2.85, -3.3, 3.3, z0 - 1, z0 + 2.8)]
# cable rail along the J2-side cheek (cable_dims.py): the bundle from the upper arm lands on the front tie block,
# lies along the cheek behind a fence that keeps it out from under the J2 cams, and leaves the turret from the
# rear tie block, which hangs over the turret plate's rear edge. A zip tie goes through each block's slot.
(ry0, ry1), (rx0, rx1) = CB.RAIL_Y, CB.RAIL_X
# The switch leads (2 each, COM and NO) join that bundle. J3's leave its terminals towards +y, so they go
# straight across the bracket (a tie block on the way) and through a gap in the fence beyond the reach of the J2
# cams; J2's leave towards -y, so they go along under the terminals (tie block), round the switch's hinge end,
# across the J1 arm (tie block) and onto the rail behind the fence's rear end. Zip ties again, nothing closed:
# a lead with its plug crimped on can be laid in. J1's switch is on the collar, not on the turret: two zip ties
# round the collar take its leads to the SKR at the back.
LEAD_GAP = (13.5, 18.5)                                  # fence gap for the J3 leads (the J2 cams reach |x| < 12)
LEAD_TIES = ((16.0, 4.0, "y"), (-15.0, -16.0, "x"), (-38.0, 0.0, "y"))    # (x, y, the way the leads run there)
LEAD_TIE_H = 3.8        # lower than the rail's blocks: they sit under the leads at the terminals (those start 4.0 over
                        # the floor), and the first one stays inside y < 8.5, clear of the J2 plate's shoulder hook
solids += [box(rx0, -20 + 0.01, ry0, ry1, z0, z1), box(20 - 0.01, rx1, ry0, ry1, z0, z1),
           box(-CB.FENCE_X, LEAD_GAP[0], ry0, ry0 + CB.FENCE_T, z0, z1 + CB.FENCE_H),
           box(LEAD_GAP[1], CB.FENCE_X, ry0, ry0 + CB.FENCE_T, z0, z1 + CB.FENCE_H)]
for xc, yc, way in LEAD_TIES:
    hl, hw, sw = CB.TIE_L / 2, 3.0, CB.TIE_SLOT[0] / 2           # half length along the leads, half width, half slot
    zb = z0 + BOSS_T if xc < ARM_X1 and abs(yc) < ARM_W / 2 else z1   # on the J1 beam: from its top, not the floor's
    if way == "x":
        solids.append(box(xc - hl, xc + hl, yc - hw, yc + hw, z0, zb + LEAD_TIE_H))
        cuts.append(box(xc - sw, xc + sw, yc - hw - 1, yc + hw + 1, zb, zb + CB.TIE_SLOT[1]))
    else:
        solids.append(box(xc - hw, xc + hw, yc - hl, yc + hl, z0, zb + LEAD_TIE_H))
        cuts.append(box(xc - hw - 1, xc + hw + 1, yc - sw, yc + sw, zb, zb + CB.TIE_SLOT[1]))
for xb in (rx0, rx1 - CB.TIE_L):
    solids.append(box(xb, xb + CB.TIE_L, ry0, ry1, z0, z1 + CB.TIE_H))
    cuts.append(box(xb + (CB.TIE_L - CB.TIE_SLOT[0]) / 2, xb + (CB.TIE_L + CB.TIE_SLOT[0]) / 2, ry0 - 1, ry1 + 1,
                    z1, z1 + CB.TIE_SLOT[1]))
plate = solids[0].fuse(solids[1:]).removeSplitter()
plate = plate.cut(cuts[0].fuse(cuts[1:])).removeSplitter()
lp = show("LimitPlate", plate, "Limit switch bracket (print)")

# ------------------------------------------------------------ J1 flag ---
# saddle over the arm's end: block from the roller up to above the arm, slot for the arm's end right
# through it, so it can only slide along the arm and the screw stops that. Its underside is the cam.
FZ0, FZ1 = ES.J1_FLAG_Z0, TOP + BOSS_T + 3.0
fw = ES.J1_FLAG_W / 2
flag = box(-FR1, -FR0, -fw, fw, FZ0, FZ1)
flag = flag.cut(box(-FR1 - 1, -FR0 + 1, -ARM_W / 2 - 0.15, ARM_W / 2 + 0.15, TOP - 0.5, TOP + BOSS_T + 0.2))
flag = flag.cut(cyl(1.7, FX, 0, TOP + BOSS_T, FZ1 + 1))
c, ra, rf, half = ES.J1_BEVEL, math.radians(ES.J1_RAMP_DEG), ES.J1_FILLET, ES.J1_FLAG_FLAT / 2
for sg in (1, -1):   # under each end: what is below the fillet and the ramp comes off, the roller runs up them from either side
    arc = [V(0, sg * (half + rf * math.sin(t)), FZ0 + rf * (1 - math.cos(t))) for t in (ra * k / 8 for k in range(9))]
    w = Part.makePolygon([V(0, sg * half, FZ0 - 1)] + arc + [V(0, sg * fw, FZ0 + c), V(0, sg * (fw + 1), FZ0 + c),
                          V(0, sg * (fw + 1), FZ0 - 1), V(0, sg * half, FZ0 - 1)])
    flag = flag.cut(Part.Face(w).extrude(V(FR1 - FR0 + 2, 0, 0)).translated(V(-FR1 - 1, 0, 0)))
flag = flag.removeSplitter()
# The flag hangs 25 mm under an arm 2.5 mm thick that reaches ~45 mm past the bracket's nearest screw: the roller
# bent it up and twisted it (the user, on the built arm, 2026-12-13). So the flag also bears on the turret plate:
# inside its arm slot it reaches in to the plate's rim, and under the plate a lip reaches further in. The
# roller's push (up, and along the flag's path) goes from the lip into the plate's underside and from the
# flag's inner face onto the rim; the arm only holds it in place. The lip stays clear of the 51211 under the
# plate, and the lot clears the collar's riser, which the flag sweeps over at the trip points.
PLATE_R, PLATE_BOT = tp.plate_d.Value / 2, tp.plate_bot.Value
CLIP_GAP, RIM_GAP = 0.1, 0.2          # lip under the plate's underside / inner face off its rim
LIP_R = tp.bear_d.Value / 2 + 1.5     # lip's inner edge, 1.5 outside the bearing
CLIP_Z0 = ES.J1_FLAG_Z0 + 1.5         # bottom of the part inside the cam's radius
clip = box(-FR0 - 0.01, -LIP_R, -fw, fw, CLIP_Z0, TOP - 0.5)
clip = clip.cut(cyl(PLATE_R + RIM_GAP, 0, 0, PLATE_BOT - CLIP_GAP, TOP + 1))
flag = flag.fuse(clip).removeSplitter()
fl = show("LimitFlag", flag, "J1 limit flag (print, M3x12 + nut): saddle on the arm, lip under the turret plate")

# ---------------------------------------------------------- J1 collar ---
CT, CZ1 = ES.J1_COLLAR_T, BODY_H - 1.0
CZ0 = CZ1 - ES.J1_COLLAR_H
SEAT_X = ES.J1_SEAT_X                                   # the riser's face
RX0, RZ1 = HR, ES.J1_EDGE - 0.3                         # riser: from the housing's surface out to the face, up to the lever face
                                                        # (not further in: over the housing's top it would hang in the air)
RZ0 = (ES.J1_EDGE - H - ES.ADJ - 1.0) - (SEAT_X - RX0)  # its underside rises 45 deg outwards and is clear of the terminals
ring = Part.makeCylinder(HR + CT, CZ1 - CZ0, V(0, 0, CZ0))
ears = [box(-8, 8, sg * (HR + 2), sg * (HR + 15), CZ0, CZ1) if sg > 0 else box(-8, 8, -(HR + 15), -(HR + 2), CZ0, CZ1)
        for sg in (1, -1)]
_w = [V(RX0, 0, RZ0), V(SEAT_X, 0, RZ0 + SEAT_X - RX0), V(SEAT_X, 0, RZ1), V(RX0, 0, RZ1)]
riser = Part.Face(Part.makePolygon(_w + _w[:1])).extrude(V(0, L + 1.2, 0)).translated(V(0, Y0_J1 - 0.6, 0))
# the SKR Pico's pad at the back: electronics.py screws the board plate to its flat face
pad = box(-ES.SKR_PAD_X, -40, -ES.SKR_PAD_W, ES.SKR_PAD_W, CZ0, ES.SKR_PAD_Z1)
col = ring.fuse(ears + [riser, pad])
col = col.cut(Part.makeCylinder(HR, ES.J1_EDGE + 2 - CZ0 + 1, V(0, 0, CZ0 - 1)))    # the housing, and nothing over its edge
ccuts = [box(-0.5, 0.5, -HR - 20, HR + 20, CZ0 - 1, ES.J1_EDGE + 2)]                 # split into halves
for hx, hy in ES.SW_HOLES:
    y, z = Y0_J1 + hx, ES.J1_EDGE + hy
    ccuts += [box(SEAT_X - WALL - NUT_CH, SEAT_X - WALL, y - NUT_W / 2, y + NUT_W / 2, z - ES.ADJ - NUT_C, RZ1 + 1),   # nut channel, open on top
              box(RX0 - 1, SEAT_X + 1, y - SLOT_W / 2, y + SLOT_W / 2, z - ES.ADJ - SLOT_W / 2, z + ES.ADJ + SLOT_W / 2)]  # slot, right through
for sg in (1, -1):
    y = sg * (HR + 8.5)
    for z in ES.J1_COLLAR_SCR_Z:
        ccuts += [Part.makeCylinder(1.7, 20, V(-10, y, z), V(1, 0, 0)),
                  box(-9, -5.2, y - 2.85, y + 2.85, z - 3.3, z + 3.3)]   # nut pocket in the rear half
    y = sg * ES.SKR_SCR_Y
    ccuts += [Part.makeCylinder(1.7, ES.SKR_PAD_X - 48, V(-ES.SKR_PAD_X - 1, y, ES.SKR_SCR_Z), V(1, 0, 0)),
              box(-ES.SKR_PAD_X + 3.4, -ES.SKR_PAD_X + 6.0, y - 2.95, y + 2.95, ES.SKR_SCR_Z - 3.3, ES.SKR_PAD_Z1 + 1)]   # pad nut, from above
col = col.cut(ccuts[0].fuse(ccuts[1:])).removeSplitter()
halves = sorted(col.Solids, key=lambda h: -h.BoundBox.XMax)
if len(halves) != 2:
    sys.exit(f"collar: expected 2 solids, got {len(halves)}")
cf = show("LimitCollarFront", halves[0], "J1 collar, front half with the switch's riser (print)")
cr = show("LimitCollarRear", halves[1], "J1 collar, rear half (print)")

# ------------------------------------------------------------ context ---
ctx = doc.addObject("App::DocumentObjectGroup", "Context")
for d, n in ((tur, "TurretBody"), (tur, "J1HubScrews"), (ua, "UpperArm"), (ua, "Crank"), (bas, "BaseHousing")):
    lk = doc.addObject("App::Link", "Ctx_" + n)
    lk.LinkedObject = d.getObject(n)
    lk.LinkTransform = True
    ctx.addObject(lk)
doc.recompute()
doc.save()

def export(shape, stem, rot=None):
    s = shape.copy()
    if rot:
        s.rotate(V(0, 0, 0), rot[0], rot[1])
    s.translate(V(0, 0, -s.BoundBox.ZMin))
    Import.export([Part.show(s, stem)], os.path.join(here, stem + ".step"))
    m = Mesh.Mesh()
    m.addFacets(s.tessellate(0.05))
    m.write(os.path.join(here, stem + ".stl"))
    doc.removeObject(stem)


export(plate, "limit_plate")
export(flag, "limit_flag", (V(0, 1, 0), -90))     # outer face (the one away from the turret) on the bed
export(halves[0], "limit_collar_front")
export(halves[1], "limit_collar_rear")
for o in (fl, cf, cr):
    print(f"{o.Name} vol {o.Shape.Volume / 1000:.2f} cm3 valid {o.Shape.isValid()} solids {len(o.Shape.Solids)}")
print(f"LimitPlate vol {plate.Volume / 1000:.2f} cm3 valid {plate.isValid()} solids {len(plate.Solids)}")
print(f"switch screws J2/J3: M2.5x{ES.M2_LEN:g} from the switch's top ends {Z_SEAT + T - ES.M2_LEN - TOP:.1f} mm over the turret plate; "
      f"nut track {NUT_FLOOR:.1f}..{NUT_ROOF:.1f} mm over it, so the screw goes {TOP + NUT_ROOF - (Z_SEAT + T - ES.M2_LEN):.1f} mm past the roof "
      f"(nut {ES.PLATE_NUT_T:g}, track {PN_W:g} wide, back wall {ES.SW_HOLES[0][1] - ES.ADJ_OUT - PN_C - BLK_Y[0]:.2f}); switch travel {ES.ADJ_OUT:g} mm out, {ES.ADJ_IN:g} mm towards the cam")
print(f"switch screws J1: M2x{ES.M2_LEN:g} ends {WALL + NUT_CH - (ES.M2_LEN - T):.1f} mm short of the nut channel's far wall, "
      f"{ES.M2_LEN - T - WALL:.1f} mm into the nut")
rise = ES.FREE_TOP_MAX - ES.PRESS_TOP
print(f"bevels: the free roller stands up to {rise:.1f} mm over a cam's flat; bevels J1 {ES.J1_BEVEL} J2 {ES.J2_BEVEL} "
      f"J3 {ES.J3_BEVEL} mm (a roller up to {ES.ROLLER_D / 2 - 0.7:.1f} mm higher than a bevel still meets its edge at 45 deg or less)")

# -------------------------------------------------------------- checks ---
def posed(shape, ang):
    r = shape.copy()
    r.rotate(V(0, 0, 0), V(0, 1, 0), -ang)
    r.translate(V(0, 0, SH_Z))
    return r


arm = Part.makeCompound([ua.getObject(n).Shape
                         for n in ("UpperArmJ2", "UpperArmJ2Cap", "UpperArmJ3", "Spacer0", "Spacer1", "Spacer2")])
crank = Part.makeCompound([ua.getObject(n).Shape for n in ("J3Crank", "J3CrankCap")])
static = {"LimitPlate": plate, "TurretBody": tur.getObject("TurretBody").Shape,
          "J1HubScrews": tur.getObject("J1HubScrews").Shape}
for tag in switches:
    static[f"Endstop{tag}"] = Part.makeCompound([switches[tag][k] for k in ("body", "term", "wires")])
    static[f"Lever{tag}"] = switches[tag]["lever_max"]      # free, as high as it may stand
    static[f"LeverLow{tag}"] = switches[tag]["lever_low"]   # pushed past a cam's flat: no cam may reach it
static.update({"LimitFlag": flag, "LimitCollarFront": halves[0], "LimitCollarRear": halves[1],
               "BaseHousing": bas.getObject("BaseHousing").Shape, "Bearing": bas.getObject("Bearing_51211").Shape})

print("static fit:")
bad = 0
# (the bracket against the hub screws is left out: the model still has the two M3x20 with their heads
# on the turret, where the bracket's screw seats now are)
pairs = [("LimitPlate", "TurretBody"), ("EndstopJ2", "EndstopJ3"), ("LimitFlag", "LimitPlate"), ("LimitFlag", "TurretBody"),
         ("LimitCollarFront", "BaseHousing"), ("LimitCollarRear", "BaseHousing"), ("LimitCollarFront", "LimitCollarRear"),
         ("EndstopJ1", "LimitCollarFront"), ("EndstopJ1", "BaseHousing"), ("LeverJ1", "LimitCollarFront"),
         ("LeverLowJ1", "LimitCollarFront"), ("LeverJ1", "BaseHousing")]
for t in ("J2", "J3"):
    pairs += [(f"Endstop{t}", "LimitPlate"), (f"Endstop{t}", "J1HubScrews"), (f"Endstop{t}", "TurretBody"),
              (f"Lever{t}", "LimitPlate"), (f"LeverLow{t}", "LimitPlate"), (f"Lever{t}", "TurretBody")]
pairs += [("LeverJ2", "EndstopJ3"), ("LeverJ3", "EndstopJ2")]
for a, b in pairs:
    v = static[a].common(static[b]).Volume
    if v > 0.01:
        bad += 1
        print(f"  overlap {a} x {b}: {v:.1f} mm3")
if not bad:
    print("  none")
# the third hub screw (y > 0) keeps its head on the turret plate, in a hole of the bracket: the model has it right
_h3 = static["J1HubScrews"].common(box(-8, 8, 5, 25, TOP - 1, TOP + 20))
print(f"hub screw that stays on the turret: {plate.distToShape(_h3)[0]:.2f} mm from the bracket"
      + ("" if plate.distToShape(_h3)[0] >= 1.5 else "   !! under 1.5"))
# the flag's lip and inner face against the turret plate: they should be CLIP_GAP and RIM_GAP off it
_t = static["TurretBody"]
_lip = flag.common(box(-PLATE_R, -LIP_R + 0.01, -50, 50, CLIP_Z0, PLATE_BOT))
_rim = flag.common(box(-PLATE_R - 5, -PLATE_R, -50, 50, PLATE_BOT + 1, TOP - 1))
print(f"J1 flag on the turret plate: lip {_lip.distToShape(_t)[0]:.2f} mm under it, inner face {_rim.distToShape(_t)[0]:.2f} mm "
      f"off its rim, lip {_lip.distToShape(static['Bearing'])[0]:.2f} mm from the 51211")

# the joints, 6 deg past their trip points; the crank and the arm don't meet the static parts together.
# A free lever is there to be pushed, so it is not in the sweep; LeverLow* is: a cam must never push that far.
worst, pressed = {}, {"J2": [], "J3": []}
STEP = 0.5
for tag, shape, lo, hi, off in (("J2", arm, ES.J2_LIM[0] - 6, ES.J2_LIM[1] + 6, 0),
                                ("J3", crank, ES.J3_LIM[0] - 6, ES.J3_LIM[1] + 6, 180)):
    n = int(round((hi - lo) / STEP))
    for i in range(n + 1):
        ang = lo + i * STEP
        mv = posed(shape, ang + off)
        if i % 4 == 0 or min(abs(ang - lo), abs(ang - hi)) < 16:   # every 2 deg is plenty away from the cams' work
            for sn, st in static.items():
                if sn in ("BaseHousing", "LimitCollarFront", "LimitCollarRear", "EndstopJ1",
                          "LeverJ1", "LeverLowJ1", "LeverJ2", "LeverJ3", "LimitFlag", "Bearing"):
                    continue   # these belong to J1, below. (The turret is in: upper_arm.py checks it inside the
                               # working range only, and the crank's tip met the plate 2.2 deg past the old high trip.)
                v = mv.common(st).Volume
                if v > 0.01 and v > worst.get((tag, sn), (0, 0))[0]:
                    worst[(tag, sn)] = (v, ang)
        for bt in ("J2", "J3"):
            if mv.common(switches[bt]["lever_op"]).Volume > 0.001:
                pressed[tag].append((bt, ang))
# J1: everything on the turret against everything on the base, a full turn
pgd = App.getDocument("pg27")
onturret = [tur.getObject("TurretBody").Shape, plate, static["EndstopJ2"], static["EndstopJ3"],
            static["LeverJ2"], static["LeverJ3"]]
for n in ("J2_Motor", "J3_Motor"):
    body = pgd.getObject("Motor_NEMA17").Shape.fuse([pgd.getObject(k).Shape for k in ("Flange", "Gearbox")])
    body.Placement = tur.getObject(n).Placement.multiply(body.Placement)
    onturret.append(body)
onturret = Part.makeCompound(onturret)        # without the flag: nothing else may touch even the free lever
onbase = {k: static[k] for k in ("LimitCollarFront", "LimitCollarRear", "EndstopJ1", "LeverJ1", "LeverLowJ1",
                                 "BaseHousing", "Bearing")}
j1_pressed = []
for i in range(int(360 / STEP) + 1):
    ang = -180 + i * STEP
    if i % 8 == 0:
        mv = onturret.copy()
        mv.rotate(V(0, 0, 0), V(0, 0, 1), ang)
        for sn, st in onbase.items():
            v = mv.common(st).Volume
            if v > 0.01 and v > worst.get(("J1", sn), (0, 0))[0]:
                worst[("J1", sn)] = (v, ang)
    fm = flag.copy()
    fm.rotate(V(0, 0, 0), V(0, 0, 1), ang)
    if i % 8 == 0 or abs(ang) > 150:
        for sn in ("LimitCollarFront", "LimitCollarRear", "EndstopJ1", "LeverLowJ1", "BaseHousing", "Bearing"):
            v = fm.common(onbase[sn]).Volume
            if v > 0.01 and v > worst.get(("J1 flag", sn), (0, 0))[0]:
                worst[("J1 flag", sn)] = (v, ang)
    if abs(ang) > 150 and fm.common(switches["J1"]["lever_op"]).Volume > 0.001:
        j1_pressed.append(ang)
print("interference sweep (arm and crank, 6 deg past their trip points, against the switches, the bracket, the turret, the hub screws; the turret a full turn over the J1 collar):")
if not worst:
    print("  none")
for (tag, sn), (v, ang) in worst.items():
    print(f"  {tag} parts x {sn}: {v:.1f} mm3 at {tag}={ang}")
print("switch pressed (a cam has the roller at its click point or deeper):")
for tag in ("J2", "J3"):
    own = sorted(a for b, a in pressed[tag] if b == tag)
    other = [a for b, a in pressed[tag] if b != tag]
    runs, start = [], None
    for k, a in enumerate(own):
        if start is None:
            start = a
        if k == len(own) - 1 or own[k + 1] - a > STEP * 1.5:
            runs.append((start, a))
            start = None
    print(f"  {tag}: " + (", ".join(f"{a:g}..{b:g}" for a, b in runs) or "never")
          + (f"   !! also presses the other switch at {other}" if other else ""))
neg, posv = [a for a in j1_pressed if a < 0], [a for a in j1_pressed if a > 0]
print("  J1: " + (f"-180..{max(neg):g}, {min(posv):g}..180" if neg and posv else f"!! {j1_pressed}"))


def trip(hit, a_out, a_in):
    """joint angle where the switch clicks, between a_out (not pressed) and a_in (pressed)"""
    for _ in range(9):
        m = (a_out + a_in) / 2
        a_out, a_in = (a_out, m) if hit(m) else (m, a_in)
    return (a_out + a_in) / 2


def flag_at(ang):
    fm = flag.copy()
    fm.rotate(V(0, 0, 0), V(0, 0, 1), ang)
    return fm


print("trip points (what endstop_dims.py's *_LIM and the cam trims are set from):")
for tag, shape, off, lim in (("J2", arm, 0, ES.J2_LIM), ("J3", crank, 180, ES.J3_LIM)):
    hit = lambda a: posed(shape, a + off).common(switches[tag]["lever_op"]).Volume > 0.001   # noqa: E731
    lo, hi = trip(hit, lim[0] + 3, lim[0] - 3), trip(hit, lim[1] - 3, lim[1] + 3)
    print(f"  {tag}: {lo:.2f} and {hi:.2f} (wanted {lim[0]:g} and {lim[1]:g}: off by {lo - lim[0]:+.2f} and {hi - lim[1]:+.2f})")
hit = lambda a: flag_at(a).common(switches["J1"]["lever_op"]).Volume > 0.001   # noqa: E731
lo, hi = trip(hit, ES.J1_LIM[0] + 3, ES.J1_LIM[0] - 3), trip(hit, ES.J1_LIM[1] - 3, ES.J1_LIM[1] + 3)
print(f"  J1: {lo:.2f} and {hi:.2f} (wanted {ES.J1_LIM[0]:g} and {ES.J1_LIM[1]:g})")
