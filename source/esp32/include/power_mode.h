#pragma once

// What the power switch asks for. The Rev A switch doesn't cut the battery --
// it only pulls D3 low when closed -- so low power is done in firmware:
//
//   Normal    switch open: everything runs.
//   Standby   switch closed: motors ignore the Jetson, Wi-Fi off. Event patterns
//             (the sleep buzz, the battery-check button) still play.
//             A computer on USB keeps the board here instead of sleeping,
//             because deep sleep drops the USB port (no flashing, no serial).
//   Sleeping  switch closed and no computer for graceMs: go to deep sleep now.
//             Opening the switch wakes the board, which restarts it.
//
// The grace period lets the sleep buzz finish and rides out USB host detection,
// which takes a moment after boot and can flicker.
// No hardware calls: main.cpp passes in the debounced switch and USB state.
// (Adapted from the wrist-module test firmware.)

#include <stdint.h>

class PowerMode {
 public:
  enum class Mode : uint8_t { Normal, Standby, Sleeping };

  explicit PowerMode(uint32_t graceMs) : graceMs_(graceMs) {}

  // Returns the mode to be in now; Sleeping means "go to deep sleep now".
  // Unsigned subtraction keeps the grace period right across millis() wraparound.
  Mode update(uint32_t nowMs, bool lowPowerRequested, bool usbHost) {
    if (!lowPowerRequested) {
      pending_ = false;
      return mode_ = Mode::Normal;
    }
    if (usbHost) {
      pending_ = false;  // any sign of the computer restarts the grace period
      return mode_ = Mode::Standby;
    }
    if (!pending_) {
      pending_ = true;
      pendingSinceMs_ = nowMs;
    }
    if (nowMs - pendingSinceMs_ >= graceMs_) return mode_ = Mode::Sleeping;
    return mode_ = Mode::Standby;  // until the grace period is up
  }

  Mode mode() const { return mode_; }

 private:
  uint32_t graceMs_;
  Mode mode_ = Mode::Normal;
  bool pending_ = false;
  uint32_t pendingSinceMs_ = 0;
};
