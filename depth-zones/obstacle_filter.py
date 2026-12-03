"""
Filters raw RealSense D435i depth frames (in meters) using IMU pitch to :
1. Remove the ground plane (floor) without cropping the bottom of the image
2. Preserve vertical walls all the way down to the baseboard.
3. Ignore close-range hands/cane handles in the user's 3D "ego-pocket"
4. Optionally mask out white cane / hand detections from YOLO
"""

import numpy as np

class ObstacleDepthFilter:
    def __init__(
        self,
        width: int = 640,
        height: int = 480,
        fy: float = 382.0,
        cy: float = 240.0,
        cam_height_m: float = 1.35,
        floor_clearance_m: float = 0.10,
        ego_dist_m: float = 0.45,
        ego_drop_m: float = 0.05,
    ):

        """
        Parameters:
            width, height: Depth stream resolution (default 640x480)
            fy: Vertical focal length in pixels; scales row offsets into ray angles.
            cy: Vertical principal point in pixels; the image row aligned with the
                camera's optical axis.
            cam_height_m: Approximate height of camera above the floor in meters.
            floor_clearance_m: Height buffer above floor to ignore (0.10m = 10cm)
            ego_dist_m: Distance in front of torso where hands/cane handle are ignored.
            ego_drop_m: Vertical drop below camera where the ego-pocket starts.
        """

        self.width = width
        self.height = height
        self.cam_height_m = cam_height_m
        self.floor_clearance_m = floor_clearance_m
        self.ego_dist_m = ego_dist_m
        self.ego_drop_m = ego_drop_m

        # Convert each image row to its normalized vertical ray coordinate.
        # cy is the optical-axis row; fy converts the pixel offset into a ray slope.
        v_coords = np.arange(height, dtype=np.float32).reshape(-1,1)
        self.v_norm = (v_coords - cy) / fy      # Shape : (H,1)

    def filter_frame(
        self,
        depth_m: np.ndarray,
        pitch_deg: float = 0.0,
        yolo_mask: np.ndarray = None,
        yolo_boxes: list = None,
    ) -> np.ndarray:
        """
        Takes a raw depth map (in meters) and returns a cleaned horizontal distance
        map where floor, hands, and cane pixels are set to 0.0.
        """

        if depth_m.shape != (self.height, self.width):
            raise ValueError(
                f"Expected depth_m shape {(self.height, self.width)}, got {depth_m.shape}"
            )

        # IMU pitch is converted to radians for the rotation below.
        # Positive values mean the camera is tilted downward toward the floor.
        pitch_radians = np.deg2rad(float(pitch_deg))
        cos_pitch = np.cos(pitch_radians)
        sin_pitch = np.sin(pitch_radians)

        # 1. Camera-frame vertical offset Y_c (positive downward)
        # v_norm converts image-row position into a vertical camera-ray direction.
        camera_vertical_offset_m = self.v_norm * depth_m

        # 2. Gravity-aligned vertical drop and true horizontal distance
        # Rotating by pitch maps camera coordinates into ground-aligned coordinates.
        gravity_aligned_drop_m = (
            camera_vertical_offset_m * cos_pitch + depth_m * sin_pitch
        )
        horizontal_distance_m = (
            depth_m * cos_pitch - camera_vertical_offset_m * sin_pitch
        )

        # 3. Wall preservation check: vertical walls have little horizontal change
        # across a 5-pixel vertical step, whereas floors change distance rapidly.
        # Vertical/horizontal change together classify walls before floor filtering.
        comparison_stride_px = 8
        horizontal_change_m = np.zeros_like(horizontal_distance_m)
        vertical_change_m = np.zeros_like(gravity_aligned_drop_m)
        horizontal_change_m[comparison_stride_px:, :] = np.abs(
            horizontal_distance_m[comparison_stride_px:, :]
            - horizontal_distance_m[:-comparison_stride_px, :]
        )
        vertical_change_m[comparison_stride_px:, :] = np.abs(
            gravity_aligned_drop_m[comparison_stride_px:, :]
            - gravity_aligned_drop_m[:-comparison_stride_px, :]
        )
        is_vertical_wall = (
            (vertical_change_m > 0.01)
            & (horizontal_change_m < 0.5 * vertical_change_m)
            & (depth_m > 0)
        )

        # 4. Identify floor pixels : near ground level AND not a vertical wall face
        # floor_threshold is 10 cm below the camera height unless configured otherwise.
        floor_threshold = self.cam_height_m - self.floor_clearance_m
        is_floor = (
            (gravity_aligned_drop_m > floor_threshold) & (~is_vertical_wall)
        )

        # 5. Identify 3D "ego-pocket" (user's own hands / cane handle close to torso)
        # This removes close personal objects, while keeping more distant obstacles.
        is_ego_hand = (
            (horizontal_distance_m > 0)
            & (horizontal_distance_m < self.ego_dist_m)
            & (gravity_aligned_drop_m > self.ego_drop_m)
        )

        # Keep valid obstacle pixels; zero out floor and close hands
        # The result stores horizontal meters, not the camera ray's raw depth.
        valid_obstacle = (depth_m > 0) & (~is_floor) & (~is_ego_hand)
        clean_depth = np.where(
            valid_obstacle, horizontal_distance_m, 0.0
        ).astype(np.float32)

        # 6. Optional YOLO masking (for once custom YOLO model is trained)
        if yolo_mask is not None:
            clean_depth[yolo_mask > 0] = 0.0
        elif yolo_boxes:
            for box in yolo_boxes:
                x1, y1, x2, y2 = [int(v) for v in box]
                x1, y1 = max(0,x1), max(0,y1)
                x2, y2 = min(self.width, x2), min(self.height, y2)
                detection_region = clean_depth[y1:y2, x1:x2]
                # Only process detections with enough near-range pixels to avoid noise.
                nearby_depths = detection_region[
                    (detection_region > 0.1) & (detection_region < 1.5)
                ]
                if nearby_depths.size > 20:
                    foreground_depth_m = np.percentile(nearby_depths, 15)
                    # Zero out foreground cane/hand, preserve walls behind it
                    detection_region[
                        detection_region <= foreground_depth_m + 0.18
                    ] = 0.0

        return clean_depth
    
# Quick synthetic test; run this file directly to verify filtering behavior.
if __name__ == "__main__":
    flt = ObstacleDepthFilter(width=640, height=480, cam_height_m=1.35)

    # Create a fake scene: flat wall 1.2m left, open floor on right
    test_depth = np.zeros((480,640), dtype=np.float32)
    test_depth[:, :320] = 1.20 # Left half: vertical wall 1.2m away

    # Simulate flat floor on right half
    for v in range(260,480):
        test_depth[v, 320:] = 1.35 / flt.v_norm[v,0]

    # Simulate a hand holding a cane at 0.35m in front of chest
    test_depth[350:420, 280:360] = 0.35

    cleaned = flt.filter_frame(test_depth, pitch_deg = 0.0)

    wall_kept = np.count_nonzero(cleaned[400:470, :250])
    floor_left = np.count_nonzero(cleaned[400:470, 380:])
    hand_left = np.count_nonzero(cleaned[350:420, 280:360])

    print(f"Bottom-of-frame wall pixels kept: {wall_kept} (should be > 0)")
    print(f"Floor pixels remaining:           {floor_left} (should be 0)")
    print(f"Close hand pixels remaining:      {hand_left} (should be 0)")
    

