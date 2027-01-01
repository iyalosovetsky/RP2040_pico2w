#include "grbl_link.h"

#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pico/flash.h"
#include "pico/time.h"

#include "shared_state.h"
#include "usb_host_cdc.h"

// Ten times a second: the arm's page moves its 3D model by these reports, and at the
// scanner rig's old 500ms the model would go in jerks.
#define STATUS_POLL_INTERVAL_MS 100
// Every so many polls the report asked for is the full one (0x87 instead of '?'): it
// repeats what the board otherwise says only when it changes - the homed state above all,
// which the bridge has to learn again after its own restart and cannot ask for otherwise.
#define FULL_REPORT_EVERY 10
// Generous on purpose: a blocking command (a long dwell) legitimately holds off 'ok'
// until it's done, and we'd rather wait than desync the queue. Homing answers only when
// the whole cycle is over, and J1 alone may need a full turn at 10 deg/s.
#define LINE_TIMEOUT_MS 30000
#define HOMING_TIMEOUT_MS 180000
// A jog goes out this long after the cancel (0x85) of the one before it, so that the
// cancel has taken by then (tools/arm_bridge.py does the same).
#define JOG_AFTER_CANCEL_MS 40
// How often to remind a live console that nothing has ever attached, in case the
// one-shot message from usb_host_cdc_init() was printed before a terminal connected.
#define NO_DEVICE_REMINDER_MS 10000

static bool waiting_ok;
static int8_t last_homed = -1;     // "|H:" of the last report that had one; -1: not said yet
static uint8_t polls_to_full;      // polls left until the next full report
static absolute_time_t waiting_deadline;
static absolute_time_t jog_not_before;
// The line whose ok/error is awaited: a "$<n>=<value>" that comes back ok is a setting
// the page may want to know (shared_state_note_setting()). `pending_own` marks a query
// the bridge sent for itself: its error is not the user's and raises no banner.
static char pending_line[GCODE_LINE_LEN];
static bool pending_own;
static absolute_time_t next_poll;
static absolute_time_t next_no_device_reminder;
static char last_status_word[GRBL_STATUS_LEN]; // for the filtered log's "Old -> New" lines
// grblHAL (like grbl) doesn't repeat WCO in every status report, only when it changes —
// a report without one still means "same offset as before", not "no offset known", so
// we cache the last one seen and keep computing WPos from it in the meantime.
static float last_wco[GRBL_MAX_AXES];
static int last_wco_count;
static bool have_last_wco;
// Set whenever a command is actually sent (queued G-code line, or a user-triggered
// realtime hold/resume/reset); makes the *next* status report show up in the filtered
// log even if the status word itself didn't change, as a "here's where things stand
// right after that" confirmation.
static bool force_next_status_log;
// Active work coordinate system (G54..G59.3): like WCO, grblHAL only reports it (as
// '|WCS:') right after it changes (G54-G59 select, G10 L2/L20, ...), not on every '?'
// report — cache the last one seen the same way. Also seeded once per mount via a '$G'
// parser-state query (see seed_queries below), so the UI shows something correct even
// before the user ever issues a coordinate-system-changing command.
static char last_wcs[GRBL_WCS_LEN];
static bool have_last_wcs;
// What the bridge asks the board by itself after every (re)connect, one line at a time:
// the parser state for the active WCS, then the settings the arm's page shows - the
// gripper's end angles ($455/$456) and what the A driver is set up for ($103/$113/$123/
// $143: J4 or the turntable). A board without one of them answers error:3, which is fine.
static const char *const seed_queries[] = {"$G", "$455", "$456", "$103", "$113", "$123", "$143"};
#define SEED_QUERY_COUNT (sizeof(seed_queries) / sizeof(seed_queries[0]))
static size_t seed_next = SEED_QUERY_COUNT; // nothing to ask until a board mounts

