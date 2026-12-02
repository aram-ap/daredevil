#!/usr/bin/env bash
# tools/start_haptics.sh
#
# Launcher for depth-zones/run_daredevil_haptics.py. The systemd service
# installed by tools/install_haptics_service.sh runs this at boot, but it also
# works by hand:
#     tools/start_haptics.sh            # live camera
#     tools/start_haptics.sh --mock     # any args are passed to the script
#
# Uses the repo's .venv if it exists, otherwise the system python3.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DIR="$REPO_DIR/depth-zones"

if [[ -x "$REPO_DIR/.venv/bin/python" ]]; then
    PYTHON="$REPO_DIR/.venv/bin/python"
else
    PYTHON="$(command -v python3)"
fi

cd "$APP_DIR"
echo "Starting run_daredevil_haptics.py with $PYTHON $*"
# exec so the Python process gets systemd's SIGINT directly and can turn the motors off.
exec "$PYTHON" -u run_daredevil_haptics.py "$@"
