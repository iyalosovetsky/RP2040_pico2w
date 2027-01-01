"""
electronics.py - mount for the BTT SKR Pico V1.0 control board, the servo adapter and the sockets on the base housing.

Builds cad/electronics.FCStd and the print files
  skr_plate.stl/.step  - flat plate with standoffs for the SKR Pico and a rail for the motor leads; 2x M3x12 into
                         nuts in the pad on the J1 collar's rear half (limits.py). Its left end is cut on a
                         45 deg mitre with a key on it, and two ramps behind it for the wing.
  servo_wing.stl/.step - flat plate with standoffs for the servo adapter, a hole for the table's socket and a
                         cradle for the 12 V jack; 4x M3x10 through its two ears into nuts in the board plate's ramps.
Print both lying down, standoffs up, no supports.
No screw cuts its own thread in the plastic: every one goes into a nut that lies in a slot open only upwards (as
the parts stand on the arm; one of them, under the upper ramp, at 45 deg) - M2.5 nuts in the eight standoffs, M3 nuts in the ramps.
Needs base, turret, limits and pg27 .FCStd in the same folder; the shared numbers are in endstop_dims.py.

Run headless:
    <FreeCAD.AppImage> freecadcmd cad/electronics.py --pass cad/electronics.FCStd

The board: 85 x 56, holes on the Raspberry Pi pattern, 58 x 49 apart, 3.5 in from the edge with the
Pi header and from the edge with the motor plugs (BTT SKR Pico V1.0-SIZE.pdf), for M2.5. Plugs go in
sideways on all four edges: motors along one long edge, endstops and thermistors along the other,
fans and the Pi UART on the short edge next to the holes, USB-C and the screw terminals (power, HE,
HB) on the far short edge. So the board stands upright on the back of the housing (-x, opposite the
J1 switch), the motor edge up, the parts outward, with room for the plugs at every edge:
  - above: the motor plugs end 18 mm over the edge at z 98; the J1 flag that sweeps round the
    housing is at r 57..68, the board at r >= 71
  - below: the endstop plugs reach down to z 6, 1 mm over the table flange, clear of the gussets
  - one collar (limits.py) holds both the J1 switch at the front and this board at the back: it reaches
    down to z 44, over the gussets (z 35); the pad for the plate is on its rear half
The J1 switch sets the collar's angle (limits.py, fitting step 5); the board just comes half a turn round.

The wing (seen from behind it is on the left; +y, the side of the SKR's UART plug) carries the rest of the wiring
at the base. It is a part of its own, flat like the board plate and screwed to that one's left end at 45 deg, so
it goes round the housing: the far corner of the adapter is 115 mm from the J1 axis, not 134 as with one flat
plate (the pictures are cad/doc/skr_plate_wing.png, the wing laid flat, and cad/doc/skr_plate_bend.png, from above).
The joint: the board plate's left end is a mitre the wing's front face lies on, and on its back face there are two
ramps, one under the PCB's lower edge and one over its upper edge; the wing has an ear 17.5 long over each, and
two M3x10 go through each ear into nuts in the ramp. A key on the mitre sits in a groove of the wing, so the
plastic sets where the wing is and the screws only press it on. The ears are that long and the screws
doubled because the table's plug is pushed in and pulled out 26 mm from the bend. The UART plug goes in between
the ears; the motor leads cross the upper ear on their way from the tab to the rail.
On the wing:
  - the Waveshare Bus Servo Adapter (A), 42 x 33, servo ports up, its 12 V screw terminal down, level with the
    SKR Pico. Jumper in A. Adapter RX to IO1 on the UART plug next to it,
    adapter TX to the RGB header's middle pin (GPIO24) on the SKR's lower edge, GND with either.
  - under it a GX16 socket (4 pins, female) for the scanner table's motor: its tails go to the SKR's E0 motor
    header in place of the J4 motor's lead - the table is an option that takes J4's driver. It is far enough
    from the bend for a screwdriver to stand on the table screw in front of the wing.
  - next to it the 12 V jack, a DC-005 board jack (5.5 x 2.1, solder lugs) in a printed cradle at the wing's
    left edge, held down by a zip tie; the supply's plug goes in along the wing, from the front left. Its lugs
    hang through windows: one pair up through the other window to the adapter's screw terminal, one pair in
    front of the wing and behind the board plate (a zip-tie slot pair on the wing, two on the plate's lower
    edge) to the SKR's POWER terminal.
  - a tab next to the bend with a slot pair for a zip tie: the bundle that comes down from the turret
    (cable_dims.py) is tied there, so the half loop pulls on the tab and not on the plugs; the servo's
    lead joins the bundle at the same tie.
On the board plate, a rail behind the motor plugs, the plate carried on up to the tab's height: the motor leads
are bent back over their plugs and lie along it, a zip tie beside every plug (a slot just over the PCB's edge, a
notch in the rail's top). The J2, J3 and J4 leads come along it from the tab; J1's comes up from the table behind
the board's right end. Left alone the leads stand up over the plugs into the turret's way.
The table's plug goes in from behind the wing. Everything stays under z 98, below the turret and its motors.

Fitting:
  1. Two M3 nuts into the pad's slots from above, before the collar goes round the housing. Nuts into the two
     parts, from above, while the boards are off: an M2.5 nut into every standoff (8), two M3 nuts into each ramp
     (4; the one nearer the bend goes down a groove in the plate's back).
  2. Collar on and set as limits.py says.
  3. Solder the tails to the GX16 socket and both pairs to the 12 V jack (centre pin +: the lug at its back).
     GX16 into its hole in the wing, nut on the front. The jack's pairs through the window under the cradle, the
     jack down into the cradle behind the lip, a small zip tie through the two side windows and over it.
  4. Board plate on the pad, 2x M3x12 cap heads from behind into the pad nuts.
  5. Boards on the standoffs - the SKR Pico with its motor plugs up, USB-C to the right seen from behind, the
     adapter on the wing with its servo ports up: 4x M2.5x8 each (x6 will do) into the nuts in the standoffs.
  6. UART plug into the SKR, then the wing: its groove onto the key, its ears onto the ramps, 4x M3x10 cap heads
     through the ears into the nuts, screwdriver from behind and to the left.
  7. Motor plugs in, each lead bent back over its plug onto the rail and tied; the bundle from the turret tied
     to the tab with no more slack than the half turn of J1 needs.
The WiFi bridge's Pico W hangs on the upper ear (pico_mount.py): its bracket's foot lies on the ear and the two
screws there are then M3x12, into the same nuts.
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

for f in ("pg27", "base", "turret", "upper_arm", "limits"):
    App.openDocument(os.path.join(here, f + ".FCStd"))
pgd, bas, tur, lim = (App.getDocument(n) for n in ("pg27", "base", "turret", "limits"))
doc = App.newDocument("Electronics")
doc.saveAs(out)
V = App.Vector

bp = bas.getObject("Params")
HR = bp.body_od.Value / 2              # housing radius
FL_T = bp.fl_t.Value                   # table flange top
GUS_TOP = FL_T + bp.gus_h.Value        # gussets end here

# board (SKR Pico V1.0)
B_L, B_W, B_T = 85.0, 56.0, 1.6
HOLES = [(u, v) for u in (3.5, 61.5) for v in (3.5, 52.5)]   # from the Pi-header edge, from the motor edge
PARTS_H = 13.0                         # tallest parts over the PCB: the screw terminals (power, HB, HE), measured
SINK_H = 11.0                          # driver heatsinks over the PCB, measured
PINS_H = 2.0                           # terminal pins under the PCB, measured
PLUG = 18.0                            # plug + start of the wire's bend, past the edge
HEAD_OUT = 3.5                         # the headers stand this far past the PCB's edge

# placement (world = base frame): the PCB's back face at x = -PCB_X, centred on y = 0, z PCB_Z0..+56
PAD_X = ES.SKR_PAD_X                   # pad's flat face (J1 collar, rear half) at x = -PAD_X
PL_T, ST_H = 4.0, 5.0                  # plate, standoffs
# Fasteners (the user, 2026-12-16: embedded fasteners, and joined parts that hold their place by their shape).
# No screw cuts its own thread: each goes into a nut lying in a slot that is open only upwards, as the parts
# stand on the arm - it is dropped in from above, cannot turn and cannot fall out.
N25_AF, N25_T = 5.0, 2.0               # M2.5 nut: across the flats, thick
N3_AF, N3_T = 5.5, 2.4                 # M3 nut
NUT_CLR, NUT_CLR_T = 0.2, 0.3          # a slot is this much wider than the flats and thicker than the nut
ST_ROOF = 1.2                          # standoff: plastic between the PCB and its nut
ST_WALL, ST_END = 1.0, 0.8             # ... beside the nut's flats, and under its lower corner
PCB_X = PAD_X + PL_T + ST_H            # 71
PCB_Z0 = 24.0
PCB_Z1 = PCB_Z0 + B_W
SCR_Y, SCR_Z = ES.SKR_SCR_Y, ES.SKR_SCR_Z

# servo adapter (Waveshare Bus Servo Adapter (A)): 42 x 33, four 2.5 holes 37 x 28 apart (Waveshare's drawing).
# Seen from behind it lies to the left of the SKR Pico (+y, the side of the UART plug), servo ports up.
A_L, A_W, A_T = 42.0, 33.0, 1.6
A_HX, A_HZ = 37.0, 28.0
A_PARTS = 12.0                         # DC jack and screw terminal over the PCB
# The adapter and the sockets are on a part of their own, the wing: a flat plate like the board plate, screwed
# to that one's left end at BEND_A, so it goes round the housing and does not stand out sideways (the user's
# idea, 2026-12-16: two flat parts, each printed lying down, instead of one bent one printed on edge).
# The wing is modelled flat, as if it carried straight on from the board plate's back face (its front face at
# x = -PAD_X - PL_T, y along it from the bend line at BEND_Y), and turned into place about that line by to_w().
BEND_Y, BEND_A = 52.0, 45.0            # the bend line: the board plate's back left edge; past the PCB at 42.5
# Pushing the table's plug into the GX16 and pulling it out turns the wing about the bend line with a 26 mm arm
# (the user, 2026-12-16: the corner has to be strong). So the ears are as long as the room allows - back to the
# first motor-lead tie on the rail and to the gusset under the plate - with two screws in each, and the plate's
# end carries the wing's front face on a mitre. For a 50 N push that is about 40 N a screw, 75 N for a pull.
LAP = 17.5                             # the wing's two ears lie this far back over the ramps on the board plate
LAP_T = (4.5, 11.0)                    # the screws in each ear, back from the bend line
# Their nuts lie in the ramp, parallel to its face, LAP_NUT_S deep under it (1.2 of plastic between the ear and
# the nut). The numbers are what the ramp has room for: 0.8 between the two slots; the far one's back corner
# comes out flush at the ramp's end wall (a nick there, the nut stays in); the near one's corner dips 1.5 into
# the plate's back, so its slot goes on up the plate as a groove - on the lower ramp that is the way the nut comes in.
LAP_NUT_S = (1.2, 1.2 + N3_T + 0.2)
# the key: a rib on the plate's mitre in a groove of the wing's front face, between the ears. It sets the wing
# along the mitre and up-down; the wing goes on straight towards the ramps, the way the screws go
KEY_Y, KEY_H, KEY_Z, KEY_CLR = (1.4, 3.4), 1.5, (43.0, 78.0), 0.15
A_Y0 = BEND_Y + 12.0                   # clear of the SKR's UART plug, which goes in between the two ears
A_Y1 = A_Y0 + A_L
A_Z1 = PCB_Z1                          # top edge level with the SKR's
A_Z0 = A_Z1 - A_W
# the wing under the adapter: the table's GX16 socket (its plug goes in from behind) and the 12 V jack
WING_Y1 = A_Y1 + 4.0
# Measured on the arm (the user, 2026-12-16): 16 mm of room under the plate's lower edge at the wing, where the
# model has 19 down to the flange - the plate sits about 3 lower on the arm than here (the cradles' 26 against
# 24 above it say the same). The wing comes down 14, which leaves 2 on the arm.
WING_ROOM = 16.0
WING_Z0 = PCB_Z0 - (WING_ROOM - 2.0)
PLATE_LOW_Y0 = 39.5                    # the board plate comes down to the wing's level from here to the bend:
                                       # the endstop plugs are at y < 36, the gusset's end at y < 38.1
LAPS = ((WING_Z0 + 3.5, PCB_Z0 - 1.0), (PCB_Z1 + 0.5, PCB_Z1 + 14.0))   # the ears: under the PCB's lower edge and over its
                                                                  # upper one, the UART plug's room between them.
# The lower one starts 3.5 higher than the wing: the gusset's slope is under the plate's corner there, 4.3 away, and
# the plate sits about 3 lower on the arm than here - with that it is still 2.0 away (checked with the plate moved).
LAP_CLEAR = 3.4                        # M3x10 through the ear and the ramp, into the nut
GX_D, GX_NUT = 16.2, 22.0              # GX16: thread 15.5 measured; nut across the corners
GX_Y, GX_Z = BEND_Y + 26.0, 23.0       # its tails clear of a screwdriver on the table screw in front of the wing;
                                       # the nut's corners stay 2 inside the wing's lower edge
# 12 V in: a DC-005 board jack (5.5 x 2.1, solder lugs, no thread; arduino.ua SKV158, the numbers are from the
# drawing on its page). It lies on the wing in a cradle, its mouth at the wing's left edge: a lip under the
# mouth, two posts beside its front, a wall behind it, a zip tie over it. The plug comes from the left.
# Its three lugs reach 4.1 under it and hang through windows in the plate: the sleeve's on the middle line 7.5
# behind the mouth, the centre pin's at 13.5, the switch lug down one side at 11, 4.8 off the middle line. The
# side windows are cut on both sides, so the jack's hand does not matter, and the zip tie goes through them.
JK_L, JK_W, JK_H = 14.2, 9.0, 11.0
JK_AX = 6.5                            # the plug's axis over the jack's underside
JK_CLR_L, JK_CLR_W = 0.4, 0.3
JK_Z = 21.0                            # the jack's middle
JK_LIP_T, JK_LIP_H = 1.5, 0.8          # the lip stays under a plug's body (11 across at most)
JK_WALL, JK_WALL_H = 2.5, 8.0
JK_POST_L = 4.5
JK_Y1 = WING_Y1 - JK_LIP_T             # the jack's mouth
JK_Y0 = JK_Y1 - JK_L - JK_CLR_L        # its back
JK_LUG = 4.1
JK_WIN_W = 2.5                         # middle window, half width: the lugs there are 3.5 wide at most
JK_SIDE_W = (3.7, 6.6)                 # side windows, from the middle line: the lug at 4.4..5.2, then the zip tie
JK_SIDE_U = (8.7, 13.3)                # ... and behind the mouth
# cable anchor: a tab on the wing next to the bend, over the gap between the two boards; the bundle that comes
# down from the turret is tied to it, so the half loop pulls on the tab and not on the plugs
TAB_Y, TAB_Z1 = (BEND_Y, BEND_Y + 16.0), PCB_Z1 + 14.0
# motor lead rail: the plate goes on up behind the motor plugs, as far as the tab. The plugs go in from above and
# the leads left on their own stand up in an arc into the turret's way (the user's photo of the built arm,
# 2026-12-15). Each lead is bent back over its plug and laid along the rail, in the 5 mm between the rail and
# the plugs, and a zip tie beside every plug holds what has gathered there: through a slot just over the PCB's
# edge and over the rail's top, in a notch. The rail's top is 3.5 under the J1 flag, which sweeps over it.
# Measured on the arm (the user, 2026-12-16), up from the PCB's top edge: the motor cradles' underside 26 (24 in
# the model), the headers' tops 3, a plug with the start of its lead about 13 - which leaves 13 for the bend -
# and the J1 flag 3-4 lower than the cradles. So the rail's top, 14 up, has more room under the flag on the arm
# than in the model, and a lead bent over at its plug peaks about 18 up, 8 under the cradles.
RAIL_Z1 = TAB_Z1
MOTOR_U = {"E0": 13.0, "X": 26.2, "Y": 39.3, "Z": 52.5}          # plug middles from the Pi-header edge (pinout)
RAIL_TIES = [B_L / 2 - u for u in (6.0, 19.6, 32.8, 45.9, 60.5)]   # between the plugs and past the outer two
RAIL_SLOT_Z = PCB_Z1 + 2.0
RAIL_NOTCH = 1.2
TIE_W, TIE_L = 1.8, 4.0                # slot for a small zip tie


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(r, x, y, z0, z1):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0))


def cyl_x(r, x0, x1, y, z):
    return Part.makeCylinder(r, x1 - x0, V(x0, y, z), V(1, 0, 0))


def show(name, shape, label, vis=True):
    o = doc.addObject("Part::Feature", name)
    o.Shape, o.Label, o.Visibility = shape, label, vis
    return o


def prism(pts, z0, z1):
    """Upright prism on a polygon given in x, y."""
    w = Part.makePolygon([V(x, y, z0) for x, y in pts] + [V(pts[0][0], pts[0][1], z0)])
    return Part.Face(w).extrude(V(0, 0, z1 - z0))


def nut_x(af, t, x0, y, z):
    """Hex nut with its axis along x, a corner up - the way it drops into a slot."""
    r = af / math.sqrt(3)
    pts = [V(x0, y + r * math.sin(math.radians(60 * k)), z + r * math.cos(math.radians(60 * k))) for k in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(t, 0, 0))


def nut_post(x_top, x_base, y, z, z_max=1e9, tilt=0.0):
    """Standoff for an M2.5 screw into a nut: a square post from the plate's face (x_base) to the PCB (x_top, further
    back), corners rounded. Returns the post, what to cut out of it - the screw's hole and the nut's slot, open at
    the top - and the nut. tilt: the slot's way in leans that many degrees from straight up towards -y."""
    w = (N25_AF + NUT_CLR) / 2
    lo = N25_AF / math.sqrt(3) + 0.1
    top = z + w + ST_WALL + 0.1
    post = box(x_top, x_base + 0.01, y - w - ST_WALL, y + w + ST_WALL, z - lo - ST_END, top)
    post = post.common(cyl_x(w + ST_WALL + 1.0, x_top - 1, x_base + 1, y, z))
    xs = x_top + ST_ROOF
    cut = box(xs, xs + N25_T + NUT_CLR_T, y - w, y + w, z - lo, top + 9.0).fuse(cyl_x(1.4, x_top - 1, x_base + PL_T + 1, y, z))
    nut = nut_x(N25_AF, N25_T, xs + 0.05, y, z)
    for q in (post, cut, nut):
        q.rotate(V(0, y, z), V(1, 0, 0), tilt)
    post = post.common(box(x_top - 1, x_base + 1, y - 20, y + 20, z - 20, min(top, z_max)))
    return post, cut, nut


