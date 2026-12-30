"""Exercise the Shell menu, placement planner and simulated Mutter calls."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class Placement(unittest.TestCase):
    def simulate(self, scenario):
        module = Path(__file__).resolve().parents[1] / "extension/placement.js"
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            script = Path(tmp) / "test.js"
            screens = (module.parent / "screens.js").read_text()
            body = "\n".join(line for line in screens.splitlines() if not line.startswith("import "))
            memory = (module.parent / "layoutMemory.js").as_uri()
            trial = (module.parent / "panelTrial.js").as_uri()
            script.write_text("import {panelTrial} from '" + trial + "';\n" +
                              "import {remember, restore} from '" + memory + "';\n" +
                              "import {plan} from '" + module.as_uri() + "';\n" + MODEL + (module.parent / "topology.js").read_text() + body + scenario)
            result = subprocess.run(["gjs", "-m", script], capture_output=True,
                                    text=True, timeout=5, env={"HOME": tmp, "PATH": "/usr/bin"})
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_profile_waits_for_input_exit_and_releases_on_stale_serial(self):
        self.simulate("""
const screen = Object.create(Screens.prototype);
screen.token = {is_cancelled:() => false};
const snapshot = state();
snapshot[2].pop();
const rows = snapshot[2].map(([x,y,s,t,p,[[name]]]) => [x,y,s,t,p,[[name,'live',{}]]]);
for (const kind of ['busy','stale','ok']) {
    const events = [];
    screen.inputShare = {virtual:false,
        async pauseForDisplay() { events.push('pause'); return kind !== 'busy'; },
        finishDisplay() { events.push('finish'); }};
    try {
        await screen.applyProfile(snapshot, rows, () => true, async (op, args) => {
            if (op === 'GetCurrentState') return kind === 'stale' ? [123] : snapshot;
            events.push(args.deepUnpack()[1]);
        });
    } catch (e) {
        if (kind !== 'stale' || e.message !== 'STALE') throw e;
    }
    check(events.join() === {busy:'pause,finish',stale:'pause,0,finish',ok:'pause,0,1,finish'}[kind],
        'unsafe profile transition ' + events);
}
""")

    def test_workspace_actions_require_explicit_choice_and_live_provider(self):
        self.simulate("""
const _ = t => t;
const PopupMenu = {PopupMenuItem:class {
    constructor() { this.label = {add_style_class_name(){}, clutter_text:{}}; }
}};
const actions = [];
const menu = {addMenuItem(){}, addAction:(_, run) => actions.push(run)};
const ExtensionState = {ACTIVE:1};
let active = 1, notices = 0, writable = true;
const Main = {extensionManager:{lookup:()=>({state:active})}, notify:()=>notices++};
const values = {'workspaces-only-on-primary':true, 'ws-switcher-mode':1,
    'show-wst-labels':0, 'show-wst-labels-on-hover':true};
const writes = [];
function set(key, value) { writes.push(key); values[key] = value; return true; }
const settings = {settings_schema:{has_key:k=>k in values}, is_writable:()=>writable,
    get_boolean:k=>values[k], get_int:k=>values[k], set_boolean:set, set_int:set};
const vs = {metadata:{version:125}, getSettings:()=>settings};
const Extension = {lookupByUUID:()=>vs};
function open() { actions.length = 0; workspaceActions(menu, settings); }
open();
check(actions.length === 3 && !writes.length, 'no automatic changes');
active = 0;
actions[1]();
values['show-wst-labels'] = 1;
active = 1;
actions[2]();
values['workspaces-only-on-primary'] = false;
actions[0]();
check(notices === 3 && !writes.length, 'stale changes ignored');
values['show-wst-labels'] = 0;
values['workspaces-only-on-primary'] = true;
open();
actions.forEach(run=>run());
check(writes.length === 3 && !values['workspaces-only-on-primary'] &&
    values['ws-switcher-mode'] === 0 && !values['show-wst-labels-on-hover'], 'explicit remedies');
open();
check(actions.length === 1, 'hide resolved conflicts');
actions[0]();
check(values['workspaces-only-on-primary'], 'reversible');
writable = false;
open();
check(!actions.length, 'locked');
""")

    def test_login_unknown_screen_state_reuses_pending_query(self):
        self.simulate("""
const screen = Object.create(Screens.prototype);
let cancelled = false, calls = 0;
screen.token = {is_cancelled: () => cancelled};
screen.virtual = null;
screen.refresh = () => { screen.checking = true; calls++; };
screen.retryUnknown();
screen.retryUnknown();
check(calls === 1, 'overlapping input and display discovery');
screen.checking = false;
screen.retryUnknown();
check(calls === 2, 'no second attempt');
screen.checking = false;
screen.virtual = false;
screen.retryUnknown();
screen.virtual = null;
cancelled = true;
screen.retryUnknown();
check(calls === 2, 'query outside pending login');
""")

    def test_connected_panel(self):
        self.simulate("""
