---
id: OA-2-T-3
story: OA-2
sprint: 4
assignee: Ilya Krasnyy
estimate_hours: 4
---

# Run both bracelets at once over Wi-Fi and catch two boards flashed as the same side

## Description
Serves OA-2 (sort obstacles into left, right, and center zones and feel them on matching motors). Both bracelets join the Jetson's hotspot, and the Jetson drives them at the same time through one UDP socket. Each bracelet announces its side until the Jetson starts sending to it. The Jetson registers it under that side and sends each command only to that bracelet. If two boards were flashed with the same side, the Jetson reports it instead of switching commands back and forth between them.
Implemented and merged in PR #10 (the hub and announcements) and PR #29 (same-side conflict detection) in `source/esp32/` and `source/jetson/`. This task file records the work and maps each criterion to its existing test.
Out of scope: the setup check and flash helper (OA-2-T-4), turning zone distances into motor strengths (`run_daredevil_haptics.py`), and the USB serial link, which is kept as a backup.

## Specs
- `source/esp32/include/announcer.h`: `Announcer(periodMs, silenceMs)` with `onLinkFrame(nowMs)` and `shouldAnnounce(nowMs)`.
  - The bracelet announces right after boot, then every `periodMs` (`ANNOUNCE_PERIOD_MS 1000` in `config.h`) while no Jetson frame has arrived over Wi-Fi.
  - It stays quiet while frames keep arriving, and starts announcing again as soon as the link goes silent.
- `source/jetson/daredevil_link/udp.py`: `UdpHub(bind, clock)` owns one non-blocking UDP socket on port `DEFAULT_PORT` (5005).
  - `poll()` reads every waiting datagram. A datagram from a known bracelet goes to that bracelet's `UdpTransport`. From an unknown address, only a valid `IDENTITY` frame registers a bracelet; anything else, including a frame with a bad CRC, is ignored.
  - `hub.bracelets["left"]` and `hub.bracelets["right"]` are ordinary `Bracelet` objects, so `set_motors`, `heartbeat` and `play_pattern` work the same as over USB. `peer_address(side)` returns where commands for that side go.
  - A bracelet that announces again from a new address (after a reboot) keeps the same `Bracelet` object, so code holding it keeps working.
- Same-side conflict (PR #29):
  - `hub.conflicts` maps a side to every IP seen claiming it at the same time.
  - A different IP that claims a side whose owner announced less than `CONFLICT_WINDOW_S` (3 s) ago is a conflict. The first board keeps the side.
  - The same IP on a new port is a reboot, not a conflict. A new IP after the old board went quiet replaces it.

## Requirements
- `Announcer` has no hardware calls, so it runs in `pio test -e native`.
- The hub tests run over real localhost sockets. The conflict tests use a fake clock and made-up hotspot addresses, so no hardware or waiting is needed.
- The UDP port is the same in `config.h` and `udp.py`.
- Existing firmware and Python tests keep passing (`cd source/jetson && python3 -m unittest discover -s tests -v`, `cd source/esp32 && pio test -e native`).

## Acceptance criteria
1. The bracelet announces right after boot and every period while unlinked, stays quiet while Jetson frames keep arriving, and resumes right after the link goes silent (`test_announcer`: `test_announces_immediately_after_boot`, `test_repeats_every_period_while_unlinked`, `test_stays_quiet_while_jetson_frames_keep_arriving`, `test_resumes_right_after_link_goes_silent`).
2. An announcement registers the bracelet by its side, and commands go to the address it announced from (`test_udp.py`: `test_announcement_registers_bracelet_by_side`, `test_commands_go_to_the_announcing_address`).
3. With both bracelets registered, a reply reaches only the bracelet that sent it (`test_replies_reach_only_the_matching_bracelet`).
4. Unknown senders, junk data and announcements with a bad CRC register nothing (`test_unknown_senders_and_garbage_are_ignored`, `test_announcement_with_bad_crc_is_ignored`).
5. A bracelet announcing from a new address keeps the same `Bracelet` object, and commands follow it to the new address (`test_reannounce_from_new_address_moves_the_same_bracelet`).
6. Two boards claiming the same side are reported in `hub.conflicts` and the first board keeps the side, even when the duplicate shows up while the owner is still announcing (`test_two_boards_claiming_the_same_side_are_reported`, `test_owner_reannouncing_keeps_a_late_duplicate_a_conflict`).
7. A reboot on a new port, a replacement board after the old one went quiet, and a left and right bracelet on different IPs are not conflicts (`test_reboot_with_same_ip_and_new_port_is_not_a_conflict`, `test_new_ip_after_the_old_board_went_quiet_replaces_it`, `test_left_and_right_on_different_ips_are_not_a_conflict`).
8. On the Jetson's hotspot, both bracelets link up together and each vibrates only for its own side's commands (checked by hand).
