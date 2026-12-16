/*

  arm_table.c - M104: the turntable on the A driver, turning on its own outside grbl's planner

  Part of grblHAL

  grblHAL is free software: you can redistribute it and/or modify
  it under the terms of the GNU General Public License as published by
  the Free Software Foundation, either version 3 of the License, or
  (at your option) any later version.

  grblHAL is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
  GNU General Public License for more details.

  You should have received a copy of the GNU General Public License
  along with grblHAL. If not, see <http://www.gnu.org/licenses/>.

  The arm's fourth driver (E0, axis A) is a slot: J4, or the 3D scanner's turntable plugged into the GX16 on
  the wing. Scanning is done by hand and by eye - the table has to keep turning evenly while the scanner's
  tilt and the arm's pose are being tried out - and grbl's planner cannot do that: its blocks run in order,
  so a turning A holds everything else up. This plugin turns the same motor on its own.

  Both ways stay available, with no setting to switch between them:
    G0 A720, $J=G91 A-90 F1080 ...   A as a planner axis: exact angles, in step with the joints, in queue order
    M104 ...                         the table on its own, whatever the planner is doing

  Usage:
    M104 P1 [S<rpm>]        turn without end, A+ (P2: A-). While it turns, the same again with another S
                            changes the speed, the other direction slows it to a stop first.
    M104 Q<deg> [S<rpm>]    turn by an angle (signed, any number of turns), then stop. While such a turn is
                            running, more of them in the same direction are added to it.
    M104 P0                 slow down and stop.
    M104 S<rpm>             new speed for a table that is turning, and for the next start.
    M104                    report: [TBL:<angle>|<rpm, signed, 0 when stopped>|<steps/deg>]
  P1, P2 and Q wait for motion already planned to finish, like any M-code; P0 and S act at once.

  The same in square brackets - [M104 P1 S3], [M104 P0], [M104 Q-90] ... - is carried out at once, without
  waiting for anything, and is also taken while the arm is being jogged, when grbl refuses all G-code
  (error 9). That is the form to use by hand and from the console; the plain one is for G-code programs.

  How: step pulses come from a hardware alarm (pico-sdk's default alarm pool) that reschedules itself from its
  own due time, so the pulse train does not depend on what the foreground is busy with. They go out through
  hal.stepper.output_step() (STEP_INJECT_ENABLE): on this board every axis has its own PIO state machine for
  its step pin, so a pulse on A disturbs no other axis. While the table turns here the motor is claimed
  (hal.stepper.claim_motor), which keeps grbl's own step and direction outputs for A off the pins; it is
  released when the table stops. Speed is ramped up and down with A's acceleration; steps per degree and the
  top rate are A's too ($103, $123, $113) - there is one motor on the driver, and those settings say which.
  The direction pin is put back as grbl left it when the table stops. (grbl writes direction pins only when a
  direction changes, so a planner move of A sent while the table turns here - it makes no steps - can leave
  grbl and the pin disagreeing about A's direction until A next reverses. Don't mix the two at the same time.)

  The "?" report gets |TBL:<angle>,<rpm>: the angle is A's machine position plus what was turned here, so it
  is the table's angle whichever way it was turned; rpm is signed and 0 when the table does not turn on its own.

  A soft reset, an alarm and an e-stop stop the table at once (no ramp); in alarm and e-stop it is not started.
  A start energises the stepper drivers, like any move does.
*/

#include "driver.h"

#if ARM_TABLE_ENABLE

#include <math.h>
#include <string.h>

#include "pico/time.h"
#include "hardware/sync.h"
#include "hardware/gpio.h"

#include "grbl/hal.h"
#include "grbl/protocol.h"
#include "grbl/state_machine.h"
#include "grbl/task.h"
#include "grbl/report.h"

#ifndef A_AXIS
#error "arm_table.c turns the A driver: it needs N_AXIS > 3."
#endif
#if !STEP_INJECT_ENABLE
#error "arm_table.c needs STEP_INJECT_ENABLE=1 (hal.stepper.output_step)."
#endif

#ifndef M3_DIRECTION_PIN
#error "arm_table.c: A's direction pin is taken from the board map's fourth motor (M3_DIRECTION_PIN)."
#endif

#define TABLE_AXIS        A_AXIS
#define TABLE_DIR_PIN     M3_DIRECTION_PIN  // A is the board's fourth motor (E0 on the SKR Pico)
#define TABLE_RPM_DEFAULT 3.0f
#define TABLE_RPM_MIN     0.01f
#define TABLE_V_MIN       2000UL    // milli-steps/s: no step interval over half a second

