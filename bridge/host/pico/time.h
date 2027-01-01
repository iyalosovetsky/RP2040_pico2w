// Host build (bridge/host): the few pico-sdk time calls the bridge's portable part uses.
#ifndef HOST_PICO_TIME_H
#define HOST_PICO_TIME_H

#include <stdbool.h>
#include <stdint.h>
#include <time.h>

typedef uint64_t absolute_time_t; // microseconds since the program started

static inline absolute_time_t get_absolute_time(void) {
    static struct timespec t0;
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    if (t0.tv_sec == 0 && t0.tv_nsec == 0) t0 = t;
    return (uint64_t) (t.tv_sec - t0.tv_sec) * 1000000u + (uint64_t) (t.tv_nsec / 1000) - (uint64_t) (t0.tv_nsec / 1000);
}
static inline absolute_time_t make_timeout_time_ms(uint32_t ms) { return get_absolute_time() + (uint64_t) ms * 1000u; }
static inline bool time_reached(absolute_time_t t) { return get_absolute_time() >= t; }
static inline uint32_t to_ms_since_boot(absolute_time_t t) { return (uint32_t) (t / 1000u); }
static inline int64_t absolute_time_diff_us(absolute_time_t from, absolute_time_t to) { return (int64_t) (to - from); }

#endif