const _ = text => text;
class Widget {
    constructor(props) {
        this.label = {text:props, clutter_text:{}, add_style_class_name(){}};
    }
    set_size() {}
    set_position() {}
    add_child() {}
}
const St = {ThemeContext: {get_for_stage:()=>({scale_factor:2})}, Widget, Bin:Widget, Label:Widget};
const global = {stage:{},display:{get_focus_window:()=>null}};
const Clutter = {ActorAlign:{CENTER:1}};
const PopupMenu = {PopupBaseMenuItem:Widget, PopupMenuItem:Widget};
const menu = Object.create(Screens.prototype);
const rows = [];
menu.item = {menu:{isOpen:false},label:{}};
menu.body = {removeAll:()=>rows.splice(0),addMenuItem:i=>rows.push(i),
    addAction:text=>rows.push(new Widget(text))};
menu.Action = class extends Widget {};
menu.rdp = {get_string:()=> 'mirror-primary', get_boolean:()=>false};
const has = text=>rows.some(r=>r.label.text?.includes?.(text));
const input = state();
menu.draw(input);
check(has('À droite') && has('Au-dessus') && menu.item.label.text.includes('3'), 'connected');
input[2].pop();
menu.draw(input);
check(!has('À droite') && has('Partage désactivé') && has('Utiliser un écran'), 'disconnected');
menu.draw(null);
check(has('Disposition indisponible') && has('Positionner les écrans'), 'native fallback');
""")

    def test_restore_temporarily_after_verification(self):
        self.simulate("""
const saved = remember(state());
for (const kind of ['ok', 'stale', 'cancel', 'invalidated', 'rejected']) {
    const snapshot = state();
    snapshot[2][2][1] += 100;
    const methods = [];
    let current = true;
    let cancelled = false;
    let reread = false;
    try {
        await restoreLayout(snapshot, saved, {is_cancelled: () => cancelled}, () => current,
            async (name, args) => {
                if (name === 'GetCurrentState') {
                    reread = methods.length === 1;
                    const next = state();
                    next[2][2][1] += 100;
                    if (kind === 'stale') next[0]++;
                    return next;
                }
                check(name === 'ApplyMonitorsConfig', name);
                const [serial, method, rows] = args.deepUnpack();
                methods.push(method);
                check(serial === 12 && rows[2][1] === 120, 'restore coordinates');
                if (kind === 'rejected') throw Error('rejected');
                if (kind === 'cancel') cancelled = true;
                if (kind === 'invalidated') current = false;
            });
    } catch (error) {
        if (kind === 'ok') throw error;
    }
    check(methods.join() === (kind === 'ok' ? '0,1' : '0'), kind + ' ' + methods);
    if (kind === 'ok') check(reread, 'serial not reread between verification and apply');
}
""")

    def test_verify_before_persist(self):
        self.simulate("""
const token = {is_cancelled: () => false};
const snapshot = state();
snapshot[1][0][2]['color-mode'] = new GLib.Variant('u', 1);
snapshot[3]['supports-changing-layout-mode'] = new GLib.Variant('b', true);
const methods = [];
await place(snapshot, 'Meta-1', 'left', token, async (name, args) => {
    if (name === 'GetCurrentState') return snapshot;
    check(name === 'ApplyMonitorsConfig', name);
    const [serial, method, rows, props] = args.deepUnpack();
    check(serial === 12 && props['layout-mode'].unpack() === 1, 'layout mode');
    check(rows[0][5][0][2]['color-mode'].unpack() === 1, 'color');
    methods.push(method);
});
check(methods.join() === '0,2', 'must verify before persistent request');
""")

    def test_no_write_after_change_or_rejection(self):
        self.simulate("""
for (const kind of ['stale', 'verify', 'cancel']) {
    let stopped = false;
    const calls = [];
    try {
        await place(state(), 'Meta-1', 'top', {is_cancelled: () => stopped}, async (name, args) => {
            if (name === 'GetCurrentState') {
                const next = state();
                if (kind === 'stale') next[0]++;
                return next;
            }
            calls.push(args.deepUnpack()[1]);
            if (kind === 'verify') throw Error('rejected');
            stopped = true;
        });
    } catch (err) {
        check(err.message === (kind === 'stale' ? 'STALE' : 'rejected'), kind);
    }
    check(calls.join() === (kind === 'stale' ? '' : '0'), 'unexpected write');
}
""")

    def test_move_current_window_with_hotplug(self):
        self.simulate("""
const _ = s => s;
const routes = [{index:0,x:0,y:0,width:960,height:540}, {index:1,x:960,y:0,width:800,height:600}];
const Main = {layoutManager: {monitors: routes}, notify() {}};
const Shell = {WindowTracker:{get_default:()=>({get_window_app:()=>null})}};
const Meta = {WindowType:{NORMAL:1},TabList:{NORMAL:1}};
let moved = [];
const win = {allows_move:()=>true, get_window_type:()=>1, is_skip_taskbar:()=>false,
    get_monitor:()=>0, move_to_monitor:index=>moved.push(index)};
const global = {display:{get_tab_list:()=>[win],get_focus_window:()=>win},
    workspace_manager:{get_active_workspace:()=>null}};
