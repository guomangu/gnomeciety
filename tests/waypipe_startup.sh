#!/bin/bash
# Private Shell, real session bus, simulated peers and no SSH or real applications.
set -euo pipefail
if [[ ${1:-} != inside ]]; then
    dir=$(mktemp -d /tmp/dd-waypipe.XXXXXXXX)
    trap 'rm -rf -- "$dir"' EXIT
    mkdir -m700 "$dir/run"
    env -i HOME="$dir" DD_LAB="$dir" XDG_RUNTIME_DIR="$dir/run" PATH=/usr/bin:/bin \
        LANG=C.UTF-8 GIO_USE_VFS=local GSETTINGS_BACKEND=keyfile LIBGL_ALWAYS_SOFTWARE=1 \
        timeout -k 3s 60s dbus-run-session -- bash "$0" inside 2>"$dir/session.log" || {
            status=$?
            tail -50 "$dir/session.log" >&2
            exit "$status"
        }
    exit
fi
[[ $HOME == /tmp/dd-waypipe.* && $HOME == "$DD_LAB" && $XDG_RUNTIME_DIR == "$HOME/run" ]]
uuid=$(python3 -c 'import json;print(json.load(open("extension/metadata.json"))["uuid"])')
schema=$(python3 -c 'import json;print(json.load(open("extension/metadata.json"))["settings-schema"])')
gnome-extensions install "build/$uuid.shell-extension.zip"
gsettings set org.gnome.shell welcome-dialog-last-shown-version "99.0"
folder="$HOME/.local/share/gnome-shell/extensions/$uuid/schemas"
glib-compile-schemas "$folder"
gsettings set org.gnome.shell enabled-extensions "['$uuid']"

cat > "$HOME/peers.py" <<'PY'
import os
from pathlib import Path

from dd import backend, core, input_profiles, service, waypipe_restore, waypipe_sessions

root = Path.home()
assert str(root).startswith('/tmp/dd-waypipe.') and str(root) == os.environ['DD_LAB']
core.hosts = lambda: {
    f'pc{i}': dict(name=f'Lab {i}', user='demo', interface='lan', permissions=['app.prepare'],
                   address=f'192.0.2.{i}', control_key='local', waypipe_key='key')
    for i in range(1, 6)
}
input_profiles.host_keys = lambda address: [('demo', address)]
store = waypipe_restore.Restore()
modes = ('current', 'app-isolated', 'game-isolated', 'app-isolated-pointer', 'current')
for host, mode in zip(core.hosts(), modes):
    app = 'Borderlands 2.desktop' if mode == 'game-isolated' else 'Demo.desktop'
    assert store.remember(host, app, 'auto', mode)
del store  # Force the manager to re-read persisted state.


def simulate(host, request, *, isolated=False):
    if request['op'] != 'app.prepare':
        raise ValueError('DENIED')
    with waypipe_sessions.reserve(host, request['app']) as slot:
        slot.observer.validate()
        if host in ('pc4', 'pc5') and not (root / 'online').exists():
            print('offline', host, flush=True)
            raise ValueError('HOST_OFFLINE')
        slot.observer.started(os.getpid())
        print('started', host, request['app'], isolated, flush=True)
        return {'ok': True, 'state': 'START_REQUESTED'}


backend.call = simulate
service.run()
PY
cleanup() {
    if (( $? )); then
        cat "$HOME/daemon" >&2
        tail -25 "$HOME/shell" >&2 || true
    fi
    kill ${shell:-} "$service" 2>/dev/null || true
}
PYTHONPATH="$PWD" python3 "$HOME/peers.py" >"$HOME/daemon" 2>&1 &
service=$!
trap cleanup EXIT
gdbus wait --session --timeout 5 org.example.DistributedDesktops1
gnome-shell --headless --wayland --no-x11 --wayland-display=wayland-lab \
    --virtual-monitor=1280x720 >"$HOME/shell" 2>&1 &
shell=$!
for i in {1..120}; do
    [[ $(grep -c '^started' "$HOME/daemon") -ge 3 && $(grep -c '^offline' "$HOME/daemon") -ge 2 ]] && break
    sleep .2
done
gnome-extensions info "$uuid" | grep 'State: ACTIVE'
[[ $(grep -c '^started' "$HOME/daemon") -eq 3 ]]
for i in 4 5; do grep -q "^offline pc$i$" "$HOME/daemon"; done
gsettings --schemadir "$folder" set "$schema" restore-sessions false
touch "$HOME/online"
sleep 11
[[ $(grep -c '^started' "$HOME/daemon") -eq 3 ]]
gsettings --schemadir "$folder" set "$schema" restore-sessions true
for i in {1..65}; do
    [[ $(grep -c '^started' "$HOME/daemon") -ge 5 ]] && break
    sleep .2
done
[[ $(grep -c '^started' "$HOME/daemon") -eq 5 ]]
for i in {1..5}; do [[ $(grep -c "^started pc$i " "$HOME/daemon") -eq 1 ]]; done
gnome-extensions disable "$uuid"
echo 'Waypipe startup: 3/5, paused, 5/5 without duplicates'
