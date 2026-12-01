#pragma once

// What actually reaches each motor: an event pattern, while one plays,
// overrides the Jetson's commands; otherwise the Jetson's strengths apply
// (which the watchdog has zeroed if the link went quiet). In low-power mode
// (power switch closed) the Jetson's strengths are ignored, but event patterns
// such as the sleep buzz and the battery-check pulses still play.

#include <stdint.h>

#include "controller.h"
#include "pattern_player.h"

inline uint8_t outputDuty(const PatternPlayer &player, const Controller &controller,
                          uint8_t index, bool lowPower = false) {
  if (player.active()) return player.duty(index);
  return lowPower ? 0 : controller.duty(index);
}
