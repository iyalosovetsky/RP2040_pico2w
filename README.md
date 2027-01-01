## RP2040 Driver

A grblHAL driver for the Raspberry Pi Pico RP2040 processor on a [Pi Pico or Pi Pico W board](https://www.raspberrypi.org/products/raspberry-pi-pico/).

This driver can be built with the [Web Builder](https://svn.io-engineering.com:8443/?driver=RP2040&board=PicoCNC).

__Important__ download information can be found [here](https://github.com/grblHAL/core/wiki/Compiling-grblHAL).  
The project has been updated to/now uses [SDK version 2.1.1](https://github.com/raspberrypi/pico-sdk/releases).

The default build environment is Visual Studio Code, it is surprisingly easy to set up on Raspberry Pi - see the [Getting started](https://datasheets.raspberrypi.org/pico/getting-started-with-pico.pdf) documentation for how to for this and other platforms.

> [!NOTE]
> The RP2350B_5X board uses a RP2350B processor, to build the firmware with Visual Studio Code choose the _pimoroni_pga2350_ board.
For other boards choose the _pico_, _pico\_w_, _pico2_ or _pico2\_w_ board that matches the processor or Pico board used.  
The board is selected in the lower right corner of the UI.

---

## This fork (btt_st3215 branch)

Configured for a **BTT SKR Pico 1.0** board (`BOARD_BTT_SKR_PICO_10` in [my_machine.h](my_machine.h)) driving a CNC with an independent rotary table and a Feetech/Waveshare ST3215 serial bus servo.

> See also [rotary-pico](https://github.com/iyalosovetsky/rotary-pico) — a standalone MicroPython firmware for the same BTT SKR Pico turntable/servo rig, independent of grblHAL.
>
> [Demo video](https://www.youtube.com/watch?v=oVeflQN5IRw) of the rig in action.

If you're working on this repo with [Claude Code](https://claude.com/claude-code), see [CLAUDE.md](CLAUDE.md) for this fork's architecture notes, and the `grblhal-driver-dev` skill (user-level, `~/.claude/skills/grblhal-driver-dev/`) for the general grblHAL extension patterns and gotchas this session's work uncovered — custom M-codes, `$`-settings, status report fields, and why some config has to live in `CMakeLists.txt` instead of `my_machine.h`.

### Robot arm (robot_arm branch, `ROBOT_ARM` CMake option, default ON)

The same board as a 4-joint arm: four **17HS15-1684S-PG27** NEMA17 steppers with a 26.85:1 planetary gearbox on the board's four TMC2209 drivers, plus the ST3215 servo as the gripper. Build the CNC + rotary table variant with `./build.sh --cnc` (`-DROBOT_ARM=OFF`).

| Joint | grbl axis | Driver / connector | Limit input |
|---|---|---|---|
| Base yaw | X | X | X-STOP (GPIO4) |
| Shoulder | Y | Y | Y-STOP (GPIO3) |
| Elbow | Z | Z | Z-STOP (GPIO25) |
| Wrist pitch | A | E0 (GPIO14/13/15, TMC addr 3) | E0-STOP (GPIO16) |
| Gripper | - | ST3215, id 1, through a Waveshare Bus Servo Adapter (A), jumper in A: adapter TX to GPIO24 (RGB header, middle pin, a 5 V output behind the board's 74HCT365), adapter RX to GPIO1 (UART header) — this board's GPIO0 is dead, see `my_machine.h` | - |

The machine is **joint-space**: G-code X/Y/Z/A are joint angles in degrees (grbl reports X/Y/Z as "mm", read them as degrees) - X = J1 base yaw, Y = J2 upper arm above horizontal, Z = J3 forearm above horizontal (an *absolute* angle: the parallelogram drives it from the turret), A = J4 tool yaw (bracket Z) or tilt (bracket Y). Cartesian moves are converted on the host by [tools/arm_ik.py](tools/arm_ik.py), which reads the link lengths and bracket offsets straight from the `cad/*.FCStd` spreadsheets: `arm_ik.py ik <x> <y> <z> [--tool grip|m775|spindle] [--mount z|y] [--pitch <deg>] [--port /dev/ttyACM0]`, `arm_ik.py fk <X> <Y> <Z> <A>` to check a pose. It refuses targets outside the working range the limit switches leave (J1 -169.65..165.65, J2 37..150.1, J3 -67.5..34.4, 30..140 deg between the links, tilt -60..130 on bracket Y). Moves are interpolated in joint space, so a G1 between two poses is not a straight line at the tool - keep approach moves short. Set per-joint sign/offset in `CAL` after homing. See [examples/arm_pick_place.gcode](examples/arm_pick_place.gcode).

Defaults baked in via `CMakeLists.txt` (all overridable with `$`-settings after flashing):
- `$100-$103` = **238.678 steps/deg** (200 × 16 microsteps × 26+103/121 / 360).
- `$110-$113` = 1800 deg/min (30 °/s, ~7.2 kHz step rate), `$120-$123` = 60 °/s².
- `$140-$143` TMC2209 current = **700 mA RMS** (motor rated 1.68 A), `$210-$213` hold current 60 %. The current is the arm's torque fuse: at the rated current a joint stalls at roughly 7-8 N·m, the gearbox allows ~3 N·m and the links are printed; 700 mA stalls at roughly 3 N·m (datasheet estimate, not measured — raise it only as far as the payload needs).
- Drivers start in StealthChop (`M569` toggles per axis) — StallGuard4 needs it.
- `$1=255` — drivers stay enabled when idle. The PG27 gearbox back-drives; with the motors released the arm falls under its own weight.
- `$37=15` — and they stay enabled after an **alarm** too. Without it grbl releases every axis 255 ms after a hard limit trip or a reset during a move, `$1=255` or not.
- `$3=0` direction invert — set per joint once wired: **+ must be** J1 anticlockwise seen from above, J2 upper arm rising and going over backwards, J3 forearm tip rising.
- Homing and limits are **on**: `$22=1` (homing; not forced after power-up — see below), `$21=5` (hard limits, J4 left out), `$20=1` (soft limits), `$5=15`; `$130-$132` = 347.3 / 125.1 / 113.9 deg, `$44=6` (J2 and J3 together), `$45=1` (then J1), `$23=0` (all towards +), `$25=600`, `$24=60`, `$27=6`. A board flashed earlier keeps its old settings: set these by hand or `$RST=$`.

**Boards and sockets on the base.** Two printed plates on the back of the base ([cad/electronics.py](cad/electronics.py); pictures: [cad/doc/skr_plate_wing.png](cad/doc/skr_plate_wing.png) from behind with the wiring, [cad/doc/skr_plate_bend.png](cad/doc/skr_plate_bend.png) from above), both printed lying down without supports. `skr_plate.stl` goes on the collar's pad and carries the SKR Pico and, above it, a rail the motor leads are zip-tied to beside their plugs — left alone they stand up over the plugs into the turret's way. `servo_wing.stl` is screwed to the plate's left end (seen from behind) at 45°, so it goes round the housing instead of standing out sideways: the plate's end is a mitre with two ramps behind it, one over and one under the SKR Pico, the wing has an ear on each, and two M3×10 go through each ear into nuts in the ramp; a key on the mitre sits in a groove of the wing, so the plastic sets the wing's place and the screws only press it on. The ears are 17.5 mm long and the screws doubled because the turntable's plug is pushed in and pulled out 26 mm from the corner. No screw of the two parts cuts its own thread: the boards' 8× M2.5×8 go into M2.5 nuts in the standoffs, the wing's 4× M3×10 into M3 nuts in the ramps, and every nut lies in a slot that is open only upwards as the parts stand on the arm — dropped in from above before the boards go on, it cannot turn or fall out (one standoff sits under the upper ramp; its slot comes in at 45°). The standoffs are square posts 7.2 across instead of round Ø7 / Ø6 ones; whether every one clears the solder joints next to its hole has not been checked on the boards. The wing carries the servo adapter with two sockets under it: 12 V in, a DC-005 board jack (5.5×2.1) in a printed cradle under a zip tie (one pair to the SKR's POWER terminal, one to the adapter's screw terminal — the ST3215 runs on the same 12 V), and a GX16, 4 pins, female, for the scanner turntable's motor. The turntable is an option on J4's driver: its socket's tails go to the E0 motor header in place of the J4 motor's lead. A tab on the wing next to the corner takes a zip tie for the cable bundle that comes down from the turret. The plate sits about 3 mm lower on the arm than in the model (16 mm of room under its lower edge, measured), so the wing comes down only 14 mm below it.

**The WiFi bridge's bracket.** The Pico W of the bridge hangs on the same corner ([cad/pico_mount.py](cad/pico_mount.py); picture: [cad/doc/pico_bracket.png](cad/doc/pico_bracket.png)): `pico_bracket.stl` has a foot on the wing's upper ear, and the two M3×10 there give way to 2× M3×12, which go through the foot and the ear into the same nuts — nothing already printed changes. From the foot an arm goes out to a tray that runs along the SKR Pico, 12 mm outside its tallest parts and level with the rail's top. The Pico W lies on the tray component side out, USB end to the right seen from behind, where the SKR Pico's USB-C plug already is and the cable between the two can make its turn (upright it does not fit between the table and the turret: 51 mm of board and about 35 of plug). Its header pins go through two slots, which is what sets its place, and a zip tie round tray and board over the RP2040 holds it down; a window in the tray lets the 2-pin Dupont onto pins 39 (VSYS) and 38 (GND), so the power wires from the SERVOS header run between the tray and the board. BOOTSEL and the LED stay reachable. Fitting: Pico W, Dupont and zip tie onto the bracket on the table, then the foot onto the ear with the two M3×12, then the plugs. Prints lying on the tray's outer face without supports, 5.6 cm³. The tray stands behind the motor plugs: to get at those the bracket comes off, two screws. In the model: no overlaps, both screws full in their nuts (6.0 mm into holes 7.0 deep), the turret a full turn 10 mm away, the farthest corner 110 mm from the J1 axis and the micro-USB plug's end 121 (the wing: 115). **Not printed or fitted yet**; the SKR Pico's parts next to the Dupont (4.5 mm to a driver's heatsink, its wires turning 1.4 mm from the motor headers) are the model's, not measured, and the plug's length is from a photo.

**The scanner in J4's place.** A Creality CR-Scan Raptor on the wrist, tilted by the ST3215 ([cad/scanner.py](cad/scanner.py); picture: [cad/doc/scan_mount_scheme.png](cad/doc/scan_mount_scheme.png)). J4 with its bracket comes off the wrist fork and its driver turns the turntable through the GX16 above; the arm carries the scanner round the object and the servo sets how steeply it looks down. Two of the three parts are the turntable rig's own (rotary-pico) and are used as they are: the springy clasp round the scanner's waist, its two ears on the servo's two horns (`scan_clasp.step`, `scan_clasp.stl` for a second copy), and the cup that holds the servo's tail, copied feature for feature. New is `scan_mount.stl`: that cup under a 44 × 38 plate for the fork's four screws, 4× M3×10 from below through the cup, before the servo goes in, into four M3 nuts pushed into the fork's bridge from its two sides ([cad/doc/wrist_fork_nuts.png](cad/doc/wrist_fork_nuts.png); the holes stand 1.5 mm from the cheeks, so no nut or head can lie on the bridge itself; a fork printed before this has Ø4.2 holes for heat inserts there instead and has to be reprinted or take inserts); it prints plate down without supports. The servo lies under the fork with its tail towards the arm, the tilt axis 44 mm ahead of the wrist axle and 45 mm below it. Tilt 0° looks straight down, 90° straight forward; the mount, the fork and the servo's case leave −15…130° free, −10…110° is the range to use. About 0.48 kg on the wrist (J4 alone was more), 0.2 N·m on the servo, 0.4 N·m about the wrist axle. What the model says the arm must not do with it: looking down, the scanner's lowest corner is 137 mm under the wrist axle (73 mm looking forward), so the wrist has to stay that far over the table; the scanner meets the turret and the J2/J3 motors only when the arm is folded back over itself (wrist less than about 35 mm ahead of the J1 axis); and behind the base it has to stay out of the boards' space (115 mm round the J1 axis, up to 98 mm). In the web console the scanner is the fourth tool, "Сканер": the J4 slider goes away and the servo slider becomes the tilt, 0 % = `$456` (M103) = looking down, 100 % = `$455` (M102) = looking forward — the two servo angles are still to be read off the arm and set. The scanner's outline in the model is seventeen convex slabs taken from a mesh of the real one ([cad/raptor_dims.py](cad/raptor_dims.py)), not a model of it. Nothing of this is printed or fitted yet, and the servo case's short end is not measured: with a square-cornered case 10.2 mm from the axis it would brush the clasp by half a millimetre between 20° and 55°.

**The turntable on the A driver.** The fourth axis is a slot, not a fixed joint: the E0 driver turns J4 or, with the scanner on the wrist, the scanner rig's turntable plugged into the GX16 on the wing (plug and unplug motors only with the 12 V off — a TMC2209 does not survive a motor lead pulled under current). It can be turned in two ways, both always there: as axis A in grbl's planner, and on its own with `M104` (below). As a planner axis it needs nothing special: A is a rotary axis that nothing homes, grbl applies soft limits (`$20`) only to homed axes and hard limits are off for it (`$21=5`), so it turns any number of revolutions: `G0 A720` is two turns, `$J=G91 A-90 F1080` a quarter turn back at 3 rpm. A table is only other numbers for A:

| | J4 (PG27 gearmotor) | turntable (direct drive, 42BYGH34) |
|---|---|---|
| `$103` steps/deg | 238.678 | 8.8889 (200 × 16 / 360) |
| `$113` top rate, deg/min | 1800 | 3600 (10 rpm) |
| `$123` acceleration, deg/s² | 60 | 120 |
| `$143` motor current, mA | 700 | 1000 |

The table's numbers are a starting point (the current is the old rig's, rate and acceleration are guesses): with them the table turns on the arm at 3 and at 10 rpm, its top rate (2027-01-01); nothing faster and no other acceleration has been tried. With `$1=255` the table's motor stays energised like the joints, at 60 % of its current. In the web console the table belongs to the "Сканер" tool: steps of 15°, 90° and a turn, a turn by any signed angle, 1 / 3 / 10 rpm, "Крутити" with "Стоп", and "Нуль" (the page's own zero; the board's A is not reset). Two buttons choose how a real table is turned: "Сам по собі" (`M104`, the default) or "У черзі з рукою" (axis A in the planner; the only way with a firmware older than `M104`, and there "Крутити" is a jog of 100 turns). [tools/arm_bridge.py](tools/arm_bridge.py) reads the four settings from the board and the page compares them with the tool: with the scanner selected and J4's numbers on the board the table buttons do nothing and a button offers to write the table's set, and the other way round for the J4 tools. Steps pressed in a row add up either way (`[M104 Q…]` adds to a turn in progress; planner steps are relative jogs in the line queue). In the model the table stands on the desk wherever you put it — drag it with the mouse in the 3D view or type its X (forward) and Y (left) from the J1 axis — and the page shows how far it is from that axis, at which J1 angle, and how far the scanner's glass is from the middle of the table top.

**The table on its own — `M104`** ([arm_table.c](arm_table.c), `ARM_TABLE_ENABLE`). Scanning is done by hand and by eye: the table has to keep turning evenly while the tilt and the pose are tried out, and as a planner axis it cannot — G-code runs in order, so while A turns the arm waits. `M104` turns the same motor from outside the planner, like the old rig's plugin did ([rotary_table.c](rotary_table.c), not in the arm build), but with acceleration ramps and exact step counts:

```
M104 P1 [S<rpm>]      ; turn without end, A+ (P2: A-); again with another S: new speed; the other direction: stops first
M104 Q<deg> [S<rpm>]  ; turn by a signed angle, any number of turns, then stop; more of them the same way add up
M104 P0               ; slow down and stop
M104 S<rpm>           ; new speed for a turning table and for the next start (3 rpm after power-up)
M104                  ; report [TBL:<angle>|<rpm>|<steps/deg>]
[M104 P1 S3]          ; any of the above in square brackets: at once, and also while the arm is being jogged
```

- As G-code, `P1`/`P2`/`Q` wait for motion already planned (so a program can start the table after a move); `P0` and `S` act at once. During a jog grbl refuses all G-code (error 9) — the bracketed form goes round that and never waits, so it is the one to type by hand, and the one the console sends.
- Steps per degree, acceleration and the top rate are A's own (`$103`, `$123`, `$113`): one motor, one set of numbers, whichever way it is turned. A speed above `$113` is cut to it.
- `?` gets `|TBL:<angle>,<rpm>`: the angle is A's machine position plus everything `M104` turned, rpm is signed and 0 unless the table is turning on its own.
- While it turns on its own the motor is taken away from the planner (`hal.stepper.claim_motor`) and handed back when it stops. Don't send A moves in that time: grbl would count steps that never reach the motor.
- A soft reset, an alarm and the e-stop stop the table at once, without a ramp.
- How: a hardware alarm that re-arms itself from its own due time puts the pulses out through the driver's step injection (`STEP_INJECT_ENABLE=1`, a `-D` flag in `CMakeLists.txt`); on the SKR Pico every axis has its own PIO state machine for its step pin, so the joints' pulses are not touched.
- Tried on the arm 2027-01-01 with the table plugged in. At first it stood still while the board counted the turn: the driver's step injection in `driver.c` cleared the one field that on a board with a PIO state machine per step pin *is* the pin, so every injected step was a pulse of nothing. With that fixed the E0 driver sees the steps (`M122` while turning at 3 rpm: `tstep` 4666, run current, no standstill, no open-load flags). and the table turns: a quarter turn at 3 rpm, seen by the user. From the web console, through the bridge on the Pico W, turning by an angle and turning without end until «Стоп» both work, up to 10 rpm - the profile's top rate (`$113=3600`). If `M104` ever counts without turning again, `M122` during the turn tells a firmware fault (`tstep` 1048575, `stst`) from a wiring one (`ola`/`olb`).
- Checked on a PC against stub hardware (step counts, ramps, reversal, reset) and in the console on the simulator; **not yet run on the board or on a table.**

**The board's LED as a status light.** The board's own RGB LED hangs on the RGB header's data line, which here is the servo's TX - left alone it takes the servo's packets for colour data and shines bright white. [st3215.c](st3215.c) (`ST3215_STATUS_LED` in [my_machine.h](my_machine.h)) therefore tells the LED its colour again after every servo poll, twice a second, over the same pin: **red** from power-up until the firmware runs, **green** while it runs, **violet** in alarm, at 15 % brightness (`ST3215_LED_LEVEL`). The same PIO UART sends it: with the pad inverted, one byte at 3.2 Mbaud is two of the LED's bits. The servo sees those 0.7 ms too, but nothing in them can pass for a packet header. Checked on a PC that the bytes decode to the intended colours, and on the board that the servo does not mind: its angle came back in every one of forty status reports over ten seconds. Green while running and violet in alarm are seen on the board; the half second of red at start-up has not been looked for.

**The console over WiFi.** The scanner rig as a project of its own is given up; what it could do moves here. Its WiFi bridge is now [bridge/](bridge/): firmware for a Pico W (or Pico 2 W) that plugs into the SKR Pico's USB port through an OTG adapter, is fed from the SERVOS header (+5V and GND to the Pico's VSYS and GND) and serves the arm's console - the same page as [cad/viewer/roboruka.html](cad/viewer/roboruka.html), 3D model included, packed into its 2 MB of flash - with the same REST API as [tools/arm_bridge.py](tools/arm_bridge.py). A new bridge starts as its own access point (`ScannerRig-xxxx`, `http://192.168.4.1/`); `/wifi` there takes the home network's name and password. Build: `PICO_SDK_PATH=... bridge/tools/build.sh --board pico_w`, then copy `bridge/build-pico_w/bridge.uf2` to the Pico in BOOTSEL mode. Details, and how to try it on a PC without flashing, in [bridge/README.md](bridge/README.md). Tried on a PC and flashed to the Pico W (the page loads over its WiFi in under a second); **the arm has not been moved through it yet.**

**Limit switches and homing.** Hardware in [cad/limits.py](cad/limits.py): one bare roller-lever microswitch (KW11-3Z-5A, the Omron SS-5GL2 case) per joint on X-STOP (J1), Y-STOP (J2), Z-STOP (J3), each held by two screws and nuts (J1: M2×12; J2/J3: M2.5×12 and M2.5 nuts —  the screws go in from above with a screwdriver - J3's with the upper arm leant back, J2's with it down on its low cam - and the nuts lie in closed tracks in the bracket's floor, dropped in through a bay in front of each seat; the switch slides 1.5 mm away from its cam and 4 mm towards it); a cam on the moving part runs over its roller at *both* ends of the joint's travel — by design J1 at ±171°, J2 at 36.0° / 153.9°, J3 at −71.5° / +32°; **measured on the arm** (2026-12-15, `*_REAL` in [cad/endstop_dims.py](cad/endstop_dims.py), which is what the firmware defaults, `arm_ik.py` and the viewer go by): J1 ±171.65°, J2 35.0° / 156.1°, J3 −69.5° / +40.4°. J3's high cam only clicks its switch on the flat, 8° late; that number comes back towards 32° once the switch is slid to the cam on the reprinted bracket — measure again then and update `*_REAL`, the `-D` values in `CMakeLists.txt` and `TRIP_HI` in the viewer. The switches let go 2.5–4.5° back from where they click, hence the 6° pull-off. Every joint is free for at least 6° past each click before anything solid stops it (`cad/forearm.py` reports it): the J3 crank used to come down on the turret plate 2.2° past its high trip, and on the arm it got there before the switch clicked. J4 has no switch (nothing on E0-STOP). The cams are part of `upper_arm_j2`, `j3_crank` and `limit_flag`.
- **Take the X-DIAG, Y-DIAG, Z-DIAG (and E0-DIAG) jumpers off the SKR Pico.** Each one ties its TMC2209's DIAG output to that STOP input (for sensorless homing). DIAG sits low, overrides the input's 10 kΩ pull-up, and a switch on that connector then never changes anything (seen on the arm, 2026-12-13). The overload guard below reads StallGuard over the UART, not DIAG.
- Wiring: the switch's **COM** to GND (middle pin) and **NO** to the signal pin (the one marked IOxx) of the STOP connector; leave the 5V pin alone. The board pulls each input up to 3.3 V (10 kΩ, then a 74LVC2G34 buffer to the RP2040). The driver reads a **high** input as *triggered* unless the axis is inverted in `$5`, so NO switches need **`$5=7`** (the arm build's default, `DEFAULT_LIMIT_SIGNALS_INVERT_MASK` in [CMakeLists.txt](CMakeLists.txt)). Wired COM + **NC** instead, that joint's bit comes out of `$5`, and a broken lead then reads as a pressed switch.
- Polarity: with nothing pressed `?` must show no `Pn:` letters for X/Y/Z, and the joint's letter while its roller is held down. If it is the other way round flip that joint's bit in `$5`. An empty input reads as triggered with its bit clear: E0-STOP (J4, no switch) shows `A` unless bit 3 is set as well.
- No E-stop input: with four axes the SKR Pico map would put reset/E-stop on the signal pin of the **SERVOS** header (GPIO29; the pins are IO29, +5V, GND, the 5 V one in the middle), and a board with nothing wired there would stay in alarm with `Pn:E`. The arm build turns the control inputs off (`CONTROL_ENABLE=0` in `CMakeLists.txt`), so the header needs no button or jumper and its +5V and GND feed the WiFi bridge ([bridge/](bridge/)). The arm is stopped from the console (**Стоп**, a soft reset) or by its power switch.
- `$H` moves J2 and J3 **up and back** together at the same rate until each finds its switch, then turns J1 to its + switch. At equal rates the angle between the links stays put until one joint is home and then only moves towards its home value, so the forearm can neither fold into the upper arm nor over-stretch on the way, whatever pose the arm starts from — and the tool goes away from the table. Home pose after the pull-off: J1 165.65°, J2 150.1°, J3 34.4°. No single-axis homing: J2 and J3 must go together.
- **A switch that trips stops the arm** (alarm 1, hard limit). The switch can't tell the two ends of the travel apart, but [arm_guard.c](arm_guard.c) remembers which way the joint was going when it got pressed, and until the switch lets go a move that goes on the same way is stopped again within 80 ms (`Arm guard: … driven further onto its limit switch`), homed or not, even with `$21=0`. Backing off is always allowed. After any such stop grbl wants a reset (Ctrl-X) and the position counts as lost: reset, `$X`, back off, `$H`. Tried on the arm 2026-12-15 at both ends of J2 and J3 and at J1's + end: stopped on the click, the second move was stopped after 0.05–0.09°, backing off went through. A change to `$130-$132` only takes effect at the next `$H` (grbl builds the work envelope when homing).
- **Homing with a switch pressed**: fine if the joint ran onto it in the homing direction (it is at its home end; grbl backs off and locates it). Otherwise — pressed at the far end, or already pressed at power-up, as with an arm that dropped backwards while unpowered — the firmware refuses (`Arm guard: limit switch pressed, not known to be the home end, on …`): `$X`, jog the joint towards the middle, `$H` again. That is why homing is not made mandatory after power-up (`$22` bit 2): with that lock grbl refuses `$X` and jogging until homed, and an unpowered arm usually lies on a switch — there would be no way out. Until `$H` has run there are no soft limits and no link angle check, only the switches.
- Machine zero of a homed joint is its + trip point. Run `tools/arm_ik.py offsets --port …` once: it stores `G10 L2 P1 X-171 Y-153.9 Z-32`, after which X/Y/Z read joint angles again. The trip points are from the CAD and good to about ±2°: put a level on the upper arm and the forearm and correct the offsets.
- Working range with soft limits on: J1 −169.5…168°, J2 37.5…150.9°, J3 −70…29° (`arm_ik.py` uses the same numbers).
- `$459=1` (default, in [arm_guard.c](arm_guard.c)): with J2 and J3 homed and `$20=1`, a target that puts the angle between the links outside 30…140° is refused like a soft limit violation — no per-joint limit can express that.
- Not tested on the arm yet.

Overload guard (in [arm_guard.c](arm_guard.c), `ARM_GUARD_ENABLE`) — the TMC2209 has no readable motor current, but in StealthChop it reports the motor's load as `SG_RESULT` (StallGuard4: 510 = no load, falling towards 0 near a stall). The drivers' DIAG outputs share the endstop inputs with the limit switches on this board (their jumpers come off, see above), so the plugin polls `SG_RESULT` over the TMC UART for every joint that is moving:
- The `?` report gets `|SG:<x>,<y>,<z>,<a>` — per joint the lowest reading since the previous report, `-` where there is none. It only shows while something moves faster than `$458` (deg/min, default 600): at standstill and when creeping there is no back-EMF to measure, so a joint that just holds a load is **not** monitored.
- `$457` — axis mask of the joints that kill the motion with **alarm 17** when the reading stays at or below 2 × their StallGuard threshold for two polls (80 ms). Default 0: report only. The thresholds are the Trinamic plugin's own `$200-$203` (also `M914`).
- Tuning: with `$457=0` jog each joint through its range at working speed, note the lowest `|SG:` value, set `$20x` a bit under half of it, then enable the joint in `$457` and check that pushing on the arm by hand trips it. Redo this after changing the current or the feed rates — both move `SG_RESULT`.
- Not tested on the arm yet. `M122` (Trinamic plugin) still gives the full driver report: over-temperature pre-warning, shorts, open load.

After flashing over an existing configuration the old values stay in flash, and the driver mode (StealthChop) has no `$`-setting of its own: run `$RST=*` once, then re-enter what was tuned by hand (`$3`, the gripper angles `$455`/`$456`).

Gripper (in [st3215.c](st3215.c), `ST3215_GRIPPER_ENABLE`):
- `M102 [P<id>]` open to `$455`, `M103 [P<id>]` close to `$456` (degrees).
- `M101 Q`, `M102` and `M103` are now **synchronized with motion**: they execute after all queued moves finish. They do not wait for the servo itself — add `G4 P<s>` before the next move.

Gearbox backlash on the PG27 is around 1°, which at 300 mm reach is several millimetres at the tool; approach pick points from the same direction to keep it repeatable.

> **Mechanics:** parallelogram (palletizer) layout - J2 and J3 both on the turret, J3 driving the forearm through a crank and rod, two levelling rods keeping the wrist level, J4 turning or tilting an interchangeable tool. Parametric FreeCAD models, print-ready STLs and an offline 3D viewer (`cad/viewer/roboruka.html`) are in [cad/](cad/).

### Command-line build

[build.sh](build.sh) wraps the CMake/Ninja/Make flow used by the VS Code extension so the firmware can be built from a terminal:

```bash
./build.sh --clean
```

Run `./build.sh --help` for board selection, feature flags (WiFi/Ethernet/Bluetooth/mDNS/MQTT/HPGL), and `PICO_SDK_PATH` overrides. Note: if `~/.pico-sdk/cmake/pico-vscode.cmake` exists (VS Code Pico extension installed), it forces the SDK path to the version pinned in [CMakeLists.txt](CMakeLists.txt) regardless of `--sdk-path`/`PICO_SDK_PATH`.

### Rotary table — M102/M103/M104

*(The X/Y/Z CNC build, `./build.sh --cnc`. In the arm build M104 is [arm_table.c](arm_table.c), described above.)*

The table motor connects to the board's 4th motor connector (GPIO14 STEP / GPIO13 DIR / GPIO15 ENABLE — see [boards/btt_skr_pico_10_map.h](boards/btt_skr_pico_10_map.h)), but it is **not** a grbl axis: `N_AXIS` stays `3` (X/Y/Z only).

grbl's G-code motion is a single coordinated multi-axis planner — every block moves all axes together and blocks execute strictly in order. There is no way to have one axis spin indefinitely while X/Y/Z keep accepting and executing independent G-code within that model; queuing the table as a 4th axis meant any "spin forever" move blocked every subsequent X/Y/Z command until it finished. [rotary_table.c](rotary_table.c) drives the table motor directly via a free-running RP2040 PWM slice, entirely outside grbl's stepper segment buffer, so it can turn continuously (or through a timed move) while X/Y/Z G-code keeps running unblocked:

```
M102 [S<pulses/s>] [P<0|1>]   ; start continuous rotation (P0 = CW, P1 = CCW)
M103                          ; stop (also stops it on a soft reset / Ctrl-X)
M104 Q<degrees> [S<pulses/s>] ; rotate by <degrees> (signed, relative), then auto-stop
```

`M104`'s auto-stop is time-based (`duration = steps / rate`, scheduled via `task_add_delayed()`) rather than an exact pulse count, so it doesn't block X/Y/Z either.

**TMC2209 setup.** Being outside `N_AXIS`, the table's TMC2209 (same shared UART bus as X/Y/Z, its own address) is never touched by grbl's own Trinamic driver setup. Left alone it takes its microstep resolution from the MS1/MS2 *pins* (used for UART address selection on this board, not microstepping) instead of the UART-configured MRES register - far coarser than X/Y/Z's 16 microsteps, and audibly rough at low `M102`/`M104` rates. `rotary_table_init()` explicitly adds it as a TMC2209 motor (`TMC2209_AddMotor`) and configures it the same way grbl's settings load does for X/Y/Z. Current and chopper algorithm are runtime `$`-settings, applied immediately on change, no reboot needed:

- `$453` - motor current, mA RMS (0-1500, capped to the fitted 42BYGH34's rating - check your own motor's rating before raising it)
- `$454` - chopper mode: `0` = StealthChop (quiet, default), `1` = SpreadCycle (louder, more torque)

> [!WARNING]
> Don't call the settings `.load()` handler (or anything that writes to the TMC2209 over UART) directly from `rotary_table_init()`/`board_init()`. It hung the board (reproduced by testing) - most likely because going through `restore()` can trigger an NVS flash write (`flash_range_erase`/`flash_range_program`) this early in boot, before whatever needs to be quiesced for that to be safe on RP2040 actually is. grbl's settings framework calls each plugin's `.load` on its own at a safe point later in boot regardless - same as [st3215.c](st3215.c), which never calls its own load function directly either - so it isn't even necessary to force it early. `TMC2209_AddMotor` already leaves the driver in a safe working state (default current, StealthChop) for the window before that happens.

Default direction invert (`$3`) and X/Y/Z limit/probe/E-stop invert are still configured live after flashing:

```
$5=7      ; invert X/Y/Z limit pins (NC-switch convention; floating pins read as triggered)
$6=1      ; invert probe
$14=64    ; invert E-stop/control signal
```

`$3` (direction invert) defaults to `7` (X/Y/Z inverted) out of the box via `DEFAULT_DIR_SIGNALS_INVERT_MASK` in [CMakeLists.txt](CMakeLists.txt) — not `my_machine.h`, because `grbl/settings.c` (which actually reads it) `#include`s `grbl/config.h` directly and never sees `my_machine.h`. The same reach problem applies to any other compile-time default that grbl *core* (not just driver.c) needs to see — put those in `CMakeLists.txt`, not `my_machine.h`.

### ST3215 bus servo — M101

[st3215.c](st3215.c) adds `M101 [P<id>] [Q<angle>]` for a Feetech/Waveshare ST3215 servo:
- `M101 Q<angle>` moves the servo (default id `1`, or the id given with `P`) to `<angle>` degrees.
- `M101` (no `Q`) reports status: `[ST3215:<id>|A:<angle>|L:<load%>|V:<voltage>|T:<temperature>]`.

The servo talks over a dedicated hardware UART (UART0, GPIO0 TX / GPIO1 RX by default — free because USB CDC is the primary console stream). ST3215 is a single-wire half-duplex bus: tie TX and RX together (with a series resistor) to the servo's signal pin.

Persistent `$`-settings (NVS-backed, survive reboots and reflashes):
- `$450` — move speed, raw ST3215 steps/s (`0` = max/uncontrolled speed)
- `$451` / `$452` — minimum / maximum allowed angle in degrees; `M101 Q` outside this range is rejected before it reaches the servo

See the header comment in [st3215.c](st3215.c) for the wiring diagram and protocol details.

---
2025-12-31