def to_w(shape):
    """The wing and what it carries: from the flat layout into place, turned about the bend line."""
    s = shape.copy()
    s.rotate(V(-PAD_X - PL_T, BEND_Y, 0), V(0, 0, 1), -BEND_A)
    return s


def uv(u, v):
    """Board drawing coordinates (u from the Pi-header edge, v from the motor edge) -> world y, z."""
    return B_L / 2 - u, PCB_Z1 - v


# ------------------------------------------------------------ the board ---
x_b, x_f = -PCB_X, -PCB_X - B_T           # back and front face of the PCB
pcb = box(x_f, x_b, -B_L / 2, B_L / 2, PCB_Z0, PCB_Z1)
for u, v in HOLES:
    y, z = uv(u, v)
    pcb = pcb.cut(cyl_x(1.375, x_f - 1, x_b + 1, y, z))
hdr = 7.0   # header height over the PCB
headers = [box(x_f - hdr, x_f, *sorted(uv(5.5, 0)[0:1] + uv(76.0, 0)[0:1]), PCB_Z1 - 6, PCB_Z1 + HEAD_OUT),   # motors
           box(x_f - hdr, x_f, *sorted(uv(7.0, 0)[0:1] + uv(62.0, 0)[0:1]), PCB_Z0 - HEAD_OUT, PCB_Z0 + 6),   # endstops, TH
           box(x_f - hdr, x_f, B_L / 2 - 6, B_L / 2 + HEAD_OUT, *sorted((uv(0, 5.0)[1], uv(0, 50.0)[1]))),     # Pi, fans
           box(x_f - hdr, x_f, -B_L / 2 - HEAD_OUT, -B_L / 2 + 8, *sorted((uv(0, 2.0)[1], uv(0, 25.0)[1])))]  # USB-C, laser
