#pragma once

// Switch debouncer: the state changes only after the raw input has held its
// new value for stableMs. Unsigned subtraction keeps it right across millis()
// wraparound. (Ported from the wrist-module test firmware.)

#include <stdint.h>

class Debouncer {
 public:
  explicit Debouncer(uint32_t stableMs, bool initial = false, uint32_t nowMs = 0)
      : stableMs_(stableMs), state_(initial), candidate_(initial), sinceMs_(nowMs) {}

  // Returns true when the debounced state just changed.
  bool update(bool raw, uint32_t nowMs) {
    if (raw != candidate_) {
      candidate_ = raw;
      sinceMs_ = nowMs;
      return false;
    }
    if (candidate_ != state_ && nowMs - sinceMs_ >= stableMs_) {
      state_ = candidate_;
      return true;
    }
    return false;
  }

  bool state() const { return state_; }

 private:
  uint32_t stableMs_;
  bool state_;
  bool candidate_;
  uint32_t sinceMs_;
};
