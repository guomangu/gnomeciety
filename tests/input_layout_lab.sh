#!/bin/bash
set -eu
if [[ $# == 0 ]]; then
 dir=$(mktemp -d /tmp/dd-edge.XXXXXXXX)
 trap 'rm -rf -- "$dir"' EXIT
 mkdir -m700 "$dir/run"
 env -i HOME="$dir" XDG_RUNTIME_DIR="$dir/run" PATH=/usr/bin:/bin LANG=C.UTF-8 GTK_A11Y=none GSETTINGS_BACKEND=memory GSK_RENDERER=cairo MESA_SHADER_CACHE_DISABLE=true timeout 20s dbus-run-session -- bash "$0" inside
 exit
fi
[[ $HOME == /tmp/dd-edge.* && $XDG_RUNTIME_DIR == "$HOME/run" ]]
gnome-shell --headless --wayland --no-x11 --wayland-display=wayland-lab --virtual-monitor=1280x720 --virtual-monitor=768x1024 >"$HOME/shell" 2>&1 &
shell=$!
cleanup() {
    kill "$shell" 2>/dev/null || true
    wait "$shell" 2>/dev/null || true
}
trap cleanup EXIT
sleep 3
WAYLAND_DISPLAY=wayland-lab python3 tests/input_layout_lab.py >"$HOME/result"
cat "$HOME/result"
grep -qx 'left startup' "$HOME/result"
