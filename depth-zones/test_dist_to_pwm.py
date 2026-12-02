import numpy as np
import pytest

from run_daredevil import dist_to_pwm


@pytest.mark.parametrize("d", [0.0, 0.2, 0.35])
def test_full_strength_at_or_inside_near_limit(d):
    assert dist_to_pwm(d) == 100


@pytest.mark.parametrize("d", [2.01, 3.0, 10.0, np.inf, np.nan, None])
def test_off_beyond_far_limit_or_no_reading(d):
    assert dist_to_pwm(d) == 0


def test_floor_just_inside_far_limit():
    assert dist_to_pwm(2.0) == 20
    assert dist_to_pwm(1.99) == 20


def test_never_increases_with_distance():
    values = [dist_to_pwm(d) for d in np.linspace(0.0, 2.5, 251)]
    assert all(a >= b for a, b in zip(values, values[1:]))


def test_steepest_change_near_midpoint():
    # Outputs are whole percent, so compare drops over 20 cm windows to avoid rounding ties.
    centres = np.arange(0.5, 1.81, 0.05)
    drops = [dist_to_pwm(c - 0.1) - dist_to_pwm(c + 0.1) for c in centres]
    steepest = centres[int(np.argmax(drops))]
    assert abs(steepest - 0.9) <= 0.1


def test_is_s_shaped_not_linear():
    # flat near both ends, steep in the middle
    near_drop = dist_to_pwm(0.4) - dist_to_pwm(0.6)
    mid_drop = dist_to_pwm(0.8) - dist_to_pwm(1.0)
    far_drop = dist_to_pwm(1.6) - dist_to_pwm(1.8)
    assert mid_drop > near_drop and mid_drop > far_drop


def test_parameters_are_tunable():
    assert dist_to_pwm(1.0, mid_m=1.5) > dist_to_pwm(1.0)
    assert dist_to_pwm(1.9, floor_pct=35) == 35
