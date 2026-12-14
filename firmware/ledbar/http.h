// The box's web server: plain non-blocking sockets, so a slow, silent or half-gone phone can never hold up loop()
// (the Arduino WebServer can, for longer than the watchdog allows). Used by ledbar.ino when Wi-Fi is on. The page is page.h (it parses the state reply made here), the rules are logic.h.
#pragma once
#ifdef ARDUINO
#include <lwip/sockets.h>
#else
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>
#define PROGMEM
#endif
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "logic.h"
#include "page.h"

// Runs one request line against the box and returns the HTTP status. Only these exact forms exist:
//   GET /    GET /s    POST /set?s=<0|1|2>&b=<boot, 8 hex>&n=<counter>    (s=0, Off, needs no b or n)
inline int route(Box &box, const char *line, uint32_t now) {
  if (!strncmp(line, "GET / HTTP/1.", 13) || !strncmp(line, "GET /s HTTP/1.", 14)) return 200;
  if (strncmp(line, "POST /set?s=", 12)) return 404;
  const char *p = line + 12;
  if (*p < '0' || *p > '2') return 400;
  State want = State(*p++ - '0');
  if (want == OFF) {
    if (*p != ' ' && *p != '&') return 400;
    box.command(OFF, 0, 0, now);
    return 200;
  }
  if (strncmp(p, "&b=", 3) || strspn(p + 3, "0123456789abcdef") != 8 || strncmp(p + 11, "&n=", 3)) return 400;
  uint32_t id = strtoul(p + 3, nullptr, 16);
  p += 14;
  size_t digits = strspn(p, "0123456789");
  if (!digits || digits > 10 || strncmp(p + digits, " HTTP/1.", 8)) return 400;
  unsigned long long from = strtoull(p, nullptr, 10);
  if (from > 0xFFFFFFFFull) return 400;
  return box.command(want, id, uint32_t(from), now) ? 200 : 409;
}

struct Http {
  static const int SLOTS = 6;             // browsers open spare idle connections; the oldest is dropped when full
  static const uint32_t PATIENCE_MS = 5000;
  struct Conn {
    int fd = -1;
    uint32_t since;
    uint8_t len, newlines;                // newlines in a row: 2 = end of the request headers
    bool haveLine, sending;
    char line[96];                        // the request line; the headers are read and thrown away
    char head[200];                       // reply headers, plus the state text
    const char *out[2];                   // head, then the page
    size_t left[2];
  } conn[SLOTS];
  int server = -1;

  static bool nonBlocking(int fd) { return fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK) == 0; }
  static void drop(Conn &c) { if (c.fd >= 0) close(c.fd); c.fd = -1; }

  bool begin(uint16_t port) {
    if (server >= 0) close(server);
    server = socket(AF_INET, SOCK_STREAM, 0);
    if (server < 0) return false;
    int yes = 1;
    setsockopt(server, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    sockaddr_in a = {};
    a.sin_family = AF_INET;
    a.sin_port = htons(port);
    a.sin_addr.s_addr = htonl(INADDR_ANY);
    // a blocking accept() would freeze loop(), so a failed nonBlocking() counts as no server
    if (bind(server, (sockaddr *)&a, sizeof a) || listen(server, SLOTS) || !nonBlocking(server)) {
      close(server); server = -1; return false;
    }
    return true;
  }

  void reply(Conn &c, Box &box, uint32_t now) {
    c.line[c.len] = 0;
    int status = route(box, c.line, now);
    bool page = !strncmp(c.line, "GET / ", 6) && status == 200;
    char state[32] = "";
    if (!page && (status == 200 || status == 409))
      snprintf(state, sizeof state, "%08lx %d %lu", (unsigned long)box.boot, box.state, (unsigned long)box.n);
    size_t body = page ? sizeof(PAGE) - 1 : strlen(state);
    int h = snprintf(c.head, sizeof c.head,
        "HTTP/1.1 %d X\r\nContent-Type: text/%s; charset=utf-8\r\nContent-Length: %u\r\n"
        "Cache-Control: no-store\r\nConnection: close\r\n\r\n%s", status, page ? "html" : "plain", (unsigned)body, state);
    c.out[0] = c.head; c.left[0] = h;
    c.out[1] = PAGE;   c.left[1] = page ? body : 0;
    c.sending = true;
    c.since = now;
  }

  // One bounded, non-blocking pass. Called from every loop().
  void poll(Box &box, uint32_t now) {
    for (int i = 0; i < SLOTS; i++) {
      int fd = accept(server, nullptr, nullptr);
      if (fd < 0) break;
      nonBlocking(fd);
      Conn *c = &conn[0];
      for (Conn &o : conn) {
        if (o.fd < 0) { c = &o; break; }
        if (now - o.since > now - c->since) c = &o;
      }
      drop(*c);
      c->fd = fd; c->since = now; c->len = c->newlines = 0; c->haveLine = c->sending = false;
    }
    for (Conn &c : conn) {
      if (c.fd < 0) continue;
      if (now - c.since > PATIENCE_MS) { drop(c); continue; }
      if (!c.sending) {
        char buf[256];
        int r = recv(c.fd, buf, sizeof buf, MSG_DONTWAIT);
        if (r == 0 || (r < 0 && errno != EAGAIN && errno != EWOULDBLOCK)) { drop(c); continue; }
        for (int i = 0; i < r && !c.sending; i++) {
          char ch = buf[i];
          if (ch == '\r') continue;
          if (ch == '\n') { c.haveLine = true; if (++c.newlines == 2) reply(c, box, now); continue; }
          c.newlines = 0;
          if (!c.haveLine && c.len < sizeof c.line - 1) c.line[c.len++] = ch;
        }
      }
      if (c.sending) {
        int k = c.left[0] ? 0 : 1;
        int w = send(c.fd, c.out[k], c.left[k], MSG_DONTWAIT | MSG_NOSIGNAL);
        if (w > 0) { c.out[k] += w; c.left[k] -= w; c.since = now; }
        else if (errno != EAGAIN && errno != EWOULDBLOCK) { drop(c); continue; }
        if (!c.left[0] && !c.left[1]) drop(c);
      }
    }
  }
};
