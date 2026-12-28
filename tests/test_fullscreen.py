"""Run the actual handoff with fake Shell windows, no RDP session."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from dd import display_link


class Fullscreen(unittest.TestCase):
    def test_profile_hint_stays_local(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch("dd.display_link.GLib.get_user_data_dir", return_value=tmp), \
                patch("dd.display_link.shutil.which", return_value="/usr/bin/remmina"), \
                patch.dict("os.environ", WAYLAND_DISPLAY="fake"), \
                patch("dd.display_link.subprocess.Popen") as start:
            folder = Path(tmp) / "remmina"
            folder.mkdir()
            profile = folder / "local.remmina"
            profile.write_text("[remmina]\nserver=10.1.2.3\nprotocol=RDP\nname=Écran 1\n")
            self.assertEqual(display_link.start("10.1.2.3"),
                             {"state": "START_REQUESTED", "profile": "Écran 1"})
            self.assertEqual(start.call_args.args[0][1:], ["--enable-fullscreen", "--connect", str(profile)])

    def test_handoff(self):
        module = (Path(__file__).resolve().parents[1] / "extension/fullscreen.js").as_uri()
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "test.js"
            script.write_text("import {DisplayHandoff} from '" + module + "';\n" + SCENARIO)
            subprocess.run(["gjs", "-m", script], timeout=4, check=True)


SCENARIO = """
function check(ok) { if (!ok) throw Error('handoff'); }
function win(title, full=false) {
    return {title, full, calls: 0,
        get_title() {return this.title;},
        is_fullscreen() {return this.full;},
        make_fullscreen() {this.calls++; this.full = true;}};
}
let windows = [win('Remmina'), win('Other')];
let activations = [];
const watch = () => new DisplayHandoff(() => windows, w => activations.push(w));
let h = watch();
const tick = () => h.tick(null, 'Office');
check(tick() === 'wait');
windows.push(win('Unrelated'));
tick(); tick();
check(!activations.length);
const target = win('Office - Remmina');
windows.push(target);
check(tick() === 'wait' && !activations.length);
tick();
check(tick() === 'done' && activations[0] === target && target.calls === 1);
target.full = false;
tick();
check(target.calls === 1);
h = watch();
for (let i=0; i<60; i++) check(tick() === 'wait');
check(tick() === 'timeout' && activations.length === 1);
windows[1].title = 'Office';
windows.push(win('Office'));
tick(); tick();
check(activations.length === 1);
windows = [];
h = watch();
const native = win('Office', true);
windows.push(native);
tick(); tick();
check(tick() === 'done' && !native.calls && activations[1] === native);
h = watch();
native.title = 'Other';
windows.push(win('Office'), win('Office'));
tick(); tick();
check(activations.length === 2);
"""
