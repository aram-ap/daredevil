# DareDevil

A wearable obstacle-detection aid for people who are blind or visually impaired. A depth camera on a chest harness finds obstacles within 2 m, and two wrist bracelets vibrate to show which side each one is on and how close it is.

**Release 1.0.** Start here:

| Document | For |
| --- | --- |
| [Installation guide](docs/release/INSTALL.md) | Setting up the Jetson, the hotspot, the start-up service and the bracelets from a fresh clone |
| [User guide](docs/release/USER_GUIDE.md) | Wearing it, what each vibration means, charging, troubleshooting |
| [Design document](docs/release/DESIGN.md) | How it works: depth pipeline, Jetson-to-bracelet protocol, firmware, hardware, tests |
| [Dependencies](docs/release/DEPENDENCIES.md) | Hardware, packages and tools, by component |
| [Style guide and Definition of Done](docs/release/STYLE_GUIDE_AND_DOD.md) | Team coding conventions and when work counts as done |
| [Task specs](docs/tasks/) | One file per task, with acceptance criteria mapped to tests |

The Test Plan and Report and the Release Summary are tabs in the team's shared User Story document.

### Project Overview

A concise summary of the problem, goals, scope, and tools behind this project.

#### Problem Statement

A computer-vision based system which uses a depth camera and a set of vibration motors along each wrist to identify obstacles and help the visually impaired avoid physical dangers.

This project will utilize an Intel RealSense Depth Camera, NVIDIA Jetson Orin Nano, ESP32 microcontrollers, small vibration motors, and Batteries for its hardware. Software will be developed to utilize the camera system to identify obstacles. Vibration motors will change intensity and pattern for giving general direction and/or identify specific dangers.


#### Project Goals

The goal by the end of class is to have a working software + hardware proof of concept that can reliably detect obstacles, provide haptic feedback to nearest obstacles, utilize variable vibration intensities, and be fully wearable.

#### Scope of Work

This will be a self-contained device. Self-powered and can be ran completely isolated.

#### Tech Stack

| Layer | Technology |
| --- | --- |
| Sensing | Intel RealSense D435i (depth + IMU), pyrealsense2 |
| Main computer | NVIDIA Jetson Orin Nano, Ubuntu (JetPack), Python 3, NumPy |
| Wireless link | Wi-Fi hotspot on a USB adapter (NetworkManager), UDP, a small framed binary protocol with CRC-8 |
| Bracelets | Seeed XIAO ESP32-C3, C++ with the Arduino framework, PlatformIO |
| Start-up | systemd service and bash scripts |
| Hardware design | KiCad 10 (PCB), Autodesk Fusion (enclosure) |
| Tests | pytest and unittest (Python), Unity via `pio test -e native` (firmware) |

#### How it works

```
D435i depth + IMU --> Jetson: remove floor and own hands --> left / center / right distance
   --> confirm over 3 frames --> distance to strength (0% past 2 m, 100% at 0.35 m)
   --> Wi-Fi (UDP 5005) --> left bracelet:  outer motors = left,  inner motors = ahead
                        --> right bracelet: outer motors = right, inner motors = ahead
```

If a bracelet hears nothing from the Jetson for 0.5 s, it turns its motors off and plays a "link lost" sweep, so silence is never mistaken for a clear path. Details are in the [design document](docs/release/DESIGN.md).

#### Repository map

| Folder | What is in it |
| --- | --- |
| [`depth-zones/`](depth-zones/) | The live system: depth filter, zone distances, strength curve, `run_daredevil_haptics.py` (main program) |
| [`source/jetson/`](source/jetson/) | Jetson side of the bracelet link (`daredevil_link`) and bracelet tools (`examples/`) |
| [`source/esp32/`](source/esp32/) | Bracelet firmware (PlatformIO) and `flash_bracelet.sh` |
| [`tools/`](tools/) | Hotspot, launcher and systemd service scripts |
| [`hardware/`](hardware/) | Wrist module PCB and enclosure |
| [`depth-clips/`](depth-clips/) | Record real depth clips and replay them through the live pipeline |
| [`depth-heatmap-live/`](depth-heatmap-live/) | Live depth heatmap from the Jetson in a browser |
| [`realsense-data-collection/`](realsense-data-collection/) | Camera distance-accuracy check |
| [`object-detection/`](object-detection/) | Experimental YOLO detection; not part of the live system |
| [`docs/`](docs/) | Release documents and task specs |