static void set_waiting(const char *line, bool own) {
    strncpy(pending_line, line, sizeof(pending_line) - 1);
    pending_line[sizeof(pending_line) - 1] = '\0';
    pending_own = own;
    waiting_ok = true;
    bool homing = line[0] == '$' && (line[1] == 'H' || line[1] == 'h');
    waiting_deadline = make_timeout_time_ms(homing ? HOMING_TIMEOUT_MS : LINE_TIMEOUT_MS);
    shared_state_set_pending(true);
}

static void clear_waiting(void) {
    waiting_ok = false;
    pending_own = false;
    pending_line[0] = '\0';
    shared_state_set_pending(false);
}

// "$455=180.0" / "$ 455 = 180" -> (455, 180.0); false for anything else.
static bool parse_setting(const char *text, int *number, float *value) {
    if (text[0] != '$') return false;
    const char *p = text + 1;
    while (*p == ' ') p++;
    char *end = NULL;
    long n = strtol(p, &end, 10);
    if (end == p || n < 0) return false;
    while (*end == ' ') end++;
    if (*end != '=') return false;
    p = end + 1;
    float v = strtof(p, &end);
    if (end == p) return false;
    while (*end == ' ') end++;
    if (*end != '\0') return false;
    *number = (int) n;
    *value = v;
    return true;
}

static int parse_csv_floats(char *s, float *out, int max) {
    int n = 0;
    char *save = NULL;
    char *tok = strtok_r(s, ",", &save);
    while (tok && n < max) {
        out[n++] = strtof(tok, NULL);
        tok = strtok_r(NULL, ",", &save);
    }
    return n;
}

