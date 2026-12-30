#!/bin/bash
set -eu
[[ "$HOME" == /tmp/dd-lab.* && "$HOME" == "$DD_TEST_HOME" && "$XDG_RUNTIME_DIR" == "$HOME/run" ]]
unset QT_PLUGIN_PATH DD_POINTER_OWNER WAYLAND_DEBUG; export PYTHONPATH="$PWD"
    sock=$XDG_RUNTIME_DIR/relay
    waypipe --socket "$sock" --no-gpu client &
    relay=$!
    trap 'kill "$relay" 2>/dev/null || true' EXIT
    for i in {1..30}; do [[ -S $sock ]] && break; sleep .05; done
    SDL_VIDEODRIVER=x11 waypipe --socket "$sock" --no-gpu --xwls --display waypipe-demo \
        server python3 tests/isolated-sdl.py --native
    exit
