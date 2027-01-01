#include "shared_state.h"

#include <string.h>

#include "pico/sync.h"
#include "pico/time.h"

static mutex_t state_mutex;
static machine_state_t state;

static mutex_t console_mutex;
static char console_lines[CONSOLE_LOG_LINES][CONSOLE_LOG_LINE_LEN];
static size_t console_head; // index of the oldest line
static size_t console_count;

static mutex_t filtered_mutex;
static char filtered_lines[FILTERED_LOG_LINES][CONSOLE_LOG_LINE_LEN];
static uint32_t filtered_seqs[FILTERED_LOG_LINES];
static size_t filtered_head;
static size_t filtered_count;
static uint32_t filtered_next_seq = 1; // 0 is reserved as "nothing seen yet" for the web page

static mutex_t queue_mutex;
static char gcode_lines[GCODE_QUEUE_DEPTH][GCODE_LINE_LEN];
static size_t queue_head;
static size_t queue_count;

#define NOW_QUEUE_DEPTH 8
static char now_lines[NOW_QUEUE_DEPTH][GCODE_LINE_LEN]; // "[...]" lines, ahead of the queue
static size_t now_head;
static size_t now_count;

static mutex_t rt_mutex;
static volatile bool rt_hold, rt_resume, rt_reset, rt_jog_cancel;

static char jog_line[GCODE_LINE_LEN]; // under rt_mutex, with the cancel that goes before it
static bool jog_waiting;
static volatile bool link_pending;

static board_settings_t board_settings; // under state_mutex

static mutex_t led_mutex;
static uint32_t led_line_count;
static bool led_pulse_pending;

void shared_state_init(void) {
    mutex_init(&state_mutex);
    mutex_init(&console_mutex);
    mutex_init(&filtered_mutex);
    mutex_init(&queue_mutex);
    mutex_init(&rt_mutex);
    mutex_init(&led_mutex);
    memset(&state, 0, sizeof(state));
    strcpy(state.status, "Unknown");
    state.homed = -1; // nothing heard from a board yet
}

void shared_state_get(machine_state_t *out) {
    mutex_enter_blocking(&state_mutex);
    *out = state;
    mutex_exit(&state_mutex);
}

void shared_state_set_status(const machine_state_t *in) {
    mutex_enter_blocking(&state_mutex);
    char alarm_keep[GRBL_ALARM_LEN];
    memcpy(alarm_keep, state.alarm, sizeof(alarm_keep));
    state = *in;
    // The alarm/error banner is cleared by the next user command (shared_state_clear_alarm),
    // not automatically when the machine's status word moves on — grblHAL can leave the
    // Alarm state on its own before the user has actually seen/acted on why it alarmed.
    memcpy(state.alarm, alarm_keep, sizeof(state.alarm));
    state.last_status_ms = to_ms_since_boot(get_absolute_time());
    mutex_exit(&state_mutex);
}

void shared_state_set_connected(bool connected) {
    mutex_enter_blocking(&state_mutex);
    state.connected = connected;
    if (!connected) {
        strcpy(state.status, "Disconnected");
        state.homed = -1; // no board: nobody to say
    }
    mutex_exit(&state_mutex);
}

void shared_state_set_alarm(const char *text) {
    mutex_enter_blocking(&state_mutex);
    strncpy(state.alarm, text, sizeof(state.alarm) - 1);
    state.alarm[sizeof(state.alarm) - 1] = '\0';
    mutex_exit(&state_mutex);
}

void shared_state_clear_alarm(void) {
    mutex_enter_blocking(&state_mutex);
    state.alarm[0] = '\0';
    mutex_exit(&state_mutex);
}

void shared_state_console_push(const char *line) {
    mutex_enter_blocking(&console_mutex);
    size_t write_idx = (console_head + console_count) % CONSOLE_LOG_LINES;
    strncpy(console_lines[write_idx], line, CONSOLE_LOG_LINE_LEN - 1);
    console_lines[write_idx][CONSOLE_LOG_LINE_LEN - 1] = '\0';
    if (console_count < CONSOLE_LOG_LINES) {
        console_count++;
    } else {
        console_head = (console_head + 1) % CONSOLE_LOG_LINES;
    }
    mutex_exit(&console_mutex);
}

