// PressFilter: one physical press = one accepted press. Bounce (extra
// interrupts within the lockout) is ignored. Hardware-free: main.cpp feeds it
// the time whenever the button interrupt fired and the pin is still LOW.

#include <unity.h>

#include "button.h"

void setUp() {}
void tearDown() {}

static const uint32_t LOCKOUT_MS = 250;

void test_first_press_is_accepted_even_at_time_zero() {
  PressFilter f(LOCKOUT_MS);
  TEST_ASSERT_TRUE(f.accept(0));
}

void test_bounce_within_the_lockout_is_ignored() {
  PressFilter f(LOCKOUT_MS);
  TEST_ASSERT_TRUE(f.accept(1000));
  TEST_ASSERT_FALSE(f.accept(1002));
  TEST_ASSERT_FALSE(f.accept(1010));
  TEST_ASSERT_FALSE(f.accept(1000 + LOCKOUT_MS - 1));
}

void test_a_new_press_after_the_lockout_is_accepted() {
  PressFilter f(LOCKOUT_MS);
  TEST_ASSERT_TRUE(f.accept(1000));
  TEST_ASSERT_TRUE(f.accept(1000 + LOCKOUT_MS));
}

void test_lockout_counts_from_the_last_accepted_press_not_from_bounces() {
  PressFilter f(LOCKOUT_MS);
  TEST_ASSERT_TRUE(f.accept(1000));
  TEST_ASSERT_FALSE(f.accept(1200));  // ignored, so it doesn't extend the lockout
  TEST_ASSERT_TRUE(f.accept(1250));
}

void test_works_across_millis_wraparound() {
  PressFilter f(LOCKOUT_MS);
  const uint32_t start = 0xFFFFFFFFu - 100;
  TEST_ASSERT_TRUE(f.accept(start));
  TEST_ASSERT_FALSE(f.accept(start + 120));  // wrapped past 0, still in lockout
  TEST_ASSERT_TRUE(f.accept(start + LOCKOUT_MS));
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_first_press_is_accepted_even_at_time_zero);
  RUN_TEST(test_bounce_within_the_lockout_is_ignored);
  RUN_TEST(test_a_new_press_after_the_lockout_is_accepted);
  RUN_TEST(test_lockout_counts_from_the_last_accepted_press_not_from_bounces);
  RUN_TEST(test_works_across_millis_wraparound);
  return UNITY_END();
}
