"""Exercise only the pure placement planner with synthetic Mutter snapshots."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class Placement(unittest.TestCase):
    def simulate(self, scenario):
        module = Path(__file__).resolve().parents[1] / "extension/placement.js"
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            script = Path(tmp) / "test.js"
            script.write_text("import {plan} from '" + module.as_uri() + "';\n" + MODEL + scenario)
            result = subprocess.run(["gjs", "-m", script], capture_output=True,
                                    text=True, timeout=5, env={"HOME": tmp, "PATH": "/usr/bin"})
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_four_edges_and_preservation(self):
        self.simulate("""
for (const side of ['left', 'right', 'top', 'bottom']) {
    const rows = apply(state(), side);
    const [a, b, v] = names.map(name => rows.find(row => row[5][0][0] === name));
    check(rows.length === 3 && a && b && v, 'outputs');
    check(b[0] - a[0] === 960 && b[1] - a[1] === 120, 'physical offset');
    check(Math.min(a[0], b[0], v[0]) === 0 && Math.min(a[1], b[1], v[1]) === 0, 'origin');
    for (const [i, row] of [a, b, v].entries()) {
        check(row[2] === logical[i][2] && row[3] === logical[i][3] &&
            row[4] === logical[i][4], 'scale, transform or primary');
        check(row[5].length === 1 && row[5][0][1] === names[i] + '-current', 'mode');
    }
    const edge = {left: v[0] + 800 === a[0], right: v[0] === b[0] + 720,
        top: v[1] + 600 === a[1], bottom: v[1] === b[1] + 1280};
    check(edge[side], side);
    const overlap = (x, w, y, h) => Math.max(x, y) < Math.min(x + w, y + h);
    check(({left: overlap(v[1], 600, a[1], 540), right: overlap(v[1], 600, b[1], 1280),
        top: overlap(v[0], 800, a[0], 960), bottom: overlap(v[0], 800, b[0], 720)})[side],
        'must share an edge, ' + side);
}
""")

    def test_physical_units(self):
        self.simulate("""
const input = state();
input[3]['layout-mode'] = new GLib.Variant('u', 2);
input[2][1][0] = 1920;
input[2][2][0] = 2640;
const result = apply(input, 'right');
check(result[2][0] === 2640, 'physical width must ignore scale');
""")

    def test_ambiguous_and_invalid_layouts(self):
        self.simulate("""
function reject(label, mutate) {
    const input = state();
    mutate(input);
    try { plan(input, 'Meta-1', 'left'); }
    catch (error) { if (error instanceof Error) return; throw error; }
    throw new Error('accepted ' + label);
}
reject('disconnected', s => s[2][1][0] += 1);
reject('overlap', s => s[2][1][0] -= 1);
reject('mirror', s => s[2][0][5].push(s[2][1][5][0]));
reject('two virtual displays', s => {
    s[1][1][0][0] = 'Meta-2';
    s[2][1][5][0][0] = 'Meta-2';
});
reject('no current mode', s => s[1][0][1].pop());
reject('zero scale', s => s[2][0][2] = 0);
reject('two primary outputs', s => s[2][1][4] = true);
""")


MODEL = """
import GLib from 'gi://GLib';
function check(ok, detail) { if (!ok) throw new Error(detail); }
const names = ['eDP-1', 'HDMI-1', 'Meta-1'];
const sizes = [[1920,1080], [1280,720], [800,600]];
const specs = names.map(name => [name, 'Vendor', 'Product', name]);
const monitors = specs.map((spec, i) => [spec, [
    [names[i] + '-old', 640, 480, 60, 1, [1], {}],
    [names[i] + '-current', ...sizes[i], 60, 1, [1,2], {'is-current': new GLib.Variant('b', true)}]
], {}]);
const logical = [[0,0,2,0,true,[specs[0]],{}], [960,120,1,1,false,[specs[1]],{}],
    [1680,120,1,0,false,[specs[2]],{}]];
function state() {
    return new GLib.Variant('(ua((ssss)a(siiddada{sv})a{sv})a(iiduba(ssss)a{sv})a{sv})',
        [12, monitors, logical, {'layout-mode': new GLib.Variant('u', 1)}]).deepUnpack();
}
function apply(input, side) {
    const output = plan(input, 'Meta-1', side);
    return new GLib.Variant('a(iiduba(ssa{sv}))', output).deepUnpack();
}
"""
