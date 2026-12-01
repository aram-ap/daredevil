// Battery logic, hardware-free:
// - percentFromMv(): divider millivolts -> LiPo charge percent.
// - pulsesForPercent(): charge percent -> 1..4 pulses for the battery-check button.
// - BatteryMonitor: when to play the low-battery alarm. It fires on the drop
//   below the threshold, repeats every repeatMs while still low, and has
//   hysteresis so noise around the threshold doesn't re-trigger it.

#include <unity.h>

#include "battery_level.h"
#include "battery_monitor.h"

void setUp() {}
void tearDown() {}

// Test-only values; the real ones live in config.h.
static const uint8_t LOW_PCT = 10;
static const uint8_t CLEAR_PCT = 15;
static const uint32_t REPEAT_MS = 60000;

// --- percentFromMv ---------------------------------------------------------

void test_percent_is_clamped_at_both_ends() {
  TEST_ASSERT_EQUAL_UINT8(0, battery::percentFromMv(0));
  TEST_ASSERT_EQUAL_UINT8(0, battery::percentFromMv(3300));
  TEST_ASSERT_EQUAL_UINT8(100, battery::percentFromMv(4200));
  TEST_ASSERT_EQUAL_UINT8(100, battery::percentFromMv(4350));  // charger voltage
}

void test_percent_hits_the_curve_points() {
  TEST_ASSERT_EQUAL_UINT8(10, battery::percentFromMv(3680));
  TEST_ASSERT_EQUAL_UINT8(50, battery::percentFromMv(3820));
  TEST_ASSERT_EQUAL_UINT8(90, battery::percentFromMv(4100));
}

void test_percent_interpolates_between_points() {
  TEST_ASSERT_EQUAL_UINT8(95, battery::percentFromMv(4150));  // halfway 4100..4200
  TEST_ASSERT_EQUAL_UINT8(15, battery::percentFromMv(3710));  // halfway 3680..3740
}

void test_percent_never_goes_down_as_voltage_rises() {
  uint8_t last = 0;
  for (uint32_t mv = 3000; mv <= 4400; mv += 5) {
    const uint8_t pct = battery::percentFromMv(mv);
    TEST_ASSERT_TRUE(pct >= last);
    last = pct;
  }
}

// --- pulsesForPercent ------------------------------------------------------

void test_pulses_round_up_in_25_percent_steps() {
  TEST_ASSERT_EQUAL_UINT8(1, battery::pulsesForPercent(0));
  TEST_ASSERT_EQUAL_UINT8(1, battery::pulsesForPercent(25));
  TEST_ASSERT_EQUAL_UINT8(2, battery::pulsesForPercent(26));
  TEST_ASSERT_EQUAL_UINT8(2, battery::pulsesForPercent(50));
  TEST_ASSERT_EQUAL_UINT8(3, battery::pulsesForPercent(51));
  TEST_ASSERT_EQUAL_UINT8(3, battery::pulsesForPercent(75));
  TEST_ASSERT_EQUAL_UINT8(4, battery::pulsesForPercent(76));
  TEST_ASSERT_EQUAL_UINT8(4, battery::pulsesForPercent(100));
}

// --- BatteryMonitor --------------------------------------------------------

void test_a_healthy_battery_gives_no_alarm() {
  BatteryMonitor m(LOW_PCT, CLEAR_PCT, REPEAT_MS);
  TEST_ASSERT_FALSE(m.update(90, 0));
  TEST_ASSERT_FALSE(m.update(40, 1000));
  TEST_ASSERT_FALSE(m.update(10, 2000));  // exactly the threshold is not low yet
  TEST_ASSERT_FALSE(m.low());
}

void test_dropping_below_the_threshold_alarms_once() {
  BatteryMonitor m(LOW_PCT, CLEAR_PCT, REPEAT_MS);
  m.update(50, 0);
  TEST_ASSERT_TRUE(m.update(9, 1000));
  TEST_ASSERT_TRUE(m.low());
  TEST_ASSERT_FALSE(m.update(8, 2000));  // still low: no new alarm yet
  TEST_ASSERT_FALSE(m.update(7, 3000));
}