terms = box(x_f - PARTS_H, x_f, -B_L / 2 - 1, -B_L / 2 + 8, PCB_Z0 + 1, PCB_Z0 + 33)                          # HE, HB, power
sinks = [box(x_f - SINK_H, x_f, *sorted((uv(u - 4.5, 0)[0], uv(u + 4.5, 0)[0])), *sorted((uv(0, 11.5)[1], uv(0, 20.5)[1])))
         for u in (12.6, 25.8, 38.9, 52.1)]                                                             # TMC2209s
caps = [cyl_x(3.15, x_f - 9, x_f, y, z) for y, z in (uv(u, 9.5) for u in (19.2, 32.4, 45.5, 63.5))]
board = Part.makeCompound([pcb] + headers + [terms] + caps + sinks)
show("SkrPico", board, "BTT SKR Pico V1.0 (bought), dummy")
# keep-out for the checks: the parts over the PCB, the plugs at all four edges, the solder under it
keep = Part.makeCompound([
    box(x_f - PARTS_H, x_f, -B_L / 2, B_L / 2, PCB_Z0, PCB_Z1),
    box(x_f - hdr - 1, x_f, *sorted(uv(5.5, 0)[0:1] + uv(76.0, 0)[0:1]), PCB_Z1, PCB_Z1 + PLUG),
    box(x_f - hdr - 1, x_f, *sorted(uv(7.0, 0)[0:1] + uv(62.0, 0)[0:1]), PCB_Z0 - PLUG, PCB_Z0),
    box(x_f - hdr - 1, x_f, B_L / 2, B_L / 2 + PLUG, *sorted((uv(0, 5.0)[1], uv(0, 50.0)[1]))),
    box(x_f - 10, x_f, -B_L / 2 - PLUG, -B_L / 2, PCB_Z0, PCB_Z1),
    box(x_b, x_b + PINS_H + 0.5, -B_L / 2, B_L / 2, PCB_Z0, PCB_Z1),
])
show("SkrKeepOut", keep, "SKR Pico: room for its parts, plugs and solder joints (check only)", vis=False)

