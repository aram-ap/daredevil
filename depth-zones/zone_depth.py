"""zone_depth.py -- two small zone helpers for the OA-2 tasks. NOT used by the live loop.

Task:           OA-2-T-1 (extract_filtered_zone_distances) and OA-2-T-2 (DirectionalZoneConfirm),
                docs/tasks/sprint-3/. Tests: tests/test_OA_2_T_1.py and tests/test_OA_2_T_2.py.
Needs hardware: no. Pure numpy, tested with synthetic frames.

The live loop does the same two jobs in backup_zone_depth.py (zone distances) and its
MultiFrameZoneTracker (confirmation over several frames).
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np

MIN_DIST_METERS = 0.5          # ER-1: obstacles within 0.5-3 m must trigger an alert
MAX_DIST_METERS = 3.0
DEFAULT_PERCENTILE = 5         # use the 5th-percentile depth, not min(), so one stray pixel can't win


# =======================================================================
# 6. Coverage-gated zone distance extraction (Added in Task 1: OA-2-T-1)
# =======================================================================
def extract_filtered_zone_distances(
    depth_m: np.ndarray,
    min_depth: float = MIN_DIST_METERS,
    max_depth: float = MAX_DIST_METERS,
    min_coverage_ratio: float = 0.08,
) -> Dict[str, Optional[float]]:
    """
    Slice a 2D depth frame into 'left', 'center', and 'right' columns and 
    compute each zone's nearest obstacle distance using a coverage-ratio guard.

    Why this exists:
- Resolution-independent noise rejection: instead of requiring a fixed pixel
      count (like 50 pixels, which changes meaning when decimation or resolution 
      changes), 'min_coverage_ratio=0.08' requires at least 8% of a zone's pixels
      to contain valid obstacle readings within [min_depth, max_depth].
- Outlier immunity: uses the 5-th percentile valid depth ('DEFAULT_PERCENTILE')
      instead of 'min()' so a few stray close-range stereo speckle pixels cannot 
      falsely trigger a close proximity alert.
    """
    # Convert input to a 64-bit float NumPt array for consistent percentile math
    arr = np.asarray(depth_m, dtype=np.float64)

    # Guard 1: Ensure the input is a 2D image (height, width) with at least 3 columns
    # so that integer division (width // 3) gives every zone at least 1 pixel column.
    if arr.ndim != 2 or arr.shape[1] < 3:
        raise ValueError("depth_m must be a 2D array with width >= 3")

    # Guard 2: Reject physically impossible depth windows or invalid coverage ratios
    if min_depth <= 0.0 or min_depth >= max_depth or not (0.0 < min_coverage_ratio <= 1.0):
        raise ValueError("invalid depth bounds or coverage ratio")

    # Partition the frame widith horizontally into three vertical columns : 
    # - left:       columns [0, W//3]
    # - center:     columns [W//3, 2*(W//3))
    # - right:      columns [2*(W//3), W)
    _, width = arr.shape
    third = width // 3
    slices = {
        "left": arr[:, :third],
        "center": arr[:, third : 2 * third],
        "right": arr[:, 2* third :],
    }

    result: Dict[str, Optional[float]] = {}
    for zone_name, zone_slice in slices.items():
        total_pixels = zone_slice.size

        # Build a boolean mask of valid obstacle readings:
        # 1. np.isfinite() rejects NaN (no-reading holes) and +/-inf.
        # 2. (zone_slice >= min_depth) & (zone_slice <= max_depth) restricts
        #    detections to the active alert window (default 0.5 m to 3.0 m).
        with np.errstate(invalid="ignore"):
            valid_mask = (
                np.isfinite(zone_slice)
                & (zone_slice >= min_depth)
                & (zone_slice <= max_depth)
            )
        valid_pixels = zone_slice[valid_mask]

        # Coverage check: if fewer than `min_coverage_ratio` (e.g., 8%) of the pixels
        # in this zone see a valid obstacle, treat it as sparse noise and return None.
        if total_pixels == 0 or (valid_pixels.size / total_pixels) < min_coverage_ratio:
            result[zone_name] = None
        else:
            # Report the 5th-percentile valid depth as the zone's nearest distance
            # so isolated single-pixel low outliers do not skew the reading.
            result[zone_name] = float(np.percentile(valid_pixels, DEFAULT_PERCENTILE))

    return result


# =======================================================================
# 7. Per-zone multi-frame confirmation (Added in Task 2: OA-2-T-2)
# =======================================================================
class DirectionalZoneConfirm:
    """Confirm obstacles per zone over N consecutive frames with M-frame dropout hysteresis."""

    ZONES = ("left", "center", "right")

    def __init__(self, confirm_frames: int = 3, clear_frames: int = 2) -> None:
        if confirm_frames < 1 or clear_frames < 1:
            raise ValueError("confirm_frames and clear_frames must be >= 1")
        self.confirm_frames = confirm_frames
        self.clear_frames = clear_frames
        self._hit_counts: Dict[str, int] = {z: 0 for z in self.ZONES}
        self._miss_counts: Dict[str, int] = {z: 0 for z in self.ZONES}
        self._confirmed: Dict[str, bool] = {z: False for z in self.ZONES}
        self._last_distance: Dict[str, Optional[float]] = {z: None for z in self.ZONES}

    def reset(self, zone: Optional[str] = None) -> None:
        """Reset confirmation state for all zones or a single named zone."""
        if zone is None:
            target_zones = self.ZONES
        else:
            if zone not in self.ZONES:
                raise KeyError(f"Unknown zone: {zone}")
            target_zones = (zone,)

        for z in target_zones:
            self._hit_counts[z] = 0
            self._miss_counts[z] = 0
            self._confirmed[z] = False
            self._last_distance[z] = None

    def update(self, raw_zones: Dict[str, Optional[float]]) -> Dict[str, Optional[float]]:
        out: Dict[str, Optional[float]] = {}
        for z in self.ZONES:
            raw_val = raw_zones.get(z)
            dist: Optional[float] = None
            if raw_val is not None:
                val = float(raw_val)
                if np.isfinite(val) and val > 0.0:
                    dist = val

            if dist is not None:
                self._hit_counts[z] += 1
                self._miss_counts[z] = 0
                self._last_distance[z] = dist
                if self._hit_counts[z] >= self.confirm_frames:
                    self._confirmed[z] = True
                out[z] = self._last_distance[z] if self._confirmed[z] else None
            else:
                self._miss_counts[z] += 1
                if self._confirmed[z]:
                    if self._miss_counts[z] >= self.clear_frames:
                        self._confirmed[z] = False
                        self._hit_counts[z] = 0
                        self._last_distance[z] = None
                        out[z] = None
                    else:
                        out[z] = self._last_distance[z]
                else:
                    self._hit_counts[z] = 0
                    self._last_distance[z] = None
                    out[z] = None
        return out