#!/bin/bash
# The fill-level beams live in a terminal window of its own on the desktop (tools/level_live.py); also from ssh.
#   tools/level_live.sh
U=$(id -u)
env DISPLAY="${DISPLAY:-:0}" WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}" XDG_RUNTIME_DIR="/run/user/$U" \
    DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$U/bus" \
    gnome-terminal --title "Feeder beams (Ctrl-C to stop)" --geometry 150x30 -- \
    bash -c "python3 '$(dirname "$(readlink -f "$0")")/level_live.py'; echo; read -p 'stopped - Enter to close '"
