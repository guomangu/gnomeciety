#!/bin/bash
# Private Shell and four disposable GTK windows. All settings use a fresh keyfile.
set -eu
cd "$(dirname "$0")/.."
vshell=vertical-workspaces@G-dH.github.com
if [[ ${1-} != inside ]]; then
    repair=0
    primary=false
    native=0
    isolate=0
    use_vs=0
    for arg in "$@"; do
        case "$arg" in
            --repair) repair=1; use_vs=1 ;;
            --only-primary) primary=true ;;
            --native) native=1 ;;
            --isolate) isolate=1; use_vs=1 ;;
            --vshell) use_vs=1 ;;
            *) echo 'Usage: tests/overview-lab.sh [--vshell] [--only-primary] [--native] [--isolate] [--repair]' >&2; exit 2 ;;
        esac
    done
    if ((repair)); then primary=true; isolate=1; fi
    dir=$(mktemp -d /tmp/dd-overview.XXXXXXXX)
    trap 'rm -rf -- "$dir"' EXIT
    mkdir -m700 "$dir/run"
    mkdir -p "$dir/.local/share/gnome-shell/extensions"
    if ((use_vs)); then
        source_dir="$HOME/.local/share/gnome-shell/extensions/$vshell"
        [[ -d "$source_dir" ]] || { echo 'V-Shell unavailable' >&2; exit 77; }
        cp -r "$source_dir/." "$dir/.local/share/gnome-shell/extensions/$vshell"
    fi
    env -i DD_REPAIR="$repair" DD_OVERVIEW="$dir" DD_PRIMARY="$primary" DD_ISOLATE="$isolate" DD_NATIVE="$native" DD_VSHELL="$use_vs" HOME="$dir" \
        XDG_RUNTIME_DIR="$dir/run" PATH=/usr/bin:/bin LANG=C.UTF-8 GIO_USE_VFS=local \
        GSETTINGS_BACKEND=keyfile LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=1 GTK_A11Y=none GSK_RENDERER=cairo \
        timeout -k 5s 40s dbus-run-session -- bash tests/overview-lab.sh inside
    exit
fi
[[ $HOME == /tmp/dd-overview.* && $HOME == "$DD_OVERVIEW" && $XDG_RUNTIME_DIR == "$HOME/run" &&
   $GSETTINGS_BACKEND == keyfile && -n $DBUS_SESSION_BUS_ADDRESS ]]
ext="$HOME/.local/share/gnome-shell/extensions/overview-lab@example.org"
mkdir "$ext"
echo '{"uuid":"overview-lab@example.org","name":"Overview lab","description":"Test","shell-version":["51"]}' >"$ext/metadata.json"
cp extension/*.js "$ext/"
echo 'export {workspaceActions};' >>"$ext/screens.js"
cp tests/overview-lab.js "$ext/extension.js"
gsettings set org.gnome.mutter dynamic-workspaces false
gsettings set org.gnome.desktop.wm.preferences num-workspaces 2
gsettings set org.gnome.mutter workspaces-only-on-primary "$DD_PRIMARY"
if ((DD_NATIVE)); then
    gsettings set org.gnome.desktop.interface enable-hot-corners false
else
    gsettings set org.gnome.desktop.interface enable-hot-corners true
fi
gsettings set org.gnome.shell welcome-dialog-last-shown-version "99.0"
if ((DD_VSHELL)); then
    schemas="$HOME/.local/share/gnome-shell/extensions/$vshell/schemas"
    set_vs() {
        gsettings --schemadir "$schemas" set org.gnome.shell.extensions.vertical-workspaces "$1" "$2"
    }
    set_vs ws-switcher-mode "$DD_ISOLATE"
    set_vs secondary-ws-thumbnails-position 2
    set_vs ws-thumbnails-position 5
    set_vs show-wst-labels 0
    set_vs show-wst-labels-on-hover true
    set_vs close-ws-button-mode 2
    gsettings set org.gnome.shell enabled-extensions "['$vshell','overview-lab@example.org']"
else
    gsettings set org.gnome.shell enabled-extensions "['overview-lab@example.org']"
fi
gnome-shell --headless --wayland --no-x11 --wayland-display=wayland-ddoverview \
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
grep -E 'OVERVIEW|overview-lab@example.org|JS ERROR|GNOME Shell-CRITICAL' "$HOME/log" | head -55 | cut -c1-320
grep -qx PASS "$HOME/result"