void test_alarm_repeats_while_still_low() {
  BatteryMonitor m(LOW_PCT, CLEAR_PCT, REPEAT_MS);
  TEST_ASSERT_TRUE(m.update(9, 1000));
  TEST_ASSERT_FALSE(m.update(9, 1000 + REPEAT_MS - 1));
  TEST_ASSERT_TRUE(m.update(9, 1000 + REPEAT_MS));
  TEST_ASSERT_FALSE(m.update(8, 1000 + REPEAT_MS + 1));
  TEST_ASSERT_TRUE(m.update(8, 1000 + 2 * REPEAT_MS));
}

void test_a_late_check_still_repeats_and_restarts_the_interval() {
  BatteryMonitor m(LOW_PCT, CLEAR_PCT, REPEAT_MS);
  TEST_ASSERT_TRUE(m.update(5, 0));
  TEST_ASSERT_TRUE(m.update(5, REPEAT_MS + 500));  // checked late
  TEST_ASSERT_FALSE(m.update(5, 2 * REPEAT_MS));   // interval counts from the late alarm
  TEST_ASSERT_TRUE(m.update(5, 2 * REPEAT_MS + 500));
}

void test_noise_around_the_threshold_does_not_retrigger() {
  BatteryMonitor m(LOW_PCT, CLEAR_PCT, REPEAT_MS);
  TEST_ASSERT_TRUE(m.update(9, 0));
  // Readings wobble; none climbs back to CLEAR_PCT, and none is a repeat yet.
  TEST_ASSERT_FALSE(m.update(11, 1000));
  TEST_ASSERT_FALSE(m.update(9, 2000));
  TEST_ASSERT_FALSE(m.update(14, 3000));
  TEST_ASSERT_FALSE(m.update(9, 4000));
  TEST_ASSERT_TRUE(m.low());
}

void test_already_low_at_boot_alarms() {
  BatteryMonitor m(LOW_PCT, CLEAR_PCT, REPEAT_MS);
  TEST_ASSERT_TRUE(m.update(3, 1000));  // first reading after power-up
}

void test_rearms_after_the_battery_recovers() {
  // E.g. the battery was charged: a later drop alarms straight away.
  BatteryMonitor m(LOW_PCT, CLEAR_PCT, REPEAT_MS);
  TEST_ASSERT_TRUE(m.update(9, 0));
  TEST_ASSERT_FALSE(m.update(15, 1000));  // recovered: cleared, but no alarm
  TEST_ASSERT_FALSE(m.low());
  TEST_ASSERT_TRUE(m.update(9, 2000));
}

void test_repeat_works_across_millis_wraparound() {
  BatteryMonitor m(LOW_PCT, CLEAR_PCT, REPEAT_MS);
  const uint32_t start = 0xFFFFFFFFu - 1000;
  TEST_ASSERT_TRUE(m.update(9, start));
  TEST_ASSERT_FALSE(m.update(9, start + 5000));  // wrapped past 0
  TEST_ASSERT_TRUE(m.update(9, start + REPEAT_MS));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_percent_is_clamped_at_both_ends);
  RUN_TEST(test_percent_hits_the_curve_points);
  RUN_TEST(test_percent_interpolates_between_points);
  RUN_TEST(test_percent_never_goes_down_as_voltage_rises);
  RUN_TEST(test_pulses_round_up_in_25_percent_steps);
  RUN_TEST(test_a_healthy_battery_gives_no_alarm);
  RUN_TEST(test_dropping_below_the_threshold_alarms_once);
  RUN_TEST(test_alarm_repeats_while_still_low);
  RUN_TEST(test_a_late_check_still_repeats_and_restarts_the_interval);
  RUN_TEST(test_noise_around_the_threshold_does_not_retrigger);
  RUN_TEST(test_already_low_at_boot_alarms);
  RUN_TEST(test_rearms_after_the_battery_recovers);
  RUN_TEST(test_repeat_works_across_millis_wraparound);
  return UNITY_END();
}
