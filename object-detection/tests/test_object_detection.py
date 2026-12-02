import numpy as np

import object_detection


def test_OA_3_T_1_process_depth_frame_reports_nearest_distance_per_zone():
    frame = np.full(
        (object_detection.FRAME_HEIGHT, object_detection.FRAME_WIDTH),
        4.0,
        dtype=np.float32,
    )
    frame[100:300, :object_detection.LEFT_ZONE_END] = 1.2
    frame[100:300,
          object_detection.LEFT_ZONE_END:object_detection.RIGHT_ZONE_START] = 1.8
    frame[100:300, object_detection.RIGHT_ZONE_START:] = 2.4

    distances, valid_mask = object_detection.process_depth_frame(frame)

    assert distances == {"Left": 1.2, "Center": 1.8, "Right": 2.4}
    assert valid_mask.shape == frame.shape
    assert not valid_mask[object_detection.CROP_Y_END:].any()


def test_OA_3_T_1_process_depth_frame_ignores_out_of_range_and_floor_rows():
    frame = np.zeros(
        (object_detection.FRAME_HEIGHT, object_detection.FRAME_WIDTH),
        dtype=np.float32,
    )
    frame[100, 100] = 0.2
    frame[100, 300] = 2.0
    frame[100, 500] = 4.0

    distances, valid_mask = object_detection.process_depth_frame(frame)

    assert distances == {"Left": None, "Center": 2.0, "Right": None}
    assert valid_mask[100, 300]
    assert not valid_mask[100, 100]
    assert not valid_mask[100, 500]


def test_OA_3_T_1_calculate_vibration_intensity_clamps_endpoints_and_clear_values():
    assert object_detection.calculate_vibration_intensity(None) == 0
    assert object_detection.calculate_vibration_intensity(0.5) == 255
    assert object_detection.calculate_vibration_intensity(3.0) == 50
    assert object_detection.calculate_vibration_intensity(0.1) == 255
    assert object_detection.calculate_vibration_intensity(4.0) == 0

