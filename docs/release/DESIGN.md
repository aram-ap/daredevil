# DareDevil 1.0: design document

This document explains how DareDevil 1.0 works and why it was built that way. It covers the parts, how data flows from the camera to the motors, the Jetson-to-bracelet protocol, the firmware, the hardware and the tests. Setup is in [INSTALL.md](INSTALL.md), use is in [USER_GUIDE.md](USER_GUIDE.md), and coding conventions are in [STYLE_GUIDE_AND_DOD.md](STYLE_GUIDE_AND_DOD.md).

## 1. System overview

```
 CHEST HARNESS                                              WRISTS
+---------------------------------------------+
| Intel RealSense D435i                       |
|   depth 640x480 @ 15 fps + accelerometer    |
|                 | USB 3                     |
|                 v                           |
| Jetson Orin Nano                            |        +------------------------+
|   depth-zones/run_daredevil_haptics.py      |        | Left bracelet          |
|     1. ObstacleDepthFilter (floor, hands)   |  Wi-Fi | XIAO ESP32-C3          |
|     2. zone distances: left/center/right    |  UDP   |   -> ULN2003A          |
|     3. confirm over 3 frames                |  5005  |   -> 4 motors          |
|     4. dist_to_pwm (logistic curve)         | <----> +------------------------+
|     5. zone -> motors per bracelet          |        +------------------------+
|     6. daredevil_link.UdpHub                | <----> | Right bracelet         |
|                                             |        |   (same, side = right) |
|   USB Wi-Fi adapter: "daredevil-hotspot"    |        +------------------------+
|   10.42.0.1                                 |
+---------------------------------------------+
```

The Jetson does all the sensing and deciding. The bracelets are output devices. They drive their motors with whatever strengths the Jetson last sent. They only act on their own for safety: link lost, low battery, the battery-check button.

| Part | Code | Language |
| --- | --- | --- |
| Depth pipeline and main loop | `depth-zones/` | Python |
| Jetson side of the bracelet link | `source/jetson/daredevil_link/` | Python (standard library only) |
| Bracelet tools: setup check, motor sweep, patterns | `source/jetson/examples/` | Python |
| Bracelet firmware | `source/esp32/` | C++ (Arduino on ESP32-C3) |
| Start-up and hotspot | `tools/` | bash, systemd |
| Wrist module PCB and enclosure | `hardware/` | KiCad 10, Fusion |
| Development tools: depth clips, live heatmap, accuracy check | `depth-clips/`, `depth-heatmap-live/`, `realsense-data-collection/` | Python |
| Experimental YOLO detection, not in the live system | `object-detection/` | Python |

## 2. Depth pipeline (Jetson)

Entry point: `depth-zones/run_daredevil_haptics.py`. Each depth frame goes through these steps.

### 2.1 Camera start-up check

`open_camera()` starts depth (640 x 480, z16, 15 fps) and the accelerometer. It then checks for 3 s that at least 3 depth frames and 3 IMU samples arrive. If they don't:

- it hardware-resets the camera and tries again (`--imu-retries`, default 2);
- then it falls back to depth only, with a fixed pitch (`--pitch`, default 0°);
- it exits with an error only if no depth frames arrive even after a reset. systemd then restarts it.

This keeps the system running when the camera's IMU or depth stream does not start sending.

### 2.2 Camera pitch

From each accelerometer sample: `pitch = atan2(-a.z, hypot(a.x, a.y))`. The pitch lets the floor be removed correctly when the wearer leans or the harness tilts.

### 2.3 Obstacle filter: `obstacle_filter.py`

`ObstacleDepthFilter.filter_frame()` turns each pixel's depth into a height above the floor, using:

- the camera height (`--cam-height`, default 1.35 m);
- the pitch;
- the camera's vertical focal length and centre (`fy`, `cy` from the stream's intrinsics).

It then removes:

