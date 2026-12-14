// Host test of ../logic.h and ../http.h: every transition, a long random run, and the real server on localhost.
//   g++ -Wall -Werror firmware/ledbar/check/check.cpp -o /tmp/ledbar-check && /tmp/ledbar-check
// `/tmp/ledbar-check serve PORT` runs the box's server and page on the laptop (check/page.mjs uses it).
#undef NDEBUG
#include <arpa/inet.h>
#include <assert.h>
#include <time.h>
#include <random>
#include <string>
#include "../http.h"

static uint32_t ms() {
  timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return uint32_t(t.tv_sec * 1000 + t.tv_nsec / 1000000);
}

static bool high[11];
static void pins(State s) {
  writePins(s, s != OFF, [](int pin, bool h) { high[pin] = h; assert(!high[PIN_OFFROAD] || high[PIN_POWER]); });
  assert(high[PIN_BEAM] == (s != OFF) && high[PIN_POWER] == (s != OFF) && high[PIN_OFFROAD] == (s == OFFROAD));
}

static Box at(State s, uint32_t changed) { Box b; b.boot = 7; b.state = s; b.n = 10; b.changed = changed; return b; }

static void transitions() {
  for (int from = OFF; from <= OFFROAD; from++)
    for (int want = OFF; want <= OFFROAD; want++)
      for (uint32_t waited : {0u, 499u, 500u}) {
        const uint32_t t0 = 0xFFFFFF00u;   // the waits cross the millis() wrap
        Box b = at(State(from), t0);
        bool allowed = want <= from || (want == from + 1 && waited >= 500);
        assert(b.command(State(want), 7, 10, t0 + waited) == allowed);
        assert(b.state == (allowed ? want : from) && (b.n > 10) == allowed);
        pins(b.state);
        // wrong or missing ID, stale counter: only Off gets through
        for (auto [id, n] : {std::pair<uint32_t, uint32_t>{8, 10}, {0, 10}, {7, 9}}) {
          Box c = at(State(from), t0);
          assert(c.command(State(want), id, n, t0 + 1000) == (want == OFF));
          assert(c.state == (want == OFF ? OFF : from));
        }
      }
  Box b = at(OFFROAD, 0); b.phoneGone(5); assert(b.state == NORMAL && b.n == 11);
  b.phoneGone(6); assert(b.state == NORMAL && b.n == 11);
  b = at(OFF, 0); b.phoneGone(5); assert(b.state == OFF);
  // leaving Off-road darkens the bar before white, also when going by way of Off
  b = at(OFFROAD, 0); b.command(NORMAL, 7, 10, 2000);
  assert(b.state == NORMAL && b.output(2000) == OFF && b.output(3499) == OFF && b.output(3500) == NORMAL);
  // during that reset the high beam relay stays closed while the position relay is open
  b = at(OFFROAD, 0); b.command(NORMAL, 7, 10, 2000);
  writePins(b.output(2000), b.state != OFF, [](int pin, bool h) { high[pin] = h; });
  assert(high[PIN_BEAM] && !high[PIN_POWER] && !high[PIN_OFFROAD]);
  b = at(OFFROAD, 0); b.command(OFF, 0, 0, 2000); b.command(NORMAL, 7, b.n, 2500);
  assert(b.output(2500) == OFF && b.output(3500) == NORMAL);
  b = Box(); assert(b.state == OFF && !b.command(NORMAL, 0, 0, 5000));   // no boot ID yet
  // a repeated command changes nothing
  b = at(OFF, 0); assert(b.command(NORMAL, 7, 10, 1000));
  assert(!b.command(NORMAL, 7, 10, 2000) && b.state == NORMAL);
  // "on" still in the air when the user slides back to off: it must not land afterwards
  b = at(OFF, 0); b.command(OFF, 0, 0, 1000); assert(!b.command(NORMAL, 7, 10, 2000) && b.state == OFF);
}

static void random_run() {
  const unsigned seed = 12345;
  std::mt19937 r(seed);
  uint64_t now = 0xFFFF0000u, changed = 0;   // 64-bit clock is the judge; the box sees the low 32 bits
  uint32_t ids = 1;
  Box box; box.boot = ids;
  long accepted = 0, offroads = 0;
  for (long step = 0; step < 2000000; step++) {
    now += r() % 20 == 0 ? r() % 100000 : r() % 400;
    if (r() % 100000 == 0) now += 0xFFFFFFFFu;
    Box was = box;
    switch (r() % 12) {
      case 0: box = Box(); box.boot = ++ids; changed = 0; assert(box.state == OFF); break;   // restart
      case 1: box.phoneGone(uint32_t(now)); assert(was.state != OFFROAD ? box.state == was.state : box.state == NORMAL); break;
      default: {
        State want = State(r() % 3);
        uint32_t id = r() % 4 ? box.boot : r() % 2 ? box.boot - 1 : 0;
        uint32_t n = r() % 4 ? box.n : box.n - 1 - r() % 3;
        bool ok = box.command(want, id, n, uint32_t(now));
        if (ok) accepted++; else assert(box.state == was.state && box.n == was.n);
        if (want == OFF) assert(ok && box.state == OFF);
        else if (id != was.boot || n != was.n) assert(!ok);
        if (box.state > was.state) {
          assert(box.state == was.state + 1 && want != OFF);
          assert(!was.changed || now - changed >= 500);
        }
        if (ok && want < was.state) assert(box.state == want);   // down is never delayed
      }
    }
    if (box.state != was.state) { changed = now; assert(box.n != was.n || box.boot != was.boot); }
    offroads += box.state == OFFROAD;
    pins(box.output(uint32_t(now)));
  }
  assert(accepted > 100000 && offroads > 10000);
  printf("random run ok (seed %u, %ld accepted commands)\n", seed, accepted);
}

