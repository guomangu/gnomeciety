#!/bin/bash
# Run from the repository root. Never use the user's session or input devices.
set -eu
if [[ $# == 0 ]]; then
    home=$(mktemp -d /tmp/dd-lab.XXXXXXXX)
    trap 'rm -rf -- "$home"' EXIT
    mkdir -m700 "$home/run"
    env -i HOME="$home" DD_TEST_HOME="$home" XDG_RUNTIME_DIR="$home/run" PATH=/usr/bin:/bin \
        LANG=C.UTF-8 GIO_USE_VFS=local GSETTINGS_BACKEND=keyfile LIBGL_ALWAYS_SOFTWARE=1 \
        timeout 32s dbus-run-session -- bash "$0" shell
    exit
fi
[[ $HOME == /tmp/dd-lab.* && $HOME == "${DD_TEST_HOME:-}" && $XDG_RUNTIME_DIR == "$HOME/run" ]]
if [[ $1 == relay ]]; then
    sock=$XDG_RUNTIME_DIR/relay
    waypipe --socket "$sock" --no-gpu client &
    relay=$!
    trap 'kill "$relay" 2>/dev/null || true' EXIT
    for i in {1..30}; do [[ -S $sock ]] && break; sleep .05; done
    SDL_VIDEODRIVER=x11 waypipe --socket "$sock" --no-gpu --xwls --display waypipe-demo \
        server python3 tests/isolated-sdl.py
    exit
fi
dest="$HOME/.local/share/gnome-shell/extensions/lab@example.org"
mkdir -p "$dest"
cp extension/isolated*.js "$dest/"
cp tests/isolated-lab.js "$dest/extension.js"
echo '{"uuid":"lab@example.org","name":"lab","description":"private","shell-version":["51"]}' > "$dest/metadata.json"
gsettings set org.gnome.shell welcome-dialog-last-shown-version "99.0"
gsettings set org.gnome.shell enabled-extensions "['lab@example.org']"
gnome-shell --headless --wayland --no-x11 --wayland-display=wayland-lab \
    --virtual-monitor=1280x720 --virtual-monitor=768x1024 >"$HOME/shell" 2>&1 &
shell=$!
trap 'kill "$shell" 2>/dev/null || true; wait "$shell" || true' EXIT
for i in {1..50}; do [[ -S $XDG_RUNTIME_DIR/wayland-lab ]] && break; sleep .1; done
sleep 2
WAYLAND_DISPLAY=wayland-lab timeout 16s dbus-run-session -- kwin_wayland \
    --wayland-display wayland-lab --socket dd-lab --output-count 1 --fullscreen true \
    --no-global-shortcuts --no-kactivities --no-lockscreen \
    --exit-with-session "bash tests/isolated-lab.sh relay" >"$HOME/kwin" 2>&1 || true
if ! grep '^LAB PASS' "$HOME/kwin"; then
    tail -20 "$HOME/kwin"
    tail -15 "$HOME/shell"
    exit 1
fi
