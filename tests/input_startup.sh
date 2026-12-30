#!/bin/bash
# Private Shell, keyfile settings and a fake companion. No network or real input.
set -eu
if [[ $# == 0 ]]; then
    dir=$(mktemp -d /tmp/dd-startup.XXXXXXXX)
    trap 'rm -rf -- "$dir"' EXIT
    mkdir -m700 "$dir/run" "$dir/bin"
    env -i HOME="$dir" DD_LAB="$dir" XDG_RUNTIME_DIR="$dir/run" PATH="$dir/bin:/usr/bin:/bin" \
        LANG=C.UTF-8 GIO_USE_VFS=local GSETTINGS_BACKEND=keyfile LIBGL_ALWAYS_SOFTWARE=1 \
        timeout 32s dbus-run-session -- bash "$0" inside
    exit
fi
[[ $HOME == /tmp/dd-startup.* && $HOME == "$DD_LAB" && $XDG_RUNTIME_DIR == "$HOME/run" ]]
cat > "$HOME/bin/distributed-desktops" <<'SCRIPT'
#!/bin/bash
if [[ $1 == input-share ]]; then
    echo "$1 $2 $3 $4" >> "$HOME/started"
    echo ARMED
    cat >/dev/null
    echo stopped >> "$HOME/started"
fi
SCRIPT
chmod 700 "$HOME/bin/distributed-desktops"
uuid=$(python3 -c 'import json;print(json.load(open("extension/metadata.json"))["uuid"])')
schema=$(python3 -c 'import json;print(json.load(open("extension/metadata.json"))["settings-schema"])')
gnome-extensions install "build/$uuid.shell-extension.zip"
gsettings set org.gnome.shell welcome-dialog-last-shown-version "99.0"
folder="$HOME/.local/share/gnome-shell/extensions/$uuid/schemas"
glib-compile-schemas "$folder"
pin=$(printf '%064d' 0)
gsettings --schemadir "$folder" set "$schema" input-presets "[('lab', 'receive', '$pin')]"
gsettings --schemadir "$folder" set "$schema" input-startup "$pin"
gsettings set org.gnome.shell enabled-extensions "['$uuid']"
# Drive only the disposable copy in the nested Shell. The companion has no devices.
python3 - "$folder/../extension.js" <<'PYTEST'
from pathlib import Path
import sys
p = Path(sys.argv[1])
source = p.read_text()
marker = '    enable() {'
assert source.count(marker) == 1
p.write_text(source.replace(marker, marker + '''
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 3000, () => {
            const share = this.inputShare;
            const session = share.session;
            const steps = [
                () => Main.overview.hide(),
                () => Main.overview.showApps(),
                () => Main.overview.hide(),
                () => Main.overview.show(),
                () => Main.overview.hide(),
                () => Main.overview.showApps(),
                () => Main.overview.hide(),
            ];
            let step = 0;
            GLib.timeout_add(GLib.PRIORITY_DEFAULT, 800, () => {
                const same = session?.ready && share.session === session && share.icon.visible;
                if (!same || (step && Main.overview.visible !== (step % 2 === 0)) || step === steps.length) {
                    const ok = same && step === steps.length && !Main.overview.visible;
                    GLib.file_set_contents(GLib.get_home_dir() + '/overview', ok ? 'ok' : 'failed ' + step);
                    return GLib.SOURCE_REMOVE;
                }
                steps[step++]();
                return GLib.SOURCE_CONTINUE;
            });
            return GLib.SOURCE_REMOVE;
        });
'''))
PYTEST
gnome-shell --headless --wayland --no-x11 --wayland-display=wayland-lab \
    --virtual-monitor=1280x720 >"$HOME/shell" 2>&1 &
shell=$!
trap 'kill "$shell" 2>/dev/null || true' EXIT
for i in {1..80}; do [[ -f $HOME/started ]] && break; sleep .15; done
gnome-extensions info "$uuid"|grep 'State: ACTIVE'
if ! grep -q '^input-share lab receive --resume$' "$HOME/started"; then
    tail -12 "$HOME/shell"
    exit 1
fi
for i in {1..100}; do [[ -f $HOME/overview ]] && break; sleep .15; done
if ! grep -qx ok "$HOME/overview"; then
    cat "$HOME/overview" "$HOME/started" || true
    tail -15 "$HOME/shell"
    exit 1
fi
echo 'Application grid and overview kept the original session'
gnome-extensions disable "$uuid"
for i in {1..20}; do grep -q '^stopped$' "$HOME/started" && break; sleep .1; done
cat "$HOME/started"
[[ $(wc -l <"$HOME/started") == 2 ]]
grep -q '^stopped$' "$HOME/started"
