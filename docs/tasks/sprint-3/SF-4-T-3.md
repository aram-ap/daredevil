---
id: SF-4-WR-2
story: SF-4
sprint: 3
assignee: Aram Aprahamian
estimate_hours: 4
---

# Warn by battery percent and report charge level on a button press

## Description
Serves SF-4 (distinct warning when battery is low or the wireless link drops, so silence is not mistaken for a clear path). The bracelet turns its battery voltage into a charge percentage. Below 10% it plays one 2 s pulse, then repeats the pulse every 5 minutes for as long as the battery stays low, so a wearer who missed the first warning still gets one. Pressing the momentary button on the wrist PCB pulses the motors 1 to 4 times to show the charge level in 25% steps.
This replaces the fixed-voltage, warn-once behavior of SF-4-T-2.
Out of scope: the power switch and low-power mode (a separate task), reporting battery level to the Jetson, and calibrating the voltage curve against a multimeter (the curve is a rough LiPo resting-voltage curve for now).

## Specs
- `source/esp32/include/battery_level.h`:
  - `battery::percentFromMv(mv)` returns 0..100. It interpolates linearly over a LiPo curve from 3300 mV = 0% to 4200 mV = 100%, clamps outside that range, and never decreases as the voltage rises.
  - `battery::pulsesForPercent(pct)` returns 1 for 0–25%, 2 for 26–50%, 3 for 51–75% and 4 for 76–100%.
- `source/esp32/include/battery_monitor.h`: `BatteryMonitor(lowPct, clearPct, repeatMs)` with `update(pct, nowMs) -> bool` and `low()`.
  - `update` returns `true` when a reading first falls below `lowPct`, then again each time `repeatMs` has passed since the last `true` while the battery is still low. A late check fires, and the next interval counts from it.
  - Once low, a reading at or above `clearPct` re-arms the monitor without firing (hysteresis). Unsigned math keeps the timing correct across `millis()` wraparound.
- `source/esp32/include/button.h`: `PressFilter(lockoutMs)` with `accept(nowMs) -> bool`. The first press is accepted, including at time 0. Any press less than `lockoutMs` after the last accepted press is rejected, and a rejected press does not extend the lockout. Correct across wraparound.
- `source/esp32/include/patterns.h`:
  - `LOW_BATTERY` is one 2000 ms step at strength 179 on every motor, played once.
  - New ids `BATTERY_LEVEL_1 = 3` to `BATTERY_LEVEL_4 = 6` (`COUNT = 7`) share one pulse (200 ms at 179, then 300 ms off) and repeat it 1 to 4 times.
  - `patterns::batteryLevel(pulses)` returns the matching id, clamping the count to 1..4. Ids 0–2 are unchanged.
- `source/esp32/include/config.h`: `BATTERY_LOW_PCT 10`, `BATTERY_CLEAR_PCT 15` and `BATTERY_ALARM_REPEAT_MS` (5 minutes) replace `BATTERY_LOW_MV` and `BATTERY_CLEAR_MV`. `BUTTON_PIN 6` (D4: SW1 to GND with the R5 10k pull-up, LOW = pressed) and `BUTTON_LOCKOUT_MS 250` are added. The firmware version is 0.5.
- `source/esp32/src/main.cpp`:
  - Every `BATTERY_CHECK_MS`, `readBatteryMv()` averages `BATTERY_SAMPLES` readings of D0 and doubles the result for the divider. The value goes through `percentFromMv` to `BatteryMonitor`, and `patterns::LOW_BATTERY` plays on `true`.
  - A falling-edge interrupt on `BUTTON_PIN` only sets a flag. In the loop, if the pin is still LOW and `PressFilter` accepts the press, the bracelet takes a fresh battery reading and plays `batteryLevel(pulsesForPercent(pct))`.
- Jetson: `protocol.PATTERNS` gains `battery_level_1` to `battery_level_4` (ids 3–6), so `Bracelet.play_pattern` and `examples/play_pattern.py` accept them.
- Edge cases:
  - A battery already low at power-up alarms on the first check.
  - With USB plugged in, the charger raises the reading, so the percentage reads high while charging.
  - A press while a pattern plays replaces that pattern, like every other pattern.

## Requirements
- `battery_level.h`, `battery_monitor.h`, `button.h` and `patterns.h` have no hardware calls, so they run in `pio test -e native`.
- Thresholds, timings and pins live in `config.h` only.
- Pattern ids are the same in `patterns.h` and `protocol.py`.
- Both firmware images build (`pio run -e left -e right`). Existing firmware and Python tests keep passing.

## Acceptance criteria
1. `percentFromMv` clamps at 0% and 100%, hits the curve points, interpolates between them, and never decreases as the voltage rises (`test_battery`: `test_percent_is_clamped_at_both_ends`, `test_percent_hits_the_curve_points`, `test_percent_interpolates_between_points`, `test_percent_never_goes_down_as_voltage_rises`).
2. `pulsesForPercent` gives 1, 2, 3 or 4 pulses with boundaries at 25, 50 and 75% (`test_pulses_round_up_in_25_percent_steps`).
3. A healthy battery gives no alarm, a drop below `lowPct` alarms once, and a battery already low at boot alarms (`test_a_healthy_battery_gives_no_alarm`, `test_dropping_below_the_threshold_alarms_once`, `test_already_low_at_boot_alarms`).
4. While low, the alarm repeats every `repeatMs` and not before. A late check still fires and restarts the interval. Timing holds across `millis()` wraparound (`test_alarm_repeats_while_still_low`, `test_a_late_check_still_repeats_and_restarts_the_interval`, `test_repeat_works_across_millis_wraparound`).
5. Readings that wobble below `clearPct` do not retrigger, and a reading at or above `clearPct` re-arms the alarm (`test_noise_around_the_threshold_does_not_retrigger`, `test_rearms_after_the_battery_recovers`).
6. `PressFilter` accepts the first press, rejects bounce within the lockout, counts the lockout from the last accepted press, and works across wraparound (`test_button`: `test_first_press_is_accepted_even_at_time_zero`, `test_bounce_within_the_lockout_is_ignored`, `test_a_new_press_after_the_lockout_is_accepted`, `test_lockout_counts_from_the_last_accepted_press_not_from_bounces`, `test_works_across_millis_wraparound`).
7. The battery-level patterns pulse 1 to 4 times, take ids 3–6 after the existing ones, clamp out-of-range counts, and the four-pulse pattern lasts 2 s. Every built-in pattern is still playable (`test_patterns`: `test_battery_level_patterns_pulse_1_to_4_times`, `test_battery_level_ids_follow_the_existing_ones`, `test_battery_level_clamps_out_of_range_counts`, `test_four_battery_pulses_play_for_two_seconds`, `test_built_in_patterns_are_playable`).
8. Pattern ids match between firmware and Python, and id 7 is rejected as unknown (`test_controller`: `test_pattern_ids_match_the_python_side`, `test_play_pattern_with_unknown_id_is_rejected`; `test_bracelet.py`: `test_pattern_ids_match_the_firmware`, `test_play_pattern_rejects_unknown_ids_and_sends_nothing`).
9. On the wrist PCB, a button press gives the expected number of pulses for the battery voltage measured with a meter. With `BATTERY_LOW_PCT` raised for the test, the 2 s alarm is felt and repeats (checked by hand).
