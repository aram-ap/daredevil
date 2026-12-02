"""
depth-zones/run_daredevil_haptics.py

run_daredevil.py plus the bracelets: same D435i depth + IMU -> ZoneDepthPipeline
loop, but the vibration strengths are also sent over Wi-Fi to the bracelets.

Zone -> bracelet:
    left obstacle   -> left bracelet
    center obstacle -> both bracelets
    right obstacle  -> right bracelet

On each bracelet the side zone drives the outer motor pair (0, 1) and the
center zone drives the inner pair (2, 3), the layout from haptic_map.py, so
"left" and "ahead" feel different on the same wrist. Motor order is still a
PLACEHOLDER in the firmware (config.h MOTOR_PINS).

Strength is run_daredevil.dist_to_pwm(): 0% beyond 2.0 m, then a logistic
(S-shaped) curve from a 20% floor at 2.0 m up to 100% at 0.35 m, steepest
around 0.9 m, scaled to the bracelet's 0..255.

Needs the Jetson hotspot up (bracelets connect to 10.42.0.1, UDP 5005):
    sudo nmcli con up daredevil-hotspot

Run from depth-zones/:
    python3 run_daredevil_haptics.py                 # live camera
    python3 run_daredevil_haptics.py --mock          # no camera: sweeps a fake obstacle
                                                     # left, center, right to test the bracelets
Bracelets that connect after start-up are picked up automatically. Ctrl+C
turns every motor off before exiting.

Startup camera check: the script confirms depth and IMU frames actually
arrive. If the IMU (or depth) sends nothing, it hardware-resets the camera and
retries (--imu-retries, default 2), then falls back to depth-only with a fixed
pitch (--pitch, default 0 = level).
"""

import sys
import time
import argparse
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
JETSON_DIR = HERE.parent / "source" / "jetson"
for d in (HERE, JETSON_DIR):
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from backup_zone_depth import ZoneDepthPipeline
from run_daredevil import dist_to_pwm, pwm_bar
from daredevil_link import protocol as p
from daredevil_link.udp import DEFAULT_PORT, UdpHub

OUTER = (0, 1)  # side zone
INNER = (2, 3)  # center zone


def pct_to_byte(pct: int) -> int:
    return int(round(np.clip(pct, 0, 100) * 255 / 100))


def bracelet_motors(pwms: dict) -> dict:
    """{'left','center','right'} percentages -> {'left': [4 x 0..255], 'right': [...]}"""
    center = pct_to_byte(pwms["center"])
    out = {}
    for side in ("left", "right"):
        motors = [0] * p.NUM_MOTORS
        for m in OUTER:
            motors[m] = pct_to_byte(pwms[side])
        for m in INNER:
            motors[m] = center
        out[side] = motors
    return out


class BraceletLink:
    def __init__(self, udp_port: int = DEFAULT_PORT):
        self.hub = UdpHub(("0.0.0.0", udp_port))
        self._known = set()

    def send(self, pwms: dict) -> None:
        self.hub.poll()  # register new/rebooted bracelets
        for side in self.hub.bracelets.keys() - self._known:
            b = self.hub.bracelets[side]
            print(f"\n[link] {side} bracelet connected at {b.transport.address[0]} (fw {b.identity.fw_version})")
            self._known.add(side)
        for side, motors in bracelet_motors(pwms).items():
            b = self.hub.bracelets.get(side)
            if b is not None:
                b.set_motors(motors)
                b.poll()  # drain ACKs so they don't pile up

    def status(self) -> str:
        return "+".join(sorted(self.hub.bracelets)) or "none"

    def close(self) -> None:
        for b in self.hub.bracelets.values():
            b.close()  # sends all-zero motors
        self.hub.close()


def print_line(prefix: str, confirmed: dict, pwms: dict, link: BraceletLink, end: str) -> None:
    print(
        f"{prefix}"
        f"L:{confirmed['left']:4.2f}m {pwm_bar(pwms['left'])} | "
        f"C:{confirmed['center']:4.2f}m {pwm_bar(pwms['center'])} | "
        f"R:{confirmed['right']:4.2f}m {pwm_bar(pwms['right'])} | "
        f"bracelets: {link.status():10s}",
        end=end,
        flush=True,
    )


