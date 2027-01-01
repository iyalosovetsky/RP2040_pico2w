# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A [grblHAL](https://github.com/grblHAL) driver for the Raspberry Pi Pico (RP2040), forked and configured for a specific machine on a **BTT SKR Pico 1.0** board: a 3-axis CNC (X/Y/Z, `BOARD_BTT_SKR_PICO_10` in [my_machine.h](my_machine.h)) plus two custom additions bolted onto the driver: a Feetech/Waveshare **ST3215 serial bus servo** and an independently-driven **rotary table** stepper. See [README.md](README.md) for the full write-up of both, including wiring notes.

Everything under `grbl/`, `motors/`, `spindle/`, `sdcard/`, `keypad/`, `bluetooth/`, `networking/`, `webui/`, `embroidery/`, `fans/`, `laser/`, `plugins/`, `plasma/`, `eeprom/`, `trinamic/` is a **git submodule** pulled from the upstream grblHAL org — treat it as vendored code, not something to casually edit. Everything else at the repo root (`driver.c`, `boards/`, `st3215.c`, `rotary_table.c`, `my_machine.h`, `CMakeLists.txt`, ...) is this driver/fork's own code.

## Build

```bash
./build.sh --clean          # full clean build -> build/grblHAL.uf2
./build.sh                  # incremental
./build.sh --help           # board selection, feature flags, PICO_SDK_PATH override
```

`build.sh` wraps the same CMake configure/build flow the VS Code Pico extension uses (Ninja if present, else Make), so it can be driven from a terminal instead. If `~/.pico-sdk/cmake/pico-vscode.cmake` exists (VS Code Pico extension installed), it silently forces the SDK path to the version pinned in [CMakeLists.txt](CMakeLists.txt) regardless of `--sdk-path`/`$PICO_SDK_PATH`.

Submodules must be checked out at the commits the superproject expects (not just "present") or the build fails with confusing API-mismatch errors (e.g. missing struct fields) because `driver.c` et al. are written against a newer/older `grbl` core than what's on disk:

```bash
git submodule update --init --recursive
```

There is no lint/test suite — this is embedded firmware; correctness is verified by flashing and exercising the machine.

### Flashing

No `picotool`-based one-shot flash: this build's USB descriptors don't expose the reset-to-BOOTSEL interface, so `picotool load -f` fails. Flash manually:

1. Hold BOOTSEL, plug in / reset the board, release BOOTSEL — it enumerates as a `RPI-RP2` USB mass-storage device.
2. Copy `build/grblHAL.uf2` onto it. The board erases/reboots into the new firmware automatically once the write completes.

Occasionally a copy doesn't fully land (board comes back up in BOOTSEL again, or the whole board seems to vanish from USB for a while) — retry the BOOTSEL cycle rather than assuming the firmware itself is broken.

## Architecture gotcha: `my_machine.h` doesn't reach grbl core

This is the single most important thing to know about this codebase, and it's cost real debugging time twice already (see git log for `N_AXIS` and `DEFAULT_DIR_SIGNALS_INVERT_MASK`).

- Project-root files (`driver.c`, `st3215.c`, `rotary_table.c`, ...) `#include "driver.h"`, which pulls in `my_machine.h` early. They see everything defined there.
- `grbl/*.c` core files `#include "config.h"` (unqualified), which the compiler resolves to `grbl/config.h` — a file in the *same directory* as the including file — before ever considering the project root's include path. **They never see `my_machine.h`.**

So a `#define` in `my_machine.h` only configures the driver-side files; anything that grbl *core* itself needs to see (axis count, default settings values baked into `grbl/settings.c`'s init struct, etc.) must instead be injected as a compiler flag in `CMakeLists.txt`:

```cmake
target_compile_definitions(grblHAL PUBLIC DEFAULT_DIR_SIGNALS_INVERT_MASK=7)
```

`-D` flags apply uniformly to every translation unit regardless of its own include chain, which is why this works and a header `#define` doesn't. If you add a new compile-time option and grbl core's behavior doesn't reflect it (default settings wrong after a fresh boot, a `$`-setting reporting `Status_SettingDisabled` when it shouldn't, etc.), check whether it's a grbl-core-visible symbol that belongs in `CMakeLists.txt` instead.

## Architecture: custom plugins live outside grbl's axis system

The rotary table is deliberately **not** a grbl axis (`N_AXIS` is 3: X/Y/Z only), even though it started out as one. grbl's G-code motion is a single coordinated multi-axis planner — every block moves all configured axes together and blocks execute strictly in order — so there is no way to have one axis spin indefinitely while other axes keep accepting and executing independent G-code within that model. [rotary_table.c](rotary_table.c) drives the table's stepper directly via a free-running RP2040 PWM slice (M102/M103/M104), entirely outside grbl's stepper segment buffer, so X/Y/Z G-code is never blocked by it. The servo ([st3215.c](st3215.c), M101) is UART-driven and was never a grbl axis at all.

