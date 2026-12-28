"""Run the GNOME profile form with local GJS and in-memory widget doubles."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class ProfileForm(unittest.TestCase):
    def run_js(self, scenario):
        source = Path(__file__).resolve().parents[1] / "extension/machines.js"
        body = "\n".join(line for line in source.read_text().splitlines()
                         if not line.startswith("import "))
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as root:
            script = Path(root) / "test.js"
            script.write_text(STUBS + (source.parent / "errors.js").read_text() + body + "\n" + scenario)
            result = subprocess.run(["gjs", "-m", script], capture_output=True, text=True,
                                    env={"HOME": root, "PATH": "/usr/bin"}, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_field_messages(self):
        self.run_js(r"""
for (const [change, expected] of [
    [{name: ''}, /nom/i],
    [{user: 'bad user'}, /SSH/i],
    [{interface: 'bad device'}, /interface/i],
    [{address: '192.168.1.300'}, /adresse|IPv4/i],
    [{control_key: ''}, /contrôle/i],
    [{control_key: 'relative'}, /contrôle/i],
    [{control_key: '/keys/a.pub'}, /publique|\.pub/i],
    [{permissions: ['app.prepare']}, /Waypipe/i],
    [{waypipe_key: 'relative'}, /Waypipe/i],
    [{waypipe_key: '/keys/b.pub'}, /publique|\.pub/i],
    [{waypipe_key: '/keys/./control'}, /distinct|différent|identique/i],
]) {
    const issue = validateProfile('pc', {...profile, ...change});
    check(typeof issue === 'string' && expected.test(issue), JSON.stringify(change) + ': ' + issue);
}
const generic = explain(new Error('INVALID_CONFIG'));
check(generic.length > 0 && !/clé|Waypipe/i.test(generic), generic);
""")

    def test_optional_key_and_home(self):
        self.run_js("""
const data = {...profile, waypipe_key: ''};
check(validateProfile('pc', data) === null && !('waypipe_key' in data), 'optional key');
data.permissions = ['app.prepare'];
data.control_key = '~/control';
data.waypipe_key = '~/waypipe';
check(validateProfile('pc', data) === null, 'two keys');
check(data.control_key === GLib.get_home_dir() + '/control', 'control expansion');
check(data.waypipe_key === GLib.get_home_dir() + '/waypipe', 'waypipe expansion');
""")

    def test_guided_lan(self):
        self.run_js("""
check(validateProfile('pc', {...profile, permissions:['workspace.activate']}).includes('Lister'), 'dependency');
for (const permissions of [['workspaces.list'], ['workspaces.list', 'workspace.activate']])
    check(!validateProfile('pc', {...profile, permissions}), 'valid combination');
let saved;
command = async (args, data) => {
    if (args[0] === 'suggest-interface') return {interface: 'lan0'};
    saved = data;
    return {saved: true};
};
editor(new Widget(), () => {});
['pc', '', profile.address, '', profile.user, profile.control_key].forEach((v,i)=>entries[i].text=v);
await click();
check(saved.name === 'pc' && saved.interface === 'lan0', 'suggestion lost');
check(!saved.permissions.length, 'granted rights');
""")

    def test_create_and_edit(self):
        self.run_js("""
let saved;
command = async (args, data) => { saved = {args, data}; return {saved: true}; };
for (const host of [null, profile, {...profile, waypipe_key: '/keys/waypipe'}]) {
    saved = null;
    entries.length = 0;
    editor(new Widget(), () => {}, host ? 'pc' : '', host ?? {});
    if (!host) {
        const values = ['pc', profile.name, profile.address, profile.interface,
            profile.user, profile.control_key];
        values.forEach((text, i) => { entries[i].text = text; });
    } else {
        entries[1].text = 'Edited';
    }
    await click();
    check(saved?.args[0] === 'save-host' && saved.args[1] === 'pc', 'save');
    check(saved.args.includes('--replace') === Boolean(host), 'replace');
    check(saved.data.name === (host ? 'Edited' : profile.name), 'name');
    check(saved.data.control_key === profile.control_key, 'control');
    check(saved.data.waypipe_key === host?.waypipe_key, 'preserve optional key');
}
""")


STUBS = """
import GLib from 'gi://GLib';
const _ = text => text;
const profile = {name: 'PC', address: '192.168.250.2', interface: 'eth0',
    user: 'demo', control_key: '/keys/control', permissions: ['catalog.list']};
function check(ok, message) { if (!ok) throw new Error(message); }
const entries = [];
let click;
class Widget {
    constructor(options) { Object.assign(this, options); }
    add() {}
    connect(signal, cb) { if (signal === 'clicked') click = cb; }
    present() {}
    force_close() {}
    add_toast() {}
}
class Entry extends Widget {
    constructor(options) { super(options); entries.push(this); }
}
const Adw = {PreferencesDialog: Widget, PreferencesPage: Widget, PreferencesGroup: Widget,
    ActionRow: Widget, SwitchRow: Widget, Toast: Widget, EntryRow: Entry};
const Gtk = {Button: Widget, Align: {CENTER: 0}};
"""
