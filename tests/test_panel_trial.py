"""Exercise the temporary panel trial against simulated Mutter and timer calls."""
import unittest

import test_placement


class PanelTrial(unittest.TestCase):
    simulate = test_placement.Placement.simulate

    def test_eligibility_and_changes(self):
        self.simulate(MODEL + """
const trial = panelTrial(mixed());
check(trial.temporary.length === 2 && trial.original.length === 3, 'wrong panel count');
check(trial.temporary[0][0] === 0 && trial.temporary[0][1] === 0, 'origin');
check(trial.temporary[1][0] === 720, 'relative placement');
for (const change of [
    s => s[2][0][2] = 1,
    s => s[2][2][2] = 2,
    s => {s[2][0][4] = true; s[2][1][4] = false;},
    s => {s[2][2][4] = true; s[2][1][4] = false;},
    s => s[2][1][5].push(s[2][0][5][0]),
    s => s[2].pop(),
    s => delete s[1][0][2]['is-builtin'],
    s => {s[2][2][0] = 0; s[2][2][1] = 540;},
]) {
    const input = mixed();
    change(input);
    check(!panelTrial(input), 'unsafe trial ' + change);
}
const active = reduced();
active[2].reverse();
check(trial.matches(active), 'reordered state');
active[1][1][0][3] = 'replacement';
check(!trial.matches(active), 'connector reused');
""")

    def test_temporary_calls_and_fallbacks(self):
        self.simulate(MODEL + """
for (const kind of ['game','manual','expiry','changed','stale','fail','disable','late','reject','timeout']) {
    const menu = Object.create(Screens.prototype);
    let current = mixed(), cancelled = false, clock = 1, timed = null, learned = 0;
    const methods = [];
    menu.token = {is_cancelled:()=>cancelled};
    menu.refresh = () => {};
    menu.settings = {get_boolean:()=>{learned++; return false;}};
    GLib.timeout_add = (_p, delay, fn) => {
        check(delay > 0 && delay <= 120000 && !timed, 'unbounded timer');
        timed = fn;
        return 88;
    };
    GLib.Source.remove = id => {check(id === 88, 'wrong timer'); timed = null;};
    GLib.get_monotonic_time = () => clock;
    const call = async (method, args) => {
        if (method === 'GetCurrentState')
            return current;
        const [serial, mode, rows] = args.deepUnpack();
        check(serial === current[0] && mode < 2, 'stale or persistent');
        methods.push(mode);
        if (mode === 0) {
            if (kind === 'stale') current = [13, ...current.slice(1)];
            if (kind === 'fail') throw Error('verification failed');
            return;
        }
        if (kind === 'reject') throw Error('apply rejected');
        if (rows.length === 3) check(rows[0][5][0][2]['color-mode'].unpack() === 1, 'panel color');
        current = rows.length === 2 ? reduced() : mixed();
        menu.observe();
        if (rows.length === 2) {
            if (kind === 'disable') cancelled = true;
            if (kind === 'late') clock += 121000000;
            if (kind === 'timeout') throw Error('lost reply');
        }
    };
    await menu.beginTrial(mixed(), call);
    if (['game','manual','expiry','changed'].includes(kind)) {
        check(timed && menu.trial && !learned, 'memory or timer');
        if (kind === 'changed') current[2][1][1] += 30;
        if (kind === 'game') {
            let onClose;
            const win = {connect: (name, cb) => {onClose = cb; return 42;},
                         disconnect: id => {check(id === 42, 'hold id'); onClose = null;}};
            check(menu.holdForGame(win, call) && !timed && menu.trial, 'hold');
            check(!menu.holdForGame(win, call), 'duplicate');
            await onClose();
            check(!onClose, 'stale signal');
        } else if (kind === 'expiry') {
            const fn = timed;
            timed = null;
            fn();
            for (let i = 0; i < 10 && menu.busy; i++) await Promise.resolve();
        } else await menu.endTrial(call);
    }
    const expected = ['stale','fail'].includes(kind) ? '0' :
        ['changed','reject'].includes(kind) ? '0,1' : '0,1,0,1';
    check(methods.join() === expected && !menu.trial && !menu.busy && !timed, kind + methods);
    if (kind === 'changed') check(!learned, 'saved a changed trial layout');
}
""")


MODEL = """
const _ = s => s;
const Main = {notify() {}};
const Gio = {Cancellable: class {is_cancelled() {return false;}}};
function mixed() {
    const input = state();
    input[1][0][2]['color-mode'] = new GLib.Variant('u', 1);
    input[2][0][4] = false;
    input[2][1][4] = true;
    input[1].forEach((m, i) => m[2]['is-builtin'] = new GLib.Variant('b', i === 0));
    return input;
}
function reduced() {
    const input = mixed();
    input[0]++;
    input[2].shift();
    for (const row of input[2]) {row[0] -= 960; row[1] -= 120;}
    delete input[1][0][1][1][6]['is-current'];
    delete input[1][0][2]['color-mode'];
    return input;
}
"""
