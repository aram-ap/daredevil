---
id: ER-1-T-3
story: ER-1
sprint: 4
assignee: Aram Aprahamian
estimate_hours: 2
---

# Turn obstacle distance into bracelet strength along an S-shaped curve so every obstacle in range can be felt

## Description
Serves ER-1 (obstacles within 0.5–3 m reliably trigger an alert). `dist_to_pwm` in `depth-zones/run_daredevil.py` turns each zone's confirmed distance into a motor strength (0–100 %), and the live script `run_daredevil_haptics.py` sends that strength to the bracelets. It used to fall in a straight line from 100 % at 0.35 m to 0 % at 2.0 m, so an obstacle near the far end gave a buzz too weak to feel, and a missing reading (`None`) crashed it. The new curve is S-shaped (logistic) over the same range. It never drops below a 20 % floor while an obstacle is in range, changes fastest around 0.9 m where the wearer most needs to notice it getting closer, and gives 0 % when there is no reading.
Implemented and merged in commit `1679c3b` (PR #42). This task file records the work and maps each criterion to its existing test.
Out of scope: obstacles between 2.0 and 3 m. They still give 0 % because `max_alert_m` defaults to 2.0. Also out of scope: tuning `mid_m`, `steepness` and `floor_pct` with a wearer (the current values are guesses), the zone pipeline that produces the distances (`ZoneDepthPipeline`), and the external `haptic_map` module, which still replaces this curve when it is installed.

## Specs
- `dist_to_pwm(dist_m, max_alert_m=2.0, min_alert_m=0.35, mid_m=0.9, steepness=6.0, floor_pct=20)` in `depth-zones/run_daredevil.py` returns an `int` from 0 to 100:
  - `100` at `min_alert_m` or closer;
  - `0` beyond `max_alert_m`, or for `inf`, `NaN` or `None`;
  - in between, a decreasing sigmoid `1 / (1 + exp(steepness * (d - mid_m)))` centered on `mid_m`, rescaled to exactly `100` at `min_alert_m` and `floor_pct` at `max_alert_m`.
- `mid_m`, `steepness` (1/m) and `floor_pct` are arguments, so they can be tuned without changing the code.
- The `run_daredevil_haptics.py` docstring describes the new curve.
- New test file `depth-zones/test_dist_to_pwm.py`.

## Requirements
- Only `numpy` and the Python standard library. No new dependencies, no camera, no bracelets.
- Callers of `dist_to_pwm` (`run_daredevil.py`, `run_daredevil_haptics.py`) do not change.
- Tests: `cd depth-zones && python3 -m pytest -q test_dist_to_pwm.py` (14 passing). Existing tests keep passing.

## Acceptance criteria
1. A distance of 0, 0.2 or 0.35 m gives full strength (`test_full_strength_at_or_inside_near_limit`).
2. A distance beyond 2.0 m, `inf`, `NaN` or `None` gives 0 and does not crash (`test_off_beyond_far_limit_or_no_reading`).
3. Any obstacle in range is strong enough to feel: 2.0 m and 1.99 m both give the 20 % floor (`test_floor_just_inside_far_limit`).
4. Strength never goes up as the obstacle moves farther away (`test_never_increases_with_distance`).
5. The curve is S-shaped: it changes fastest within 0.1 m of 0.9 m and is flatter near both ends (`test_steepest_change_near_midpoint`, `test_is_s_shaped_not_linear`).
6. Changing `mid_m` or `floor_pct` changes the output (`test_parameters_are_tunable`).