Consequences of a motor living outside `N_AXIS`:
- It's invisible to grbl's own Trinamic driver setup, which only configures the first `N_AXIS` TMC2209s. A motor added this way must be configured explicitly via `TMC2209_AddMotor()` (see `rotary_table_init()`) or it's left on power-on-reset defaults (wrong microstepping, wrong current) — this caused audibly rough/jerky motion until fixed.
- Never call anything that writes to NVS flash (`settings_restore()`/`settings_save()`, or a plugin's own `.load()` handler with a fresh/corrupt NVS region) directly from `board_init()`. Doing so hung the board (reproduced by testing) — most likely `flash_range_erase()`/`flash_range_program()` isn't safe to call this early in boot. grbl's settings framework calls each registered plugin's `.load()` on its own at a safe point later; let it.

## Robot arm build (`ROBOT_ARM`)

`option(ROBOT_ARM ...)` in [CMakeLists.txt](CMakeLists.txt) (default ON on the `robot_arm` branch) turns the machine into a 4-joint arm: `N_AXIS=4`, joint defaults (steps/deg, rates, TMC current, idle lock 255) injected as `-D` flags for the reason above, `ROTARY_TABLE_ENABLE` off (its E0 driver is joint A) and `ST3215_GRIPPER_ENABLE` on, which reuses M102/M103 for gripper open/close (`$455`/`$456`). The two features claim the same M-codes, so `st3215.c` `#error`s if both are enabled. Kinematics are deliberately host-side ([tools/arm_ik.py](tools/arm_ik.py)); grbl only ever sees joint angles. [arm_guard.c](arm_guard.c) (`ARM_GUARD_ENABLE`, `$457`/`$458`) polls TMC2209 StallGuard4 over the TMC UART for moving joints, reports it as `|SG:` and can raise alarm 17 on overload; it gets the driver handles through the Trinamic plugin's `on_driver_postinit` hook set in [tmc_uart.c](tmc_uart.c). It also refuses targets outside the 30..140 deg link-angle range (`$459`, via `grbl.check_travel_limits`), stops a joint that is driven further onto its already pressed limit switch (it remembers the direction the switch was run onto) and refuses homing with a switch pressed unless the joint is known to be at its home end (`grbl.home_machine`): each joint's one limit switch trips at both ends of travel (hardware in `cad/limits.py`, numbers in `cad/endstop_dims.py` — `*_LIM` is the design, `*_REAL` what was measured on the arm; `tools/arm_ik.py` imports `*_REAL` and the homing defaults in `CMakeLists.txt` are copied from it). Homing and limits are on by default (`$22=1`, `$21=5`, `$20=1`, `$27=6`; no init lock — with it grbl refuses `$X` and jogging until homed, and the guard refuses to home from a switch at an unknown end, which is how an unpowered arm usually lies). J2 and J3 must home together, towards +, at the same rate — that keeps the link angle valid on the way. `$37=15` is part of the defaults because grbl de-energises the steppers 255 ms after any alarm even with `$1=255` — an arm that trips a limit switch would otherwise drop. The 3D scanner ([cad/scanner.py](cad/scanner.py)) takes J4's place on the wrist: mechanically the J4 bracket comes off, its driver (E0) turns the turntable — as axis A with the table's `$103`/`$113`/`$123`/`$143` (the web console writes either set; A is never homed, so nothing limits its turns), or on its own, outside the planner, with `M104` ([arm_table.c](arm_table.c), `ARM_TABLE_ENABLE`: step pulses from a pico-sdk alarm through `hal.stepper.output_step`, hence `STEP_INJECT_ENABLE=1` in `CMakeLists.txt`; `[M104 …]` in square brackets goes through `grbl.on_user_command` and is taken in any state, also during a jog) —, and the scanner's tilt is the same ST3215 the gripper code drives (M101, or M102/M103 with `$455`/`$456` as the two end tilts) — firmware has no scanner mode beyond that.

## WiFi bridge (`bridge/`)

A separate firmware for a Pico W / Pico 2 W (its own `CMakeLists.txt`, built with `PICO_SDK_PATH=... bridge/tools/build.sh [--board pico_w]`, nothing to do with the grblHAL build): USB host on the SKR Pico's port, the arm's web console and 3D model packed into its flash (`tools/gen_web_files.py`, `tools/pack_parts.py`), and the REST API that [tools/arm_bridge.py](tools/arm_bridge.py) also speaks — change the API in both, the page ([cad/viewer/roboruka.html](cad/viewer/roboruka.html)) is one. `bridge/host/` builds the same logic as a PC program (with `fake_board.py` or the real port) for testing without flashing. The Pico sits on a printed bracket on the wing's upper ear ([cad/pico_mount.py](cad/pico_mount.py)) and is fed from the SERVOS header's +5V/GND, which is why the arm build has no reset/E-stop input (`CONTROL_ENABLE=0`). See [bridge/README.md](bridge/README.md).

## Custom M-codes (this fork's own plugins)

Both use `UserMCode_Generic1..4` (M101-M104), explicitly reserved in `grbl/gcode.h` for private/non-public use, and both reserve `Setting_UserDefined_0..9` (`$450`-`$459`, also explicitly reserved for private plugins) for their own persistent settings — see `grbl/settings.h` before picking new IDs.

- **M101** ([st3215.c](st3215.c)) — `M101 [P<id>] [Q<angle>]`: move/query the ST3215 servo. `$450`-`$452` control speed and angle clamping.
- **M102/M103/M104** ([rotary_table.c](rotary_table.c), CNC build only; the arm build's M104 is `arm_table.c`, see above) — start/stop/timed-move for the rotary table. `$453`/`$454` control motor current and TMC2209 chopper mode (StealthChop/SpreadCycle), applied live via the `tmchal_t` handle, no reboot needed.

Both append fields to the `?` realtime status report via `grbl.on_realtime_report` chaining (`|ST3215:<angle>`, `|TBL:<angle>|TBLABS:<absolute angle>`). The servo's field is backed by a periodic background poll (`task_add_delayed`, ~500ms), not a live UART read on every `?`, so it doesn't add round-trip latency to status polling.

## Board-specific pin map

Only one board is active at a time via `my_machine.h`'s `BOARD_*` defines; the corresponding `boards/<board>_map.h` supplies pin assignments and `boards/<board>.c` supplies `board_init()` (called from `driver.c`, guarded by `#ifdef HAS_BOARD_INIT`). This is the hook point both custom plugins' `_init()` functions are called from — follow that pattern for anything else that needs one-time setup tied to this specific board.
