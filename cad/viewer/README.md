# Interactive arm viewer

`roboruka.html` shows the scheme-C arm built from the CAD itself: `parts.js` holds every
part of `cad/*.FCStd` as a mesh in its own joint frame, plus the motor placements and the
geometry the kinematics need. Only the tool bodies (775, 52 mm spindle) and the gripper
module are simple stand-ins - they are not in the CAD. three.js r128 (MIT) is vendored in
`vendor/`, so the page opens offline straight from the repo:

```bash
xdg-open cad/viewer/roboruka.html
```

X-ray: a click selects a part and draws it again over everything (a second render pass on
layer 1 after clearing depth), shift+wheel sets that part's opacity, a right click makes a
part solid again. The rail's "Рентген" section has the selected part's description and one
opacity slider per group. A new part gets its group from `GROUP_OF` in the page (CAD part
name -> group key); anything not listed lands in "Кисть та інструмент".

Homing ("Хомінг", and the start of "Демо-цикл") runs the firmware's cycle from `CMakeLists.txt`:
J2 + J3 towards +, then J1; seek, 3 deg pull-off, slow locate, pull-off. The limit switches'
roller levers turn with the joints: `export_parts.py` works out, from the CAD cams and levers, each
lever's angle against the joint angle near each trip point (`limits` in `parts.js`), and the switch
counts as clicked when the roller is at or below its click height from `endstop_dims.py`.

After changing any `cad/*.py` model, rebuild its `.FCStd` and then refresh the meshes:

```bash
<FreeCAD.AppImage> freecadcmd cad/viewer/export_parts.py
```

Hosted at **https://web.ibotz.space/roboruka/** (behind the usual *.ibotz.space Google login):
zen4 runs a static nginx container (`web-static`, port 8091, serves `~/www`) and ibotz2's
nginx proxies to it over the VPN - `web.ibotz.space.nginx` is that site's config. Publish a
new version with:

```bash
cad/viewer/deploy_web.sh
```

## Live mode: the real arm

Served by something that answers `GET /api/status`, the page grows a **Наживо** section and
becomes the arm's control panel:

```bash
python3 tools/arm_bridge.py            # USB serial to the SKR Pico; http://localhost:8765/
```

`tools/arm_bridge.py` is the bridge on a PC; the same page and the same REST API
(`/api/status`, `/api/gcode`, `/api/jog`, `/api/jogcancel`, `/api/hold`, `/api/resume`,
`/api/reset`) are also in the firmware of a Pico W that plugs into the SKR Pico's USB port
and puts the console on WiFi ([../../bridge/](../../bridge/)). Add
`?bridge=http://host:port` to use an API on another host. Only one program can hold the
serial port, so close picocom first; the server listens on this PC only (`--bind` to change).

- The section shows grblHAL's state, the three limit inputs and the board's positions, ten
  times a second.
- **Прив'язати позу**: set the sliders to the pose the real arm is in and press it; from then
  on the model follows the arm (pose = board position + the offset taken at that moment).
  After real homing the offsets are the trip points; until homing works this is done by eye.
- **Керувати**: a J1..J4 slider now sets a *target*: a see-through copy of the arm shows where
  it will go, and the move goes out when the slider is let go (`$J=G53 ...` at the chosen speed,
  all changed joints in one jog, the running jog cancelled first). A joint moves by the distance
  its slider was dragged from where the arm was, so a wrong tie makes the picture wrong, not
  the move bigger. J2 and J3 targets are clamped to 30..140 deg between the links *as the page
  believes the pose to be*. **Стоп** cancels the jog and drops the target.
- **Кисть** (in the motors section): the tool point one step (5 / 10 / 25 mm) along X, Y or Z,
  by the page's own inverse kinematics (elbow up, J4 kept). Without a tied board it moves the
  model; with control on it sets the target and goes. A step the arm can't make flashes red.
  The move itself is a joint-space jog, so the tool does not travel in a straight line.
- **Захват** (`M102` / `M103`), **$H** and **$X** go to the board as they are; the last line of
  the board's console shows under them, and the StallGuard readings when the board reports them.
  A homed arm ties itself: machine zero is then the + trip point of J1..J3, and the bridge passes on the
  board's own word that it is homed (`homed` in the status) - so it also holds for a page opened after the
  homing or on another device. A tie made by hand is dropped when the Pico bridge has restarted (it is fed from
  the board, which then counts from zero again).
- The page starts in the pose it was last left in (kept in the browser's localStorage: the sliders as set by
  hand, or the tied arm's pose, refreshed every second). With no homing yet that is where the arm most likely
  still is, so tying again is one click.
- Nothing here knows the arm's limits until the firmware has homed: watch the arm.

`python3 tools/arm_bridge.py --sim` serves the same page with no board: joints that move in
memory at the jog's feed rate, `$H` that runs them to the trip points, limit inputs there.

Tested in a headless browser against `--sim`, and on the board with the unconnected A axis and by hand on
J1..J3 (2026-12-13).

The same page is also a private claude.ai artifact: https://claude.ai/artifact/T8ELjPK7bbDcdPbRnszxEH
