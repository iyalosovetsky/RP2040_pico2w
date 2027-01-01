// Host build (bridge/host): pico-sdk mutexes as pthread ones.
#ifndef HOST_PICO_SYNC_H
#define HOST_PICO_SYNC_H

#include <pthread.h>

typedef pthread_mutex_t mutex_t;
static inline void mutex_init(mutex_t *m) { pthread_mutex_init(m, NULL); }
static inline void mutex_enter_blocking(mutex_t *m) { pthread_mutex_lock(m); }
static inline void mutex_exit(mutex_t *m) { pthread_mutex_unlock(m); }

#endif