# ----------------------------------------------------------------- plate ---
PY0, PY1 = uv(B_L, 0)[0] + 17.5, B_L / 2      # under the hole pairs, clear of the terminals' solder
plate = box(-PAD_X - PL_T, -PAD_X, PY0, PY1, PCB_Z0, PCB_Z1)
xp0, xp1 = -PAD_X - PL_T, -PAD_X
# the post next to the wing has the upper ramp over it: its nut goes in at 45 deg, from the board's side of the ramp
POST_TILT = {(3.5, 3.5): 45.0}
posts = [nut_post(-PCB_X, xp0, *uv(u, v), z_max=PCB_Z1 + 0.3, tilt=POST_TILT.get((u, v), 0.0)) for u, v in HOLES]
plate = plate.fuse([q[0] for q in posts])
# the lower posts reach 0.3 under the plate's edge: the plate comes down with them there
plate = plate.fuse([box(xp0, xp1, q[0].BoundBox.YMin, q[0].BoundBox.YMax, q[0].BoundBox.ZMin, PCB_Z0 + 0.01)
                    for q in posts if q[0].BoundBox.ZMin < PCB_Z0])
# on to the bend line: a bridge behind the UART plug, a part below the SKR's level for the lower ear, the rail
plate = plate.fuse([box(xp0, xp1, PY1 - 0.01, BEND_Y, PCB_Z0, PCB_Z1),
                    box(xp0, xp1, PLATE_LOW_Y0, BEND_Y, LAPS[0][0], PCB_Z0 + 0.01),
                    box(xp0, xp1, BEND_Y - 8.0, BEND_Y, WING_Z0, LAPS[0][0] + 0.01),
                    box(xp0, xp1, PY0, BEND_Y, PCB_Z1 - 0.01, RAIL_Z1)])