- **the floor**: anything lower than 0.10 m above the floor (`floor_clearance_m`). Walls are kept all the way down to the baseboard, because the floor is removed by height, not by cropping the bottom of the image;
- **the wearer's own hands and cane handle**: an "ego pocket" closer than 0.45 m and more than 0.05 m below the camera.

### 2.4 Zone distance: `backup_zone_depth.py`

The filtered frame is split into three equal vertical strips: **left**, **center** and **right**. For each strip:

- only depths from 0.15 m to 4.0 m count;
- at least 8% of the strip's pixels must be valid (`min_fill_ratio`). This ignores a thin cane shaft or stereo noise;
- the zone distance is the **10th percentile** of the valid depths. That is the nearest surface, without single noisy pixels.

### 2.5 Confirmation

`ZoneDepthPipeline` passes a zone's distance on only after it has been within 2.0 m for **3 frames in a row** (0.2 s at 15 fps). One missed frame resets the count. This stops brief flickers, such as a hand moving past, from buzzing the wearer.

### 2.6 Distance to strength: `dist_to_pwm()` in `run_daredevil.py`

A logistic (S-shaped) curve maps the confirmed distance to a strength in percent:

| Distance | Strength |
| --- | --- |
| > 2.0 m | 0% |
| 2.0 m | 20% (floor) |
| 1.3 m | 27% |
| 0.9 m | 61% (steepest point, steepness 6) |
| 0.6 m | 91% |
| <= 0.35 m | 100% |

The curve was chosen to make a room easier to navigate and direction easier to understand (story ER-2). The 20% floor keeps the first alert noticeable, and the steep middle makes a change in distance easy to feel.

### 2.7 Zone to motors: `bracelet_motors()`

Each bracelet has 4 motors: indices 0 and 1 are the **outer** pair, 2 and 3 the **inner** pair.

| Zone | Left bracelet | Right bracelet |
| --- | --- | --- |
| left | outer pair | off |
| center | inner pair | inner pair |
| right | off | outer pair |

Percent is scaled to 0 to 255 and sent as one `SET_MOTORS` message per bracelet per frame. Sides and ahead feel different on the same wrist, and "ahead" is felt the same on both wrists.

### 2.8 Why these choices

| Decision | Reason |
| --- | --- |
| Range limited to 2 m (was planned 0.5 to 3 m) | Makes it easier to navigate a room |
| Three fixed zones, not object detection | Depth zones work for any object and need no trained model. They answer "which side, and how close". YOLO detection (`object-detection/`) was tried, but it is not part of the live loop |
| 10th percentile + 8% fill | Nearest real surface while ignoring the cane, noise and edge pixels |
| 3-frame confirmation | Fewer false alerts, at the cost of 0.2 s delay |
| Floor removal by height using the IMU | Keeps low obstacles and walls that a fixed crop would cut off |

## 3. Jetson-to-bracelet link

Code: `source/jetson/daredevil_link/protocol.py` and `source/esp32/include/protocol.h`. Both must change together; tests check that the bytes and ids match.

### 3.1 Network

- The Jetson hosts the Wi-Fi network `daredevil-hotspot` on a **USB Wi-Fi adapter**, so its built-in Wi-Fi stays free for normal use. NetworkManager gives the Jetson `10.42.0.1`.
- Each bracelet joins it and talks to `10.42.0.1`, UDP port **5005**. One datagram carries one frame.
- `UdpHub` (`udp.py`) uses one socket for all bracelets. It learns each bracelet's address from its announcements.

The hotspot needs no outside router or internet, so the system works anywhere. A lost UDP packet does little harm, because the next frame comes 67 ms later at 15 fps.

### 3.2 Frame format

```
+------+------+------+-----+-----+-----------------+-------+
| 0xAA | 0x55 | type | seq | len | payload (0..16) | CRC-8 |
+------+------+------+-----+-----+-----------------+-------+
```

CRC-8 uses polynomial 0x07, initial value 0x00, over type, seq, len and payload. The same framing works over USB serial, which is used for flashing checks and bench tests.

