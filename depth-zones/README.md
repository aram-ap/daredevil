# depth-zones: from a depth frame to bracelet vibration (Project Daredevil)

Turns a RealSense depth frame into "how close is the nearest obstacle on my left / ahead /
right" and then into vibration strengths for the two bracelets.

## The live path (what runs on the Jetson)

`tools/start_haptics.sh` starts `run_daredevil_haptics.py`, which, for every frame:

1. `obstacle_filter.py` removes the floor (using the camera tilt from the IMU), keeps walls,
   and ignores the user's own hand and cane.
2. `backup_zone_depth.py` splits the cleaned frame into left / center / right, takes the
   nearest distance in each, and only reports an obstacle after 3 frames in a row.
3. `run_daredevil.py: dist_to_pwm()` turns each distance into a strength, 0 to 100 %
   (off beyond 2.0 m, full at 0.35 m or closer).
4. `run_daredevil_haptics.py` sends those strengths to the bracelets over Wi-Fi
   (`source/jetson/daredevil_link`).

`run_daredevil.py` runs steps 1 to 3 on their own and prints the result (add `--mock` to
run without a camera).

## Other files

| File | What it is |
| --- | --- |
| `zone_depth.py` | Two small zone helpers written for the OA-2 tasks (`extract_filtered_zone_distances`, `DirectionalZoneConfirm`). Not used by the live path |
| `test_dist_to_pwm.py`, `tests/` | Unit tests on synthetic frames; no camera needed |

## Run without hardware
```bash
cd depth-zones
python3 run_daredevil.py --mock            # five simulated scenarios
python3 -m pytest -q
```

To replay a recorded clip through the live path, see `depth-clips/replay_live_pipeline.py`.