# the left end is cut on the mitre, so the wing's front face lies on it over the whole height, and behind each
# ear there is a ramp on the back face: sloping up towards the board, so both print with the plate lying down
sa, ca = math.sin(math.radians(BEND_A)), math.cos(math.radians(BEND_A))
plate = plate.fuse(prism([(xp0, BEND_Y), (xp0, BEND_Y - 0.5), (xp1, BEND_Y - 0.5), (xp1, BEND_Y + PL_T * ca / sa)],
                         WING_Z0, RAIL_Z1))
plate = plate.fuse([prism([(xp0, BEND_Y), (xp0 - LAP * sa, BEND_Y - LAP * ca), (xp0 + 0.5, BEND_Y - LAP * ca),
                           (xp0 + 0.5, BEND_Y)], z0, z1) for z0, z1 in LAPS])
plate = plate.fuse(to_w(box(xp0 - KEY_H, xp0 + 0.3, BEND_Y + KEY_Y[0], BEND_Y + KEY_Y[1], *KEY_Z)))    # the key
LAP_SCREWS = [(BEND_Y - t, (z0 + z1) / 2) for z0, z1 in LAPS for t in LAP_T]
pcuts = [q[1] for q in posts]                                                   # M2.5 into the nuts in the posts
pcuts += [cyl_x(1.7, -PAD_X - PL_T - 1, -PAD_X + 1, sg * SCR_Y, SCR_Z) for sg in (1, -1)]
# a window between the standoffs: air for the board's underside, less to print
pcuts.append(box(-PAD_X - PL_T - 1, -PAD_X + 1, uv(56.0, 0)[0], uv(9.0, 0)[0], PCB_Z0 + 9, SCR_Z - 6))
pcuts.append(box(-PAD_X - PL_T - 1, -PAD_X + 1, uv(56.0, 0)[0], uv(9.0, 0)[0], SCR_Z + 6, PCB_Z1 - 9))
pcuts += [to_w(cyl_x(LAP_CLEAR / 2, xp0 - 0.5, xp0 + 7.0, y, z)) for y, z in LAP_SCREWS]
# the ramps' nut slots, in the wing's flat layout (x into the ramp from its face, y back from the bend line)
n3w, n3lo = (N3_AF + NUT_CLR) / 2, N3_AF / math.sqrt(3) + 0.1
lap_nuts = []
for z0, z1 in LAPS:
    for i, t in enumerate(LAP_T):
        zc = (z0 + z1) / 2
        pcuts.append(to_w(box(xp0 + LAP_NUT_S[0], xp0 + LAP_NUT_S[1], BEND_Y - t - n3w, BEND_Y - t + n3w,
                              zc - n3lo, z1 + 9.0)))      # on up: the way in (on the lower ramp past a standoff's corner)
        lap_nuts.append(nut_x(N3_AF, N3_T, xp0 + LAP_NUT_S[0] + 0.1, BEND_Y - t, zc))


def tie_pair(y, z, gap, upright=True, x0=xp0, x1=xp1):
    """Two slots a zip tie goes through, gap apart; upright = for a bundle that runs along z."""
    if upright:
        return [box(x0 - 1, x1 + 1, y + sg * gap / 2 - TIE_W / 2, y + sg * gap / 2 + TIE_W / 2, z - TIE_L / 2, z + TIE_L / 2)
                for sg in (1, -1)]
    return [box(x0 - 1, x1 + 1, y - TIE_L / 2, y + TIE_L / 2, z + sg * gap / 2 - TIE_W / 2, z + sg * gap / 2 + TIE_W / 2)
            for sg in (1, -1)]


for t in ((30.0, PCB_Z0 + 4.5, 5.0, False),                       # the 12 V pair to the SKR, behind the plate
          (PY0 + 6.0, PCB_Z0 + 4.5, 5.0, False)):                 # ... where it comes out next to the POWER terminal
    pcuts += tie_pair(*t)
for y in RAIL_TIES:
    pcuts += [box(xp0 - 1, xp1 + 1, y - TIE_L / 2, y + TIE_L / 2, RAIL_SLOT_Z - TIE_W / 2, RAIL_SLOT_Z + TIE_W / 2),
              box(xp0 - 1, xp1 + 1, y - TIE_L / 2, y + TIE_L / 2, RAIL_Z1 - RAIL_NOTCH, RAIL_Z1 + 1)]
plate = plate.cut(pcuts[0].fuse(pcuts[1:])).removeSplitter()
pl = show("SkrPlate", plate, "Board plate (print): SKR Pico on nuts in its standoffs, the rail for the motor leads, key and ramps with nuts for the wing; 2x M3x12 into the pad")

# ------------------------------------------------------------------ wing ---
# flat layout: front face at x = wx1 (the board plate's back face carried on), back face and standoffs towards -x
wx0, wx1 = xp0 - PL_T, xp0
a_xb = wx0 - ST_H                         # the adapter's PCB: back face, front face
a_xf = a_xb - A_T
wing = box(wx0, wx1, BEND_Y, WING_Y1, WING_Z0, A_Z1)
wing = wing.fuse([box(wx0, wx1, BEND_Y - LAP, BEND_Y + 0.01, z0, z1) for z0, z1 in LAPS] +
                 [box(wx0, wx1, TAB_Y[0], TAB_Y[1], A_Z1 - 0.01, TAB_Z1)])