| Type | Direction | Payload |
| --- | --- | --- |
| `SET_MOTORS` 0x01 | Jetson -> bracelet | 4 bytes, strength 0..255 per motor |
| `HEARTBEAT` 0x02 | Jetson -> bracelet | none; keeps the link alive |
| `IDENTIFY` 0x03 | Jetson -> bracelet | none; bracelet answers with `IDENTITY` |
| `PLAY_PATTERN` 0x04 | Jetson -> bracelet | pattern id |
| `ACK` 0x81 | bracelet -> Jetson | acked type, status (OK, bad length, unknown type, bad argument) |
| `IDENTITY` 0x83 | bracelet -> Jetson | side (0 left, 1 right), firmware major, minor, motor count |

### 3.3 Finding the bracelets

- An unlinked bracelet sends `IDENTITY` to the Jetson every 1 s (`announcer.h`). It stops once frames arrive, and starts again at once if they stop.
- So bracelets that switch on late, or reboot, are picked up with no action from the wearer.
- If a second board claims a side whose owner announced less than 3 s ago (`CONFLICT_WINDOW_S`), the hub records a conflict. `check_bracelets` reports it with the command to reflash one board.

### 3.4 Fail-safe

- If a bracelet gets no valid frame for **500 ms**, its watchdog (`controller.h`) turns the motors off and plays the **link-lost** pattern once.
- A bracelet therefore never keeps vibrating, or stays silent, without the wearer knowing the link is gone.
- When the program stops (Ctrl+C or `systemctl stop`, both SIGINT), it sends all-zero motors to each bracelet before it exits.

## 4. Bracelet firmware

`source/esp32`, version 0.5. One code base, built twice: `pio run -e left` and `pio run -e right` set `BRACELET_SIDE`.

| File | Job |
| --- | --- |
| `src/main.cpp` | Connects the logic to the hardware: Wi-Fi, UDP, USB serial, PWM, ADC, button interrupt. No decisions |
| `include/protocol.h` | Frame encode and parse, CRC-8 |
| `include/controller.h` | What each frame does; the 500 ms link watchdog |
| `include/output.h` | Picks the motor strengths: a playing pattern overrides the Jetson's |
| `include/pattern_player.h`, `include/patterns.h` | Event patterns and the steps of each |
| `include/announcer.h` | When to send `IDENTITY` |
| `include/battery_level.h`, `include/battery_monitor.h` | Millivolts to percent; when to warn |
| `include/button.h` | Battery-check button with a 250 ms lockout against contact bounce |
| `include/config.h` | Pins, timings, network address, firmware version |
| `include/secrets.h` | Hotspot name and password, git-ignored |

Every header takes the time as a parameter (`nowMs`) instead of reading the clock. This lets `pio test -e native` test all the logic on a laptop with no board.

### 4.1 Motors

- Motors are on GPIO 3, 4, 7 and 10 (PCB connectors MOT 1 to MOT 4), each switched by a ULN2003A channel.
- PWM runs at 20 kHz, above hearing so the motors don't whine, with 8-bit resolution to match the 0..255 strength byte.
- MOT 5 (GPIO 20) is on the PCB but unused.

### 4.2 Patterns

A pattern plays over the Jetson's commands until it ends.

| Id | Name | Steps |
| --- | --- | --- |
| 0 | boot | 2 x (all motors ~40% 100 ms, off 100 ms) |
| 1 | link_lost | one sweep, motor 0 to 3, 180/255 for 120 ms each |
| 2 | low_battery | all motors ~70% for 2 s |
| 3-6 | battery_level_1..4 | 1-4 x (all ~70% 200 ms, off 300 ms) |

Strengths and timings are marked PLACEHOLDER in `patterns.h`, to be tuned with wearers.

### 4.3 Battery

