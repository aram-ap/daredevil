# DareDevil 1.0: installation guide

This guide sets up a DareDevil 1.0 system from a fresh clone. When you finish, the Jetson starts the obstacle-to-vibration software at power-up, and both bracelets join its Wi-Fi hotspot by themselves.

There are three parts, done in this order:

1. [The Jetson](#1-the-jetson-chest-harness): camera software, Python packages, the bracelet hotspot and the start-up service.
2. [The bracelets](#2-the-bracelets-firmware): build and flash the firmware, one bracelet as left and one as right.
3. [First run](#3-first-run-check): check that everything talks.

For exact package versions, see [DEPENDENCIES.md](DEPENDENCIES.md). For how to wear and use the device, see [USER_GUIDE.md](USER_GUIDE.md).

Steps marked **UNVERIFIED** were written from the code and the team's notes. Nobody has yet re-run them on a freshly flashed Jetson.

## What you need

| Item | Notes |
| --- | --- |
| NVIDIA Jetson Orin Nano (JetPack, Ubuntu 24.04) | Runs the camera and haptics software |
| Intel RealSense D435i | Depth camera with IMU, on a USB 3 port |
| USB Wi-Fi adapter | Hosts the bracelet hotspot. The Jetson's built-in Wi-Fi stays free for normal networking |
| 2 x wrist module (XIAO ESP32-C3 PCB, 4 motors, LiPo battery) | See [hardware/README.md](../../hardware/README.md) |
| USB-C data cable | For flashing the bracelets |
| A laptop (macOS or Linux) | Optional. Flashing can also be done from the Jetson |

## 1. The Jetson (chest harness)

### 1.1 Get the code

```bash
git clone https://github.com/aram-ap/daredevil.git
cd daredevil
```

All later commands run from this `daredevil/` folder unless a step says otherwise.

### 1.2 System packages

```bash
sudo apt update
sudo apt install -y git python3-pip python3-venv python3-numpy python3-opencv network-manager
```

On the Jetson, use JetPack's OpenCV (`python3-opencv`). Do not `pip install opencv-python` over it (see `depth-zones/requirements.txt`).

### 1.3 The RealSense camera library (pyrealsense2): UNVERIFIED

The Jetson needs librealsense built with its Python bindings (`pyrealsense2`). The repository does not record how this was done on the team's Jetson. Follow Intel's Jetson guide in the librealsense repository: <https://github.com/IntelRealSense/librealsense/blob/master/doc/installation_jetson.md>. When building from source, turn on the Python bindings (`-DBUILD_PYTHON_BINDINGS=true`).

Check it with the camera plugged in:

```bash
python3 -c "import pyrealsense2 as rs; print(len(rs.context().devices), 'camera(s) found')"
```

Expected: `1 camera(s) found`.

### 1.4 Python environment

`tools/start_haptics.sh` uses the repository's `.venv` if it exists, otherwise the system `python3`. Create the venv with `--system-site-packages` so it can still see the system `pyrealsense2` and OpenCV:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r source/jetson/requirements.txt pytest
```

The live system only needs `numpy`, `pyrealsense2` and the code in this repository. `pyserial` is needed by the bracelet tools when a bracelet is on USB. `pytest` runs the tests.

`source/esp32/flash_bracelet.sh` looks for a separate venv at `source/jetson/.venv`. If that venv is missing, it falls back to `python3`. Either way, the Python it uses needs `pyserial`:

```bash
python3 -m venv source/jetson/.venv
source/jetson/.venv/bin/pip install -r source/jetson/requirements.txt
```

### 1.5 The bracelet hotspot

The bracelets join a Wi-Fi network called `daredevil-hotspot`, which the Jetson hosts on the USB Wi-Fi adapter. They send to the Jetson at `10.42.0.1`, UDP port `5005`. 10.42.0.1 is NetworkManager's default address for a hotspot.

Plug in the USB Wi-Fi adapter. Find its device name; it usually starts with `wlx`:

```bash
nmcli device status
```

Create the hotspot once. Choose your own password, at least 8 characters. It must match `WIFI_PASSWORD` in the bracelet's `secrets.h` (step 2.2).

```bash
sudo nmcli device wifi hotspot ifname <wifi-device> con-name daredevil-hotspot ssid daredevil-hotspot password '<password>'
```

Check that `tools/hotspot_up.sh` can bring it up:

```bash
sudo tools/hotspot_up.sh
```

Expected: `hotspot_up: starting 'daredevil-hotspot' on wlx...`. The script finds the adapter by where it is plugged in, not by its name, so a replacement adapter also works. It re-binds the connection to the adapter it finds. Run it again after swapping adapters.

### 1.6 Start the software at power-up

```bash
sudo tools/install_haptics_service.sh install
```

This installs and starts the systemd service `daredevil-haptics`. At every boot, the service:

- brings up the hotspot (`tools/hotspot_up.sh`);
- runs `tools/start_haptics.sh`, which starts `depth-zones/run_daredevil_haptics.py`;
- restarts the program 5 s after a crash (`Restart=on-failure`);
- stops with SIGINT, so the motors turn off.

Arguments after `install` are passed to the program. For example, for a camera worn 1.2 m above the floor:

```bash
sudo tools/install_haptics_service.sh install --cam-height 1.2
```

Other commands:

```bash
tools/install_haptics_service.sh status
```

```bash
tools/install_haptics_service.sh logs
```

```bash
sudo tools/install_haptics_service.sh uninstall
```

Use `HOTSPOT=<name>` before `install` for a hotspot connection with a different name, or `HOTSPOT=` to skip the hotspot step.

## 2. The bracelets (firmware)

This can be done on a laptop or on the Jetson.

### 2.1 Install PlatformIO

```bash
python3 -m pip install --user platformio
```

You can also use the PlatformIO extension for VS Code. The first build downloads the ESP32 toolchain (`espressif32`, Arduino framework) by itself.

### 2.2 Add the hotspot password

```bash
cd source/esp32
cp include/secrets.example.h include/secrets.h
```

Edit `include/secrets.h` so `WIFI_SSID` and `WIFI_PASSWORD` match the hotspot from step 1.5. Git ignores `secrets.h`. Never commit it.

### 2.3 Flash each bracelet

Plug in **one** bracelet at a time, with a USB-C data cable. Then, from `source/esp32`:

```bash
./flash_bracelet.sh left
```

Then unplug it, plug in the other bracelet, and run:

```bash
./flash_bracelet.sh right
```

The script:

- finds the plugged-in XIAO ESP32-C3 (USB ID `303A:1001`);
- builds and uploads the `left` or `right` image (`pio run -e <side> -t upload`);
- waits for the bracelet to restart;
- runs `examples.check_bracelets` on it.

Expected last line: `All good: left found and answering.` (or `right`). If more than one XIAO is plugged in, name the port: `./flash_bracelet.sh left /dev/ttyACM0`.

Mark each bracelet with its side. The released enclosures have braille markers for this.

## 3. First run check

1. Power on the Jetson and both bracelets. Each bracelet gives two soft pulses when it starts.
2. Watch the log:

   ```bash
   tools/install_haptics_service.sh logs
   ```

   Expected:
   - `[camera] depth + IMU OK`
   - `Live loop running.`
   - one line per bracelet: `[link] left bracelet connected at 10.42.0.x (fw 0.5)`, and the same for right

3. To test the bracelets without the camera, stop the service and run the mock sweep. It moves a pretend obstacle from 2.5 m to 0.35 m in the left, center and right zones in turn:

   ```bash
   sudo systemctl stop daredevil-haptics
   ```

   ```bash
   tools/start_haptics.sh --mock
   ```

   Press Ctrl+C to stop, then start the service again:

   ```bash
   sudo systemctl start daredevil-haptics
   ```

4. To check the bracelet setup over Wi-Fi (sides, firmware versions, same-side conflicts), stop the service first. Only one program can use UDP port 5005.

   ```bash
   cd source/jetson && python3 -m examples.check_bracelets --wifi
   ```

## 4. Run the automated tests

None of the tests need the camera or the bracelets. Run the Python ones from the repository root with `pytest` installed:

```bash
python -m pytest depth-zones depth-clips/tests realsense-data-collection/tests
```

```bash
pip install flask && python -m pytest object-detection/tests
```

```bash
cd source/jetson && python3 -m unittest discover -s tests
```

```bash
cd source/esp32 && pio test -e native
```

On release 1.0 the counts were: `depth-zones` 89, `depth-clips` 17, `realsense-data-collection` 9, `object-detection` 11, `source/jetson` 45, firmware 57 (228 in total, all passing).

Known issue: a plain `python -m pytest` from the root also collects `source/jetson/tests` (it is listed in `pytest.ini`), but cannot import `daredevil_link` there and reports 5 errors. Those tests pass with the `unittest` command above.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| `No module named 'pyrealsense2'` | The Python in use cannot see librealsense. Recreate `.venv` with `--system-site-packages`, or delete `.venv` so the system `python3` is used |
| `[camera] check 1/3 failed: no IMU ...` | The program restarts the camera up to `--imu-retries` times (default 2), then runs depth-only with a fixed pitch (`--pitch`, default 0). Check the USB 3 cable |
| `No bracelets yet. Is the hotspot up?` | `nmcli connection show --active` should list `daredevil-hotspot`. Run `sudo tools/hotspot_up.sh` |
| A bracelet never connects | Its `secrets.h` must match the hotspot name and password. Reflash it. A bracelet re-announces itself every second until linked |
| `hotspot_up: no USB Wi-Fi adapter found` | Plug in the adapter. The script waits 30 s (`HOTSPOT_WAIT`) |
| `Address already in use` from a bracelet tool | The service is using UDP 5005. `sudo systemctl stop daredevil-haptics` first |
| Two boards report the same side | `check_bracelets` prints the fix: reflash one with the other side |
