// REST endpoint implementations, called by http_server.c once a full request has been
// received. Builds JSON responses into a buffer owned by the caller (the connection's
// own buffer, so concurrent connections never share mutable state).
#ifndef API_HANDLERS_H
#define API_HANDLERS_H

#include <stddef.h>

#include "http_server.h"

// `query` is what followed '?' in the request line ("" if nothing did); `req_headers` is the
// request from its first byte up to the blank line, not NUL-terminated at req_headers_len.
void api_dispatch(const char *method, const char *path, const char *query,
                   const char *req_headers, size_t req_headers_len,
                   const char *body, size_t body_len,
                   char *out_buf, size_t out_cap, http_response_t *resp);

#endif
