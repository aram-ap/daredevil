// Power switch logic, hardware-free:
// - Debouncer: the switch state only changes after the raw input holds steady.
// - PowerMode: switch open = Normal; closed = Standby, then Sleeping (deep
//   sleep) after the grace period, unless a computer is on USB.

#include <unity.h>

#include "debounce.h"
#include "power_mode.h"

void setUp() {}
void tearDown() {}

static const uint32_t STABLE_MS = 50;
static const uint32_t GRACE_MS = 3000;
using Mode = PowerMode::Mode;

// --- Debouncer -------------------------------------------------------------

void test_debouncer_starts_in_the_given_state() {
  Debouncer open(STABLE_MS, false, 0);
  Debouncer closed(STABLE_MS, true, 0);
  TEST_ASSERT_FALSE(open.state());
  TEST_ASSERT_TRUE(closed.state());
}

void test_debouncer_changes_only_after_the_input_holds_steady() {
  Debouncer d(STABLE_MS, false, 0);
  TEST_ASSERT_FALSE(d.update(true, 100));
  TEST_ASSERT_FALSE(d.update(true, 100 + STABLE_MS - 1));
  TEST_ASSERT_FALSE(d.state());
  TEST_ASSERT_TRUE(d.update(true, 100 + STABLE_MS));  // reports the change once
  TEST_ASSERT_TRUE(d.state());
  TEST_ASSERT_FALSE(d.update(true, 100 + STABLE_MS + 1));
}

void test_debouncer_ignores_bounce() {
  Debouncer d(STABLE_MS, false, 0);
  d.update(true, 100);
  d.update(false, 110);  // bounced back: the timer restarts
  d.update(true, 120);
  TEST_ASSERT_FALSE(d.update(true, 100 + STABLE_MS));  // only 30 ms since the last bounce
  TEST_ASSERT_TRUE(d.update(true, 120 + STABLE_MS));
}

void test_debouncer_works_across_millis_wraparound() {
  const uint32_t start = 0xFFFFFFFFu - 10;
  Debouncer d(STABLE_MS, false, start);
  d.update(true, start);
  TEST_ASSERT_FALSE(d.update(true, start + 20));  // wrapped past 0
  TEST_ASSERT_TRUE(d.update(true, start + STABLE_MS));
}

// --- PowerMode -------------------------------------------------------------

void test_switch_open_is_normal() {
  PowerMode p(GRACE_MS);
  TEST_ASSERT_EQUAL(Mode::Normal, p.mode());
  TEST_ASSERT_EQUAL(Mode::Normal, p.update(0, false, false));
  TEST_ASSERT_EQUAL(Mode::Normal, p.update(10000, false, true));
}

void test_switch_closed_without_usb_sleeps_after_the_grace_period() {
  PowerMode p(GRACE_MS);
  TEST_ASSERT_EQUAL(Mode::Standby, p.update(1000, true, false));
  TEST_ASSERT_EQUAL(Mode::Standby, p.update(1000 + GRACE_MS - 1, true, false));
  TEST_ASSERT_EQUAL(Mode::Sleeping, p.update(1000 + GRACE_MS, true, false));
}

void test_switch_closed_with_usb_stays_in_standby() {
  PowerMode p(GRACE_MS);
  for (uint32_t t = 0; t <= 4 * GRACE_MS; t += 500) {
    TEST_ASSERT_EQUAL(Mode::Standby, p.update(t, true, true));
  }
}

void test_usb_seen_during_the_grace_period_restarts_it() {
  PowerMode p(GRACE_MS);
  p.update(0, true, false);
  p.update(2000, true, true);  // computer seen: grace period cancelled
  TEST_ASSERT_EQUAL(Mode::Standby, p.update(2500, true, false));  // starts again here
  TEST_ASSERT_EQUAL(Mode::Standby, p.update(2500 + GRACE_MS - 1, true, false));
  TEST_ASSERT_EQUAL(Mode::Sleeping, p.update(2500 + GRACE_MS, true, false));
}

void test_opening_the_switch_during_the_grace_period_cancels_sleep() {
  PowerMode p(GRACE_MS);
  p.update(0, true, false);
  TEST_ASSERT_EQUAL(Mode::Normal, p.update(1000, false, false));
  TEST_ASSERT_EQUAL(Mode::Standby, p.update(5000, true, false));  // a fresh grace period
  TEST_ASSERT_EQUAL(Mode::Standby, p.update(5000 + GRACE_MS - 1, true, false));
}

void test_grace_period_works_across_millis_wraparound() {
  PowerMode p(GRACE_MS);
  const uint32_t start = 0xFFFFFFFFu - 1000;
  p.update(start, true, false);
  TEST_ASSERT_EQUAL(Mode::Standby, p.update(start + 2000, true, false));  // wrapped past 0
  TEST_ASSERT_EQUAL(Mode::Sleeping, p.update(start + GRACE_MS, true, false));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_debouncer_starts_in_the_given_state);
  RUN_TEST(test_debouncer_changes_only_after_the_input_holds_steady);
  RUN_TEST(test_debouncer_ignores_bounce);
  RUN_TEST(test_debouncer_works_across_millis_wraparound);
  RUN_TEST(test_switch_open_is_normal);
  RUN_TEST(test_switch_closed_without_usb_sleeps_after_the_grace_period);
  RUN_TEST(test_switch_closed_with_usb_stays_in_standby);
  RUN_TEST(test_usb_seen_during_the_grace_period_restarts_it);
  RUN_TEST(test_opening_the_switch_during_the_grace_period_cancels_sleep);
  RUN_TEST(test_grace_period_works_across_millis_wraparound);
  return UNITY_END();
}