typedef struct {
    volatile bool running;
    volatile bool stopping;         // slowing down to a stop
    bool finite;                    // a turn by an angle
    volatile uint32_t remaining;    // ... steps left of it
    uint32_t ramp;                  // steps that slowing down from the present speed takes
    volatile uint32_t v_target;     // milli-steps/s
    uint32_t v, v_low;              // present speed; the speed a turn starts and ends at
    uint32_t accel;                 // steps/s^2
    axes_signals_t dir;
    int32_t sign;
    volatile int32_t pos;           // steps made here since power-up, + is A+
    volatile uint32_t run;          // number of the present start: an alarm left over from an earlier one stops itself
} table_t;

typedef struct {
    bool set;
    bool finite;
    float deg;                      // angle, or only its sign for a turn without end
} table_cmd_t;

static table_t tbl = {0};
static bool dir_level;              // the direction pin as grbl left it
static table_cmd_t pending = {0};   // what to do once the table has stopped
static float rpm_set = TABLE_RPM_DEFAULT;

static user_mcode_ptrs_t user_mcode;
static on_realtime_report_ptr on_realtime_report;
static on_report_options_ptr on_report_options;
static on_state_change_ptr on_state_change;
static on_reset_ptr on_reset;
static on_user_command_ptr on_user_command;

static void table_next (void *data);

// The table has stopped. Called from the alarm (interrupt) or with it not running.
static inline void table_stopped (void)
{
    tbl.running = tbl.stopping = false;
    gpio_put(TABLE_DIR_PIN, dir_level);
    hal.stepper.claim_motor(TABLE_AXIS, false);
}

// One step, and when the next one is due. Interrupt context.
static int64_t table_step (alarm_id_t id, void *data)
{
    if(!tbl.running || (uint32_t)(uintptr_t)data != tbl.run)
        return 0;

    hal.stepper.output_step((axes_signals_t){ .bits = bit(TABLE_AXIS) }, tbl.dir);
    tbl.pos += tbl.sign;

    if(tbl.finite && --tbl.remaining == 0) {
        table_stopped();
        if(pending.set)
            protocol_enqueue_foreground_task(table_next, NULL);
        return 0;
    }

    uint32_t dv = (uint32_t)((uint64_t)tbl.accel * 1000000ULL / tbl.v),  // speed change over the step just made: a / v
             target = tbl.stopping || (tbl.finite && tbl.remaining <= tbl.ramp) ? tbl.v_low : tbl.v_target;

    if(tbl.v < target) {
        tbl.v = tbl.v + dv < target ? tbl.v + dv : target;
        tbl.ramp++;
    } else if(tbl.v > target) {
        tbl.v = tbl.v > target + dv ? tbl.v - dv : target;
        if(tbl.ramp)
            tbl.ramp--;
    }

    if(tbl.stopping && tbl.v <= tbl.v_low) {
        table_stopped();
        if(pending.set)
            protocol_enqueue_foreground_task(table_next, NULL);
        return 0;
    }

    return -(int64_t)(1000000000UL / tbl.v);    // from when this step was due: no drift
}

// rpm -> milli-steps/s, within A's top rate
static uint32_t table_speed (float rpm)
{
    float deg_min = fminf(rpm * 360.0f, settings.axis[TABLE_AXIS].max_rate);
    float v = deg_min / 60.0f * settings.axis[TABLE_AXIS].steps_per_mm * 1000.0f;

    return v < (float)TABLE_V_MIN ? TABLE_V_MIN : (uint32_t)v;
}

static void table_set_speed (float rpm)
{
    uint32_t v = table_speed(rpm);

    // the speed a turn starts and ends at: what one step from rest gives, or the turn's own speed if that is lower
    float a = settings.axis[TABLE_AXIS].acceleration / 3600.0f * settings.axis[TABLE_AXIS].steps_per_mm; // steps/s^2
    uint32_t v0 = (uint32_t)(sqrtf(2.0f * fmaxf(a, 1.0f)) * 1000.0f);

    if(v0 < TABLE_V_MIN)
        v0 = TABLE_V_MIN;

    uint32_t state = save_and_disable_interrupts();
    tbl.accel = a < 1.0f ? 1 : (a > 1000000.0f ? 1000000UL : (uint32_t)a);
    tbl.v_low = v0 < v ? v0 : v;
    tbl.v_target = v;
    restore_interrupts(state);
}