def wait_for_bracelets(link: BraceletLink, wait_s: float) -> None:
    print(f"Waiting up to {wait_s:.0f} s for bracelets on UDP {link.hub.address[1]}...")
    deadline = time.monotonic() + wait_s
    while time.monotonic() < deadline and len(link.hub.bracelets) < 2:
        link.send({"left": 0, "center": 0, "right": 0})
        time.sleep(0.05)
    if not link.hub.bracelets:
        print("No bracelets yet. Is the hotspot up? Continuing; they'll be picked up when they connect.")


def run_mock(link: BraceletLink) -> None:
    print("MOCK mode: fake obstacle approaches 2.5 m -> 0.35 m in each zone (Ctrl+C to quit)\n")
    hz = 15
    for zone in ("left", "center", "right"):
        print(f"--- obstacle in {zone} zone ---")
        for d in np.linspace(2.5, 0.35, 3 * hz):
            confirmed = {"left": np.inf, "center": np.inf, "right": np.inf, zone: float(d)}
            pwms = {z: dist_to_pwm(v) for z, v in confirmed.items()}
            link.send(pwms)
            print_line("\r", confirmed, pwms, link, end="")
            time.sleep(1 / hz)
        print()
        clear = {"left": 0, "center": 0, "right": 0}
        end = time.monotonic() + 1.0
        while time.monotonic() < end:
            link.send(clear)
            time.sleep(1 / hz)


CHECK_SECONDS = 3.0      # how long the startup check watches for frames
RESET_SETTLE_S = 3.0     # wait after hardware_reset() before looking for the camera again
REENUMERATE_S = 15.0     # give up waiting for the camera to come back after this long


def _make_cfg(rs, with_imu: bool):
    # Same stream settings as the working-tree run_daredevil.py on this Jetson.
    cfg = rs.config()
    cfg.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 15)
    if with_imu:
        cfg.enable_stream(rs.stream.accel)
    return cfg


def _check_streams(rs, pipe, need_imu: bool) -> str:
    """Watch the first frames. Returns '' if OK, else what was missing."""
    depth_n = accel_n = 0
    end = time.monotonic() + CHECK_SECONDS
    while time.monotonic() < end:
        ok, frames = pipe.try_wait_for_frames(1000)
        if not ok:
            continue
        if frames.get_depth_frame():
            depth_n += 1
        if need_imu and frames.first_or_default(rs.stream.accel):
            accel_n += 1
        if depth_n >= 3 and (accel_n >= 3 or not need_imu):
            return ""
    missing = []
    if depth_n < 3:
        missing.append(f"depth ({depth_n} frames)")
    if need_imu and accel_n < 3:
        missing.append(f"IMU ({accel_n} samples)")
    return " and ".join(missing) + f" in {CHECK_SECONDS:.0f} s"


def _reset_camera(rs) -> None:
    devices = rs.context().devices
    if len(devices) == 0:
        raise RuntimeError("no RealSense camera found")
    print("[camera] restarting camera (hardware reset)...")
    devices[0].hardware_reset()
    time.sleep(RESET_SETTLE_S)
    end = time.monotonic() + REENUMERATE_S
    while time.monotonic() < end:
        if len(rs.context().devices) > 0:
            time.sleep(1.0)  # let it finish booting
            return
        time.sleep(0.5)
    raise RuntimeError("camera did not come back after reset")


def _try_open(rs, with_imu: bool):
    pipe = rs.pipeline()
    try:
        profile = pipe.start(_make_cfg(rs, with_imu))
    except RuntimeError as e:
        return None, None, f"could not start ({e})"
    problem = _check_streams(rs, pipe, need_imu=with_imu)
    if problem:
        pipe.stop()
        return None, None, f"no {problem}"
    return pipe, profile, ""