static void parsing() {
  Box b = at(OFF, 0);
  for (const char *bad : {"", "GET /set?s=1&b=00000007&n=10 HTTP/1.1", "POST /set?s=3&b=00000007&n=10 HTTP/1.1",
         "POST /set?s=1 HTTP/1.1", "POST /set?s=1&b=7&n=10 HTTP/1.1", "POST /set?s=1&b=00000007&n= HTTP/1.1",
         "POST /set?s=1&b=00000007&n=10x HTTP/1.1", "POST /set?s=1&b=00000007&n=99999999999 HTTP/1.1",
         "POST /set?s=1&b=00000007&n=4294967306 HTTP/1.1", "POST /set?s=01 HTTP/1.1", "POST /set?p=1 HTTP/1.1",
         "GET /x HTTP/1.1", "PUT /s HTTP/1.1"}) {
    int code = route(b, bad, 1000);
    assert((code == 400 || code == 404) && b.state == OFF && b.n == 10);
  }
  assert(route(b, "POST /set?s=1&b=00000007&n=9 HTTP/1.1", 1000) == 409 && b.state == OFF);
  assert(route(b, "POST /set?s=1&b=00000007&n=10 HTTP/1.1", 1000) == 200 && b.state == NORMAL);
  assert(route(b, "POST /set?s=0 HTTP/1.1", 1001) == 200 && b.state == OFF);
}

static int dial(uint16_t port) {
  int fd = socket(AF_INET, SOCK_STREAM, 0);
  sockaddr_in a = {};
  a.sin_family = AF_INET; a.sin_port = htons(port); a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  assert(!connect(fd, (sockaddr *)&a, sizeof a));
  return fd;
}

// Sends a request and pumps the server until it closes the connection; poll() must never block.
static std::string ask(Http &h, Box &b, uint16_t port, const std::string &req) {
  int fd = dial(port);
  assert(send(fd, req.data(), req.size(), 0) == (ssize_t)req.size());
  std::string got;
  for (uint32_t start = ms(); ms() - start < 2000;) {
    uint32_t t = ms();
    h.poll(b, t);
    assert(ms() - t < 50);
    char buf[4096];
    int r = recv(fd, buf, sizeof buf, MSG_DONTWAIT);
    if (r > 0) got.append(buf, r);
    if (r == 0) break;
    usleep(500);
  }
  close(fd);
  return got;
}

static void server() {
  static Http h;
  uint16_t port = 18000 + getpid() % 1000;
  assert(h.begin(port));
  Box b = at(OFF, ms() - 1000);
  // stalled clients: one says nothing, one stops mid-line, more of them than there are slots
  int stuck[Http::SLOTS + 2];
  for (int &fd : stuck) { fd = dial(port); h.poll(b, ms()); }
  assert(send(stuck[0], "POST /set?s=1", 13, 0) == 13);
  std::string page = ask(h, b, port, "GET / HTTP/1.1\r\nHost: x\r\n\r\n");
  assert(page.find("200") != std::string::npos && page.substr(page.find("\r\n\r\n") + 4) == PAGE);
  assert(ask(h, b, port, "GET /s HTTP/1.1\r\nHost: x\r\n\r\n").find("\r\n\r\n00000007 0 10") != std::string::npos);
  std::string long_headers = "POST /set?s=1&b=00000007&n=10 HTTP/1.1\r\nX: " + std::string(2000, 'a') + "\r\n\r\n";
  assert(ask(h, b, port, long_headers).find("\r\n\r\n00000007 1 11") != std::string::npos);
  assert(ask(h, b, port, "POST /set?s=0 HTTP/1.1\r\n\r\n").find("00000007 0 ") != std::string::npos && b.state == OFF);
  h.poll(b, ms() + Http::PATIENCE_MS + 100);   // the stalled ones are given up on
  for (auto &c : h.conn) assert(c.fd < 0);
  for (int fd : stuck) close(fd);
  printf("server ok (page %zu bytes)\n", sizeof(PAGE) - 1);
}

int main(int argc, char **argv) {
  if (argc == 3 && !strcmp(argv[1], "serve")) {
    static Http h;
    Box box;
    box.boot = std::random_device{}() | 1;
    assert(h.begin(atoi(argv[2])));
    for (;;) { uint32_t t = ms(); h.poll(box, t); pins(box.output(t)); usleep(2000); }
  }
  transitions();
  parsing();
  random_run();
  server();
  puts("logic and server: all checks pass");
}
