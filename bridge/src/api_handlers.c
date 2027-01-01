#include "api_handlers.h"

#include <ctype.h>
#include <stdbool.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "grbl_link.h"
#include "shared_state.h"
#include "web_files.h"
#include "wifi_config.h"

// Only the newest few console lines go into every /api/status poll — keep the response
// small since the web page re-fetches it twice a second over WiFi. STATUS_FILTERED_LINES
// is deliberately bigger than STATUS_CONSOLE_LINES: it's the window the web page's
// client-side scrollback (mergeFilteredLines() in web/index.html) has to catch every
// new-sequence line in before it scrolls out — too small a window here means lines get
// silently skipped whenever more than that many land between two 500ms polls, no matter
// how big the client-side buffer is. 30 still fits CONSOLE_LOG_LINES' existing ring
// buffer capacity (shared_state.h) with no extra RAM, and the resulting JSON still fits
// RESP_BUF_SIZE (http_server.c) with room to spare.
#define STATUS_CONSOLE_LINES 12
#define STATUS_FILTERED_LINES 30

// snprintf's return value is how much it *would* have written given unlimited space —
// once accumulated `pos` has already reached `cap` in a chain of "pos += snprintf(out +
// pos, cap - pos, ...)" calls, the next call's `cap - pos` (both size_t, unsigned)
// underflows to a huge number, and snprintf happily writes past the end of `out` for as
// long as its format demands. handle_status() below chains many such calls (one per
// JSON field) — this wrapper clamps `pos` so it can never exceed `cap`, so a
// wider-than-expected field just gets silently truncated instead of corrupting whatever
// memory follows the buffer.
static size_t japp(char *out, size_t cap, size_t pos, const char *fmt, ...) {
    if (pos >= cap) {
        return cap;
    }
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(out + pos, cap - pos, fmt, ap);
    va_end(ap);
    if (n < 0) {
        return pos;
    }
    pos += (size_t) n;
    return pos > cap ? cap : pos;
}

static size_t json_escape_append(char *out, size_t out_cap, size_t pos, const char *s) {
    for (; *s && pos + 2 < out_cap; s++) {
        unsigned char c = (unsigned char) *s;
        if (c == '"' || c == '\\') {
            out[pos++] = '\\';
            out[pos++] = (char) c;
        } else if (c < 0x20) {
            // Drop stray control characters rather than emit invalid JSON.
        } else {
            out[pos++] = (char) c;
        }
    }
    return pos;
}

// The value of "<name>=" in a query string, as a number; false if it is not there.
static bool query_uint(const char *query, const char *name, uint32_t *out) {
    size_t nlen = strlen(name);
    for (const char *p = query; p && *p; ) {
        if (strncmp(p, name, nlen) == 0 && p[nlen] == '=') {
            *out = (uint32_t) strtoul(p + nlen + 1, NULL, 10);
            return true;
        }
        p = strchr(p, '&');
        if (p) p++;
    }
    return false;
}

