---
id: OA-3-T-1
story: OA-3
sprint: 4
assignee: Kaleb Kasparian
estimate_hours: 3
---

# Create pytest scripts for object detection

## Description
Serves OA-3 (create test scripts for the object-detection implementation). This task adds focused pytest coverage for the SQLite event logger and the two object-detection pipelines. It verifies pure depth, zone, vibration, YOLO, overlay, and database behavior without a camera or live YOLO model.

Hardware execution, RealSense streaming, YOLO model downloads, Flask server lifetime, and external motor control are out of scope.

## Specs
- Add `object-detection/conftest.py` so tests can import modules from `object-detection/` regardless of the pytest working directory.
- Add `object-detection/tests/test_database_logger.py` covering `init_db`, `log_obstacle_event`, and `log_yolo_event`.
- Add `object-detection/tests/test_object_detection.py` covering `process_depth_frame` and `calculate_vibration_intensity`.
- Add `object-detection/tests/test_yolo_object.py` covering `get_zone`, `sample_depth_at_box`, `calculate_vibration_intensity`, and `draw_overlay`.
- Add repository-level `pytest.ini` that discovers the Python test suites and uses `-ra` for concise test reporting.
- Database tests use temporary SQLite files and do not modify `daredevil_object_log.db`.
- Optional runtime dependencies such as OpenCV, Flask, RealSense, and ultralytics are not required for the pure helper tests.
- Remove unused imports found in the object-detection scripts only when they are not needed by the tested behavior.

## Requirements
- Use pytest and NumPy/OpenCV only for tests that need those packages.
- Do not start a camera loop, download a YOLO model, start the web server, or write to the checked-in SQLite database.
- Keep existing object-detection behavior unchanged apart from verified unused-import cleanup.
- The focused test command is:

  `python -m pytest -q object-detection/tests`

- Existing repository tests must keep passing.

## Acceptance criteria
1. `test_database_logger.py` verifies that `init_db` creates `obstacle_logs` and `yolo_logs`, obstacle readings are rounded and inserted, YOLO confidence/distance values are rounded, and `None` distances remain SQL `NULL`.
2. `test_object_detection.py` verifies left, center, and right depth zones report their nearest valid distance, out-of-range readings and the floor crop are rejected, `None` is returned for empty zones, and vibration intensity is clear and clamped at the expected endpoints.
3. `test_yolo_object.py` verifies zone boundaries return the correct names, depth sampling returns the median valid patch value or `None`, the YOLO vibration mapping matches the 0.3–3.0 m range, and `draw_overlay` preserves the frame shape and mutates an independently copied output frame.
4. The object-detection test directory passes with no RealSense or YOLO hardware and reports 11 passing tests.
5. Running the repository pytest configuration discovers the object-detection tests alongside the other sprint test suites.
