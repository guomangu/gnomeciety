"""GNOME overview lifecycle and Mutter snapshots without a live session."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class DesktopTests(unittest.TestCase):
    def run_module(self, name, scenario):
        source = Path(__file__).resolve().parents[1] / "extension" / name
        body = "\n".join(line for line in source.read_text().splitlines()
                         if not line.startswith("import "))
        with tempfile.TemporaryDirectory() as root:
            module = Path(root) / "test.js"
            module.write_text("const _ = s => s;\n" + body + "\n" + scenario)
            result = subprocess.run(["gjs", "-m", module], capture_output=True,
                                    timeout=5, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_monitor_geometry(self):
        self.run_module("topology.js", """
import GLib from 'gi://GLib';
const virtual = ['Meta-0', '', '', ''];
const local = ['eDP-1', '', '', ''];
const mode = ['id', 1920, 1080, 60, 1, [1,2], {'is-current': new GLib.Variant('b', true)}];
const snapshot = kind => new GLib.Variant('(ua((ssss)a(siiddada{sv})a{sv})a(iiduba(ssss)a{sv})a{sv})',
    [9, [[virtual, [mode], {}], [local, [mode], {}]],
    [[0,0,2,1,false,[virtual],{}], [540,0,1,0,true,[local],{}]],
    {'layout-mode': new GLib.Variant('u',kind)}]).deepUnpack();
const [v, l] = layout(snapshot(1));
if (v.width !== 540 || v.height !== 960 || !v.virtual || l.virtual || l.x !== 540)
    throw Error('scale, orientation or connector');
const mirror = snapshot(2);
mirror[2][0][5].push(local);
if (layout(mirror)[0].names.length !== 2 || layout(mirror)[0].width !== 1080)
    throw Error('mirror or physical scale');
mirror[1] = [];
if (layout(mirror).length) throw Error('removed output');
""")

    def test_selection(self):
        self.run_module("activities.js", CARDS + """
const data = entry.data;
entry.data = null;
entry.loading = true;
shell.accessMessage = code => code;
show();
if (!activities.list.children[0].text.includes('Connexion')) throw Error('loading');
entry.loading = false;
entry.error = 'HOST_OFFLINE';
activities.draw();
if (activities.list.children.length !== 1 || !activities.list.children[0].text.includes('HOST_OFFLINE') ||
    activities.list.children[0].reactive) throw Error('offline');
entry.data = data;
show();
if (!activities.scroll.visible || activities.list.children[1].reactive) throw Error('active');
activities.list.children[2].emit('clicked');
entry.data.session = 'new';
drain();
if (opened) throw Error('expired session');
show();
activities.list.children[2].emit('clicked');
drain();
if (opened !== 1 || shell.reveal.join('/') !== 'acer/new/b') throw Error('confirmation');
entry.activate = false;
show();
if (activities.list.children[2].reactive) throw Error('read only');
activities.clear();
activities.destroy();
if (!activities.scroll.destroyed || overview.signals.size) throw Error('cleanup');
""")

    def test_grid_open_and_late_updates(self):
        self.run_module("activities.js", CARDS + """
apps.checked = true;
adjustment.value = 2;
show();
hidden();
layoutManager.emit('monitors-changed');
activities.draw();
hidden();
apps.checked = false;
apps.emit('notify::checked');
hidden();
adjustment.value = 1.4;
adjustment.emit('notify::value');
hidden();
adjustment.value = 1;
adjustment.emit('notify::value');
drain();
card().emit('clicked');
drain();
check(opened === 1 && shell.reveal.join() === 'acer,first,b', 'card action broken');
activities.destroy();
""")

    def test_unknown_controls_and_animation(self):
        self.run_module("activities.js", CARDS + """
overview.animationInProgress = true;
show();
hidden();
overview.animationInProgress = false;
overview.emit('shown');
card();
activities.destroy();
delete controls._stateAdjustment;
const fallback = new Activities(shell, text => text);
show();
fallback.draw();
check(!fallback.scroll.visible, 'unknown controls must fail closed');
fallback.destroy();
""")

    def test_grid_transition_target_and_fading_grid(self):
        self.run_module("activities.js", CARDS + """
adjustment.getStateTransitionParams = () => ({finalState:2});
show();
hidden();
adjustment.getStateTransitionParams = () => ({finalState:1});
grid.visible = true;
grid.emit("notify::visible");
activities.draw();
hidden();
grid.opacity = 0;
grid.emit("notify::opacity");
card();
activities.destroy();
""")

    def test_switch_views_while_overview_is_visible(self):
        self.run_module("activities.js", CARDS + """
