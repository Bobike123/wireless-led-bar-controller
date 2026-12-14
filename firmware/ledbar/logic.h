// The box's whole rule set. No Arduino calls, so check/check.cpp runs it on a laptop.
// ledbar.ino writes the pins from `state`; http.h turns phone requests into command().
#pragma once
#include <stdint.h>

enum State : uint8_t { OFF, NORMAL, OFFROAD };   // one value, so "off-road with power off" cannot exist
// Relay board, high = relay on: IN2 (position light) on PIN_POWER, IN3 on PIN_OFFROAD, IN1 (high beam) on PIN_BEAM.
// On a board where wire IN1 is still on the GPIO4 strip, PIN_BEAM drives nothing and IN1 follows PIN_POWER.
const int PIN_POWER = 4, PIN_OFFROAD = 5, PIN_BEAM = 3;
// Spares the relays. Also covers "NORMAL held 200 ms before OFFROAD": entering NORMAL is a change.
const uint32_t UP_WAIT_MS = 500;
// The light bar holds amber until its position power is cut: going back to white needs this long with GPIO4 low.
const uint32_t BAR_RESET_MS = 1500;   // 1000 left a dim amber in the car

struct Box {
  State state = OFF;
  uint32_t boot = 0;      // random per start, set by ledbar.ino; 0 = no up command accepted yet
  uint32_t n = 0;         // bumped by every change and every accepted command
  uint32_t changed = 0;   // millis() of the last change of state

  bool barAmber = false;  // the bar may still be holding amber
  uint32_t resetMs = BAR_RESET_MS;   // the owner can change it from the app
  uint32_t amberLeft = 0; // millis() when Off-road was left

  void go(State s, uint32_t now) {
    if (s == state) return;
    if (state == OFFROAD) { barAmber = true; amberLeft = now; }
    state = s; n++; changed = now;
  }
  // What the relays get (ledbar.ino feeds it to writePins). The phone page shows `state`.
  State output(uint32_t now) {
    if (barAmber && now - amberLeft >= resetMs) barAmber = false;
    return barAmber && state == NORMAL ? OFF : state;
  }

  // `id` and `from` are the boot ID and counter the phone's page was showing. False = rejected, nothing changed.
  bool command(State want, uint32_t id, uint32_t from, uint32_t now) {
    if (want != OFF) {                                        // OFF is accepted whatever the ID, counter or time
      if (!boot || id != boot || from != n) return false;
      if (want > state && (want != state + 1 || now - changed < UP_WAIT_MS)) return false;
    }
    if (want == state) n++;   // nothing to change, but an "up" command still in the air must not undo this one
    else go(want, now);
    return true;
  }
  void phoneGone(uint32_t now) { if (state == OFFROAD) go(NORMAL, now); }   // Power stays
};

// The only place that touches the relay pins. The order keeps PIN_OFFROAD from ever being high with PIN_POWER low.
// `s` is Box::output(); `beam` follows Box::state instead, so the high beam does not blink during the amber reset.
template <class Write> void writePins(State s, bool beam, Write write) {
  if (s != OFFROAD) write(PIN_OFFROAD, false);
  write(PIN_BEAM, beam);
  write(PIN_POWER, s != OFF);
  if (s == OFFROAD) write(PIN_OFFROAD, true);
}
