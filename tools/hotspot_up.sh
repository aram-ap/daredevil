#!/usr/bin/env bash
# tools/hotspot_up.sh
#
# Brings up the bracelet Wi-Fi hotspot on the USB Wi-Fi adapter, so the
# Jetson's built-in Wi-Fi card stays free for normal networking.
#
#     sudo tools/hotspot_up.sh                      # connection "daredevil-hotspot"
#     sudo tools/hotspot_up.sh <connection-name>
#
# The adapter is found by where it is plugged in (its sysfs device sits under a
# USB bus), not by name, so a replacement adapter with a different MAC (and so
# a different wlx... interface name) still works. The hotspot connection is
# re-bound to that interface each time before it is brought up.

set -euo pipefail

CON="${1:-daredevil-hotspot}"
WAIT_S="${HOTSPOT_WAIT:-30}"   # USB adapters can show up a few seconds after boot

find_usb_wifi() {
    local d
    for d in /sys/class/net/*; do
        [[ -d "$d/wireless" || -d "$d/phy80211" ]] || continue
        if readlink -f "$d/device" | grep -q '/usb[0-9]*/'; then
            basename "$d"
            return 0
        fi
    done
    return 1
}

IFACE=""
for ((i = 0; i < WAIT_S; i++)); do
    IFACE="$(find_usb_wifi)" && break
    sleep 1
done
if [[ -z "$IFACE" ]]; then
    echo "hotspot_up: no USB Wi-Fi adapter found after ${WAIT_S}s; hotspot not started." >&2
    exit 1
fi

if ! nmcli -t -f NAME connection show | grep -qx "$CON"; then
    echo "hotspot_up: NetworkManager has no connection named '$CON'." >&2
    exit 1
fi

current="$(nmcli -g connection.interface-name connection show "$CON")"
if [[ "$current" != "$IFACE" ]]; then
    echo "hotspot_up: binding '$CON' to $IFACE (was '${current:-any}')"
    nmcli connection modify "$CON" connection.interface-name "$IFACE"
fi

# Wait for NetworkManager to take over the adapter before activating.
for ((i = 0; i < WAIT_S; i++)); do
    state="$(nmcli -g GENERAL.STATE device show "$IFACE" 2>/dev/null || true)"
    [[ -n "$state" && "$state" != *unmanaged* && "$state" != *unavailable* ]] && break
    sleep 1
done

echo "hotspot_up: starting '$CON' on $IFACE"
nmcli connection up "$CON" ifname "$IFACE"
