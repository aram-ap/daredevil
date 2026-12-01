#pragma once

// Event vibration patterns: THE TEMPLATE TO EDIT.
//
// Each step is { {motor 0, motor 1, motor 2, motor 3}, milliseconds }, with
// strengths 0..255 (0 = off). A pattern plays its steps in order, `repeats`
// times. While a pattern plays it overrides the Jetson's motor commands.
//
// To add a pattern: add its steps and a Pattern below, add an Id before COUNT,
// and add it to ALL in the same order. test_patterns checks every pattern here
// is playable (at least one step and one round, no 0 ms step).
//
// PLACEHOLDER strengths and timings -- tune them on the real bracelet.

#include <stddef.h>

#include "pattern_player.h"

namespace patterns {

// Builds a Pattern and counts the steps for you, so the count can't be wrong.
template <size_t N>
constexpr Pattern make(const PatternStep (&steps)[N], uint8_t repeats) {
  return Pattern{steps, static_cast<uint8_t>(N), repeats};
}

// Boot: two short soft pulses on all motors ("I'm on").
static const PatternStep BOOT_STEPS[] = {
    {{102, 102, 102, 102}, 100},  // ~40%
    {{0, 0, 0, 0}, 100},
};
static const Pattern BOOT_PATTERN = make(BOOT_STEPS, 2);

// Link lost: one sweep across the motors ("the Jetson stopped talking").
static const PatternStep LINK_LOST_STEPS[] = {
    {{180, 0, 0, 0}, 120},
    {{0, 180, 0, 0}, 120},
    {{0, 0, 180, 0}, 120},
    {{0, 0, 0, 180}, 120},
};
static const Pattern LINK_LOST_PATTERN = make(LINK_LOST_STEPS, 1);

// Low battery (below BATTERY_LOW_PCT): one 2 s strong pulse on all motors.
// main.cpp repeats it every BATTERY_ALARM_REPEAT_MS while the battery stays low.
static const PatternStep LOW_BATTERY_STEPS[] = {
    {{179, 179, 179, 179}, 2000},  // ~70%
};
static const Pattern LOW_BATTERY_PATTERN = make(LOW_BATTERY_STEPS, 1);

// Battery level (battery-check button on D4): 1-4 short pulses, one per
// started 25% of charge (see battery::pulsesForPercent). All four share one
// pulse; only the number of repeats differs.
static const PatternStep BATTERY_PULSE_STEPS[] = {
    {{179, 179, 179, 179}, 200},  // ~70%
    {{0, 0, 0, 0}, 300},
};
static const Pattern BATTERY_LEVEL_1_PATTERN = make(BATTERY_PULSE_STEPS, 1);
static const Pattern BATTERY_LEVEL_2_PATTERN = make(BATTERY_PULSE_STEPS, 2);
static const Pattern BATTERY_LEVEL_3_PATTERN = make(BATTERY_PULSE_STEPS, 3);
static const Pattern BATTERY_LEVEL_4_PATTERN = make(BATTERY_PULSE_STEPS, 4);

// Sleep: one short pulse when the power switch moves to low power ("got it").
// Waking needs no pattern: it restarts the board, which plays BOOT.
static const PatternStep SLEEP_STEPS[] = {
    {{179, 179, 179, 179}, 150},  // ~70%
};
static const Pattern SLEEP_PATTERN = make(SLEEP_STEPS, 1);

// New ids go at the end so the Jetson's existing ids don't change
// (source/jetson/daredevil_link/protocol.py must match).
enum Id : uint8_t {
  BOOT,
  LINK_LOST,
  LOW_BATTERY,
  BATTERY_LEVEL_1,
  BATTERY_LEVEL_2,
  BATTERY_LEVEL_3,
  BATTERY_LEVEL_4,
  SLEEP,
  COUNT
};

// Indexed by Id.
static const Pattern *const ALL[COUNT] = {
    &BOOT_PATTERN,
    &LINK_LOST_PATTERN,
    &LOW_BATTERY_PATTERN,
    &BATTERY_LEVEL_1_PATTERN,
    &BATTERY_LEVEL_2_PATTERN,
    &BATTERY_LEVEL_3_PATTERN,
    &BATTERY_LEVEL_4_PATTERN,
    &SLEEP_PATTERN,
};

inline const Pattern &get(Id id) { return *ALL[id]; }

// The battery-level pattern with this many pulses (clamped to 1..4).
inline Id batteryLevel(uint8_t pulses) {
  if (pulses < 1) pulses = 1;
  if (pulses > 4) pulses = 4;
  return static_cast<Id>(BATTERY_LEVEL_1 + (pulses - 1));
}

}  // namespace patterns
