import numpy as np

import yolo_object


def test_OA_3_T_1_get_zone_uses_boundaries():
    assert yolo_object.get_zone(yolo_object.LEFT_ZONE_END - 1) == "Left"
    assert yolo_object.get_zone(yolo_object.LEFT_ZONE_END) == "Center"
    assert yolo_object.get_zone(yolo_object.RIGHT_ZONE_START - 1) == "Center"
    assert yolo_object.get_zone(yolo_object.RIGHT_ZONE_START) == "Right"


def test_OA_3_T_1_sample_depth_at_box_uses_median_of_valid_patch():
    depth = np.zeros((yolo_object.FRAME_HEIGHT, yolo_object.FRAME_WIDTH),
                     dtype=np.float32)
    cx, cy = 320, 200
    depth[cy - 5:cy + 6, cx - 5:cx + 6] = 1.0
    depth[cy, cx] = 2.0

    result = yolo_object.sample_depth_at_box(depth, 300, 180, 340, 220)

    assert result == 1.0


def test_OA_3_T_1_sample_depth_at_box_returns_none_for_no_valid_pixels():
    depth = np.zeros((yolo_object.FRAME_HEIGHT, yolo_object.FRAME_WIDTH),
                     dtype=np.float32)

    assert yolo_object.sample_depth_at_box(depth, 300, 180, 340, 220) is None


def test_OA_3_T_1_calculate_vibration_intensity_matches_distance_range():
    assert yolo_object.calculate_vibration_intensity(None) == 0
    assert yolo_object.calculate_vibration_intensity(0.3) == 255
    assert yolo_object.calculate_vibration_intensity(3.0) == 50
    assert yolo_object.calculate_vibration_intensity(1.65) == 152


def test_OA_3_T_1_draw_overlay_preserves_frame_shape_and_output_copy():
    frame = np.zeros((yolo_object.FRAME_HEIGHT, yolo_object.FRAME_WIDTH, 3),
                     dtype=np.uint8)
    detections = [{
        "box": (50, 60, 100, 120),
        "label": "person",
        "conf": 0.9,
        "depth_m": 1.25,
        "zone": "Left",
    }]

    result = yolo_object.draw_overlay(
        frame,
        detections,
        {"Left": 200, "Center": 100, "Right": 0},
    )

    assert result.shape == frame.shape
    assert result is not frame
    assert np.any(result != 0)
