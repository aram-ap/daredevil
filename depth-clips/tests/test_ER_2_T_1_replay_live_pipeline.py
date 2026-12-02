"""ER-2-T-1 tests: replay a recorded clip through the live pipeline.

Task file: docs/tasks/sprint-4/ER-2-T-1.md. Every test docstring starts with the task id and names
the acceptance criterion it covers. Synthetic frames only: no camera, no clip files.
"""
import numpy as np
import pytest

import clip_tools as ct
import replay_live_pipeline as rp
from run_daredevil import dist_to_pwm

H, W, SCALE = 480, 640, 0.001          # frame size and meters per raw unit
META = {"depth_scale": SCALE, "fx": 385.0, "fy": 382.0, "ppx": 320.0, "ppy": 240.0}


def save_clip(tmp_path, n=5, wall_m=1.2, accel=None):
    """Save a clip of n identical frames: a wall in the left third, nothing elsewhere."""
    frame = np.zeros((H, W), np.uint16)
    frame[:, :200] = int(wall_m / SCALE)
    depth = np.tile(frame, (n, 1, 1))
    if accel is None:
        accel = np.full((n, 3), np.nan, np.float32)          # NaN = clip recorded without an IMU
    path = str(tmp_path / "clip.npz")
    ct.save_npz(path, depth, np.arange(n) * 33.3, accel, META)
    return path


def test_ER_2_T_1_left_wall_is_confirmed_on_the_third_frame_only_in_left(tmp_path):
    """ER-2-T-1 criterion 1: left reads inf for 2 frames, then the wall distance; the others stay inf."""
    rows = rp.replay_clip(save_clip(tmp_path, wall_m=1.2))
    assert [r["zones"]["left"] for r in rows[:2]] == [np.inf, np.inf]
    assert rows[2]["zones"]["left"] == pytest.approx(1.2, abs=0.05)
    assert all(r["zones"]["center"] == np.inf and r["zones"]["right"] == np.inf for r in rows)


def test_ER_2_T_1_pwm_is_dist_to_pwm_of_each_zone(tmp_path):
    """ER-2-T-1 criterion 2: pwm equals dist_to_pwm; a clear zone is 0 and a nearer wall is stronger."""
    near = rp.replay_clip(save_clip(tmp_path, wall_m=0.8))[-1]
    far = rp.replay_clip(save_clip(tmp_path, wall_m=1.6))[-1]
    for z in rp.ZONES:
        assert near["pwm"][z] == dist_to_pwm(near["zones"][z])
    assert near["pwm"]["center"] == 0 and near["pwm"]["right"] == 0
    assert near["pwm"]["left"] > far["pwm"]["left"] > 0


def test_ER_2_T_1_pitch_is_zero_without_imu_and_30_for_a_30_degree_sample(tmp_path):
    """ER-2-T-1 criterion 3: no IMU -> 0.0; a sample tilted 30 degrees -> 30.0."""
    assert rp.replay_clip(save_clip(tmp_path))[0]["pitch_deg"] == 0.0
    tilt = np.radians(30)
    accel = np.tile(np.array([0.0, 9.8 * np.cos(tilt), -9.8 * np.sin(tilt)], np.float32), (5, 1))
    assert rp.replay_clip(save_clip(tmp_path, accel=accel))[0]["pitch_deg"] == pytest.approx(30.0, abs=0.01)


def test_ER_2_T_1_summarize_reports_each_zone(tmp_path):
    """ER-2-T-1 criterion 4: frames, and per zone active_pct, nearest_m, max_pwm (None if never active)."""
    s = rp.summarize(rp.replay_clip(save_clip(tmp_path, n=5, wall_m=1.2)))
    assert s["frames"] == 5
    left = s["zones"]["left"]
    assert left["active_pct"] == pytest.approx(60.0)       # confirmed on frames 3, 4, 5 of 5
    assert left["nearest_m"] == pytest.approx(1.2, abs=0.05)
    assert left["max_pwm"] > 0
    assert s["zones"]["right"] == {"active_pct": 0.0, "nearest_m": None, "max_pwm": 0}


def test_ER_2_T_1_command_prints_one_line_per_zone(tmp_path, capsys):
    """ER-2-T-1 criterion 5: the command prints left, center and right lines and returns normally."""
    rp.main([save_clip(tmp_path)])
    out = capsys.readouterr().out
    assert all(f"  {z} " in out for z in rp.ZONES)
