"""Exercise the Shell removal and O-Tiling handoff on a private GJS event loop."""
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "extension"


class RetiredDisplayTests(unittest.TestCase):
    def simulate(self, scenario):
        source = [f"import {{parkWindows}} from '{(EXT / 'parkWindows.js').as_uri()}';", MODEL]
        for name in ('tilingTopology', 'tilingGuard', 'retiredDisplay'):
            source.extend(line for line in (EXT / f'{name}.js').read_text().splitlines()
                          if not line.startswith('import '))
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            script = Path(tmp) / "scenario.js"
            script.write_text('\n'.join([*source, scenario]))
            result = subprocess.run(["gjs", "-m", script], timeout=5, capture_output=True,
                                    text=True, env={"HOME": tmp, "PATH": "/usr/bin"})
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_tiling_permutation_is_atomic(self):
        self.simulate("""
const a = [0, 4], b = [1, 2], oldSlot = [2, 0];
const forks = [0, 1, 2].map(monitor => ({monitor}));
const forest = {toplevel:new Map([[0, [1, a]], [1, [2, b]]]), forks};
class Rectangle {
    static from_meta(rect) {return rect;}
    width = 640;
    height = 480;
}
const owner = {displays: [0, new Map()], auto_tiler:{forest},
    monitors:{iter:() => [[1,a], [2,b], [3,oldSlot]]}, monitor_work_area:() => new Rectangle()};
const before = new Map([['DP',0], ['eDP',1], ['Meta-0',2]]);
const after = new Map([['eDP',0], ['DP',1]]);
Main.layoutManager.monitors = [{index:0,width:640,height:480}];
check(!alignTiling(owner,before,after,1) && a[0] === 0 && !owner.displays[1].size, 'partial layout');
Main.layoutManager.monitors.push({index:1,width:640,height:480});
let cancelled = false;
GLib.MainContext = {default: () => ({find_source_by_id: id => id === 9 ?
    {destroy: () => {cancelled = true;}} : null})};
owner._timeouts = {displays_updating: 9};
owner.displays[1] = new Map([[0, {}], [1, {}]]);
check(alignTiling(owner,before,after,1), 'alignment');
check(cancelled && owner._timeouts.displays_updating === null, 'pending migration');
check(a.join() === '1,4' && b.join() === '0,2' && oldSlot[0] === 2, 'shared storage');
check(forks.map(f => f.monitor).join() === '1,0,1' && forks[0].on_primary_display, 'trees');
check(owner.displays[0] === 1 && owner.displays[1].size === 2, 'cache');
const topology = new TilingTopology();
topology.sync({state:1, metadata:{version:33}});
check(!topology.changed(before, after), 'unknown version');
topology.destroy();
""")

    def test_panel_precedence_and_cleanup(self):
        module = (EXT / 'virtualPanel.js').read_text()
        helpers = module[module.index("const key ="):module.index("export class VirtualPanel")]
        self.simulate(helpers + """
const row = (name, serial, primary=false) => [0,0,1,0,primary,[[name,'V','',serial]]];
const rows = [row('DP','1',true),row('Meta-0','2'),row('Meta-1','2'),
    row('Meta-2','3'),row('Meta-3','4'),row('Meta-4','')];
let positions = {'V-1':'TOP', 'V-3':'BOTTOM', '4':'LEFT'}, writes = 0;
const settings = {get_string:k => k === key ? JSON.stringify(positions) : 'BOTTOM',
    is_writable:() => true, set_string:(k,v) => {positions=JSON.parse(v); writes++; return true;}};
let owned = reconcilePanels(settings, rows, new Set());
check(owned.size === 2 && positions['V-2'] === 'TOP' && positions['Meta-1'] === 'TOP', 'duplicate');
owned = reconcilePanels(settings, rows, owned);
check(writes === 1 && positions['V-3'] === 'BOTTOM' && positions[4] === 'LEFT', 'explicit');
positions['V-2'] = 'RIGHT';
owned = reconcilePanels(settings, [], owned);
check(!owned.size && positions['V-2'] === 'RIGHT' && !positions['Meta-1'], 'respect edits');
positions = {'V-1':'BOTTOM'};
check(!reconcilePanels(settings, rows, owned).size && writes === 2, 'primary bottom');
""")

    def test_only_former_residents_follow_removed_output(self):
        self.simulate("""
const local = windowAt(0), another = windowAt(0, {ws: spaces[1]});
const game = windowAt(1, {fullscreen: true}), hidden = windowAt(1, {minimized: true});
const dialog = windowAt(1, {parent: game}), closed = windowAt(1);
const tracker = new RetiredDisplay();
const late = windowAt(1);
reconfigure([['eDP-1']], () => {
    clients.delete(closed);
    for (const w of clients) enter(w, 0);
});
check(spaces.length === 3 && appended === 1 && !activated, 'one new inactive workspace');
for (const w of [game, hidden, late])
    check(w.ws === spaces[2] && w.moves === 1, 'former resident');
check(hidden.minimized && game.fullscreen && !dialog.moves && !closed.moves, 'state or transient');
check(local.ws === spaces[0] && another.ws === spaces[1] && !local.moves && !another.moves, 'local');
tracker.update([{names:['eDP-1']}]);
check(appended === 1, 'duplicate removal');
tracker.destroy();
""")

    def test_manual_move_unknown_topology_and_empty_removal(self):
        self.simulate("""
const w = windowAt(1);
const tracker = new RetiredDisplay();
enter(w, 0);
tracker.update(null);
tracker.update([]);
reconfigure([['eDP-1']]);
check(!appended && !w.moves && spaces.length === 2, 'empty after manual migration');
reconfigure([['eDP-1','Meta-7']]);
reconfigure([['eDP-1']]);
check(!appended && !w.moves, 'mirror');
tracker.destroy();
""")

    def test_multiple_displays_and_connector_renumbering(self):
        self.simulate("""
outputs.push(['Meta-3'], ['Meta-4']);
const first = windowAt(1), second = windowAt(2), last = windowAt(3);
const tracker = new RetiredDisplay();
reconfigure([['eDP-1'],['Meta-4']], () => {
    enter(first, 0); enter(second, 0); enter(last, 1);
});
check(appended === 2 && first.ws !== second.ws && first.moves && second.moves, 'separate workspaces');
check(!last.moves && last.monitor === 1, 'renumbered surviving connector');
reconfigure([['eDP-1']], () => enter(last, 0));
check(appended === 3 && last.moves === 1 && first.moves === 1 && second.moves === 1, 'renumbered owner');
tracker.destroy();
""")

    def test_disabling_during_removal(self):
        self.simulate("""
const w = windowAt(1);
const tracker = new RetiredDisplay();
monitors.emit('monitors-changing');
tracker.destroy();
enter(w, 0);
outputs = [['eDP-1']];
monitors.emit('monitors-changed');
advance(30000);
check(!w.moves && !appended && !display.signals.size && !monitors.signals.size, 'teardown');
""")

    def test_no_workspace_for_ineligible_windows_or_failed_moves(self):
        self.simulate("""
const sticky = windowAt(0, {pinned:true});
const skipped = [sticky, windowAt(0,{always:true}), windowAt(0,{type:1}),
    windowAt(0,{skip:true}), windowAt(0,{override:true}), windowAt(0,{ws:null}),
    windowAt(0,{parent:sticky}), windowAt(-1)];
check(!parkWindows(skipped, context) && !appended, 'ineligible');
const failed = windowAt(0,{fail:true});
check(!parkWindows([failed], context) && spaces.length === 2 && removed === 1, 'orphan');
const implicit = windowAt(1);
const target = parkWindows([failed, implicit, implicit], context);
check(target === spaces[2] && implicit.monitor === 0 && implicit.moves === 1, 'implicit pin');
check(!sticky.moves && sticky.pinned && !activated, 'explicit pin or focus');
""")

    def test_empty_unplug_preserves_local_workspace_after_tiling(self):
        self.simulate("""
tiling = true;
const local = windowAt(0, {ws: spaces[1]});
const tracker = new RetiredDisplay();
reconfigure([['eDP-1']]);
advance(2500);
local.change_workspace(spaces[0]);
advance(30000);
check(!appended && !removed && local.ws === spaces[1], 'existing workspace lost');
tracker.destroy();
""")

    def test_delayed_tiler_migration_respects_user_gestures(self):
        self.simulate("""
tiling = true;
const a = windowAt(0), b = windowAt(0), dragged = windowAt(0), gone = windowAt(0);
const guard = new TilingGuard();
guard.arm(new Map([...clients].map(w => [w, w.ws])), new Set([a]));
advance(2500);
a.minimized = false;
a.change_workspace(spaces[1]);
event = {};
b.change_workspace(spaces[1]);
event = null;
Main.overview.emit('window-drag-begin', dragged);
dragged.change_workspace(spaces[1]);
gone.emit('unmanaged');
gone.change_workspace(spaces[1]);
advance(30000);
check(a.ws === spaces[0] && a.minimized && a.moves === 2, 'late migration');
check(b.ws === spaces[1] && dragged.ws === spaces[1] && gone.moves === 1, 'user or closed window');
check(!timers.size && !display.signals.size && !a.signals.size, 'signals left');
guard.arm(new Map([[a,a.ws]]));
guard.destroy();
advance(3000);
a.change_workspace(spaces[1]);
advance(30000);
check(a.ws === spaces[1] && !timers.size, 'late write after disable');
""")


