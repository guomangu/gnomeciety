"""Re-use the Mutter snapshot fixture without connecting to a compositor."""
import unittest
import test_placement


class LayoutMemory(unittest.TestCase):
    simulate = test_placement.Placement.simulate

    def test_same_layout_is_noop(self):
        self.simulate("""
const input = state();
const saved = remember(input);
check(typeof saved === 'string' && JSON.parse(saved), 'JSON');
for (const text of ['Vendor', 'Product', 'Meta-1', '-current'])
    check(!saved.includes(text), 'stored metadata: ' + text);
check(restore(input, saved) === null, 'unnecessary write');
""")

    def test_arbitrary_offset_after_reconnection(self):
        self.simulate("""
const old = state();
old[2][0][0] += 800;
old[2][1][0] += 800;
old[2][2][0] = 0;
old[2][2][1] = 231;
const saved = remember(old);
const next = state();
next[1][2][0][0] = next[2][2][5][0][0] = 'Meta-42';
next[1][2][1][1][0] = 'replacement-mode';
next[2][0][4] = false;
next[2][1][4] = true;
next[2][1][3] = 3;
const rows = new GLib.Variant('a(iiduba(ssa{sv}))', restore(next, saved)).deepUnpack();
for (let i = 0; i < 3; i++) {
    const name = next[1][i][0][0];
    const row = rows.find(r => r[5][0][0] === name);
    check(row[0] === old[2][i][0] && row[1] === old[2][i][1], 'placement ' + name);
    check(row[2] === next[2][i][2] && row[3] === next[2][i][3] &&
        row[4] === next[2][i][4], 'logical settings ' + name);
    check(row[5][0][1] === next[1][i][1][1][0], 'current mode ' + name);
}
""")

    def test_reject_incompatible_layout(self):
        self.simulate("""
function rejected(fn) {
    try { fn(); } catch (e) { if (e instanceof Error) return; throw e; }
    throw Error('unsafe layout accepted');
}
const saved = remember(state());
for (const change of [
    s => s[2][0][5].push(s[2][1][5][0]),
    s => {s[1][1][0][0] = s[2][1][5][0][0] = 'Meta-7';},
]) {
    const input = state();
    change(input);
    rejected(() => remember(input));
    rejected(() => restore(input, saved));
}
const shifted = state();
shifted[2][1][1] += 20;
rejected(() => restore(shifted, saved));
const resized = state();
resized[1][2][1][1][1] = 1024;
rejected(() => restore(resized, saved));
rejected(() => restore(state(), 'not JSON'));
""")
