"""ER-2-T-2 tests: the live code path still works after the comparison tool was removed.

Task file: docs/tasks/sprint-4/ER-2-T-2.md. Every test docstring starts with the task id and names
the acceptance criterion it covers. No camera, no bracelets, no clip files.
"""
import subprocess
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]


def test_ER_2_T_2_comparison_tool_is_gone_and_nothing_mentions_it():
    """ER-2-T-2 criterion 1: files deleted; no .py or .md outside docs/tasks mentions compare_pipelines."""
    assert not (REPO / "depth-zones" / "compare_pipelines.py").exists()
    assert not (REPO / "depth-zones" / "tests" / "test_ER_1_T_2_compare_pipelines.py").exists()
    tracked = subprocess.run(["git", "ls-files", "*.py", "*.md"], cwd=REPO, capture_output=True,
                             text=True, check=True).stdout.splitlines()
    this_file = Path(__file__).relative_to(REPO).as_posix()
    for name in tracked:
        if name.startswith("docs/tasks/") or name == this_file:
            continue
        assert "compare_pipelines" not in (REPO / name).read_text(errors="ignore"), name


def test_ER_2_T_2_live_script_imports_without_camera():
    """ER-2-T-2 criterion 2: the live script imports with no camera (pyrealsense2 is only loaded when it runs)."""
    import run_daredevil_haptics  # noqa: F401  (the import itself is the test)


def test_ER_2_T_2_zone_strengths_become_motor_vectors():
    """ER-2-T-2 criterion 3: left drives motors 0,1 of the left bracelet; center drives 2,3 of both."""
    from run_daredevil_haptics import bracelet_motors
    side = bracelet_motors({"left": 100, "center": 0, "right": 0})
    assert side["left"] == [255, 255, 0, 0] and side["right"] == [0, 0, 0, 0]
    ahead = bracelet_motors({"left": 0, "center": 100, "right": 0})
    assert ahead["left"] == [0, 0, 255, 255] and ahead["right"] == [0, 0, 255, 255]


def test_ER_2_T_2_left_wall_reaches_only_the_left_bracelet():
    """ER-2-T-2 criterion 4: wall in the left third -> pipeline -> dist_to_pwm -> bracelet motors."""
    from backup_zone_depth import ZoneDepthPipeline
    from run_daredevil import dist_to_pwm
    from run_daredevil_haptics import bracelet_motors

    pipeline = ZoneDepthPipeline(width=640, height=480, cam_height_m=1.35, confirm_frames=3)
    frame = np.zeros((480, 640), np.float32)
    frame[:, :200] = 1.0                                   # wall 1 m away, left third only
    for _ in range(3):                                     # 3 frames so the obstacle is confirmed
        _, _, confirmed = pipeline.process_frame(frame)
    motors = bracelet_motors({z: dist_to_pwm(d) for z, d in confirmed.items()})
    assert motors["left"][0] > 0 and motors["left"][1] > 0
    assert motors["right"] == [0, 0, 0, 0]
