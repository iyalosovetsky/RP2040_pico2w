// The pages the bridge serves, packed into the firmware by tools/gen_web_files.py.
// Every file lies in flash already gzipped (unless it was packed to begin with) and is
// sent as it is; `headers` carries what the browser needs to know about that.
#ifndef WEB_FILES_H
#define WEB_FILES_H

typedef struct {
    const char *path;         // as asked for: "/", "/parts.js", ...
    const char *content_type;
    const char *headers;      // "Content-Encoding: gzip\r\nETag: ...\r\nCache-Control: ...\r\n"
    const char *etag;         // with its quotes, as it comes back in If-None-Match
    const unsigned char *data;
    unsigned int len;
} web_file_t;

extern const web_file_t web_files[];
extern const unsigned int web_files_count;

#endif
