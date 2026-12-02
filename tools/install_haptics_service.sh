#!/usr/bin/env bash
# tools/install_haptics_service.sh
#
# Installs a systemd service that starts depth-zones/run_daredevil_haptics.py
# when the Jetson boots, and restarts it if it crashes (e.g. camera not ready).
#
#     sudo tools/install_haptics_service.sh install [script args...]
#     sudo tools/install_haptics_service.sh uninstall
#     tools/install_haptics_service.sh status
#     tools/install_haptics_service.sh logs
#
# Examples:
#     sudo tools/install_haptics_service.sh install
#     sudo tools/install_haptics_service.sh install --cam-height 1.2 --wait 10
#
# Before starting the script, the service brings up the Wi-Fi hotspot the
# bracelets connect to on the USB Wi-Fi adapter (tools/hotspot_up.sh; nmcli
# connection "daredevil-hotspot", override with HOTSPOT=<name> when
# installing, or HOTSPOT= to skip).
#
# Stopping the service sends SIGINT, the same as Ctrl+C, so the script turns
# every motor off before it exits.

set -euo pipefail

SERVICE=daredevil-haptics
UNIT_PATH="/etc/systemd/system/$SERVICE.service"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LAUNCHER="$REPO_DIR/tools/start_haptics.sh"
HOTSPOT_UP="$REPO_DIR/tools/hotspot_up.sh"
HOTSPOT="${HOTSPOT-daredevil-hotspot}"

need_root() {
    if [[ $EUID -ne 0 ]]; then
        echo "Run with sudo: sudo $0 $*" >&2
        exit 1
    fi
}

# The user that owns the repo runs the script (not root).
run_user() {
    if [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != root ]]; then
        echo "$SUDO_USER"
    else
        stat -c %U "$REPO_DIR"
    fi
}

install_service() {
    need_root install "$@"
    local user group args="" hotspot_line=""
    user="$(run_user)"
    group="$(id -gn "$user")"
    chmod +x "$LAUNCHER" "$HOTSPOT_UP"

    for a in "$@"; do args+=" $(printf '%q' "$a")"; done
    if [[ -n "$HOTSPOT" ]]; then
        # "+" runs this one step as root; "-" keeps going if the hotspot fails to start.
        hotspot_line="ExecStartPre=-+$HOTSPOT_UP $(printf '%q' "$HOTSPOT")"
    fi

    cat > "$UNIT_PATH" <<UNIT
[Unit]
Description=Daredevil depth zones -> haptic bracelets
Wants=NetworkManager.service
After=NetworkManager.service network.target

[Service]
Type=simple
User=$user
Group=$group
SupplementaryGroups=video plugdev
WorkingDirectory=$REPO_DIR/depth-zones
Environment=PYTHONUNBUFFERED=1
$hotspot_line
ExecStart=$LAUNCHER$args
KillSignal=SIGINT
TimeoutStopSec=10
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT

    systemctl daemon-reload
    systemctl enable "$SERVICE.service"
    systemctl restart "$SERVICE.service"
    echo "Installed $UNIT_PATH (runs as $user) and started it."
    echo "Logs:  journalctl -u $SERVICE -f"
}

uninstall_service() {
    need_root uninstall
    systemctl disable --now "$SERVICE.service" 2>/dev/null || true
    rm -f "$UNIT_PATH"
    systemctl daemon-reload
    echo "Removed $SERVICE.service."
}

case "${1:-}" in
    install)   shift; install_service "$@" ;;
    uninstall) uninstall_service ;;
    status)    systemctl status "$SERVICE.service" --no-pager ;;
    logs)      journalctl -u "$SERVICE.service" -f ;;
    *)
        sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'
        exit 1
        ;;
esac
