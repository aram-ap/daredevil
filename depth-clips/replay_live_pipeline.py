"""replay_live_pipeline.py -- run a recorded clip through the live pipeline, no camera needed.

Task:           ER-2-T-1 (docs/tasks/sprint-4/ER-2-T-1.md)
Needs hardware: no. Needs a .npz clip made by clip_tools.py (record_clip.py + `clip_tools.py export`).

The live system does two things to every depth frame (see depth-zones/run_daredevil_haptics.py):
    1. ZoneDepthPipeline.process_frame()  -> a confirmed distance for left / center / right
    2. dist_to_pwm()                      -> a vibration strength, 0-100 %, for each zone
This script does exactly those two steps on a saved clip and prints what the bracelets
would have felt.

Usage:
    python3 replay_live_pipeline.py clips/x.npz [--cam-height-m 1.35]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

# The live code lives in depth-zones/, a sibling folder. Adding it to the import path lets this
# script import the real pipeline instead of keeping its own copy that could drift out of date.
ZONES_DIR = Path(__file__).resolve().parent.parent / "depth-zones"
sys.path.insert(0, str(ZONES_DIR))

import clip_tools                                  # noqa: E402  (same folder as this script)
from backup_zone_depth import ZoneDepthPipeline    # noqa: E402  (zone distances: the live pipeline)
from run_daredevil import dist_to_pwm              # noqa: E402  (distance -> strength, as on the bracelets)

ZONES = ("left", "center", "right")


# Camera tilt, in degrees, from one accelerometer sample. The pipeline needs it to tell the floor
# from a wall: tilt the camera down and the floor moves up in the image. This is the same formula
# as the live loop in run_daredevil_haptics.py. A clip recorded without the IMU stores NaN
# for the sample, and we treat that as "camera level" (0 degrees).
def pitch_from_accel(accel) -> float:
    ax, ay, az = (float(v) for v in accel)
    if not np.isfinite([ax, ay, az]).all():
        return 0.0
    return float(np.degrees(np.arctan2(-az, np.hypot(ax, ay))))


# Run every frame of a clip through the live pipeline and return one result per frame:
#   zones: confirmed distance in meters for left / center / right (inf = nothing there)
#   pwm:   the vibration strength (0-100) the bracelets would get for that distance
# "Confirmed" means the obstacle was seen in 3 frames in a row, so the first two frames of a
# new obstacle always read inf. That is the pipeline's own filter, not something added here.
def replay_clip(path: str, cam_height_m: float = 1.35) -> List[dict]:
    clip = clip_tools.load_npz(path)
    frames = clip["depth"]                         # (N, h, w) raw uint16 depth
    n, h, w = frames.shape

    # Same settings as the live loop. The focal length (fy) and optical center (ppy) come from
    # the clip's saved camera calibration, so the floor model matches the camera that recorded it.
    pipeline = ZoneDepthPipeline(width=w, height=h, fy=float(clip["fy"]), cy=float(clip["ppy"]),
                                 cam_height_m=cam_height_m, confirm_frames=3)
    rows = []
    for i in range(n):
        depth_m = frames[i].astype(np.float32) * float(clip["depth_scale"])   # raw units -> meters
        pitch = pitch_from_accel(clip["accel"][i])
        _, _, confirmed = pipeline.process_frame(depth_m, pitch_deg=pitch)
        rows.append({
            "t_ms": float(clip["t_ms"][i]),
            "pitch_deg": pitch,
            "zones": {z: float(confirmed[z]) for z in ZONES},
            "pwm": {z: dist_to_pwm(confirmed[z]) for z in ZONES},
        })
    return rows


# Boil the per-frame results down to three numbers per zone: how often it vibrated, how close
# the nearest obstacle got, and the strongest vibration. This is what main() prints.
def summarize(rows: List[dict]) -> dict:
    zones: Dict[str, dict] = {}
    for z in ZONES:
        active = [r for r in rows if r["pwm"][z] > 0]
        nearest: Optional[float] = min((r["zones"][z] for r in active), default=None)
        zones[z] = {
            "active_pct": 100.0 * len(active) / len(rows) if rows else 0.0,
            "nearest_m": nearest,
            "max_pwm": max((r["pwm"][z] for r in rows), default=0),
        }
    return {"frames": len(rows), "zones": zones}


# Command line: replay one clip and print one summary line per zone.
def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("clip", help=".npz clip made by clip_tools.py")
    p.add_argument("--cam-height-m", type=float, default=1.35, help="camera height above the floor (default 1.35)")
    args = p.parse_args(argv)

    summary = summarize(replay_clip(args.clip, args.cam_height_m))
    print(f"{args.clip}: {summary['frames']} frames")
    for z in ZONES:
        s = summary["zones"][z]
        nearest = f"{s['nearest_m']:.2f} m" if s["nearest_m"] is not None else "--"
        print(f"  {z:6s} active {s['active_pct']:5.1f}% of frames   nearest {nearest:>7s}   max strength {s['max_pwm']:3d}%")


if __name__ == "__main__":
    main()
