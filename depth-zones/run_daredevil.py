"""
depth-zones/run_daredevil.py

Master integration runner for Project Daredevil.
Connects D435i Depth + IMU -> ObstacleDepthFilter -> ZoneDepthPipeline
-> Haptic Mapping -> SQLite Database Logger.
"""

import sys
import time
import argparse
from pathlib import Path
import numpy as np

# Allow importing database_logger.py from the parent ~/daredevil/ directory
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backup_zone_depth import ZoneDepthPipeline

# Optional sibling/parent modules (graceful fallback if function names differ)
try:
    import imu_pitch
except ImportError:
    imu_pitch = None

try:
    import haptic_map
except ImportError:
    haptic_map = None

try:
    import database_logger
except ImportError:
    database_logger = None


def dist_to_pwm(dist_m: float, max_alert_m: float = 2.0, min_alert_m: float = 0.35,
                mid_m: float = 0.9, steepness: float = 6.0, floor_pct: int = 20) -> int:
    """
    Uses haptic_map.py if available, otherwise maps distance to PWM duty cycle
    (0..100 %) along a logistic (S-shaped) curve:

      * <= min_alert_m          -> 100 %
      * >  max_alert_m / no hit -> 0 %
      * in between: a decreasing sigmoid centred on mid_m, rescaled so it is exactly
        100 % at min_alert_m and floor_pct at max_alert_m. Strength changes fastest
        around mid_m and flattens out toward both ends; floor_pct keeps any detected
        obstacle strong enough to feel.

    mid_m, steepness (1/m) and floor_pct are PLACEHOLDERS to tune with a wearer.
    """
    if haptic_map is not None:
        for fn_name in ("distance_to_pwm", "map_distance_to_pwm", "compute_pwm", "get_haptic_intensity"):
            if hasattr(haptic_map, fn_name):
                return int(getattr(haptic_map, fn_name)(dist_m))

    if dist_m is None or not np.isfinite(dist_m) or dist_m > max_alert_m:
        return 0
    if dist_m <= min_alert_m:
        return 100

    def sigmoid(d: float) -> float:
        return 1.0 / (1.0 + np.exp(steepness * (d - mid_m)))

    s_near, s_far = sigmoid(min_alert_m), sigmoid(max_alert_m)
    norm = (sigmoid(dist_m) - s_far) / (s_near - s_far)   # 1 at min_alert_m, 0 at max_alert_m
    return int(np.clip(round(floor_pct + norm * (100 - floor_pct)), 0, 100))


def pwm_bar(pwm: int, width: int = 10) -> str:
    """Renders an ASCII progress bar for terminal debugging over SSH."""
    filled = int(round((pwm / 100.0) * width))
    return "[" + ("#" * filled) + ("-" * (width - filled)) + f"] {pwm:3d}%"


