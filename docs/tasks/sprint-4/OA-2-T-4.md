---
id: OA-2-T-4
story: OA-2
sprint: 4
assignee: Ilya Krasnyy
estimate_hours: 3
---

# Check the bracelet setup and flash each bracelet as left or right

## Description
Serves OA-2 (sort obstacles into left, right, and center zones and feel them on matching motors). Zones only reach the right motors if one bracelet is flashed as left and the other as right, both are on the same firmware, and each one is worn on the matching wrist. `check_bracelets.py` finds the bracelets over Wi-Fi or USB, lists every setup mistake together with the command that fixes it, then buzzes left and then right so the wearer can label each bracelet. `flash_bracelet.sh` flashes one bracelet with the chosen side and runs that check on it straight away. The hotspot password file stays out of git.
Implemented and merged in PR #29 (`source/esp32/flash_bracelet.sh`, `source/jetson/examples/check_bracelets.py`) and PR #30 (`.gitignore`). This task file records the work and maps each criterion to its existing test.
Out of scope: how the hub finds the bracelets and detects same-side conflicts (OA-2-T-3), starting the software at boot (WR-1), and fixing problems automatically (the check only reports them).

## Specs
- `source/jetson/examples/check_bracelets.py`:
  - `assess(found, conflicts, expect)` returns a list of problems, each with its fix. An empty list means the setup is right. It reports:
    - an expected side that was not found;
    - a board reporting an unknown side;
    - two boards claiming the same side, found over USB or in `UdpHub.conflicts`, with the `pio run -e <other side>` command to reflash one of them;
    - a motor count different from `protocol.NUM_MOTORS`;
    - different firmware versions on the two bracelets.
  - `expect` limits the check to one side, for use right after flashing a single board.
  - `buzz_each(bracelets, ...)` plays the boot pattern on each bracelet in turn, left first. It uses `PLAY_PATTERN` instead of motor commands, because a motor stream that stops triggers the link-lost pattern 0.5 s later. It returns each side's ACK status (`None` means no ACK).
  - Command line: `--wifi` or `--port <glob>`, `--expect both|left|right`, `--no-buzz`, `--wait` and `--udp-port`. Exit code 0 means everything is right; 1 means something needs fixing.
  - On exit it closes only the links, not the bracelets, so the check does not set off the link-lost pattern.
- `source/esp32/flash_bracelet.sh left|right [port]`:
  - Refuses to run without `include/secrets.h`.
  - Without a port, picks the only plugged-in XIAO ESP32-C3 (USB ID `303A:1001`, so the Jetson's own USB devices are skipped). It stops with a message if there is none or more than one.
  - Flashes `pio run -e <side>`, waits for the restart, then runs `check_bracelets --port <port> --expect <side>`.
- `.gitignore` ignores `source/esp32/include/secrets.h`. `secrets.example.h` remains the template.

## Requirements
- `assess` and `buzz_each` take plain data and fake bracelets, so they are tested without hardware.
- Every reported problem says how to fix it.
- Existing Python tests keep passing (`cd source/jetson && python3 -m unittest discover -s tests -v`).

## Acceptance criteria
1. Both sides on matching firmware give no problems, and a missing side is reported (`test_check_bracelets.py`: `test_both_sides_matching_firmware_is_ok`, `test_missing_side_is_reported`).
2. Two boards claiming the same side are reported once with the reflash command, whether found over USB or reported by the hub (`test_two_boards_with_the_same_side_are_reported_with_the_fix`, `test_hub_conflicts_are_reported_the_same_way`).
3. A wrong motor count and different firmware versions are reported (`test_wrong_motor_count_is_reported`, `test_different_firmware_versions_are_reported`).
4. With `expect` set to one side, only that side is checked (`test_expecting_one_side_only_checks_that_side`).
5. Each bracelet is buzzed with the boot pattern, left before right, and its ACK is reported (`test_buzzes_left_then_right_and_reports_acks`).
6. `flash_bracelet.sh` flashes a single plugged-in bracelet and the check that follows reports the requested side. With no XIAO, two XIAOs, or no `secrets.h`, it stops with a message (checked by hand).
7. `git status` does not list `source/esp32/include/secrets.h` after it is created (checked by hand).
