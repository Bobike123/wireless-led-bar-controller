// g++ -std=c++17 firmware/ledbar/check/gate_test.cpp -o /tmp/gate && /tmp/gate
#include <assert.h>
#include "../gate.h"

int main() {
  Gate g;
  strcpy(g.code, "4321");
  assert(g.enter("aa", "Owner", "4321", 1) == IN && g.allowed("aa") == 0);
  assert(g.enter("bb", "Tablet", "4321", 2) == CLOSED && g.allowed("bb") < 0);   // no new phones unless open
  g.open = true;
  assert(g.enter("bb", "Tab|let", "4321", 3) == IN && !strcmp(g.dev[1].name, "Tab let"));
  assert(g.block(1, true) && g.allowed("bb") < 0 && g.enter("bb", "T", "4321", 4) == BLOCKED);
  assert(g.block(1, false) && g.allowed("bb") == 1);
  assert(g.pause(1) && g.allowed("bb") < 0 && g.block(1, false) && g.allowed("bb") == 1);
  assert(!g.block(0, true) && !g.pause(0) && !g.forget(0));                       // the owner stays
  g.enter("cc", "C", "4321", 5);
  g.pause(2);
  assert(g.forget(1) && g.count == 2 && g.find("cc") == 1 && g.allowed("cc") < 0);  // the pause moves with it
  for (int i = 1; i < MAX_TRIES; i++) assert(g.enter("x", "x", "0000", 100) == WRONG);
  assert(g.enter("x", "x", "0000", 100) == WAIT);
  assert(g.enter("aa", "Owner", "4321", 100 + LOCK_MS - 1) == WAIT);              // the right code waits too
  assert(g.enter("aa", "Owner", "4321", 100 + LOCK_MS) == IN);
  assert(Gate::isCode("0007") && !Gate::isCode("123") && !Gate::isCode("12a4") && !Gate::isCode("12345"));
  assert(Gate::isPass("12345678") && !Gate::isPass("1234567") && !Gate::isPass("1234567a") && !Gate::isPass(""));
  puts("gate ok");
}