const actions = [];
addMoves({addAction:(text,cb)=>actions.push(cb)}, routes.map(m=>({...m,names:['X']})));
check(actions.length === 1, 'already on source');
actions[0]();
routes.pop();
actions[0]();
check(moved.join() === '1', 'stale move');
""")

    def test_virtual_window_actions(self):
        self.simulate(WINDOWS + """
show();
check(!events.length && actions.has('Agrandir') && !actions.has('Restaurer'), 'initial');
actions.get('Réduire')();
actions.get('Agrandir')();
maximized = true;
show();
check(actions.has('Restaurer') && !actions.has('Agrandir'), 'maximized');
actions.get('Restaurer')();
maximized = false;
show();
actions.get('Ajuster à la zone utile')();
check(events.join('|') === 'min|max|restore|false,-800,62,800,568', 'native commands and logical work area');
""")

    def test_center_virtual_window(self):
        self.simulate(WINDOWS + """
show();
actions.get('Centrer à 80 %')();
check(events.join('|') === 'false,-720,119,640,454', 'centered within work area');
events.length = 0;
maximized = true;
win.unmaximize = () => { events.push('restore'); maximized = false; };
show();
actions.get('Centrer à 80 %')();
check(events.join('|') === 'restore|false,-720,119,640,454', 'restore then center once');
""")

    def test_center_after_restore_rechecks_window(self):
        self.simulate(WINDOWS + """
for (const change of [
    () => { maximized = true; },
    () => { active = null; },
    () => { live = []; },
    () => { index = 0; },
    () => { routes.pop(); },
    () => { can = false; },
    () => { win.get_work_area_for_monitor = () => null; },
]) {
    reset();
    events.length = 0;
    maximized = true;
    win.unmaximize = () => { events.push('restore'); maximized = false; change(); };
    show();
    actions.get('Centrer à 80 %')();
    check(events.join('|') === 'restore', 'unsafe after restore: ' + change);
}
""")

    def test_virtual_window_exclusions(self):
        self.simulate(WINDOWS + """
for (const change of [
    () => { active = null; },
    () => { index = 0; },
    () => { win.minimized = true; },
    () => { win.is_fullscreen = () => true; },
    () => { win.get_window_type = () => 4; },
    () => { win.is_skip_taskbar = () => true; },
    () => { win.get_transient_for = () => ({}); },
    () => { outputs[1].names.push('mirror'); },
    () => { can = false; },
]) {
    reset();
    change();
    show();
    check(!actions.size && !events.length, 'ineligible: ' + change);
}
""")

    def test_virtual_window_rechecks_target(self):
        self.simulate(WINDOWS + """
for (const change of [
    () => { active = {...win}; },
    () => { live = []; },
    () => { index = 0; },
    () => { routes.pop(); },
    () => { can = false; },
    () => { win.is_fullscreen = () => true; },
]) {
    reset();
    show();
    check(actions.size === 4, 'missing actions');
    change();
    for (const callback of actions.values()) callback();
    check(!events.length, 'stale action: ' + change);
}
reset();
show();
maximized = true;
actions.get('Agrandir')();
check(!events.length, 'state changed while menu was open');
reset();
show();
win.get_work_area_for_monitor = () => ({x:-800,y:30,width:0,height:600});
actions.get('Ajuster à la zone utile')();
check(!events.length, 'zero size');
show();
check(!actions.has('Ajuster à la zone utile') && actions.has('Réduire'), 'invalid area');
""")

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


WINDOWS = """
const _ = text => text;
const Meta = {WindowType:{NORMAL:1}, TabList:{NORMAL:1}};
const Shell = {WindowTracker:{get_default:()=>({get_window_app:()=>null})}};
const routes = [];
const Main = {layoutManager:{monitors:routes}, notify() {}};
const global = {display:{get_focus_window:()=>active, get_tab_list:()=>live},
    workspace_manager:{get_active_workspace:()=>null}};
const events = [];
const actions = new Map();
let win, index, active, live, can, maximized, outputs;
function reset() {
    routes.splice(0, routes.length, {index:0,x:0,y:0,width:960,height:540},
        {index:1,x:-800,y:30,width:800,height:600});
    outputs = routes.map(m => ({...m, names:[m.index ? 'Meta-1' : 'eDP-1'], virtual:m.index === 1}));
    maximized = false;
    can = true;
    index = 1;
    win = {get_monitor:()=>index, get_window_type:()=>1, is_skip_taskbar:()=>false,
        get_transient_for:()=>null, minimized:false, is_fullscreen:()=>false,
        can_minimize:()=>can, can_maximize:()=>can, is_maximized:()=>maximized,
        allows_resize:()=>can, allows_move:()=>can, minimize:()=>events.push('min'),
        maximize:()=>events.push('max'), unmaximize:()=>events.push('restore'),
        get_work_area_for_monitor:i=>i === 1 ? {x:-800,y:62,width:800,height:568} : null,
        move_resize_frame:(...args)=>events.push(args.join())};
    active = win;
    live = [win];
}
function show() {
    actions.clear();
    addWindowActions({addAction:(label, cb)=>actions.set(label, cb)}, outputs);
}
reset();
"""