#### Quick start

On the Jetson, after following the [installation guide](docs/release/INSTALL.md):

```bash
sudo tools/install_haptics_service.sh install   # start at every power-up
tools/install_haptics_service.sh logs           # watch it run
tools/start_haptics.sh --mock                   # test the bracelets without the camera (stop the service first)
```

Flash a bracelet (one at a time, from `source/esp32`, after creating `include/secrets.h`):

```bash
./flash_bracelet.sh left
```

Run the tests (no hardware needed):

```bash
python -m pytest depth-zones depth-clips/tests realsense-data-collection/tests
```

```bash
cd source/jetson && python3 -m unittest discover -s tests
```

```bash
cd source/esp32 && pio test -e native
```

#### Hardware

Hardware design files live in [`hardware/`](hardware/). All PCB work is done in **KiCad 10**, and enclosures are modeled in **Autodesk Fusion**. See the [hardware README](hardware/README.md) for full details.

```
hardware/
+-- README.md
+-- models/                        3D models for enclosures
|   +-- Wrist Module/
|       +-- Wrist_Module_Enclosure.f3z    Fusion archive (editable source)
|       +-- Wrist Module Enclosure.3mf    Print-ready model (open in a slicer)
|       +-- enclosure.png                 Assembled render
|       +-- enclosure_exploded.png        Exploded render
+-- wrist_module/                  KiCad project for the wrist haptic board
    +-- wrist_module.kicad_pro     Project file (open this in KiCad)
    +-- wrist_module.kicad_sch     Schematic
    +-- wrist_module.kicad_pcb     PCB layout
    +-- wrist_module.kicad_prl     Local KiCad UI settings (per user)
    +-- Prints/                    Exported schematic and board renders
    |   +-- wrist_module.pdf       Schematic (PDF)
    |   +-- wrist_schematic.png    Schematic (PNG, made from the PDF)
    |   +-- wrist_module.png       Front render
    |   +-- pcb_traces.png         PCB layout showing copper traces
    |   +-- wrist_module_back.png  Back render
    +-- Library/                   Third-party symbols and footprints
        +-- 113991054/             Seeed XIAO ESP32C3 symbol, footprint, and 3D model
        +-- OPL_Kicad_Library-master/  Seeed Open Parts Library
```

##### Wrist Module

The wrist module is a small battery-powered board worn on each wrist. It drives up to five vibration motors that signal the direction and type of nearby obstacles.

| Schematic | PCB (front) | PCB (traces) |
| --- | --- | --- |
| ![Wrist module schematic](hardware/wrist_module/Prints/wrist_schematic.png) | ![Wrist module PCB, front](hardware/wrist_module/Prints/wrist_module.png) | ![Wrist module PCB layout with traces](hardware/wrist_module/Prints/pcb_traces.png) |

| Part | Purpose |
| --- | --- |
| Seeed XIAO ESP32-C3 | Microcontroller; controls motor intensity and patterns |
| ULN2003A | Darlington driver array that switches the motors |
| 5 x motor connectors (MOT 1-5) | Vibration motor outputs, each with a 1N5819 flyback diode |
| Battery connector (BATT CONN) | Battery power input |
| PWR SW (SPDT) | Main power switch |
| TOGG BTN | User push button |
| PWR LED | Power indicator |

To open the project, open `hardware/wrist_module/wrist_module.kicad_pro` in KiCad 10. If symbols or footprints show as missing, add the libraries under `hardware/wrist_module/Library/` in **Preferences -> Manage Symbol/Footprint Libraries** (as project-specific libraries).

The board is housed in a two-part 3D-printed enclosure (base and lid, fastened with four cap screws that also hold the PCB). The lid has openings for the push button and power LED, and the base has side cutouts for the connectors and switch. The editable Fusion source (`.f3z`) and a print-ready `.3mf` are in [`hardware/models/Wrist Module/`](hardware/models/Wrist%20Module/).

| Enclosure (assembled) | Enclosure (exploded) |
| --- | --- |
| ![Wrist module enclosure, assembled](hardware/models/Wrist%20Module/enclosure.png) | ![Wrist module enclosure, exploded with PCB](hardware/models/Wrist%20Module/enclosure_exploded.png) |