size_t shared_state_console_snapshot(char out[][CONSOLE_LOG_LINE_LEN], size_t max_lines) {
    mutex_enter_blocking(&console_mutex);
    size_t n = console_count < max_lines ? console_count : max_lines;
    // Return the *newest* n lines, oldest-first within that window.
    size_t skip = console_count - n;
    for (size_t i = 0; i < n; i++) {
        size_t idx = (console_head + skip + i) % CONSOLE_LOG_LINES;
        memcpy(out[i], console_lines[idx], CONSOLE_LOG_LINE_LEN);
    }
    mutex_exit(&console_mutex);
    return n;
}

void shared_state_filtered_push(const char *line) {
    mutex_enter_blocking(&filtered_mutex);
    size_t write_idx = (filtered_head + filtered_count) % FILTERED_LOG_LINES;
    strncpy(filtered_lines[write_idx], line, CONSOLE_LOG_LINE_LEN - 1);
    filtered_lines[write_idx][CONSOLE_LOG_LINE_LEN - 1] = '\0';
    filtered_seqs[write_idx] = filtered_next_seq++;
    if (filtered_count < FILTERED_LOG_LINES) {
        filtered_count++;
    } else {
        filtered_head = (filtered_head + 1) % FILTERED_LOG_LINES;
    }
    mutex_exit(&filtered_mutex);
}

size_t shared_state_filtered_snapshot(uint32_t out_seq[], char out[][CONSOLE_LOG_LINE_LEN], size_t max_lines) {
    mutex_enter_blocking(&filtered_mutex);
    size_t n = filtered_count < max_lines ? filtered_count : max_lines;
    size_t skip = filtered_count - n;
    for (size_t i = 0; i < n; i++) {
        size_t idx = (filtered_head + skip + i) % FILTERED_LOG_LINES;
        memcpy(out[i], filtered_lines[idx], CONSOLE_LOG_LINE_LEN);
        out_seq[i] = filtered_seqs[idx];
    }
    mutex_exit(&filtered_mutex);
    return n;
}

size_t shared_state_filtered_since(uint32_t since, uint32_t out_seq[],
                                    char out[][CONSOLE_LOG_LINE_LEN], size_t max_lines,
                                    uint32_t *latest) {
    mutex_enter_blocking(&filtered_mutex);
    *latest = filtered_next_seq - 1;
    size_t n = 0;
    for (size_t i = 0; i < filtered_count && n < max_lines; i++) {
        size_t idx = (filtered_head + i) % FILTERED_LOG_LINES;
        if (filtered_seqs[idx] > since) {
            memcpy(out[n], filtered_lines[idx], CONSOLE_LOG_LINE_LEN);
            out_seq[n] = filtered_seqs[idx];
            n++;
        }
    }
    mutex_exit(&filtered_mutex);
    return n;
}

bool gcode_queue_push(const char *line) {
    mutex_enter_blocking(&queue_mutex);
    bool ok = queue_count < GCODE_QUEUE_DEPTH;
    if (ok) {
        size_t write_idx = (queue_head + queue_count) % GCODE_QUEUE_DEPTH;
        strncpy(gcode_lines[write_idx], line, GCODE_LINE_LEN - 1);
        gcode_lines[write_idx][GCODE_LINE_LEN - 1] = '\0';
        queue_count++;
    }
    mutex_exit(&queue_mutex);
    return ok;
}

bool gcode_queue_push_now(const char *line) {
    mutex_enter_blocking(&queue_mutex);
    bool ok = now_count < NOW_QUEUE_DEPTH;
    if (ok) {
        size_t write_idx = (now_head + now_count) % NOW_QUEUE_DEPTH;
        strncpy(now_lines[write_idx], line, GCODE_LINE_LEN - 1);
        now_lines[write_idx][GCODE_LINE_LEN - 1] = '\0';
        now_count++;
    }
    mutex_exit(&queue_mutex);
    return ok;
}

void gcode_queue_clear(void) {
    mutex_enter_blocking(&queue_mutex);
    queue_count = 0;
    now_count = 0;
    mutex_exit(&queue_mutex);
}

bool gcode_queue_pop(char *out, size_t out_cap) {
    mutex_enter_blocking(&queue_mutex);
    if (now_count > 0) {
        strncpy(out, now_lines[now_head], out_cap - 1);
        out[out_cap - 1] = '\0';
        now_head = (now_head + 1) % NOW_QUEUE_DEPTH;
        now_count--;
        mutex_exit(&queue_mutex);
        return true;
    }
    bool ok = queue_count > 0;
    if (ok) {
        strncpy(out, gcode_lines[queue_head], out_cap - 1);
        out[out_cap - 1] = '\0';
        queue_head = (queue_head + 1) % GCODE_QUEUE_DEPTH;
        queue_count--;
    }
    mutex_exit(&queue_mutex);
    return ok;
}