A_HOLES = [(A_Y0 + A_L / 2 + sy * A_HX / 2, A_Z0 + A_W / 2 + sz * A_HZ / 2) for sy in (1, -1) for sz in (1, -1)]
aposts = [nut_post(a_xb, wx0, y, z, z_max=A_Z1) for y, z in A_HOLES]
wing = wing.fuse([q[0] for q in aposts])
# the 12 V jack's cradle
jw = JK_W / 2 + JK_CLR_W / 2
cradle = [box(wx0 - JK_LIP_H, wx0 + 0.01, JK_Y1, WING_Y1, JK_Z - jw - JK_WALL, JK_Z + jw + JK_WALL),            # lip
          box(wx0 - JK_WALL_H, wx0 + 0.01, JK_Y0 - JK_WALL, JK_Y0, JK_Z - jw - JK_WALL, JK_Z + jw + JK_WALL)]   # back wall
cradle += [box(wx0 - JK_WALL_H, wx0 + 0.01, JK_Y1 - JK_POST_L, JK_Y1, JK_Z + sg * jw, JK_Z + sg * (jw + JK_WALL))
           if sg > 0 else
           box(wx0 - JK_WALL_H, wx0 + 0.01, JK_Y1 - JK_POST_L, JK_Y1, JK_Z - jw - JK_WALL, JK_Z - jw) for sg in (1, -1)]
wing = wing.fuse(cradle)
wcuts = [q[1] for q in aposts]                                                  # M2.5 into the nuts in the posts
wcuts.append(box(wx1 - KEY_H - 0.2, wx1 + 1, BEND_Y + KEY_Y[0] - KEY_CLR, BEND_Y + KEY_Y[1] + KEY_CLR,
                 KEY_Z[0] - 0.3, KEY_Z[1] + 0.3))                                 # the groove for the plate's key
wcuts += [cyl_x(LAP_CLEAR / 2, wx0 - 1, wx1 + 1, y, z) for y, z in LAP_SCREWS]
wcuts.append(cyl_x(GX_D / 2, wx0 - 1, wx1 + 1, GX_Y, GX_Z))
# the jack's lugs: a window under it from behind the posts to the back wall, and a notch in the wall for the
# centre pin's lug, which comes out of the jack's back
wcuts += [box(wx0 - 0.01, wx1 + 1, JK_Y0, JK_Y1 - 6.0, JK_Z - JK_WIN_W, JK_Z + JK_WIN_W),
          box(wx0 - 4.0, wx1 + 1, JK_Y0 - JK_WALL - 1, JK_Y0 + 0.01, JK_Z - JK_WIN_W, JK_Z + JK_WIN_W)]
wcuts += [box(wx0 - 0.01, wx1 + 1, JK_Y1 - JK_SIDE_U[1], JK_Y1 - JK_SIDE_U[0],
              *sorted((JK_Z + sg * JK_SIDE_W[0], JK_Z + sg * JK_SIDE_W[1]))) for sg in (1, -1)]
# way through for the 12 V pair from the socket's tails (in front of the wing) up to the adapter's screw terminal
wcuts.append(box(wx0 - 1, wx1 + 1, A_Y1 - 24.5, A_Y1 - 17.5, A_Z0 - 9.0, A_Z0 - 4.0))
for t in (((TAB_Y[0] + TAB_Y[1]) / 2, PCB_Z1 + 6.5, 9.5, True),   # the bundle from the turret, on the tab
          (BEND_Y + 6.0, PCB_Z0 + 12.0, 5.0, False)):             # the 12 V pair on its way to the board plate
    wcuts += tie_pair(*t, x0=wx0, x1=wx1)
wing = wing.cut(wcuts[0].fuse(wcuts[1:])).removeSplitter()
wing_flat = wing
wing = to_w(wing_flat)
wg = show("ServoWing", wing, "Wing (print): servo adapter on nuts in its standoffs, GX16 for the table, 12 V jack; groove for the plate's key, 4x M3x10 into the nuts in the ramps")

# ------------------------------------------------- servo adapter, sockets (dummies) ---
# drawing coordinates of the adapter: a from its left edge, b from its bottom edge, seen from the parts' side
# with the servo ports up; from behind the arm its left is +y


def ab(a, b):
    return A_Y1 - a, A_Z0 + b


def abox(a0, a1, b0, b1, h):
    (y1, z0), (y0, z1) = ab(a0, b0), ab(a1, b1)
    return box(a_xf - h, a_xf, y0, y1, z0, z1)


apcb = box(a_xf, a_xb, A_Y0, A_Y1, A_Z0, A_Z1)
for y, z in A_HOLES:
    apcb = apcb.cut(cyl_x(1.25, a_xf - 1, a_xb + 1, y, z))
aparts = [abox(5.0, 15.0, 28.0, 33.0, 7.0), abox(17.5, 27.5, 28.0, 33.0, 7.0),    # servo ports
          abox(29.0, 37.0, 29.0, 32.0, 9.0),                                        # UART pins: TX RX GND
          abox(4.5, 14.5, -3.5, 11.0, 11.0),                                        # DC jack (not used)
          abox(17.0, 24.5, -0.5, 7.5, 10.0),                                        # screw terminal, 12 V in
          abox(28.0, 37.0, -1.0, 6.5, 3.3),                                         # USB-C (not used)
          abox(32.5, 37.5, 13.0, 21.0, 8.5)]                                        # A/B jumpers
adapter = to_w(Part.makeCompound([apcb] + aparts))
show("ServoAdapter", adapter, "Waveshare Bus Servo Adapter (A) (bought), dummy")
akeep = to_w(Part.makeCompound([
    box(a_xf - A_PARTS, a_xf, A_Y0, A_Y1, A_Z0 - 3.5, A_Z1),
    box(a_xf - 8.0, a_xf, *sorted((ab(5.0, 0)[0], ab(27.5, 0)[0])), A_Z1, A_Z1 + PLUG),       # servo plug and its lead
    box(a_xb, a_xb + PINS_H + 0.5, A_Y0, A_Y1, A_Z0, A_Z1),
]))
show("ServoAdapterKeepOut", akeep, "Servo adapter: room for its parts, the servo plug and solder joints (check only)", vis=False)