show();
card();
apps.checked = true;
apps.emit('notify::checked');
hidden();
apps.checked = false;
apps.emit('notify::checked');
drain();
card();
adjustment.gestureInProgress = true;
adjustment.emit('notify::gesture-in-progress');
hidden();
adjustment.gestureInProgress = false;
adjustment.emit('notify::gesture-in-progress');
drain();
card();
search.searchActive = true;
search.emit('notify::search-active');
hidden();
search.searchActive = false;
search.emit('notify::search-active');
drain();
card();
overview.emit('hiding');
activities.draw();
hidden();
overview.visible = false;
overview.emit('hidden');
activities.destroy();
for (const source of [overview,layoutManager,adjustment,apps,search,grid])
    check(source.signals.size === 0, 'signal leak');
check(!opened && idles.size === 0 && activities.scroll.destroyed, 'unexpected activation or idle leak');
""")


CARDS = """
function check(ok, message) {
    if (!ok)
        throw Error(message);
}
const ControlsState = {WINDOW_PICKER: 1};
const global = {stage: {}};
const idles = new Map();
let next = 0;
const GLib = {
    idle_add(_priority, callback) { idles.set(++next, callback); return next; },
    Source: {remove: id => idles.delete(id)},
};
function drain() {
    for (const [id, callback] of idles) {
        idles.delete(id);
        callback();
    }
}
class Signals {
    signals = new Map();
    connect(signal, callback) { this.signals.set(++next, [signal,callback]); return next; }
    disconnect(id) { check(this.signals.delete(id), 'unknown signal'); }
    emit(name) {
        for (const [signal, callback] of this.signals.values())
            if (signal === name) callback(this);
    }
}
class Actor extends Signals {
    clutter_text = {};
    children = [];
    constructor(props = {}) { super(); Object.assign(this, props); }
    set_policy() {}
    set_child(child) { this.children = [child]; }
    add_child(child) { this.children.push(child); }
    set_position() {}
    set_size() {}
    show() { this.visible = true; }
    hide() { this.visible = false; }
    destroy_all_children() {
        for (const child of this.children) child.destroy();
        this.children = [];
    }
    destroy() { this.destroy_all_children(); this.signals.clear(); this.destroyed = true; }
}
const Clutter = {Orientation: {}};
const St = {
    ScrollView: Actor, BoxLayout: Actor, Button: class extends Actor {}, Label: class extends Actor {},
    ThemeContext: {get_for_stage: () => ({scale_factor: 1})}, PolicyType: {},
};
const adjustment = new Actor({value:1, gestureInProgress:false});
const apps = new Actor({checked:false});
const search = new Actor({searchActive:false});
const grid = new Actor({visible:false, opacity:32});
const controls = {
    appDisplay:grid,
    _stateAdjustment:adjustment, dash:{showAppsButton:apps}, _searchController:search,
};
const overview = new Actor({visible:false, _overview:{controls}});
overview.hide = () => {
    overview.emit('hiding');
    overview.visible = false;
    overview.emit('hidden');
};
const layoutManager = new Actor({overviewGroup:new Actor(),
    primaryMonitor:{x:0, y:0, width:1920, height:1080}});
const Main = {overview, layoutManager};
let opened = 0;
const entry = {id:'acer', name:'Acer', activate:true,
    data:{session:'first', cards:[['a','A',true,0],['b','B',false,3]]}};
const shell = {auto:{entries:new Map([[entry.id, entry]])},
    button:{menu:{isOpen:false, open(){opened++;}}}, refresh(){}, pollImports(){}, endPoll(){}};
const activities = new Activities(shell, text => text);
function show() {
    overview.visible = true;
    overview.emit('showing');
    overview.emit('shown');
    drain();
}
function card() {
    const button = activities.list.children.find(child => child instanceof St.Button && child.reactive);
    check(activities.scroll.visible && button?.reactive && button.can_focus, 'window card unavailable');
    return button;
}
function hidden() {
    drain();
    check(!activities.scroll.visible, 'cards over the application grid');
    // Simulate a queued click on a button hidden by the view transition.
    for (const child of activities.list.children)
        if (child instanceof St.Button) child.emit('clicked');
    drain();
    check(!activities.pending && !opened && overview.visible, 'grid accepted a card activation');
}
"""