size_t gcode_queue_len(void) {
    mutex_enter_blocking(&queue_mutex);
    size_t n = queue_count + now_count;
    mutex_exit(&queue_mutex);
    return n;
}

void shared_state_set_jog(const char *line) {
    mutex_enter_blocking(&rt_mutex);
    strncpy(jog_line, line, sizeof(jog_line) - 1);
    jog_line[sizeof(jog_line) - 1] = '\0';
    jog_waiting = true;
    rt_jog_cancel = true;
    mutex_exit(&rt_mutex);
}

bool shared_state_jog_waiting(void) {
    mutex_enter_blocking(&rt_mutex);
    bool waiting = jog_waiting;
    mutex_exit(&rt_mutex);
    return waiting;
}

bool shared_state_take_jog(char *out, size_t out_cap) {
    mutex_enter_blocking(&rt_mutex);
    // not while its cancel is still to go out: the jog must follow it
    bool got = jog_waiting && !rt_jog_cancel;
    if (got) {
        strncpy(out, jog_line, out_cap - 1);
        out[out_cap - 1] = '\0';
        jog_waiting = false;
    }
    mutex_exit(&rt_mutex);
    return got;
}

void shared_state_drop_jog(void) {
    mutex_enter_blocking(&rt_mutex);
    jog_waiting = false;
    mutex_exit(&rt_mutex);
}

void shared_state_set_pending(bool pending) {
    link_pending = pending;
}

bool shared_state_pending(void) {
    return link_pending;
}

void shared_state_get_settings(board_settings_t *out) {
    mutex_enter_blocking(&state_mutex);
    *out = board_settings;
    mutex_exit(&state_mutex);
}

void shared_state_note_setting(int number, float value) {
    mutex_enter_blocking(&state_mutex);
    board_settings_t *b = &board_settings;
    switch (number) {
        case 455: b->grip_open = value; b->has_grip_open = true; break;
        case 456: b->grip_close = value; b->has_grip_close = true; break;
        case 103: b->a_steps = value; b->has_a_steps = true; break;
        case 113: b->a_rate = value; b->has_a_rate = true; break;
        case 123: b->a_accel = value; b->has_a_accel = true; break;
        case 143: b->a_current = value; b->has_a_current = true; break;
        default: break;
    }
    mutex_exit(&state_mutex);
}

void shared_state_forget_settings(void) {
    mutex_enter_blocking(&state_mutex);
    memset(&board_settings, 0, sizeof(board_settings));
    mutex_exit(&state_mutex);
}

void shared_state_request_realtime(char which) {
    mutex_enter_blocking(&rt_mutex);
    if (which == '!') rt_hold = true;
    else if (which == '~') rt_resume = true;
    else if (which == 0x18) rt_reset = true;
    else if (which == RT_JOG_CANCEL) rt_jog_cancel = true;
    mutex_exit(&rt_mutex);
}

bool shared_state_take_realtime(char *out) {
    mutex_enter_blocking(&rt_mutex);
    bool got = true;
    // the reset first: it overrides whatever else was asked for
    if (rt_reset) { *out = 0x18; rt_reset = false; }
    else if (rt_jog_cancel) { *out = RT_JOG_CANCEL; rt_jog_cancel = false; }
    else if (rt_hold) { *out = '!'; rt_hold = false; }
    else if (rt_resume) { *out = '~'; rt_resume = false; }
    else got = false;
    mutex_exit(&rt_mutex);
    return got;
}

void shared_state_notify_status_line(void) {
    mutex_enter_blocking(&led_mutex);
    led_line_count++;
    if (led_line_count % LED_HEARTBEAT_EVERY_N_LINES == 0) {
        led_pulse_pending = true;
    }
    mutex_exit(&led_mutex);
}

bool shared_state_take_led_pulse(void) {
    mutex_enter_blocking(&led_mutex);
    bool pending = led_pulse_pending;
    led_pulse_pending = false;
    mutex_exit(&led_mutex);
    return pending;
}

static volatile uint32_t core1_tick_count;

void shared_state_core1_tick(void) {
    core1_tick_count++;
}

uint32_t shared_state_core1_tick_count(void) {
    return core1_tick_count;
}
