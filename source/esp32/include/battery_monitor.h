#pragma once

// Decides when to play the low-battery alarm.
//
// - The alarm fires the moment the charge drops below lowPct, then again every
//   repeatMs for as long as it stays low.
// - Hysteresis: once low, the battery only counts as recovered at or above
//   clearPct, so a reading wobbling around lowPct doesn't keep re-triggering.
//
// No hardware calls: main.cpp reads the voltage divider, converts it to percent
// (battery_level.h) and passes it in with the time.

#include <stdint.h>

class BatteryMonitor {
 public:
  BatteryMonitor(uint8_t lowPct, uint8_t clearPct, uint32_t repeatMs)
      : lowPct_(lowPct), clearPct_(clearPct), repeatMs_(repeatMs) {}

  // Feed one reading. Returns true when the alarm should play now.
  // Unsigned subtraction keeps the repeat timing right across millis() wraparound.
  bool update(uint8_t pct, uint32_t nowMs) {
    if (low_) {
      if (pct >= clearPct_) {
        low_ = false;  // recovered (e.g. charged): re-arm
        return false;
      }
      if (nowMs - lastAlarmMs_ >= repeatMs_) {
        lastAlarmMs_ = nowMs;
        return true;
      }
      return false;
    }
    if (pct < lowPct_) {
      low_ = true;
      lastAlarmMs_ = nowMs;
      return true;
    }
    return false;
  }

  bool low() const { return low_; }

 private:
  uint8_t lowPct_;
  uint8_t clearPct_;
  uint32_t repeatMs_;
  bool low_ = false;
  uint32_t lastAlarmMs_ = 0;
};