def run_system(cam_height_m: float = 1.35, mock: bool = False):
    # Build one pipeline instance so filtering and temporal confirmation persist
    # across every frame (or every simulated frame in mock mode).
    pipeline = ZoneDepthPipeline(
        width=640,
        height=480,
        cam_height_m=cam_height_m,
        floor_clearance_m=0.10,
        min_fill_ratio=0.08,
        confirm_frames=3,
    )

    if mock:
        print("Running full-system integration in MOCK mode (Ctrl+C to quit)...\n")
        # Each tuple adds a labeled synthetic scene and optional IMU pitch.
        scenarios = [
            ("Open Hallway (Floor Only)", 0.0, None),
            ("Tilted Down 20 deg at Floor", 20.0, None),
            ("Hand in Ego-Pocket (0.35m) + Cane Shaft (0.9m)", 5.0, "hand_and_cane"),
            ("Approaching Wall on Left (1.10m)", 0.0, "wall_left"),
            ("Close Wall Ahead (0.55m)", 0.0, "wall_center"),
        ]
        try:
            for label, pitch, kind in scenarios:
                print(f"\n--- Scenario: {label} (Pitch: {pitch:+.1f} deg) ---")
                frame = np.zeros((480, 640), dtype=np.float32)
                # Generate a floor whose lower image rows correspond to floor depth.
                for v in range(260, 480):
                    frame[v, :] = 1.35 / max(0.05, pipeline.depth_filter.v_norm[v, 0])

                if kind == "hand_and_cane":
                    frame[350:420, 280:360] = 0.35  # Ego hand
                    frame[220:460, 317:323] = 0.90  # 6px cane shaft
                elif kind == "wall_left":
                    frame[:, :210] = 1.10
                elif kind == "wall_center":
                    frame[:, 213:426] = 0.55

                for f_idx in range(1, 4):
                    _, _, confirmed = pipeline.process_frame(frame, pitch_deg=pitch)
                    zone_pwm_percentages = {
                        zone_name: dist_to_pwm(distance_m)
                        for zone_name, distance_m in confirmed.items()
                    }
                    print(
                        f"  Frame {f_idx} | "
                        f"L: {confirmed['left']:4.2f}m "
                        f"{pwm_bar(zone_pwm_percentages['left'])} | "
                        f"C: {confirmed['center']:4.2f}m "
                        f"{pwm_bar(zone_pwm_percentages['center'])} | "
                        f"R: {confirmed['right']:4.2f}m "
                        f"{pwm_bar(zone_pwm_percentages['right'])}"
                    )
                    time.sleep(0.15)
        except KeyboardInterrupt:
            pass
        return

    # Live RealSense D435i Mode
    import pyrealsense2 as rs

    realsense_pipeline = rs.pipeline()
    realsense_config = rs.config()
    # Request aligned resolution/format for depth and accelerometer motion data.
    realsense_config.enable_stream(
        rs.stream.depth, 640, 480, rs.format.z16, 15
    )
    realsense_config.enable_stream(rs.stream.accel)

    profile = realsense_pipeline.start(realsense_config)
    # Raw depth values are device-specific integers; scale them into meters.
    depth_scale_m_per_unit = (
        profile.get_device().first_depth_sensor().get_depth_scale()
    )
    depth_intrinsics = (
        profile.get_stream(rs.stream.depth)
        .as_video_stream_profile()
        .get_intrinsics()
    )

    # fy is the vertical focal length (pixels), and ppy is the vertical principal
    # point (optical-axis row). The filter uses both to compute each row's ray.
    pipeline.depth_filter = pipeline.depth_filter.__class__(
        width=depth_intrinsics.width,
        height=depth_intrinsics.height,
        fy=depth_intrinsics.fy,
        cy=depth_intrinsics.ppy,
        cam_height_m=cam_height_m,
    )

    print("Project Daredevil Live Loop Running! Press Ctrl+C to stop.\n")
    pitch_deg = 0.0

    try:
        while True:
            frames = realsense_pipeline.wait_for_frames()
            depth_frame = frames.get_depth_frame()
            if not depth_frame:
                continue

            # Accelerometer pitch replaces the IMU module here and is reused for
            # ground-plane rotation until the next motion frame supplies a new value.
            accel_frame = frames.first_or_default(rs.stream.accel)
            if accel_frame:
                a = accel_frame.as_motion_frame().get_motion_data()
                pitch_deg = float(np.rad2deg(np.arctan2(-a.z, np.hypot(a.x, a.y))))

            depth_m = (
                np.asanyarray(depth_frame.get_data(), dtype=np.float32)
                * depth_scale_m_per_unit
            )
            _, _, confirmed = pipeline.process_frame(depth_m, pitch_deg=pitch_deg)
            # Convert each confirmed zone distance to a haptic duty cycle.
            zone_pwm_percentages = {
                zone_name: dist_to_pwm(distance_m)
                for zone_name, distance_m in confirmed.items()
            }

            print(
                f"\rPitch:{pitch_deg:+5.1f}° | "
                f"L:{confirmed['left']:4.2f}m "
                f"{pwm_bar(zone_pwm_percentages['left'])} | "
                f"C:{confirmed['center']:4.2f}m "
                f"{pwm_bar(zone_pwm_percentages['center'])} | "
                f"R:{confirmed['right']:4.2f}m "
                f"{pwm_bar(zone_pwm_percentages['right'])}",
                end="",
                flush=True,
            )
    except KeyboardInterrupt:
        print("\nShutting down Project Daredevil.")
    finally:
        realsense_pipeline.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mock", action="store_true", help="Run 5 simulated scenarios without D435i")
    parser.add_argument("--cam-height", type=float, default=1.35, help="Camera height in meters")
    args = parser.parse_args()
    run_system(cam_height_m=args.cam_height, mock=args.mock)
