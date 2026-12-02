---
id: ER-2-T-1
story: ER-2
sprint: 4
assignee: Chad Helminiak
estimate_hours: 3
---

# Replay a recorded depth clip through the live pipeline and report what the bracelets would get

## Description
Serves ER-2 (check the system in real places; task 11.1 recorded clips in two places). The live system turns each depth frame into three zone distances with `ZoneDepthPipeline` (`depth-zones/backup_zone_depth.py`) and turns each distance into a vibration strength with `dist_to_pwm` (`depth-zones/run_daredevil.py`). Today that only runs with the camera attached. This task adds one small script that feeds a recorded `.npz` clip (from `depth-clips/clip_tools.py`) through those same two functions, so anyone can see on a laptop what the left, center and right bracelet strengths would have been.
Out of scope: recording clips, sending anything to the bracelets, changing `ZoneDepthPipeline` or `dist_to_pwm`, and reading `.bag` or `.db3` files.

## Specs
- New file `depth-clips/replay_live_pipeline.py`.
- `replay_clip(path, cam_height_m=1.35)` reads an `.npz` clip and runs every frame through `ZoneDepthPipeline` (built from the clip's `fy` and `ppy`, `confirm_frames=3`, as in `run_daredevil_haptics.py`). It returns one dict per frame: `{"t_ms": float, "pitch_deg": float, "zones": {"left": m, "center": m, "right": m}, "pwm": {"left": 0-100, "center": 0-100, "right": 0-100}}`.
  - `zones` holds the confirmed distance in meters, `inf` meaning clear. `pwm` is `dist_to_pwm` of that distance.
  - `pitch_deg` is `degrees(arctan2(-az, hypot(ax, ay)))` from the frame's accelerometer sample, the same formula as the live loop. A frame with no IMU sample (NaN) uses `0.0`.
- `summarize(rows)` returns `{"frames": int, "zones": {"left": {...}, "center": {...}, "right": {...}}}` where each zone has `active_pct` (percent of frames with `pwm > 0`), `nearest_m` (smallest confirmed distance, `None` if never active) and `max_pwm`.
- `python depth-clips/replay_live_pipeline.py <clip.npz> [--cam-height-m H]` prints one line per zone with those three numbers and exits with status 0.

## Requirements
- Only `numpy` and the Python standard library, plus the existing `clip_tools.py`, `backup_zone_depth.py` and `run_daredevil.py`. No new dependencies, no camera, no RealSense SDK.
- No existing file changes.
- Tests use synthetic frames, so no clip files are needed. Existing tests keep passing.

## Acceptance criteria
1. A wall in the left third of the frame gives a `left` distance of `inf` for the first two frames and the wall's distance from the third frame on, while `center` and `right` stay `inf`.
2. `pwm` for each zone equals `dist_to_pwm` of that zone's distance, so a clear zone is `0` and a nearer wall gives a larger `pwm` than a farther one.
3. `pitch_deg` is `0.0` for a clip with no IMU, and a clip with an accelerometer sample tilted 30 degrees gives `30.0` (within 0.01).
4. `summarize` reports `frames`, and for each zone `active_pct`, `nearest_m` and `max_pwm`, with `nearest_m` equal to `None` for a zone that never saw an obstacle.
5. The command line prints one line for each of `left`, `center` and `right` and exits with status 0 on a saved clip.