// Start from rest
static void table_start (table_cmd_t cmd)
{
    uint32_t steps = (uint32_t)lroundf(fabsf(cmd.deg) * settings.axis[TABLE_AXIS].steps_per_mm);

    if(cmd.finite && steps == 0)
        return;

    table_set_speed(rpm_set);

    tbl.finite = cmd.finite;
    tbl.remaining = steps;
    tbl.sign = cmd.deg < 0.0f ? -1 : 1;
    tbl.dir.bits = cmd.deg < 0.0f ? bit(TABLE_AXIS) : 0;
    tbl.ramp = 0;
    tbl.v = tbl.v_low;
    tbl.stopping = false;

    hal.stepper.enable((axes_signals_t){ .bits = AXES_BITMASK }, false);
    hal.stepper.claim_motor(TABLE_AXIS, true);
    dir_level = gpio_get_out_level(TABLE_DIR_PIN);
    tbl.run++;
    tbl.running = true;

    if(add_alarm_in_us(1000000000UL / tbl.v, table_step, (void *)(uintptr_t)tbl.run, true) < 0) {
        table_stopped();
        report_message("Table: no timer for its steps", Message_Warning);
    }
}

// The command that waited for the table to stop
static void table_next (void *data)
{
    if(pending.set && !tbl.running && !(state_get() & (STATE_ALARM|STATE_ESTOP))) {
        table_cmd_t cmd = pending;
        pending.set = false;
        table_start(cmd);
    }
}

static void table_stop (void)
{
    pending.set = false;
    if(tbl.running)
        tbl.stopping = true;
}

// At once, no ramp. Also from interrupt context (reset).
static void table_halt (void)
{
    pending.set = false;
    if(tbl.running)
        table_stopped();
}

static void table_go (table_cmd_t cmd)
{
    cmd.set = true;

    if(!tbl.running) {
        pending.set = false;
        table_start(cmd);
        return;
    }

    bool same_dir = (cmd.deg < 0.0f) == (tbl.sign < 0);

    if(same_dir && !tbl.stopping && !cmd.finite && !tbl.finite)
        table_set_speed(rpm_set);                           // already turning that way: only the speed
    else if(same_dir && !tbl.stopping && cmd.finite && tbl.finite) {
        // more of the same turn: added to it, unless it ended in the meantime
        uint32_t steps = (uint32_t)lroundf(fabsf(cmd.deg) * settings.axis[TABLE_AXIS].steps_per_mm);
        uint32_t state = save_and_disable_interrupts();
        bool added = tbl.running;
        if(added)
            tbl.remaining += steps;
        restore_interrupts(state);
        if(added)
            table_set_speed(rpm_set);
        else
            table_start(cmd);
    } else {
        pending = cmd;                                      // anything else: stop first, then do it
        tbl.stopping = true;
        if(!tbl.running)                                    // it stopped before the flag was seen
            table_next(NULL);
    }
}

static float table_angle (void)
{
    return (float)(sys.position[TABLE_AXIS] + tbl.pos) / settings.axis[TABLE_AXIS].steps_per_mm;
}

static float table_rpm (void)
{
    return tbl.running ? (float)tbl.sign * (float)tbl.v / 1000.0f / settings.axis[TABLE_AXIS].steps_per_mm / 6.0f : 0.0f;
}

// ---- M104 ----

typedef struct {
    bool has_p, has_q, has_s;
    float p, q, s;
} table_words_t;

static status_code_t table_check (table_words_t *w)
{
    if(w->has_p && (!isintf(w->p) || w->p < 0.0f || w->p > 2.0f))
        return Status_GcodeValueOutOfRange;

    if(w->has_p && w->has_q)
        return Status_GcodeValueOutOfRange;

    if(w->has_s && !(w->s >= TABLE_RPM_MIN))
        return Status_GcodeValueOutOfRange;

    return Status_OK;
}

static void table_report (void)
{
    char buf[60];

    strcpy(buf, "[TBL:");
    strcat(buf, ftoa(table_angle(), 2));
    strcat(buf, "|");
    strcat(buf, ftoa(table_rpm(), 2));
    strcat(buf, "|");
    strcat(buf, ftoa(settings.axis[TABLE_AXIS].steps_per_mm, 4));
    strcat(buf, "]" ASCII_EOL);
    hal.stream.write(buf);
}

static status_code_t table_command (table_words_t *w)
{
    bool start = w->has_q || (w->has_p && w->p != 0.0f);

    if(start && (state_get() & (STATE_ALARM|STATE_ESTOP)))
        return Status_SystemGClock;

    if(w->has_s)
        rpm_set = w->s;

    if(w->has_q)
        table_go((table_cmd_t){ .finite = true, .deg = w->q });
    else if(w->has_p) {
        if(w->p == 0.0f)
            table_stop();
        else
            table_go((table_cmd_t){ .finite = false, .deg = w->p == 1.0f ? 1.0f : -1.0f });
    } else if(w->has_s) {
        if(tbl.running)
            table_set_speed(rpm_set);
    } else
        table_report();

    return Status_OK;
}

static user_mcode_type_t mcode_check (user_mcode_t mcode)
{
    return mcode == UserMCode_Generic4
                     ? UserMCode_Normal
                     : (user_mcode.check ? user_mcode.check(mcode) : UserMCode_Unsupported);
}

