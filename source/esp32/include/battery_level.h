#pragma once

// Battery voltage -> state of charge, and state of charge -> how many pulses
// the battery-check button gives. No hardware calls.
//
// The curve is a rough resting-voltage curve for a single-cell LiPo (from the
// wrist-module test firmware). Under motor load the voltage sags, and with USB
// plugged in the charger lifts it, so treat the result as a hint.

#include <stdint.h>

namespace battery {

struct CurvePoint {
  uint16_t mv;
  uint8_t pct;
};

static const CurvePoint CURVE[] = {
    {3300, 0},  {3450, 5},  {3680, 10}, {3740, 20}, {3770, 30},  {3790, 40},
    {3820, 50}, {3870, 60}, {3920, 70}, {3980, 80}, {4100, 90}, {4200, 100},
};
static const uint8_t CURVE_POINTS = sizeof(CURVE) / sizeof(CURVE[0]);

// 0..100, interpolated linearly between curve points, clamped at both ends.
inline uint8_t percentFromMv(uint32_t mv) {
  if (mv <= CURVE[0].mv) return 0;
  if (mv >= CURVE[CURVE_POINTS - 1].mv) return 100;
  for (uint8_t i = 1; i < CURVE_POINTS; i++) {
    if (mv <= CURVE[i].mv) {
      const uint32_t span = CURVE[i].mv - CURVE[i - 1].mv;
      const uint32_t into = mv - CURVE[i - 1].mv;
      return CURVE[i - 1].pct +
             static_cast<uint8_t>((CURVE[i].pct - CURVE[i - 1].pct) * into / span);
    }
  }
  return 100;
}

// Pulses for the battery-check button, one per started 25%:
// 0-25% -> 1, 26-50% -> 2, 51-75% -> 3, 76-100% -> 4.
inline uint8_t pulsesForPercent(uint8_t pct) {
  if (pct <= 25) return 1;
  if (pct <= 50) return 2;
  if (pct <= 75) return 3;
  return 4;
}

}  // namespace battery
