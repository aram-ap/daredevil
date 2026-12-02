---
id: WR-1-T-1
story: WR-1
sprint: 3
assignee: Aram Aprahamian
estimate_hours: 3
---

# Start the bracelet hotspot and the haptics script automatically when the Jetson boots

## Description
Serves WR-1 (the system starts on its own at boot). Running the system used to take three manual steps after every boot: bring up the hotspot the bracelets connect to, activate the right Python, and start `depth-zones/run_daredevil_haptics.py`. That is not possible for a wearer with no screen or keyboard. This task adds three scripts in `tools/`. Together they install a systemd service that brings up the hotspot on the USB Wi-Fi adapter, starts the haptics script, and restarts it if it crashes. Stopping the service turns every motor off.
Implemented and merged in commit `144e1ce` (PR #41). This task file records the work and maps each criterion to how it is checked.
Out of scope: creating the `daredevil-hotspot` NetworkManager connection (done once by hand), the bracelet firmware and flashing (OA-2-T-4), how the hub finds the bracelets (OA-2-T-3), and any change to `run_daredevil_haptics.py`.

## Specs
- `tools/hotspot_up.sh [connection]` (default `daredevil-hotspot`, run as root):
  - Finds the USB Wi-Fi adapter by its place on the USB bus, not by its name, so a replacement adapter with a different `wlx...` name still works. The built-in Wi-Fi card stays free for normal networking.
  - Waits up to `HOTSPOT_WAIT` seconds (default 30) for the adapter to appear and for NetworkManager to manage it.
  - Binds the connection to that adapter if it is bound elsewhere, then runs `nmcli connection up`.
  - Exits 1 with a message if there is no USB Wi-Fi adapter or no connection with that name.
- `tools/start_haptics.sh [args...]`:
  - Uses the repo's `.venv/bin/python` if it exists, otherwise the system `python3`.
  - `exec`s `run_daredevil_haptics.py` from `depth-zones/` with every argument passed through (for example `--mock`), so the Python process gets the stop signal directly.
- `tools/install_haptics_service.sh install|uninstall|status|logs`:
  - `install [script args...]` (root) writes `/etc/systemd/system/daredevil-haptics.service`, enables it and starts it. The service:
    - runs as the user who owns the repo, not root, with the `video` and `plugdev` groups for the camera and USB devices;
    - runs `hotspot_up.sh` as root before starting, and keeps going if the hotspot fails (`HOTSPOT=<name>` picks another connection, `HOTSPOT=` skips it);
    - runs `start_haptics.sh` with the arguments given to `install`;
    - stops with `SIGINT`, the same as Ctrl+C, so the script turns every motor off, and restarts 5 s after a crash.
  - `uninstall` disables and removes the service. `status` and `logs` show `systemctl status` and follow `journalctl`.
  - With no command, it prints its usage and exits 1.

## Requirements
- Bash, systemd and NetworkManager (`nmcli`) only, all already on the Jetson. No new dependencies.
- No change to the Python code.
- The scripts work from any clone location, because they find the repo from their own path.
- All three scripts pass `bash -n`.

## Acceptance criteria
1. After `sudo tools/install_haptics_service.sh install` and a reboot, the hotspot is up on the USB adapter and both bracelets connect and respond to obstacles with no one logged in (checked by hand).
2. `hotspot_up.sh` still brings up the hotspot after the USB Wi-Fi adapter is swapped for one with a different interface name, and exits 1 with a message when no USB adapter is plugged in (checked by hand).
3. `tools/start_haptics.sh --mock` starts the script with the repo's `.venv` when it exists and passes `--mock` through (checked by hand).
4. `sudo systemctl stop daredevil-haptics` turns every bracelet motor off before the service exits, and killing the Python process makes the service start it again about 5 s later (checked by hand).
5. Installing with `HOTSPOT=` writes a service with no hotspot step, and `uninstall` removes the service so it no longer starts at boot (checked by hand).
6. `bash -n` passes on all three scripts in `tools/`.