MODEL = """
function check(ok, message) { if (!ok) throw new Error(message); }
let now = 0, next = 0, event = null, tiling = false;
const timers = new Map(), clients = new Set();
function advance(ms) {
    const end = now + ms;
    while (timers.size) {
        const [id, job] = [...timers].sort((a,b) => a[1].at - b[1].at)[0];
        if (job.at > end) break;
        timers.delete(id); now = job.at; job.fn();
    }
    now = end;
}
const GLib = {idle_add(p,fn) {return this.timeout_add(p,0,fn);}, timeout_add(_p, ms, fn) {
    timers.set(++next, {at: now + ms, fn}); return next;
}, get_monotonic_time: () => now * 1000, Source: {remove: id => timers.delete(id)}};
const Clutter = {get_current_event: () => event};
const Meta = {WindowType:{NORMAL:0}, prefs_get_workspaces_only_on_primary: () => true};
class Signals {
    signals = new Map();
    connect(signal, fn) { this.signals.set(++next,[signal,fn]); return next; }
    disconnect(id) { this.signals.delete(id); }
    emit(name,...args) {
        for (const [signal, fn] of [...this.signals.values()])
            if (name === signal) fn(this,...args);
    }
}
const ExtensionState = {ACTIVE:1};
const Main = {wm:{keepWorkspaceAlive(){}}, overview:new Signals(), layoutManager:new Signals(),
    sessionMode:{currentMode:'user'}, extensionManager:Object.assign(new Signals(),{
        lookup: () => tiling ? {state:1} : null})};
let outputs = [['eDP-1'],['Meta-2']];
const monitors = Object.assign(new Signals(), {
    get_logical_monitors: () => outputs.map((names,i) => ({get_number: () => i,
        get_monitors: () => names.map(name => ({get_connector: () => name}))})),
    get_monitor_for_connector: name => outputs.findIndex(row => row.includes(name))});
function reconfigure(rows, migrate = () => {}) {
    monitors.emit('monitors-changing');
    outputs = rows;
    migrate();
    monitors.emit('monitors-changed');
    advance(100);
}
const display = Object.assign(new Signals(), {
    list_all_windows: () => [...clients], get_primary_monitor: () => 0});
function space() { return {index() {return spaces.indexOf(this);},
    list_windows() {return [...clients].filter(w => w.ws === this);}}; }
const spaces = [space(),space()];
let appended = 0, removed = 0, activated = false;
const manager = {get_active_workspace: () => spaces[0], get_workspace_by_index: i => spaces[i],
    append_new_workspace(focus) {activated ||= focus; appended++; spaces.push(space()); return spaces.at(-1);},
    remove_workspace(ws) {removed++; spaces.splice(spaces.indexOf(ws),1);}};
const context = {manager, onlyPrimary:true, normal:0, timestamp:10, primary:0};
const global = {display, backend:{get_monitor_manager: () => monitors},
    workspace_manager: manager, get_current_time: () => 10};
function enter(w, index) {w.monitor = index; display.emit('window-entered-monitor',index,w);}
function windowAt(monitor, props={}) {
    const w = Object.assign(new Signals(), {ws:spaces[0], monitor, type:0, moves:0,
        get_user_time() {return 0;}, get_window_type() {return this.type;},
        is_always_on_all_workspaces() {return this.always;},
        is_on_all_workspaces() {return this.pinned || this.monitor > 0;},
        is_override_redirect() {return this.override;}, is_skip_taskbar() {return this.skip;},
        get_transient_for() {return this.parent;}, get_workspace() {return this.ws;},
        get_monitor() {return this.monitor;}, move_to_monitor(i) {enter(this,i);},
        can_minimize() {return true;}, minimize() {this.minimized=true;},
        change_workspace(ws) {
            if (this.fail) throw Error('unmanaged');
            this.ws = ws; this.moves++; this.emit('workspace-changed');
        }}, props);
    clients.add(w); display.emit('window-created',w); return w;
}
"""