// With "?since=<n>" (the arm's page): only the replies after sequence number n, oldest
// first, and no raw transcript - ten answers a second stay a few hundred bytes. Without
// it (the scanner rig's page, curl): the newest lines of both logs, as before.
static void handle_status(const char *query, char *out, size_t cap, http_response_t *resp) {
    // static, not stack-local: core0's entire stack is one of the RP2040's 4KB scratch
    // banks (see sections_stack.incl in the SDK) — console+filtered+filtered_seq alone
    // total ~5.2KB (30 filtered lines x 120 bytes was the change that tipped this over),
    // more than the whole stack on its own before even counting the rest of the call
    // chain down from main()'s poll loop. handle_status() is only ever called
    // synchronously from that single-threaded loop (never reentrant), so static here is
    // safe and just moves this into .bss instead of blowing the stack.
    static machine_state_t st;
    shared_state_get(&st);

    uint32_t since = 0;
    bool only_new = query_uint(query, "since", &since);

    static char console[STATUS_CONSOLE_LINES][CONSOLE_LOG_LINE_LEN];
    size_t n_console = only_new ? 0 : shared_state_console_snapshot(console, STATUS_CONSOLE_LINES);
    static char filtered[STATUS_FILTERED_LINES][CONSOLE_LOG_LINE_LEN];
    static uint32_t filtered_seq[STATUS_FILTERED_LINES];
    uint32_t latest_seq = 0;
    size_t n_filtered = only_new
        ? shared_state_filtered_since(since, filtered_seq, filtered, STATUS_FILTERED_LINES, &latest_seq)
        : shared_state_filtered_snapshot(filtered_seq, filtered, STATUS_FILTERED_LINES);
    if (!only_new) {
        shared_state_filtered_since(UINT32_MAX, NULL, NULL, 0, &latest_seq);
    }

    board_settings_t bs;
    shared_state_get_settings(&bs);

    size_t pos = 0;
    pos = japp(out, cap, pos,
               "{\"connected\":%s,\"status\":\"%s\",\"naxes\":%u,\"mpos\":[",
               st.connected ? "true" : "false", st.status, st.naxes);
    for (uint8_t i = 0; i < st.naxes && i < GRBL_MAX_AXES; i++) {
        pos = japp(out, cap, pos, "%s%.3f", i ? "," : "", (double) st.mpos[i]);
    }
    pos = japp(out, cap, pos, "],\"has_wpos\":%s,\"wpos\":[", st.has_wpos ? "true" : "false");
    for (uint8_t i = 0; i < st.naxes && i < GRBL_MAX_AXES; i++) {
        pos = japp(out, cap, pos, "%s%.3f", i ? "," : "", (double) st.wpos[i]);
    }
    pos = japp(out, cap, pos, "],\"feed\":%.3f,\"speed\":%.3f,\"alarm\":",
               (double) st.feed, (double) st.speed);
    if (st.alarm[0]) {
        pos = japp(out, cap, pos, "\"");
        pos = json_escape_append(out, cap, pos, st.alarm);
        pos = japp(out, cap, pos, "\"");
    } else {
        pos = japp(out, cap, pos, "null");
    }

    // Turntable (TBL/TBLABS) and tilt servo (ST3215), reported outside grbl's own axes.
    // The arm's build reports the table's speed with its angle and its page reads
    // {"angle","rpm"}; the scanner rig's build reports the angle alone and its page
    // reads a plain number - each board gets the form its page knows.
    if (st.has_table && st.has_table_rpm) {
        pos = japp(out, cap, pos, ",\"table\":{\"angle\":%.2f,\"rpm\":%.2f},\"table_abs\":%.2f",
                   (double) st.table_deg, (double) st.table_rpm, (double) st.table_abs_deg);
    } else if (st.has_table) {
        pos = japp(out, cap, pos, ",\"table\":%.2f,\"table_abs\":%.2f",
                   (double) st.table_deg, (double) st.table_abs_deg);
    } else {
        pos = japp(out, cap, pos, ",\"table\":null,\"table_abs\":null");
    }
    if (st.has_servo) {
        pos = japp(out, cap, pos, ",\"servo\":%.2f", (double) st.servo_deg);
    } else {
        pos = japp(out, cap, pos, ",\"servo\":null");
    }
    if (st.wcs[0]) {
        pos = japp(out, cap, pos, ",\"wcs\":\"%s\"", st.wcs);
    } else {
        pos = japp(out, cap, pos, ",\"wcs\":null");
    }

    // Active inputs (limit switches XYZA, probe, e-stop...), StallGuard per joint, the
    // gripper's end angles and the A driver's settings: what the arm's page shows.
    pos = japp(out, cap, pos, ",\"homed\":%s", st.homed < 0 ? "null" : st.homed ? "true" : "false");
    pos = japp(out, cap, pos, ",\"pins\":\"");
    pos = json_escape_append(out, cap, pos, st.pins);
    pos = japp(out, cap, pos, "\",\"sg\":");
    if (st.n_sg) {
        for (uint8_t i = 0; i < st.n_sg; i++) {
            if (st.sg[i] < 0) pos = japp(out, cap, pos, "%snull", i ? "," : "[");
            else pos = japp(out, cap, pos, "%s%d", i ? "," : "[", (int) st.sg[i]);
        }
        pos = japp(out, cap, pos, "]");
    } else {
        pos = japp(out, cap, pos, "null");
    }
    if (bs.has_grip_open || bs.has_grip_close) {
        const char *sep = "";
        pos = japp(out, cap, pos, ",\"grip\":{");
        if (bs.has_grip_open) { pos = japp(out, cap, pos, "\"open\":%.2f", (double) bs.grip_open); sep = ","; }
        if (bs.has_grip_close) pos = japp(out, cap, pos, "%s\"close\":%.2f", sep, (double) bs.grip_close);
        pos = japp(out, cap, pos, "}");
    } else {
        pos = japp(out, cap, pos, ",\"grip\":null");
    }
    if (bs.has_a_steps || bs.has_a_rate || bs.has_a_accel || bs.has_a_current) {
        const char *sep = "";
        pos = japp(out, cap, pos, ",\"axis_a\":{");
        if (bs.has_a_steps) { pos = japp(out, cap, pos, "\"steps\":%.5f", (double) bs.a_steps); sep = ","; }
        if (bs.has_a_rate) { pos = japp(out, cap, pos, "%s\"rate\":%.3f", sep, (double) bs.a_rate); sep = ","; }
        if (bs.has_a_accel) { pos = japp(out, cap, pos, "%s\"accel\":%.3f", sep, (double) bs.a_accel); sep = ","; }
        if (bs.has_a_current) pos = japp(out, cap, pos, "%s\"current\":%.1f", sep, (double) bs.a_current);
        pos = japp(out, cap, pos, "}");
    } else {
        pos = japp(out, cap, pos, ",\"axis_a\":null");
    }
    pos = japp(out, cap, pos, ",\"queue\":%u,\"console_seq\":%u",
               (unsigned) (gcode_queue_len() + (shared_state_pending() ? 1 : 0)
                           + (shared_state_jog_waiting() ? 1 : 0)),
               (unsigned) latest_seq);

    wifi_mode_t mode = wifi_config_current_mode();
    pos = japp(out, cap, pos,
               ",\"wifi_mode\":\"%s\",\"ap_ssid\":\"%s\",\"last_status_ms\":%u",
               mode == WIFI_MODE_AP ? "ap" : "sta", wifi_config_ap_ssid(),
               (unsigned) st.last_status_ms);
    if (!only_new) {
        pos = japp(out, cap, pos, ",\"console\":[");
        for (size_t i = 0; i < n_console; i++) {
            pos = japp(out, cap, pos, "%s\"", i ? "," : "");
            pos = json_escape_append(out, cap, pos, console[i]);
            pos = japp(out, cap, pos, "\"");
        }
        pos = japp(out, cap, pos, "]");
    }
    pos = japp(out, cap, pos, ",\"console_filtered\":[");
    for (size_t i = 0; i < n_filtered; i++) {
        pos = japp(out, cap, pos, "%s\"", i ? "," : "");
        pos = json_escape_append(out, cap, pos, filtered[i]);
        pos = japp(out, cap, pos, "\"");
    }
    // Parallel array of per-line sequence numbers (shared_state_filtered_push()) — the
    // ring buffer here only holds a handful of lines, so the web page accumulates its
    // own longer scrollback across polls by tracking which sequence numbers it has
    // already appended instead of us growing this buffer.
    pos = japp(out, cap, pos, "],\"console_filtered_seq\":[");
    for (size_t i = 0; i < n_filtered; i++) {
        pos = japp(out, cap, pos, "%s%u", i ? "," : "", (unsigned) filtered_seq[i]);
    }
    pos = japp(out, cap, pos, "]}");

    resp->status = 200;
    resp->status_text = "OK";
    resp->content_type = "application/json";
    resp->body = out;
    resp->body_len = pos < cap ? pos : cap - 1;
}

