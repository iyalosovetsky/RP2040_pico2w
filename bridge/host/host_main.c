// The bridge's own logic as a program on a PC: the same grbl_link.c, shared_state.c and
// api_handlers.c as in the firmware, and the same packed pages, with a serial port in
// place of the USB host link and plain sockets in place of lwIP. For trying a change to
// the API or to a page without flashing a Pico - against the real board's port, or
// against fake_board.py when no board is at hand.
//
//   host/build.sh && host/build/bridge_host /dev/ttyACM1 8768     (see host/build.sh)
//
// What it does not cover: WiFi, lwIP, TinyUSB - src/http_server.c, usb_host_cdc.c,
// wifi_config.c and main.c are not part of it.
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>
#include <termios.h>
#include <unistd.h>

#include "api_handlers.h"
#include "grbl_link.h"
#include "shared_state.h"
#include "usb_host_cdc.h"
#include "wifi_config.h"

// ---- the link to the board: a serial port instead of the USB host ----
static const char *port_path;
static int port_fd = -1;
static usb_host_cdc_line_cb_t line_cb;
static usb_host_cdc_mount_cb_t mount_cb;
static char line_buf[512];
static size_t line_len;
static time_t next_open;

void usb_host_cdc_init(void) {}
void usb_host_cdc_set_line_callback(usb_host_cdc_line_cb_t cb) { line_cb = cb; }
void usb_host_cdc_set_mount_callback(usb_host_cdc_mount_cb_t cb) { mount_cb = cb; }
bool usb_host_cdc_is_mounted(void) { return port_fd >= 0; }

static void port_close(void) {
    close(port_fd);
    port_fd = -1;
    line_len = 0;
    if (mount_cb) mount_cb(false);
}

bool usb_host_cdc_write(const uint8_t *data, size_t len) {
    if (port_fd < 0) return false;
    while (len) {
        ssize_t n = write(port_fd, data, len);
        if (n < 0 && (errno == EAGAIN || errno == EINTR)) { usleep(500); continue; }
        if (n <= 0) { port_close(); return false; }
        data += n;
        len -= (size_t) n;
    }
    return true;
}

void usb_host_cdc_task(void) {
    if (port_fd < 0) {
        if (time(NULL) >= next_open) {
            next_open = time(NULL) + 1;
            int fd = open(port_path, O_RDWR | O_NOCTTY | O_NONBLOCK);
            if (fd >= 0) {
                struct termios t;
                if (tcgetattr(fd, &t) == 0) {
                    cfmakeraw(&t);
                    cfsetspeed(&t, B115200);
                    tcsetattr(fd, TCSANOW, &t);
                }
                port_fd = fd;
                if (mount_cb) mount_cb(true);
            }
        }
        usleep(1000);
        return;
    }
    char buf[1024];
    ssize_t n = read(port_fd, buf, sizeof(buf));
    if (n == 0 || (n < 0 && errno != EAGAIN && errno != EINTR)) {
        port_close();
        return;
    }
    if (n < 0) {
        usleep(1000);
        return;
    }
    for (ssize_t i = 0; i < n; i++) {
        char c = buf[i];
        if (c == '\n') {
            while (line_len && line_buf[line_len - 1] == '\r') line_len--;
            line_buf[line_len] = '\0';
            if (line_len && line_cb) line_cb(line_buf);
            line_len = 0;
        } else if (line_len < sizeof(line_buf) - 1) {
            line_buf[line_len++] = c;
        }
    }
}

// ---- WiFi: there is none here ----
wifi_mode_t wifi_config_current_mode(void) { return WIFI_MODE_STA; }
const char *wifi_config_ap_ssid(void) { return ""; }
void wifi_config_schedule_apply(const wifi_credentials_t *creds, uint32_t delay_ms) {
    (void) delay_ms;
    printf("[host] WiFi credentials for \"%s\" would be saved here\n", creds->ssid);
}

// ---- HTTP: one request per connection, as src/http_server.c answers them ----
static void *core1(void *arg) {
    (void) arg;
    grbl_link_core1_main();
    return NULL;
}

static void serve(int fd) {
    static char req[8192], out[7168];
    size_t len = 0, header_end = 0;
    int content_length = 0;
    while (len < sizeof(req) - 1) {
        ssize_t n = recv(fd, req + len, sizeof(req) - 1 - len, 0);
        if (n <= 0) return;
        len += (size_t) n;
        req[len] = '\0';
        if (!header_end) {
            char *e = strstr(req, "\r\n\r\n");
            if (!e) continue;
            header_end = (size_t) (e - req) + 4;
            char *cl = strcasestr(req, "\r\nContent-Length:");
            if (cl && cl < e) content_length = atoi(cl + 17);
        }
        if (len >= header_end + (size_t) content_length) break;
    }
    if (!header_end) return;

    char method[8] = {0}, path[160] = {0};
    sscanf(req, "%7s %159s", method, path);
    const char *query = "";
    char *q = strchr(path, '?');
    if (q) { *q = '\0'; query = q + 1; }

    http_response_t resp = {0};
    api_dispatch(method, path, query, req, header_end, req + header_end, (size_t) content_length,
                 out, sizeof(out), &resp);
    char head[384];
    int hn = snprintf(head, sizeof(head),
        "HTTP/1.0 %d %s\r\nContent-Type: %s\r\nContent-Length: %u\r\n%s"
        "Connection: close\r\nAccess-Control-Allow-Origin: *\r\n\r\n",
        resp.status, resp.status_text, resp.content_type, (unsigned) resp.body_len,
        resp.extra_headers ? resp.extra_headers : "");
    send(fd, head, (size_t) hn, MSG_NOSIGNAL);
    for (size_t sent = 0; sent < resp.body_len; ) {
        ssize_t n = send(fd, resp.body + sent, resp.body_len - sent, MSG_NOSIGNAL);
        if (n <= 0) break;
        sent += (size_t) n;
    }
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s <serial port of the board> [http port, default 8768]\n", argv[0]);
        return 1;
    }
    port_path = argv[1];
    int http_port = argc > 2 ? atoi(argv[2]) : 8768;
    signal(SIGPIPE, SIG_IGN);

    shared_state_init();
    pthread_t t;
    pthread_create(&t, NULL, core1, NULL);

    int srv = socket(AF_INET, SOCK_STREAM, 0), one = 1;
    setsockopt(srv, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
    struct sockaddr_in addr = {0};
    addr.sin_family = AF_INET;
    addr.sin_port = htons((uint16_t) http_port);
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK); // the page can move the arm: this PC only
    if (bind(srv, (struct sockaddr *) &addr, sizeof(addr)) != 0 || listen(srv, 16) != 0) {
        perror("http");
        return 1;
    }
    printf("bridge on this PC: http://127.0.0.1:%d/  <->  %s\n", http_port, port_path);
    fflush(stdout);
    for (;;) {
        int fd = accept(srv, NULL, NULL);
        if (fd < 0) continue;
        struct timeval tv = {5, 0};
        setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
        serve(fd);
        close(fd);
    }
}
