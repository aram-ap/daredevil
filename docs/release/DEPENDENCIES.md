# DareDevil 1.0: dependencies

This file lists everything DareDevil 1.0 needs to build, run and test, taken from the code's imports and the `requirements.txt` files. Install steps are in [INSTALL.md](INSTALL.md).

Versions are minimums only where a requirements file sets one. Elsewhere, "tested with" gives the versions the team ran.

## Hardware

| Part | Used for |
| --- | --- |
| NVIDIA Jetson Orin Nano | Runs the depth pipeline and talks to the bracelets |
| Intel RealSense D435i | Depth stream (640 x 480 at 15 fps) and the accelerometer for camera pitch |
| USB Wi-Fi adapter (any NetworkManager can run as a hotspot) | Hosts the `daredevil-hotspot` network for the bracelets |
| Battery for the harness | Powers the Jetson and camera |
| 2 x wrist module | Seeed XIAO ESP32-C3, ULN2003A driver, 4 vibration motors, LiPo battery, power switch, battery-check button. Parts list in [hardware/README.md](../../hardware/README.md) |

## The live system (what runs at power-up)

`depth-zones/run_daredevil_haptics.py`, started by `tools/start_haptics.sh`.

| Dependency | Version | Source | Notes |
| --- | --- | --- | --- |
| Ubuntu on JetPack | Ubuntu 24.04 | NVIDIA | The JetPack version is not recorded |
| Python | 3 (tested with 3.9, 3.10, 3.13) | system | |
| NumPy | tested with 2.0.2, 2.2.6 | apt `python3-numpy` or pip | |
| pyrealsense2 (librealsense) | not recorded | built for the Jetson | **UNVERIFIED** install steps, see INSTALL.md 1.3 |
| NetworkManager (`nmcli`) | Ubuntu's | apt `network-manager` | Hosts the hotspot |
| systemd | Ubuntu's | system | Runs the `daredevil-haptics` service |
| bash | Ubuntu's | system | `tools/*.sh` |

The live system also uses `source/jetson/daredevil_link` (the bracelet link) from this repository. It uses only the Python standard library over Wi-Fi.

## Python modules, by folder

| Folder | Needs | Requirements file |
| --- | --- | --- |
| `depth-zones` | numpy, opencv-python (only `zone_depth.py`; on the Jetson use apt `python3-opencv`), pytest; pyrealsense2 for live runs | `depth-zones/requirements.txt` |
| `source/jetson` (bracelet link and tools) | pyserial >= 3.5 (only for bracelets on USB); tests use `unittest` from the standard library | `source/jetson/requirements.txt` |
| `depth-clips` (record and replay depth clips) | numpy, opencv-python-headless (only for `clip_tools.py video`), pytest; pyrealsense2 to record or read `.bag`/`.db3` | `depth-clips/requirements.txt` |
| `depth-heatmap-live` (live depth view in a browser) | numpy, opencv-python-headless, pyrealsense2 | `depth-heatmap-live/requirements.txt` |
| `realsense-data-collection` (distance accuracy check) | numpy, matplotlib (listed, not used yet), pytest, pyrealsense2 | `realsense-data-collection/requirements.txt` |
| `object-detection` (experimental, not in the live system) | numpy, opencv-python, flask, ultralytics (YOLOv8), pyrealsense2, sqlite3 (standard library); tests need flask | none. `flask` and `ultralytics` are not in any requirements file |

## Bracelet firmware

`source/esp32`, built with PlatformIO (`source/esp32/platformio.ini`).

| Dependency | Version | Notes |
| --- | --- | --- |
| PlatformIO Core or the PlatformIO VS Code extension | not pinned | `pip install platformio` |
| Platform `espressif32` | not pinned (latest at first build) | Downloaded by PlatformIO |
| Board `seeed_xiao_esp32c3` | | |
| Framework `arduino` (Arduino-ESP32) | comes with `espressif32` | Uses `WiFi`, `WiFiUdp` and LEDC PWM |
| Platform `native` + Unity test framework, C++17 | | `pio test -e native` runs the logic tests on a computer |
| A host C++ compiler (gcc or clang) | | Needed by the `native` environment |

The firmware has no third-party libraries. `include/secrets.h` (hotspot name and password) is made from `include/secrets.example.h` and is never committed.

## Design files

| Tool | Used for |
| --- | --- |
| KiCad 10 | Wrist module schematic and PCB (`hardware/wrist_module`) |
| Autodesk Fusion | Wrist module enclosure (`hardware/models/Wrist Module`, `.f3z`; `.3mf` for printing) |
| A 3D-printer slicer | Printing the `.3mf` enclosure |

## Known gaps

- How `pyrealsense2` was installed on the team's Jetson, and the JetPack and librealsense versions, are not recorded.
- `object-detection` has no requirements file, so `flask` and `ultralytics` have to be installed by hand.
- No Python package versions are pinned except `pyserial>=3.5`.
