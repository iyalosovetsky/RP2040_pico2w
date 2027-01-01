// Thread-safe state shared between core0 (WiFi/HTTP) and core1 (USB-host/grblHAL link).
//
// Axis count is NOT hardcoded to this rig's specific motors: the turntable (M102-M104)
// and the ST3215 tilt servo (M101) are driven independently of grbl's motion planner in
// this custom grblHAL build (see rotary_table.c / st3215.c) and never appear in the
// standard '<...>' status report. Only whatever grbl axes actually exist (typically the
// scanner's X/Y carriage) show up in MPos/WPos, so we just parse however many the report
// contains, up to GRBL_MAX_AXES.
#ifndef SHARED_STATE_H
#define SHARED_STATE_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define GRBL_MAX_AXES 6
#define GRBL_STATUS_LEN 16
#define GRBL_ALARM_LEN 80
#define GRBL_WCS_LEN 8 // "G54".."G59", "G59.1".."G59.3"
#define GRBL_PINS_LEN 16 // "Pn:" letters: limits XYZA..., P probe, R reset, E e-stop, ...
#define CONSOLE_LOG_LINES 32
// The filtered log is what a page shows as the board's replies. It is longer than the full
// one so that a whole "$$" (some 150 lines that arrive within one poll) is still there when
// the page asks for what it has not seen yet (shared_state_filtered_since()).
#define FILTERED_LOG_LINES 192
#define CONSOLE_LOG_LINE_LEN 120 // fits a typical raw status report (TBL/TBLABS/ST3215) with margin
#define GCODE_QUEUE_DEPTH 32
#define GCODE_LINE_LEN 96

typedef struct {
    bool connected; // USB CDC link to grblHAL currently mounted and enumerated
    char status[GRBL_STATUS_LEN]; // "Idle", "Run", "Hold", "Alarm", "Door", ...
    uint8_t naxes;
    float mpos[GRBL_MAX_AXES];
    float wpos[GRBL_MAX_AXES];
    bool has_wpos;
    float feed;
    float speed;
    // Turntable (M102-M104) and ST3215 tilt servo (M101) state, reported by this rig's
    // grblHAL fork as extra '|TBL:'/'|TBLABS:'/'|ST3215:' status fields since they're
    // driven independently of grbl's own axes (see the naxes comment above).
    bool has_table;
    float table_deg;     // TBL: turntable angle, wrapped to [0,360)
    float table_abs_deg; // TBLABS: turntable angle, unwrapped total rotation
    bool has_servo;
    float servo_deg;     // ST3215: tilt servo angle
    // The arm build's own fields: the table turning outside the planner reports its speed
    // next to its angle ("|TBL:<angle>,<rpm>", arm_table.c), arm_guard.c adds the lowest
    // StallGuard reading of each moving joint ("|SG:a,b,c,d", '-' where there is none).
    bool has_table_rpm;
    float table_rpm;
    uint8_t n_sg;               // 0: no |SG: in the report
    int16_t sg[GRBL_MAX_AXES];  // -1: no reading for that joint
    char pins[GRBL_PINS_LEN];   // "Pn:" as the board sent it, "" when no input is active
    // "|H:1" / "|H:0": whether every joint that homes has been homed. The board says it when
    // it changes and in a full report; -1 until it has. After the arm's $H machine zero is
    // the + end of J1..J3, so a homed board's positions are real joint angles - the page
    // ties its model to them from this, whether or not it saw the homing happen.
    int8_t homed;
    char wcs[GRBL_WCS_LEN]; // active work coordinate system ("G54".."G59.3"), empty if unknown
    char alarm[GRBL_ALARM_LEN]; // last ALARM:/error: text; cleared by the next user command
    uint32_t last_status_ms;    // board uptime (ms) of the last parsed '?' report
} machine_state_t;

// Settings of the board the arm's page wants to know: the gripper's (or the scanner
// tilt's) two end angles and what the A driver is set up for. Read once per connection
// (grbl_link.c) and kept current as they are written through the bridge.
typedef struct {
    bool has_grip_open, has_grip_close;   // $455, $456
    float grip_open, grip_close;
    bool has_a_steps, has_a_rate, has_a_accel, has_a_current; // $103, $113, $123, $143
    float a_steps, a_rate, a_accel, a_current;
} board_settings_t;

void shared_state_init(void);

void shared_state_get_settings(board_settings_t *out);
void shared_state_note_setting(int number, float value); // ignores the ones nobody asks about
void shared_state_forget_settings(void);                  // the board went away

// Thread-safe snapshot / update of the machine state.
void shared_state_get(machine_state_t *out);
void shared_state_set_status(const machine_state_t *in);
void shared_state_set_connected(bool connected);
void shared_state_set_alarm(const char *text);  // sets the banner text (ALARM: or error: line)
void shared_state_clear_alarm(void);             // called on any user-initiated command