def open_camera(rs, imu_retries: int):
    """Startup check: open depth + IMU and confirm both deliver data. If not,
    restart the camera and retry up to imu_retries times, then fall back to
    depth-only (with one more restart if depth frames don't arrive either).
    Returns (pipeline, profile, has_imu)."""
    for attempt in range(imu_retries + 1):
        pipe, profile, problem = _try_open(rs, with_imu=True)
        if pipe is not None:
            print("[camera] depth + IMU OK")
            return pipe, profile, True
        print(f"[camera] check {attempt + 1}/{imu_retries + 1} failed: {problem}")
        if attempt < imu_retries:
            _reset_camera(rs)

    for attempt in range(2):
        pipe, profile, problem = _try_open(rs, with_imu=False)
        if pipe is not None:
            print("[camera] depth OK")
            return pipe, profile, False
        print(f"[camera] depth-only check failed: {problem}")
        if attempt == 0:
            _reset_camera(rs)
    raise RuntimeError("camera is not delivering depth frames, even after a restart")


def run_live(link: BraceletLink, cam_height_m: float, fixed_pitch_deg: float = 0.0,
             imu_retries: int = 2) -> None:
    import pyrealsense2 as rs

    pipeline = ZoneDepthPipeline(
        width=640,
        height=480,
        cam_height_m=cam_height_m,
        floor_clearance_m=0.10,
        min_fill_ratio=0.08,
        confirm_frames=3,
    )

    rs_pipe, profile, has_imu = open_camera(rs, imu_retries)
    if not has_imu:
        print(f"[camera] IMU unavailable: running depth-only with fixed pitch {fixed_pitch_deg:+.1f}° (--pitch).")
    try:
        depth_scale = profile.get_device().first_depth_sensor().get_depth_scale()
        intr = profile.get_stream(rs.stream.depth).as_video_stream_profile().get_intrinsics()
        pipeline.depth_filter = pipeline.depth_filter.__class__(
            width=intr.width,
            height=intr.height,
            fy=intr.fy,
            cy=intr.ppy,
            cam_height_m=cam_height_m,
        )

        print("Live loop running. Press Ctrl+C to stop.\n")
        pitch_deg = fixed_pitch_deg
        while True:
            frames = rs_pipe.wait_for_frames()
            depth_frame = frames.get_depth_frame()
            if not depth_frame:
                continue

            accel_frame = frames.first_or_default(rs.stream.accel)
            if accel_frame:
                a = accel_frame.as_motion_frame().get_motion_data()
                pitch_deg = float(np.rad2deg(np.arctan2(-a.z, np.hypot(a.x, a.y))))

            depth_m = np.asanyarray(depth_frame.get_data(), dtype=np.float32) * depth_scale
            _, _, confirmed = pipeline.process_frame(depth_m, pitch_deg=pitch_deg)
            pwms = {z: dist_to_pwm(d) for z, d in confirmed.items()}
            link.send(pwms)
            print_line(f"\rPitch:{pitch_deg:+5.1f}° | ", confirmed, pwms, link, end="")
    finally:
        rs_pipe.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mock", action="store_true", help="no camera: sweep a fake obstacle through each zone")
    parser.add_argument("--cam-height", type=float, default=1.35, help="camera height in metres (default 1.35)")
    parser.add_argument("--pitch", type=float, default=0.0,
                        help="camera pitch in degrees to assume when the IMU is unavailable (default 0 = level)")
    parser.add_argument("--imu-retries", type=int, default=2,
                        help="camera restarts to try at startup if the IMU sends no data (default 2)")
    parser.add_argument("--udp-port", type=int, default=DEFAULT_PORT, help=f"bracelet UDP port (default {DEFAULT_PORT})")
    parser.add_argument("--wait", type=float, default=5.0, help="seconds to wait for bracelets at start (default 5)")
    args = parser.parse_args()

    link = BraceletLink(args.udp_port)
    try:
        wait_for_bracelets(link, args.wait)
        if args.mock:
            run_mock(link)
        else:
            run_live(link, args.cam_height, args.pitch, args.imu_retries)
    except KeyboardInterrupt:
        pass
    finally:
        print("\nStopping: motors off.")
        link.close()


if __name__ == "__main__":
    main()