def socket(y, z, d, nut, out, back):
    """Panel socket: collar and mating end behind the wing (-x), nut and solder tails towards the housing."""
    return Part.makeCompound([cyl_x(d / 2 - 0.1, wx0 - out, wx1 + back, y, z),
                              cyl_x(d / 2 + 1.7, wx0 - 2.5, wx0, y, z),
                              cyl_x(nut / 2, wx1, wx1 + 3.0, y, z)])


gx = to_w(socket(GX_Y, GX_Z, GX_D, GX_NUT, 10.0, 14.0))
pw_flat = Part.makeCompound([box(wx0 - JK_H, wx0, JK_Y1 - JK_L, JK_Y1, JK_Z - JK_W / 2, JK_Z + JK_W / 2),
                             box(wx0 - 0.01, wx0 + JK_LUG, JK_Y1 - 13.9, JK_Y1 - 13.1, JK_Z - 1.75, JK_Z + 1.75),
                             box(wx0 - 0.01, wx0 + JK_LUG, JK_Y1 - 7.9, JK_Y1 - 7.1, JK_Z - 1.5, JK_Z + 1.5),
                             box(wx0 - 5.0, wx0 + JK_LUG, JK_Y1 - 12.5, JK_Y1 - 9.5, JK_Z - 5.2, JK_Z - 4.4)])
pw = to_w(pw_flat)
show("TableSocket", gx, "GX16 socket, 4 pins, female: the scanner table's motor (bought), dummy")
show("PowerSocket", pw, "12 V jack, DC-005, 5.5 x 2.1 (bought), dummy")
plug12_flat = Part.makeCylinder(5.5, 55.0, V(wx0 - JK_AX, WING_Y1 + 0.01, JK_Z), V(0, 1, 0))     # 12 V plug
skeep = to_w(Part.makeCompound([cyl_x(10.0, wx0 - 60.0, wx1 + 22.0, GX_Y, GX_Z),              # plug + lead out, tails in
                                plug12_flat]))
show("SocketKeepOut", skeep, "Sockets: room for the plugs behind the wing and the tails in front of it (check only)", vis=False)
# the two screws of the joint (cap heads on the ears) and a screwdriver standing on the table screw in front of the wing
lap_scr = to_w(Part.makeCompound([cyl_x(2.75, wx0 - 3.0, wx0, y, z).fuse(cyl_x(1.5, wx0 - 0.01, wx0 + 10.0, y, z))
                                  for y, z in LAP_SCREWS]))
show("WingScrews", lap_scr, "4x M3x10 cap head: wing to the board plate, into the nuts in the ramps")
lap_nut = to_w(Part.makeCompound(lap_nuts))
show("WingNuts", lap_nut, "4x M3 nut in the board plate's ramps, dropped in from above")
brd_nut = Part.makeCompound([q[2] for q in posts] + [to_w(q[2]) for q in aposts])
show("BoardNuts", brd_nut, "8x M2.5 nut in the standoffs, dropped in from above; 8x M2.5x8 through the boards")
_r = bp.screw_r.Value
driver = cyl(3.5, _r * math.cos(math.radians(135)), _r * math.sin(math.radians(135)), FL_T + 5, PCB_Z1 + 18.0)

# ---------------------------------------------------------------- colours / save ---
doc.recompute()
doc.save()


def export(shape, stem, rot=None):
    s = shape.copy()
    if rot:
        s.rotate(V(0, 0, 0), rot[0], rot[1])
    s.translate(V(0, 0, -min(p.z for p in s.tessellate(0.05)[0])))     # BoundBox is loose round the slanted holes
    Import.export([Part.show(s, stem)], os.path.join(here, stem + ".step"))
    m = Mesh.Mesh()
    m.addFacets(s.tessellate(0.05))
    m.write(os.path.join(here, stem + ".stl"))
    doc.removeObject(stem)


export(plate, "skr_plate", (V(0, 1, 0), 90))      # front face (x = -PAD_X) on the bed, standoffs and ramps up
export(wing_flat, "servo_wing", (V(0, 1, 0), 90))  # front face on the bed, standoffs and cradle up
for o in (pl, wg):
    print(f"{o.Name} vol {o.Shape.Volume / 1000:.2f} cm3 valid {o.Shape.isValid()} solids {len(o.Shape.Solids)}")

# ---------------------------------------------------------------- checks ---
housing = bas.getObject("BaseHousing").Shape
heads = Part.makeCompound([cyl(4.3, bp.screw_r.Value * math.cos(math.radians(45 + 90 * k)),
                               bp.screw_r.Value * math.sin(math.radians(45 + 90 * k)), FL_T, FL_T + 5) for k in range(4)])
static = {"BaseHousing": housing, "TableScrewHeads": heads,
          "LimitCollarFront": lim.getObject("LimitCollarFront").Shape,
          "LimitCollarRear": lim.getObject("LimitCollarRear").Shape, "EndstopJ1": lim.getObject("EndstopJ1").Shape}
mine = {"SkrPlate": plate, "ServoWing": wing, "SkrPico": board, "SkrKeepOut": keep, "ServoAdapter": adapter,
        "ServoAdapterKeepOut": akeep, "TableSocket": gx, "PowerSocket": pw, "SocketKeepOut": skeep}
print("static fit:")
bad = 0
for a in mine:
    for b, s in list(static.items()) + [(k, v) for k, v in mine.items() if k > a]:
        if {a, b} in ({"SkrPico", "SkrKeepOut"}, {"SkrPlate", "SkrKeepOut"}, {"ServoAdapter", "ServoAdapterKeepOut"},
                      {"ServoWing", "ServoAdapterKeepOut"}, {"TableSocket", "SocketKeepOut"}, {"PowerSocket", "SocketKeepOut"},
                      {"ServoWing", "TableSocket"}, {"ServoWing", "SocketKeepOut"}):
            continue   # a board is its own keep-out; the standoffs go through the solder layer; the GX16 is in its hole
        v = mine[a].common(s).Volume
        if v > 0.01:
            bad += 1
            print(f"  overlap {a} x {b}: {v:.1f} mm3")
if not bad:
    print("  none")
