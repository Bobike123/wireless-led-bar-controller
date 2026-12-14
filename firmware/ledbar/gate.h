#pragma once
// Who may use the box over Bluetooth: the 4-digit code, the lockout and the list of phones. Pure C++ so that
// check/gate_test.cpp can run it on the laptop; ledbar.ino saves `code`, `open` and `dev` in the chip's memory.
// The first phone that gets in is the owner (dev[0]): only it may change settings, and it cannot be blocked.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

const int MAX_DEV = 8, MAX_TRIES = 5;
const uint32_t LOCK_MS = 60000;   // after MAX_TRIES wrong codes; 10 000 codes then take over 30 hours to try

struct Dev { char addr[24]; char name[24]; uint8_t blocked; };

enum Answer { IN, WRONG, WAIT, BLOCKED, CLOSED, FULL };

struct Gate {
  char code[5] = "";
  Dev dev[MAX_DEV] = {};
  int count = 0;
  bool open = false;    // may a new phone join? The owner switches it in the app.
  uint8_t paused = 0;   // bit i: disconnected by the owner, refused until the box restarts
  int wrong = 0;
  uint32_t lockedAt = 0;

  static bool isCode(const char *s) { return strlen(s) == 4 && strspn(s, "0123456789") == 4; }
  // The Wi-Fi password: digits only (owner's rule, the phone shows a number pad), 8 is WPA2's minimum.
  static bool isPass(const char *s) { size_t n = strlen(s); return n >= 8 && n <= 63 && strspn(s, "0123456789") == n; }

  uint32_t lockLeft(uint32_t now) {
    if (wrong < MAX_TRIES) return 0;
    if (now - lockedAt < LOCK_MS) return LOCK_MS - (now - lockedAt);
    wrong = 0;
    return 0;
  }
  int find(const char *addr) const {
    for (int i = 0; i < count; i++) if (!strcmp(dev[i].addr, addr)) return i;
    return -1;
  }
  bool refused(int i) const { return i && (dev[i].blocked || (paused >> i & 1)); }

  // A listed, not blocked phone. Checked on every access, so blocking works on a phone already connected.
  int allowed(const char *addr) const { int i = find(addr); return i >= 0 && !refused(i) ? i : -1; }

  Answer enter(const char *addr, const char *name, const char *given, uint32_t now) {
    if (lockLeft(now)) return WAIT;
    if (strcmp(given, code)) {
      if (++wrong >= MAX_TRIES) lockedAt = now;
      return lockLeft(now) ? WAIT : WRONG;
    }
    wrong = 0;
    int i = find(addr);
    if (i < 0) {
      if (count && !open) return CLOSED;
      if (count == MAX_DEV) return FULL;
      i = count++;
      dev[i] = {};
      snprintf(dev[i].addr, sizeof dev[i].addr, "%s", addr);
    }
    snprintf(dev[i].name, sizeof dev[i].name, "%s", name);
    for (char *c = dev[i].name; *c; c++) if ((unsigned char)*c < 32 || *c == '|') *c = ' ';   // '|' splits the list
    return refused(i) ? BLOCKED : IN;
  }
  // i = 0 is the owner: never blocked, disconnected or removed
  bool block(int i, bool on) {
    if (i < 1 || i >= count) return false;
    dev[i].blocked = on;
    if (!on) paused &= ~(1 << i);
    return true;
  }
  bool pause(int i) {
    if (i < 1 || i >= count) return false;
    paused |= 1 << i;
    return true;
  }
  bool forget(int i) {
    if (i < 1 || i >= count) return false;
    for (int k = i; k < count - 1; k++) dev[k] = dev[k + 1];
    paused = (paused & ((1 << i) - 1)) | ((paused >> (i + 1)) << i);
    dev[--count] = {};
    return true;
  }
};