// Body is plain text, one G-code/console command per line (blank lines ignored) —
// simplest thing a curl one-liner or the bundled web page can produce.
static void handle_gcode_post(const char *body, size_t body_len, char *out, size_t cap,
                               http_response_t *resp) {
    shared_state_clear_alarm(); // any user command dismisses the last error:/ALARM: banner
    int queued = 0, rejected = 0, total = 0;
    size_t i = 0;
    while (i < body_len) {
        size_t start = i;
        while (i < body_len && body[i] != '\n') i++;
        size_t end = i;
        while (end > start && (body[end - 1] == '\r' || isspace((unsigned char) body[end - 1]))) end--;
        while (start < end && isspace((unsigned char) body[start])) start++;
        if (i < body_len) i++; // skip the '\n'

        if (end > start) {
            total++;
            char line[GCODE_LINE_LEN];
            size_t len = end - start;
            if (len >= sizeof(line)) len = sizeof(line) - 1;
            memcpy(line, body + start, len);
            line[len] = '\0';
            // "[M104 ...]": the board takes it at once and in any state - ahead of the queue
            bool ok = line[0] == '[' ? gcode_queue_push_now(line) : gcode_queue_push(line);
            if (ok) queued++; else rejected++;
        }
    }

    size_t pos = snprintf(out, cap, "{\"total\":%d,\"queued\":%d,\"rejected\":%d}", total, queued, rejected);
    resp->status = (total > 0 && queued == 0) ? 503 : 200;
    resp->status_text = resp->status == 200 ? "OK" : "Service Unavailable";
    resp->content_type = "application/json";
    resp->body = out;
    resp->body_len = pos < cap ? pos : cap - 1;
}