pw_m = pw_flat.mirror(V(0, 0, JK_Z), V(0, 0, 1))      # a jack of the other hand: its switch lug on the other side
print(f"12 V jack in its cradle: overlap {wing_flat.common(pw_flat).Volume:.2f} mm3, other hand {wing_flat.common(pw_m).Volume:.2f} mm3; "
      f"plug to the wing {plug12_flat.distToShape(wing_flat)[0]:.2f} mm")
print(f"wing on the board plate: {wing.distToShape(plate)[0]:.2f} mm, common {wing.common(plate).Volume:.2f} mm3; "
      f"joint screws in their holes: overlap {lap_scr.common(plate).Volume + lap_scr.common(wing).Volume:.2f} mm3, in their nuts "
      f"{lap_scr.common(lap_nut).Volume:.0f} mm3 (full: {4 * math.pi * 1.5 ** 2 * N3_T:.0f}), "
      f"their heads to the SKR's parts and plugs {lap_scr.distToShape(keep)[0]:.2f} mm")
both = plate.fuse(wing)


AX_W = V(math.cos(math.radians(BEND_A)), -math.sin(math.radians(BEND_A)), 0)      # the wing's x, turned into place


def held(nut, name, ax, tilt=0.0):
    """A nut in its slot (ax: its axis; tilt: its way in, degrees from straight up towards -y): touches nothing,
    0.6 mm any way but out runs into plastic, and the way in is free for 9 mm."""
    up = V(0, -math.sin(math.radians(tilt)), math.cos(math.radians(tilt)))
    side = ax.cross(up)
    res = {"in place": nut.common(both).Volume}
    for k, d in (("out", up), ("back", up * -1), ("along the screw +", ax), ("along the screw -", ax * -1),
                 ("sideways +", side), ("sideways -", side * -1)):
        m = nut.copy()
        m.translate(d * 0.6)
        res[k] = m.common(both).Volume
    way = 0.0
    for k in range(1, 19):
        m = nut.copy()
        m.translate(up * (0.5 * k))
        way = max(way, m.common(both).Volume)
    ok = res["in place"] < 0.01 and way < 0.01 and all(v > 0.3 for k, v in res.items() if k not in ("in place", "out"))
    print(f"  {name}: " + ("held, way in free" if ok else "NOT RIGHT") + f"  (way in {way:.2f}, " + ", ".join(f"{k} {v:.2f}" for k, v in res.items()) + ")")


print("nuts in their slots (overlap with the two parts in mm3: on the way in, in place, and moved 0.6 mm each way):")
for i, n in enumerate(lap_nut.Solids):
    held(n, f"M3 in the {'lower' if i < 2 else 'upper'} ramp, {'near' if i % 2 == 0 else 'far from'} the bend", AX_W)
for i, n in enumerate(brd_nut.Solids):
    held(n, f"M2.5 under the {'SKR Pico' if i < 4 else 'adapter'}, post {i % 4 + 1}", V(1, 0, 0) if i < 4 else AX_W,
         POST_TILT.get(HOLES[i], 0.0) if i < 4 else 0.0)
kw = to_w(box(wx1 - KEY_H - 0.2, wx1, BEND_Y + KEY_Y[0] - KEY_CLR, BEND_Y + KEY_Y[1] + KEY_CLR, KEY_Z[0] - 0.3, KEY_Z[1] + 0.3))
print(f"key in its groove: {kw.common(plate).Volume:.0f} mm3 of key inside ({KEY_H * (KEY_Y[1] - KEY_Y[0]) * (KEY_Z[1] - KEY_Z[0]):.0f} is all of it)")
for nm, sh, dz in (("SKR Pico", pcb, 0), ("adapter", to_w(apcb), 0)):
    part = plate if nm == "SKR Pico" else wing
    print(f"posts under the {nm}: PCB to the part {sh.distToShape(part)[0]:.2f} mm, overlap {sh.common(part).Volume:.2f} mm3")
print("screwdriver on the table screw in front of the wing: " +
      ", ".join(f"{k} {driver.distToShape(v)[0]:.1f}" for k, v in mine.items() if k in ("SkrPlate", "ServoWing", "TableSocket", "SocketKeepOut")) + " mm")
far = max(math.hypot(v.x, v.y) for k in ("ServoWing", "ServoAdapterKeepOut") for v in (p.Point for p in mine[k].Vertexes))
print(f"farthest corner of the wing and the adapter from the J1 axis: {far:.0f} mm")
gap = {a: min(mine[a].distToShape(static[b])[0] for b in ("LimitCollarFront", "EndstopJ1", "BaseHousing"))
       for a in ("SkrPlate", "ServoWing", "SkrKeepOut")}
print("gap to the housing, the J1 board and the collar's front half: " + ", ".join(f"{a} {d:.2f} mm" for a, d in gap.items()))
print(f"plate on the pad: {plate.distToShape(static['LimitCollarRear'])[0]:.2f} mm")
d_t = mine["SkrKeepOut"].distToShape(heads)[0]
print(f"gap from the plugs to the table screw heads: {d_t:.2f} mm")

# the turret a full turn
onturret = [tur.getObject("TurretBody").Shape, tur.getObject("J1HubScrews").Shape] + \
    [lim.getObject(n).Shape for n in ("LimitPlate", "LimitFlag", "EndstopJ2", "EndstopJ3")]
for n in ("J2_Motor", "J3_Motor"):
    body = pgd.getObject("Motor_NEMA17").Shape.fuse([pgd.getObject(k).Shape for k in ("Flange", "Gearbox")])
    body.Placement = tur.getObject(n).Placement.multiply(body.Placement)
    onturret.append(body)
onturret = Part.makeCompound(onturret)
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
    d = mv.distToShape(Part.makeCompound(list(mine.values())))[0]
    if d < near[0]:
        near = (d, ang)
print("J1 sweep (turret, its brackets, flag and motors a full turn over the board):")
for a, (v, ang) in hit.items():
    print(f"  {a}: {v:.1f} mm3 at J1={ang}")
if not hit:
    print(f"  none; nearest {near[0]:.2f} mm at J1={near[1]}")