// Full console log: ring buffer of every raw line sent to and received from grblHAL,
// for the web UI's "full" view.
void shared_state_console_push(const char *line);
// Copies up to max_lines into out[][CONSOLE_LOG_LINE_LEN], oldest first. Returns count copied.
size_t shared_state_console_snapshot(char out[][CONSOLE_LOG_LINE_LEN], size_t max_lines);

// Filtered console log: sent commands and everything received *except* raw '<...>'
// status reports, which only appear here as a synthetic "Old -> New" line when the
// parsed status word actually changes (grbl_link.c's parse_status_report()). Same
// ring-buffer shape/API as the full log, for the web UI's "filtered" view.
//
// Each entry also gets a monotonically increasing sequence number (1, 2, 3, ... —
// never resets, wraps only past 2^32 pushes) so the web page can tell *which* lines
// out of a given snapshot it has already seen. The ring buffer here still only holds
// CONSOLE_LOG_LINES entries — the page keeps its own larger scrollback by accumulating
// every new-sequence line across polls instead of us growing this buffer.
void shared_state_filtered_push(const char *line);
// Copies up to max_lines into out[]/out_seq[], oldest-of-the-window first. Returns count copied.
size_t shared_state_filtered_snapshot(uint32_t out_seq[], char out[][CONSOLE_LOG_LINE_LEN], size_t max_lines);
// The lines after sequence number `since`, oldest first, at most max_lines of them: a page
// that passes the last number it has gets only what is new, and catches up over a few
// polls if there is more than fits one answer. *latest is the newest number given out so
// far (0: nothing yet) - smaller than the page's own means the bridge restarted.
size_t shared_state_filtered_since(uint32_t since, uint32_t out_seq[],
                                    char out[][CONSOLE_LOG_LINE_LEN], size_t max_lines,
                                    uint32_t *latest);

// Outbound G-code line queue: HTTP handlers (core0) push, grbl_link (core1) pops.
bool gcode_queue_push(const char *line);         // false if the queue is full
bool gcode_queue_pop(char *out, size_t out_cap); // false if the queue is empty
size_t gcode_queue_len(void);
void gcode_queue_clear(void);                    // a soft reset: nothing that waited may run after it
// Lines that do not wait their turn: the board takes "[M104 ...]" at once and in any state
// (grbl.on_user_command), so such a line goes out before anything queued. gcode_queue_pop()
// hands these out first; gcode_queue_len() counts them too.
bool gcode_queue_push_now(const char *line);

// A jog from a page's slider. It replaces the jog that is running: the cancel (0x85) goes
// out first, then - once it has had a moment to take - this line, ahead of the queue. A
// newer jog replaces one that is still waiting here.
void shared_state_set_jog(const char *line);
bool shared_state_jog_waiting(void);
bool shared_state_take_jog(char *out, size_t out_cap); // core1 side
void shared_state_drop_jog(void);

// Whether a line is out and its ok/error has not come back yet (core1 sets it), for the
// "queue" number in /api/status.
void shared_state_set_pending(bool pending);
bool shared_state_pending(void);

// Real-time single-byte requests (hold/resume/soft-reset/jog cancel), coalesced: a second request of
// the same kind before core1 drains the first is a no-op, which matches grbl's real-time
// semantics (each is idempotent, not a counted command).
#define RT_JOG_CANCEL ((char) 0x85)
void shared_state_request_realtime(char which); // '!' | '~' | 0x18 | RT_JOG_CANCEL
bool shared_state_take_realtime(char *out);      // core1 side: pop one pending request

// LED heartbeat: core1 (grbl_link.c) calls this once per parsed '<...>' status report;
// every 50th call arms a pending pulse that core0 (led.c) consumes to blink the onboard
// LED, as a simple "still talking to grblHAL" indicator. 50: status reports arrive every
// 100ms (STATUS_POLL_INTERVAL_MS in grbl_link.c), so the LED still pulses every 5 s.
#define LED_HEARTBEAT_EVERY_N_LINES 50
void shared_state_notify_status_line(void);
bool shared_state_take_led_pulse(void); // core0 side: true once, then clears

// Core1 liveness counter for the watchdog (main.c): core1 bumps this every pass of its
// main loop, unconditionally, regardless of whether grblHAL itself is responding — a
// USB/driver-level lockup (bad cable, wedged TinyUSB state) stops this counter even
// though grblHAL was never going to reply anyway, which is exactly the case a "waiting
// for ok" timeout doesn't catch. No mutex: a plain monotonic counter only ever compared
// for "did this change", where a torn read is harmless.
void shared_state_core1_tick(void);
uint32_t shared_state_core1_tick_count(void);

#endif