static status_code_t mcode_validate (parser_block_t *gc_block)
{
    status_code_t state = Status_OK;

    if(gc_block->user_mcode == UserMCode_Generic4) {

        table_words_t w = {
            .has_p = gc_block->words.p, .has_q = gc_block->words.q, .has_s = gc_block->words.s,
            .p = gc_block->values.p, .q = gc_block->values.q, .s = gc_block->values.s
        };

        state = table_check(&w);

        // starting waits for motion already planned; stopping and a new speed do not
        gc_block->user_mcode_sync = w.has_q || (w.has_p && w.p != 0.0f);
        gc_block->words.p = gc_block->words.q = gc_block->words.s = Off;

    } else
        state = Status_Unhandled;

    return state == Status_Unhandled && user_mcode.validate ? user_mcode.validate(gc_block) : state;
}

static void mcode_execute (uint_fast16_t state, parser_block_t *gc_block)
{
    if(gc_block->user_mcode == UserMCode_Generic4) {

        table_words_t w = {
            .has_p = gc_block->words.p, .has_q = gc_block->words.q, .has_s = gc_block->words.s,
            .p = gc_block->values.p, .q = gc_block->values.q, .s = gc_block->values.s
        };

        table_command(&w);

    } else if(user_mcode.execute)
        user_mcode.execute(state, gc_block);
}

// [M104 ...]: the same words, carried out at once and in any state
static status_code_t onUserCommand (char *line)
{
    if(!(line[0] == '[' && CAPS(line[1]) == 'M' && line[2] == '1' && line[3] == '0' && line[4] == '4' &&
          (line[5] == ' ' || line[5] == ']' || line[5] == '\0' || CAPS(line[5]) == 'P' || CAPS(line[5]) == 'Q' || CAPS(line[5]) == 'S')))
        return on_user_command ? on_user_command(line) : Status_Unhandled;

    table_words_t w = {0};
    uint_fast8_t pos = 5;

    while(line[pos] && line[pos] != ']') {

        char c = CAPS(line[pos]);
        float v;

        pos++;
        if(c == ' ')
            continue;

        if(!(c == 'P' || c == 'Q' || c == 'S'))
            return Status_GcodeUnsupportedCommand;

        if(!read_float(line, &pos, &v))
            return Status_BadNumberFormat;

        if(c == 'P') {
            if(w.has_p)
                return Status_GcodeWordRepeated;
            w.has_p = true; w.p = v;
        } else if(c == 'Q') {
            if(w.has_q)
                return Status_GcodeWordRepeated;
            w.has_q = true; w.q = v;
        } else {
            if(w.has_s)
                return Status_GcodeWordRepeated;
            w.has_s = true; w.s = v;
        }
    }

    status_code_t state = table_check(&w);

    return state == Status_OK ? table_command(&w) : state;
}

// ---- reports, stops ----

static void onRealtimeReport (stream_write_ptr stream_write, report_tracking_flags_t report)
{
    char buf[40];

    strcpy(buf, "|TBL:");
    strcat(buf, ftoa(table_angle(), 2));
    strcat(buf, ",");
    strcat(buf, ftoa(table_rpm(), 2));
    stream_write(buf);

    if(on_realtime_report)
        on_realtime_report(stream_write, report);
}

static void onStateChanged (sys_state_t state)
{
    if(state & (STATE_ALARM|STATE_ESTOP))
        table_halt();

    if(on_state_change)
        on_state_change(state);
}

static void onReset (void)
{
    table_halt();

    if(on_reset)
        on_reset();
}

static void onReportOptions (bool newopt)
{
    on_report_options(newopt);

    if(!newopt)
        report_plugin("Arm turntable (M104)", "0.01");
}

void arm_table_init (void)
{
    if(hal.stepper.output_step == NULL || hal.stepper.claim_motor == NULL)
        return;

    memcpy(&user_mcode, &grbl.user_mcode, sizeof(user_mcode_ptrs_t));

    grbl.user_mcode.check = mcode_check;
    grbl.user_mcode.validate = mcode_validate;
    grbl.user_mcode.execute = mcode_execute;

    on_realtime_report = grbl.on_realtime_report;
    grbl.on_realtime_report = onRealtimeReport;

    on_report_options = grbl.on_report_options;
    grbl.on_report_options = onReportOptions;

    on_state_change = grbl.on_state_change;
    grbl.on_state_change = onStateChanged;

    on_reset = grbl.on_reset;
    grbl.on_reset = onReset;

    on_user_command = grbl.on_user_command;
    grbl.on_user_command = onUserCommand;
}

#endif // ARM_TABLE_ENABLE