static void handle_realtime(char which, char *out, size_t cap, http_response_t *resp) {
    shared_state_clear_alarm(); // any user command dismisses the last error:/ALARM: banner
    shared_state_request_realtime(which);
    size_t pos = snprintf(out, cap, "{\"ok\":true}");
    resp->status = 200;
    resp->status_text = "OK";
    resp->content_type = "application/json";
    resp->body = out;
    resp->body_len = pos;
}

// Body: one "$J=..." line. The jog that runs is cancelled first and this one goes out
// ahead of the queue (grbl_link.c) - a slider that is dragged again replaces its move.
static void handle_jog(const char *body, size_t body_len, char *out, size_t cap,
                        http_response_t *resp) {
    size_t start = 0, end = body_len;
    while (start < end && isspace((unsigned char) body[start])) start++;
    while (end > start && isspace((unsigned char) body[end - 1])) end--;
    char line[GCODE_LINE_LEN];
    size_t len = end - start;
    bool ok = len >= 3 && len < sizeof(line) && body[start] == '$'
              && (body[start + 1] == 'J' || body[start + 1] == 'j') && body[start + 2] == '='
              && memchr(body + start, '\n', len) == NULL;
    resp->content_type = "application/json";
    resp->body = out;
    if (!ok) {
        resp->status = 400;
        resp->status_text = "Bad Request";
        resp->body_len = snprintf(out, cap, "{\"error\":\"one $J= line\"}");
        return;
    }
    memcpy(line, body + start, len);
    line[len] = '\0';
    shared_state_clear_alarm();
    shared_state_set_jog(line);
    resp->status = 200;
    resp->status_text = "OK";
    resp->body_len = snprintf(out, cap, "{\"ok\":true}");
}

// Body: SSID on the first line, password (if any) on the second — simple and easy to
// produce from the AP-mode config page's plain <form>, no JSON parser needed.
static void handle_wifi_post(const char *body, size_t body_len, char *out, size_t cap,
                              http_response_t *resp) {
    wifi_credentials_t creds;
    memset(&creds, 0, sizeof(creds));

    size_t nl = 0;
    while (nl < body_len && body[nl] != '\n') nl++;
    size_t ssid_len = nl;
    while (ssid_len > 0 && (body[ssid_len - 1] == '\r' || isspace((unsigned char) body[ssid_len - 1]))) ssid_len--;
    if (ssid_len > WIFI_SSID_MAX_LEN) ssid_len = WIFI_SSID_MAX_LEN;
    memcpy(creds.ssid, body, ssid_len);

    if (nl < body_len) {
        size_t pw_start = nl + 1;
        size_t pw_end = body_len;
        while (pw_end > pw_start && (body[pw_end - 1] == '\r' || body[pw_end - 1] == '\n')) pw_end--;
        size_t pw_len = pw_end - pw_start;
        if (pw_len > WIFI_PASS_MAX_LEN) pw_len = WIFI_PASS_MAX_LEN;
        memcpy(creds.password, body + pw_start, pw_len);
    }

    if (creds.ssid[0] == '\0') {
        resp->status = 400;
        resp->status_text = "Bad Request";
        resp->content_type = "application/json";
        resp->body = out;
        resp->body_len = snprintf(out, cap, "{\"error\":\"ssid required\"}");
        return;
    }

    wifi_config_schedule_apply(&creds, 800);

    resp->status = 200;
    resp->status_text = "OK";
    resp->content_type = "application/json";
    resp->body = out;
    resp->body_len = snprintf(out, cap, "{\"ok\":true,\"rebooting\":true}");
}

