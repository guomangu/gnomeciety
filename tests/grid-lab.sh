#!/bin/bash
# Private Shell only. No session settings or application launch.
set -eu
cd "$(dirname "$0")/.."
vshell=vertical-workspaces@G-dH.github.com
if [[ ${1-} != inside ]]; then
    cards=1
    use_vs=0
    for arg in "$@"; do
        case "$arg" in
            --no-cards) cards=0 ;;
            --vshell) use_vs=1 ;;
            *) echo 'Usage: tests/grid-lab.sh [--vshell] [--no-cards]' >&2; exit 2 ;;
        esac
    done
    dir=$(mktemp -d /tmp/dd-grid.XXXXXXXX)
    trap 'rm -rf -- "$dir"' EXIT
    mkdir -m700 "$dir/run"
    mkdir -p "$dir/.local/share/applications" "$dir/.local/share/gnome-shell/extensions"
    if ((use_vs)); then
        source_dir="$HOME/.local/share/gnome-shell/extensions/$vshell"
        [[ -d "$source_dir" ]] || { echo 'V-Shell unavailable' >&2; exit 77; }
        cp -r "$source_dir/." "$dir/.local/share/gnome-shell/extensions/$vshell"
    fi
    env -i DD_GRID="$dir" DD_CARDS="$cards" DD_VSHELL="$use_vs" HOME="$dir" \
        XDG_RUNTIME_DIR="$dir/run" PATH=/usr/bin:/bin LANG=C.UTF-8 GIO_USE_VFS=local \
        GSETTINGS_BACKEND=keyfile LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=1 \
        timeout -k 5s 40s dbus-run-session -- bash tests/grid-lab.sh inside
    exit
fi
[[ $HOME == /tmp/dd-grid.* && $HOME == "$DD_GRID" && $XDG_RUNTIME_DIR == "$HOME/run" &&
   $GSETTINGS_BACKEND == keyfile && -n $DBUS_SESSION_BUS_ADDRESS ]]
ext="$HOME/.local/share/gnome-shell/extensions/grid-lab@example.org"
mkdir "$ext"
echo '{"uuid":"grid-lab@example.org","name":"Grid lab","description":"Test","shell-version":["51"]}' >"$ext/metadata.json"
cp tests/grid-lab.js "$ext/extension.js"
cp extension/activities.js "$ext/activities.js"
for i in {1..120}; do
    printf '[Desktop Entry]\nType=Application\nName=Grid %s\nExec=/usr/bin/true\nIcon=folder\n' "$i" \
        >"$HOME/.local/share/applications/grid$i.desktop"
done
gsettings set org.gnome.shell welcome-dialog-last-shown-version "99.0"
if ((DD_VSHELL)); then
    gsettings set org.gnome.shell enabled-extensions "['$vshell','grid-lab@example.org']"
else
    gsettings set org.gnome.shell enabled-extensions "['grid-lab@example.org']"
fi
gnome-shell --headless --wayland --no-x11 --wayland-display=wayland-ddgrid \
    --virtual-monitor=1280x720 --virtual-monitor=1024x768 >"$HOME/log" 2>&1 &
pid=$!
stop_shell() {
    kill "$pid" 2>/dev/null || :
    wait "$pid" || :
}
trap stop_shell EXIT
for i in {1..300}; do
    [[ ! -f "$HOME/result" ]] && kill -0 "$pid" 2>/dev/null || break
    sleep .1
done
grep -E 'GRID|grid-lab@example.org|JS ERROR|GNOME Shell-CRITICAL' "$HOME/log" | head -35 | cut -c1-320
grep -qx PASS "$HOME/result"
