---
id: ER-2-T-2
story: ER-2
sprint: 4
assignee: Chad Helminiak
estimate_hours: 2
---

# Remove the one-off pipeline comparison tool and guard the live code path with a test

## Description
Serves ER-2 (check the system in real places) and the release goal that the repository holds only code the team can explain. `depth-zones/compare_pipelines.py` was a one-time experiment (task ER-1-T-2, Sprint 3) that ran two zone pipelines side by side on one clip. The live system uses only `ZoneDepthPipeline`, so the tool and its tests are dead code. This task removes them (they stay in git history under the `ER-1-T-2-done` tag) and adds one small test that proves the live path still works after the removal.
Out of scope: `depth-zones/zone_depth.py` and the tests of OA-2-T-1 and OA-2-T-2 that use it (a team decision), and any change to the live files.

## Specs
- Delete `depth-zones/compare_pipelines.py` and `depth-zones/tests/test_ER_1_T_2_compare_pipelines.py`.
- Remove the sentence about `compare_pipelines.py` from `depth-clips/CLIPS.md`.
- Add `depth-zones/tests/test_ER_2_T_2_live_path.py`, which uses no camera and no bracelets:
  - imports `run_daredevil_haptics` (the live script) and calls `bracelet_motors`;
  - sends one synthetic frame with a wall in the left third through `ZoneDepthPipeline` and `dist_to_pwm`, three frames in a row, then through `bracelet_motors`.

## Requirements
- No change to any file the live system runs (`run_daredevil_haptics.py`, `run_daredevil.py`, `backup_zone_depth.py`, `obstacle_filter.py`, `source/`).
- Only `numpy`, `pytest` and the Python standard library in the new test.
- All remaining tests under `depth-zones/` and `depth-clips/` keep passing.

## Acceptance criteria
1. `depth-zones/compare_pipelines.py` and its test file no longer exist, and no `.py` or `.md` file outside `docs/tasks/` mentions `compare_pipelines`.
2. `run_daredevil_haptics` imports with no camera and no `pyrealsense2` installed.
3. `bracelet_motors` turns zone strengths into one 4-motor vector per bracelet: a left-zone strength drives motors 0 and 1 of the left bracelet only, and a center strength drives motors 2 and 3 of both bracelets.
4. A synthetic wall in the left third, run through `ZoneDepthPipeline` for three frames, then `dist_to_pwm` and `bracelet_motors`, gives non-zero outer motors on the left bracelet and an all-zero right bracelet.