static void handle_wifi_get(char *out, size_t cap, http_response_t *resp) {
    wifi_mode_t mode = wifi_config_current_mode();
    size_t pos = snprintf(out, cap, "{\"mode\":\"%s\",\"ap_ssid\":\"%s\"}",
                           mode == WIFI_MODE_AP ? "ap" : "sta", wifi_config_ap_ssid());
    resp->status = 200;
    resp->status_text = "OK";
    resp->content_type = "application/json";
    resp->body = out;
    resp->body_len = pos;
}

static void not_found(char *out, size_t cap, http_response_t *resp) {
    resp->status = 404;
    resp->status_text = "Not Found";
    resp->content_type = "application/json";
    resp->body = out;
    resp->body_len = snprintf(out, cap, "{\"error\":\"not found\"}");
}

// True if the request carries "If-None-Match" with this ETag in it: the browser already
// has the file as it is in this firmware.
static bool has_etag(const char *headers, size_t len, const char *etag) {
    static const char name[] = "\nif-none-match:";
    size_t nlen = sizeof(name) - 1, elen = strlen(etag);
    for (size_t i = 0; i + nlen <= len; i++) {
        size_t j = 0;
        while (j < nlen && tolower((unsigned char) headers[i + j]) == name[j]) j++;
        if (j < nlen) continue;
        for (size_t k = i + nlen; k + elen <= len && headers[k] != '\r' && headers[k] != '\n'; k++) {
            if (memcmp(headers + k, etag, elen) == 0) return true;
        }
        return false;
    }
    return false;
}

// A page or a script out of flash (web_files.c). It lies there gzipped and goes out as it
// is; a browser that shows it has the same one gets a 304 and no body.
static bool serve_file(const char *path, const char *headers, size_t headers_len,
                        http_response_t *resp) {
    for (unsigned int i = 0; i < web_files_count; i++) {
        const web_file_t *f = &web_files[i];
        if (strcmp(path, f->path) != 0) continue;
        resp->content_type = f->content_type;
        resp->extra_headers = f->headers;
        if (has_etag(headers, headers_len, f->etag)) {
            resp->status = 304;
            resp->status_text = "Not Modified";
            resp->body = "";
            resp->body_len = 0;
        } else {
            resp->status = 200;
            resp->status_text = "OK";
            resp->body = (const char *) f->data;
            resp->body_len = f->len;
        }
        return true;
    }
    return false;
}

void api_dispatch(const char *method, const char *path, const char *query,
                   const char *req_headers, size_t req_headers_len,
                   const char *body, size_t body_len,
                   char *out_buf, size_t out_cap, http_response_t *resp) {
    bool is_get = strcmp(method, "GET") == 0;
    bool is_post = strcmp(method, "POST") == 0;

    if (is_get && serve_file(path, req_headers, req_headers_len, resp)) {
        return;
    }
    if (is_get && strcmp(path, "/api/status") == 0) {
        handle_status(query, out_buf, out_cap, resp);
        return;
    }
    if (is_post && strcmp(path, "/api/gcode") == 0) {
        handle_gcode_post(body, body_len, out_buf, out_cap, resp);
        return;
    }
    if (is_post && strcmp(path, "/api/jog") == 0) {
        handle_jog(body, body_len, out_buf, out_cap, resp);
        return;
    }
    if (is_post && strcmp(path, "/api/jogcancel") == 0) {
        shared_state_drop_jog(); // a jog that had not gone out yet must not start after this
        handle_realtime(RT_JOG_CANCEL, out_buf, out_cap, resp);
        return;
    }
    if (is_post && strcmp(path, "/api/hold") == 0) {
        handle_realtime('!', out_buf, out_cap, resp);
        return;
    }
    if (is_post && strcmp(path, "/api/resume") == 0) {
        handle_realtime('~', out_buf, out_cap, resp);
        return;
    }
    if (is_post && strcmp(path, "/api/reset") == 0) {
        handle_realtime(0x18, out_buf, out_cap, resp);
        return;
    }
    if (is_get && strcmp(path, "/api/wifi") == 0) {
        handle_wifi_get(out_buf, out_cap, resp);
        return;
    }
    if (is_post && strcmp(path, "/api/wifi") == 0) {
        handle_wifi_post(body, body_len, out_buf, out_cap, resp);
        return;
    }

    not_found(out_buf, out_cap, resp);
}