static void parse_status_report(const char *raw) {
    static char buf[256]; // static, like ns below: core1 only, and its stack is 2 KB
    strncpy(buf, raw, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';
    size_t len = strlen(buf);
    if (len && buf[len - 1] == '>') {
        buf[len - 1] = '\0';
    }

    char *save = NULL;
    char *tok = strtok_r(buf, "|", &save);
    if (!tok) {
        return;
    }

    static machine_state_t ns;
    memset(&ns, 0, sizeof(ns));
    ns.connected = true;

    const char *status_name = (tok[0] == '<') ? tok + 1 : tok;
    strncpy(ns.status, status_name, sizeof(ns.status) - 1);

    float mpos[GRBL_MAX_AXES] = {0};
    float wpos[GRBL_MAX_AXES] = {0};
    float wco[GRBL_MAX_AXES] = {0};
    int n_mpos = 0, n_wpos = 0, n_wco = 0;
    bool have_mpos = false, have_wpos = false, have_wco = false;
    float table_deg = 0, table_abs_deg = 0, servo_deg = 0;
    bool have_table = false, have_table_abs = false, have_servo = false;
    float table_rpm = 0;
    bool have_table_rpm = false;
    char wcs_buf[GRBL_WCS_LEN] = {0};
    bool have_wcs = false;

    tok = strtok_r(NULL, "|", &save);
    while (tok) {
        char *colon = strchr(tok, ':');
        if (colon) {
            *colon = '\0';
            const char *key = tok;
            char *val = colon + 1;
            if (strcmp(key, "MPos") == 0) {
                n_mpos = parse_csv_floats(val, mpos, GRBL_MAX_AXES);
                have_mpos = n_mpos > 0;
            } else if (strcmp(key, "WPos") == 0) {
                n_wpos = parse_csv_floats(val, wpos, GRBL_MAX_AXES);
                have_wpos = n_wpos > 0;
            } else if (strcmp(key, "WCO") == 0) {
                n_wco = parse_csv_floats(val, wco, GRBL_MAX_AXES);
                have_wco = n_wco > 0;
            } else if (strcmp(key, "FS") == 0 || strcmp(key, "F") == 0) {
                float fs[2] = {0};
                int nfs = parse_csv_floats(val, fs, 2);
                if (nfs >= 1) ns.feed = fs[0];
                if (nfs >= 2) ns.speed = fs[1];
            } else if (strcmp(key, "TBL") == 0) {
                // the scanner rig's build sends the angle alone, the arm's adds the speed
                float tbl[2] = {0};
                int ntbl = parse_csv_floats(val, tbl, 2);
                have_table = ntbl > 0;
                table_deg = tbl[0];
                have_table_rpm = ntbl > 1;
                table_rpm = tbl[1];
            } else if (strcmp(key, "TBLABS") == 0) {
                have_table_abs = parse_csv_floats(val, &table_abs_deg, 1) > 0;
            } else if (strcmp(key, "ST3215") == 0) {
                have_servo = parse_csv_floats(val, &servo_deg, 1) > 0;
            } else if (strcmp(key, "Pn") == 0) {
                strncpy(ns.pins, val, sizeof(ns.pins) - 1);
            } else if (strcmp(key, "H") == 0) {
                last_homed = val[0] == '1' ? 1 : 0;
            } else if (strcmp(key, "SG") == 0) {
                char *sg_save = NULL;
                for (char *t = strtok_r(val, ",", &sg_save); t && ns.n_sg < GRBL_MAX_AXES;
                     t = strtok_r(NULL, ",", &sg_save)) {
                    ns.sg[ns.n_sg++] = (*t >= '0' && *t <= '9') ? (int16_t) atoi(t) : -1;
                }
            } else if (strcmp(key, "WCS") == 0) {
                strncpy(wcs_buf, val, sizeof(wcs_buf) - 1);
                wcs_buf[sizeof(wcs_buf) - 1] = '\0';
                have_wcs = true;
            }
            // Ov/Bf/Ln and other optional fields are left for a later iteration.
        }
        tok = strtok_r(NULL, "|", &save);
    }

    if (have_mpos) {
        ns.naxes = (uint8_t) n_mpos;
        memcpy(ns.mpos, mpos, sizeof(mpos));
    }
    if (have_wco) {
        memcpy(last_wco, wco, sizeof(wco));
        last_wco_count = n_wco;
        have_last_wco = true;
    }
    if (have_wcs) {
        strncpy(last_wcs, wcs_buf, sizeof(last_wcs) - 1);
        last_wcs[sizeof(last_wcs) - 1] = '\0';
        have_last_wcs = true;
    }
    if (have_last_wcs) {
        strncpy(ns.wcs, last_wcs, sizeof(ns.wcs) - 1);
        ns.wcs[sizeof(ns.wcs) - 1] = '\0';
    }

    ns.homed = last_homed;

    if (have_wpos) {
        ns.has_wpos = true;
        memcpy(ns.wpos, wpos, sizeof(wpos));
        if (n_wpos > ns.naxes) ns.naxes = (uint8_t) n_wpos;
    } else if (have_mpos && have_last_wco) {
        // This report may not have repeated WCO — use the last one we saw, per grbl's
        // own protocol (WCO is only sent when it changes, not on every report).
        ns.has_wpos = true;
        int n = n_mpos < last_wco_count ? n_mpos : last_wco_count;
        for (int i = 0; i < n; i++) {
            ns.wpos[i] = mpos[i] - last_wco[i];
        }
    }

    // TBL/TBLABS normally arrive together; still show a wrapped-only reading if TBLABS
    // is ever missing rather than dropping the whole thing.
    if (have_table || have_table_abs) {
        ns.has_table = true;
        ns.table_deg = table_deg;
        ns.table_abs_deg = have_table_abs ? table_abs_deg : table_deg;
        ns.has_table_rpm = have_table_rpm;
        ns.table_rpm = table_rpm;
    }
    if (have_servo) {
        ns.has_servo = true;
        ns.servo_deg = servo_deg;
    }

    // Filtered log: skip the (frequent) raw status report *most* of the time, but let
    // one through verbatim — not paraphrased, so e.g. a manually sent '?' still shows
    // its real MPos/TBL/ST3215/... — on an actual state transition (Idle -> Run,
    // Run/Jog -> Idle, ...) or, even without one, right after a user command, as a
    // "here's where things stand now" confirmation.
    bool changed = last_status_word[0] && strcmp(last_status_word, ns.status) != 0;
    if (changed || force_next_status_log) {
        shared_state_filtered_push(raw);
    }
    force_next_status_log = false;
    strncpy(last_status_word, ns.status, sizeof(last_status_word) - 1);
    last_status_word[sizeof(last_status_word) - 1] = '\0';

    shared_state_set_status(&ns);
}

// Parses a '$G' parser-state reply, e.g. '[GC:G0 G54 G17 G21 G90 G94 M0 M5 M9 T0 F0 S0]',
// for its active work coordinate system word (G54..G59.3) — used once per mount to seed
// last_wcs before any G54-G59 command has actually been issued (see seed_queries).
static void parse_gc_wcs(const char *line) {
    char buf[96];
    strncpy(buf, line, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';

    char *save = NULL;
    char *tok = strtok_r(buf, " []", &save);
    while (tok) {
        const char *word = strchr(tok, ':'); // strips a leading "GC:" off the first token
        word = word ? word + 1 : tok;
        if (word[0] == 'G') {
            char *end = NULL;
            long val = strtol(word + 1, &end, 10);
            if (val >= 54 && val <= 59 && (*end == '\0' || *end == '.')) {
                strncpy(last_wcs, word, sizeof(last_wcs) - 1);
                last_wcs[sizeof(last_wcs) - 1] = '\0';
                have_last_wcs = true;
                return;
            }
        }
        tok = strtok_r(NULL, " []", &save);
    }
}

static void on_line(const char *line) {
    // Full log: absolutely everything, unfiltered.
    shared_state_console_push(line);

    if (line[0] == '<') {
        // Raw status reports are the one thing the filtered log doesn't want verbatim —
        // parse_status_report() pushes a synthetic "Old -> New" line there on an actual
        // state change instead.
        parse_status_report(line);
        shared_state_notify_status_line(); // drives the onboard LED heartbeat (led.c)
        return;
    }

    // Filtered log: everything else — ok/error/ALARM/messages/banners/$$ dumps.
    shared_state_filtered_push(line);

    if (strncmp(line, "[GC:", 4) == 0) {
        parse_gc_wcs(line);
    }

    int number;
    float value;
    if (parse_setting(line, &number, &value)) {
        shared_state_note_setting(number, value); // the answer to "$455", or a line of "$$"
    }

    if (strcmp(line, "ok") == 0) {
        if (waiting_ok && parse_setting(pending_line, &number, &value)) {
            shared_state_note_setting(number, value); // "$455=170" was taken
        }
        clear_waiting();
        return;
    }
    if (strncmp(line, "error:", 6) == 0) {
        if (!pending_own) {
            shared_state_set_alarm(line);
        }
        clear_waiting();
        return;
    }
    if (strncmp(line, "ALARM:", 6) == 0) {
        shared_state_set_alarm(line);
        return;
    }
    if (strncmp(line, "Grbl", 4) == 0 || strncmp(line, "GrblHAL", 7) == 0) {
        // Startup banner: the controller just (re)booted, nothing is in flight anymore.
        clear_waiting();
        last_homed = -1;      // it says again in the next full report
        polls_to_full = 0;
        return;
    }
}

static void on_mount(bool mounted) {
    shared_state_set_connected(mounted);
    clear_waiting();
    last_homed = -1;
    polls_to_full = 0;
    shared_state_forget_settings();
    seed_next = mounted ? 0 : SEED_QUERY_COUNT; // ask again on every (re)connect
    shared_state_console_push(mounted ? "[link] grblHAL connected" : "[link] grblHAL disconnected");
}

// Sends one line and waits for its ok/error from then on. A user's line shows in both
// logs as "> line"; the bridge's own questions (`own`) do not. The buffers are static:
// this runs on core1 only, and core1's stack is 2 KB.
static bool send_line(const char *line, bool own) {
    static char out[GCODE_LINE_LEN + 1];
    static char tagged[GCODE_LINE_LEN + 4];
    size_t n = strlen(line);
    if (n > GCODE_LINE_LEN - 1) n = GCODE_LINE_LEN - 1;
    memcpy(out, line, n);
    out[n] = '\n';
    if (!usb_host_cdc_write((const uint8_t *) out, n + 1)) {
        return false;
    }
    if (!own) {
        snprintf(tagged, sizeof(tagged), "> %s", line);
        shared_state_console_push(tagged);
        shared_state_filtered_push(tagged);
        force_next_status_log = true;
    }
    set_waiting(line, own);
    return true;
}

void grbl_link_core1_main(void) {
    static char line[GCODE_LINE_LEN]; // core1 only, kept off its small stack
    flash_safe_execute_core_init();

    usb_host_cdc_set_line_callback(on_line);
    usb_host_cdc_set_mount_callback(on_mount);
    usb_host_cdc_init();

    next_poll = make_timeout_time_ms(STATUS_POLL_INTERVAL_MS);
    jog_not_before = get_absolute_time();
    next_no_device_reminder = make_timeout_time_ms(NO_DEVICE_REMINDER_MS);

    while (true) {
        shared_state_core1_tick(); // watchdog liveness signal (main.c) — every pass, no exceptions

        usb_host_cdc_task();

        bool mounted = usb_host_cdc_is_mounted();

        if (!mounted && time_reached(next_no_device_reminder)) {
            printf("[usb] still no device on the USB host port — check the OTG adapter/VBUS wiring\r\n");
            next_no_device_reminder = make_timeout_time_ms(NO_DEVICE_REMINDER_MS);
        }

        char rt;
        if (mounted && shared_state_take_realtime(&rt)) {
            usb_host_cdc_write((const uint8_t *) &rt, 1);
            if (rt == RT_JOG_CANCEL) {
                // Every move of a slider sends one: it goes to the full log only.
                shared_state_console_push("> jog cancel");
                jog_not_before = make_timeout_time_ms(JOG_AFTER_CANCEL_MS);
            } else {
                const char *label = rt == '!' ? "> ! (hold)" : rt == '~' ? "> ~ (resume)" : "> ^X (reset)";
                shared_state_console_push(label);
                shared_state_filtered_push(label);
                force_next_status_log = true;
            }
            if (rt == 0x18) {
                // Nothing that waited may run after a reset, and the line that was out gets
                // no answer any more.
                gcode_queue_clear();
                shared_state_drop_jog();
                clear_waiting();
            }
        }

        if (mounted && time_reached(next_poll)) {
            uint8_t q = '?';
            if (polls_to_full == 0) {
                q = 0x87;
                polls_to_full = FULL_REPORT_EVERY;
            }
            polls_to_full--;
            usb_host_cdc_write(&q, 1);
            next_poll = make_timeout_time_ms(STATUS_POLL_INTERVAL_MS);
        }

        if (waiting_ok && time_reached(waiting_deadline)) {
            shared_state_console_push("[link] timed out waiting for ok, resuming queue");
            clear_waiting();
        }

        // A jog from a slider: ahead of everything queued, once its cancel has taken.
        if (mounted && !waiting_ok && time_reached(jog_not_before) &&
            shared_state_take_jog(line, sizeof(line))) {
            send_line(line, false);
        }

        if (mounted && !waiting_ok && seed_next < SEED_QUERY_COUNT) {
            if (send_line(seed_queries[seed_next], true)) {
                seed_next++;
            }
        }

        // The queue waits for a jog that is still to go out: the jog was asked for later
        // but is meant to replace the move that runs now.
        if (mounted && !waiting_ok && !shared_state_jog_waiting() &&
            gcode_queue_pop(line, sizeof(line))) {
            send_line(line, false);
        }
    }
}
