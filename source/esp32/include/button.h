#pragma once

// Turns raw button-press interrupts into real presses.
//
// A mechanical button bounces: one press can fire the falling-edge interrupt
// several times within a few milliseconds. After a press is accepted, any
// further press within lockoutMs is ignored, so one press is one press.
// main.cpp also checks that the pin is still LOW before accepting.
// No hardware calls: main.cpp passes in the time.

#include <stdint.h>

class PressFilter {
 public:
  explicit PressFilter(uint32_t lockoutMs) : lockoutMs_(lockoutMs) {}

  // Call when the interrupt reported a press. Returns true if it counts.
  // Unsigned subtraction keeps the lockout right across millis() wraparound.
  bool accept(uint32_t nowMs) {
    if (accepted_ && nowMs - lastMs_ < lockoutMs_) return false;
    accepted_ = true;
    lastMs_ = nowMs;
    return true;
  }

 private:
  uint32_t lockoutMs_;
  bool accepted_ = false;
  uint32_t lastMs_ = 0;
};