- A 100k/100k divider feeds half the battery voltage to GPIO 2. The firmware averages 8 ADC readings once per second.
- A linear LiPo curve converts the voltage to a percentage: 3300 mV is 0%, 4200 mV is 100%.
- Below 10% the bracelet plays `low_battery`, and repeats it every 5 minutes while the charge stays low. The warning re-arms once the charge is back at 15% or more.
- The button on GPIO 6 plays one pulse per started 25% of charge.

The curve has not been checked against a meter. Readings are high while USB is plugged in.

## 5. Start-up and operations

| Piece | Job |
| --- | --- |
| `tools/hotspot_up.sh` | Finds the USB Wi-Fi adapter by its USB bus path, not its name. Re-binds the `daredevil-hotspot` connection to it and brings it up. Waits up to 30 s for the adapter |
| `tools/start_haptics.sh` | Runs `run_daredevil_haptics.py` with the repo's `.venv` Python if present. Uses `exec`, so systemd's SIGINT reaches Python directly |
| `tools/install_haptics_service.sh` | Writes and enables `/etc/systemd/system/daredevil-haptics.service` |

The service:

- runs as the repo owner, not root, with the `video` and `plugdev` groups for the camera;
- runs the hotspot step as root first (`ExecStartPre=-+`). The `-` means a hotspot failure does not stop the program;
- restarts the program 5 s after a crash (`Restart=on-failure`);
- stops with SIGINT, with a 10 s timeout.

## 6. Hardware

The wrist module PCB (`hardware/wrist_module`, KiCad 10) carries:

- a Seeed XIAO ESP32-C3;
- a ULN2003A driver;
- five motor connectors, each with a 1N5819 flyback diode;
- a battery connector;
- an SPDT power switch;
- the battery-check button;
- a power LED;
- the battery divider.

The XIAO charges the LiPo over its USB-C port.

The enclosure (`hardware/models/Wrist Module`) is printed in two parts, held by four cap screws that also hold the PCB. Braille markers tell left from right by touch. Renders and the parts table are in the top-level [README](../../README.md#hardware) and [hardware/README.md](../../hardware/README.md).

## 7. Testing

| Suite | What it covers | How to run |
| --- | --- | --- |
| `depth-zones` (89) | Zone depth, floor and hand filter, confirmation, strength curve, haptic map, link contract | `python -m pytest depth-zones` |
| `depth-clips/tests` (17) | Recording and replaying real depth clips through the live pipeline | `python -m pytest depth-clips/tests` |
| `realsense-data-collection/tests` (9) | Distance accuracy statistics and the results file | `python -m pytest realsense-data-collection/tests` |
| `object-detection/tests` (11) | Detection helpers and the SQLite logger | `python -m pytest object-detection/tests` (needs flask) |
| `source/jetson/tests` (45) | Protocol, bracelet API, UDP hub and conflicts, ACK stats, setup check | `cd source/jetson && python3 -m unittest discover -s tests` |
| `source/esp32/test` (57) | Protocol, controller and watchdog, patterns, battery, button, announcer | `cd source/esp32 && pio test -e native` |

- All 228 tests pass on release 1.0. None need the camera or bracelets: they use synthetic frames, fake transports and a clock passed in as a parameter.
- Hardware behaviour was checked by the system test scenarios in the Test Plan and Report (the "Test Plan and Report" tab of the team's User Story document).
- `depth-clips` lets the team replay recorded real-world clips through the same pipeline, to tune settings without wearing the harness.

## 8. Known limitations

- Story OA-3 (false and missed alerts kept to 1 to 2 per test course) failed: the course was recorded but not scored.
- The battery percentage is uncalibrated.
- The placement of each motor on the wrist, and the pattern strengths and timings, are first choices (PLACEHOLDER in `config.h` and `patterns.h`).
- The camera sees only ahead at chest height. It does not detect drop-offs or stairs going down.
- How `pyrealsense2` was built on the Jetson is not recorded (see [DEPENDENCIES.md](DEPENDENCIES.md#known-gaps)).
