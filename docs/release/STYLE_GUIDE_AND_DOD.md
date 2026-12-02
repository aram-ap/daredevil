# DareDevil: style guide and Definition of Done

These are the conventions the team has actually followed in this repository.

## Style guide

### Every file
- Starts with a short comment or docstring saying what the file is, which task or story it serves, and how to run it.
- Anything not yet checked on the real hardware is marked `UNVERIFIED` or `PLACEHOLDER` in a comment, so a reader can tell a guess from a measured value.
- Hardware-dependent code is kept thin; the logic around it is written so it can be tested on a laptop.

### Python (Jetson, vision, tools)
- 4-space indent. `snake_case` for functions, variables and file names; `CamelCase` for classes; `UPPER_SNAKE` for constants. Lines stay near 100 characters.
- Type hints on public functions; a one-line docstring on each public function and class.
- Optional or hardware-only imports (`pyrealsense2`, `serial`) are imported inside the function that needs them, so everything else works and tests run without the hardware.
- Tests use pytest: files named `test_*.py`, one test per behavior, and a docstring saying what it checks. Task tests are named with the task id and put in the folder's `tests/` directory (for example `test_ER_2_T_1_replay_live_pipeline.py`). Tests use synthetic data and never need the camera, bracelets or clip files.

### Firmware (C++, ESP32-C3)
- `#pragma once` in headers, 2-space indent, `camelCase` methods and variables, a trailing underscore on private members (`startMs_`), `UPPER_SNAKE` for constants and `#define`s.
- Logic lives in headers under `source/esp32/include/` and takes the time as a parameter (`nowMs`) instead of calling the hardware, so `pio test -e native` can test it on a computer. `src/main.cpp` only connects the logic to the pins.
- Pins, timings and the hotspot address live in `config.h`. The Wi-Fi name and password live only in `secrets.h`, which is git-ignored; `secrets.example.h` is the template.

### Shell scripts
- Start with `#!/usr/bin/env bash`, a comment block giving the purpose and usage examples, and `set -euo pipefail`.

### The Jetson-to-bracelet message format
- Defined in `source/jetson/daredevil_link/protocol.py` and `source/esp32/include/protocol.h`. Change both in the same pull request and update the matching tests, which check the bytes and ids match.

### Git
- One task per branch (`task/<id>`; other work uses `feature/...` or `docs/...`) and one task per pull request. Merge with a merge commit; do not squash.
- Task commits start with the task id: `ER-2-T-1: task spec`, then `ER-2-T-1: replay recorded depth clips through the live pipeline`. Other commits use a short imperative subject.
- A pull request names the task, says what changed, how it was tested and what was not verified, and is reviewed by a teammate other than the author.
- Everyone pushes their own work under their own name.

## Definition of Done

### A task is done when
1. The task file `docs/tasks/sprint-N/<id>.md` exists, with its specs and numbered acceptance criteria, and was committed first and tagged `<id>-base`.
2. The code and its tests are in a pull request that names the task, and every acceptance criterion has a test (or, if it needs hardware, a recorded hand check).
3. All existing tests still pass, and the new tests pass without hardware.
4. A teammate has reviewed the pull request and it is merged to `main`; the merge is tagged `<id>-done`.
5. Anything checked on the hardware has its measured result written down (sprint report, test report or the task file), not only remembered.
6. README or docs are updated if how to run something changed.
7. The task's card on the scrum board is moved to Completed.

### A user story is done when
- All of its tasks are done, or the ones left are moved to the product backlog on purpose.
- Its acceptance test from the sprint plan has been run on the real system and passed, and the result is in the Test Plan and Report. A story that was only checked informally is reported as partly delivered, not done.
- The Product Owner has accepted it, and it is counted in the burn-up chart.

### A sprint is done when
- The sprint report lists what was completed and what was not, with the reason, and its numbers match the scrum board and burn-up chart.
- Unfinished tasks are carried over or dropped, and dropped ones are shown in the Dropped column rather than deleted.

### The release is done when
- All stories counted as delivered meet the story definition above, and the Release Summary lists known problems and the product backlog.
- `main` runs: the automated tests pass, and the install guide works from a fresh clone.
- Source code, tests, scrum documents, test plan and report, release summary and release documents are all on the release branch.
