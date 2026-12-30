"""Exercise monitor transitions in GJS with a clock and an authenticated nested compositor stub."""
from pathlib import Path
import subprocess
import unittest


class IsolatedScaleTests(unittest.TestCase):
    def run_case(self, scenario):
        path = Path(__file__).resolve().parents[1] / "extension/isolatedScale.js"
        source = "\n".join(line.removeprefix("export ") for line in path.read_text().splitlines()
                           if not line.startswith("import "))
        result = subprocess.run(["gjs", "-c", STUBS + source + scenario + "\nfinish();"],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_both_directions_after_drag_and_keyboard_move(self):
        self.run_case("""
start();
display.emit('grab-op-begin', win, Meta.GrabOp.MOVING);
transfer(1);
advance(1000);
check(!changes.length, 'reconfigured during drag');
display.emit('grab-op-end', win, Meta.GrabOp.MOVING);
advance(220);
check(!changes.length, 'did not wait for monitor to settle');
advance(1200);
check(changes.join() === 'leave1,enter1', 'wrong forward transition ' + changes);
transfer(0);
advance(1200);
check(changes.join() === 'leave1,enter1,leave0,enter0', 'missed reverse transition ' + changes);
check(!timers.size, 'configure loop');
""")

    def test_native_resize_preserves_lock_but_stale_buffer_needs_refresh(self):
        self.run_case("""
const layout = Main.layoutManager;
layout.monitors[2] = {x:-768,y:0,width:768,height:1366,geometry_scale:1};
win.get_frame_rect = win.get_buffer_rect = () => ({...layout.monitors[monitor]});
start();
transfer(2);
advance(1200);
check(!changes.length && !timers.size, 'cycled after native fit');
win.get_buffer_rect = () => ({...layout.monitors[2]});
transfer(0);
advance(1200);
check(changes.join() === 'leave0,enter0', 'stale buffer missed');
""")

    def test_recreated_outputs_during_refresh_and_scale_fallback(self):
        self.run_case("""
const layout = Main.layoutManager;
delete layout.monitors[1].geometry_scale;
display.get_monitor_scale = i => i === 1 ? 1.25 : 1;
win.move_to_monitor = i => transfer(i);
start();
transfer(1);
advance(320);
check(!fullscreen, 'scale fallback missed');
transfer(0);
layout.monitors = layout.monitors.map(m => ({...m}));
layout.emit('monitors-changed');
advance(1000);
check(monitor === 1 && fullscreen && !timers.size, 'lost destination');
""")

    def test_previous_windowed_coordinates_cannot_undo_new_monitor(self):
        self.run_case("""
start();
const unmake = win.unmake_fullscreen;
win.unmake_fullscreen = () => { unmake(); transfer(0); };
win.move_to_monitor = index => { changes.push('move'+index); transfer(index); };
transfer(1);
advance(320);
check(!fullscreen && monitor === 0, 'missing simulated return to previous output');
advance(2000);
check(fullscreen && monitor === 1, 'wrong output after refresh');
check(changes.join() === 'leave1,move1,enter1' && !timers.size, 'configure loop ' + changes);
""")

    def test_new_drag_supersedes_pending_destination(self):
        self.run_case("""
start();
transfer(1);
advance(320);
check(!fullscreen, 'expected delayed restoration');
display.emit('grab-op-begin', win, Meta.GrabOp.MOVING);
transfer(2);
advance(1000);
check(!fullscreen, 'restored during a new drag');
display.emit('grab-op-end', win, Meta.GrabOp.MOVING);
advance(1000);
check(fullscreen && monitor === 2 && !timers.size, 'new destination was overridden');
""")

    def test_same_scale_different_resolutions_both_directions(self):
        self.run_case("""
let probes = 0;
start((pid, done) => { probes++; done(pid === 301); });
transfer(2); // 1920x1080 → 1366x768
advance(1200);
check(changes.join() === 'leave2,enter2', 'stale larger resolution');
transfer(0);
advance(1200);
check(changes.join() === 'leave2,enter2,leave0,enter0', 'stale smaller resolution');
check(probes === 2 && fullscreen && !timers.size, 'unexpected cycle or ownership checks');
""")

    def test_no_refresh_on_hover_identical_geometry_or_rapid_round_trip(self):
        self.run_case("""
let probes = 0;
Main.layoutManager.monitors[2] = {...Main.layoutManager.monitors[0], x:1920};
start((_pid, done) => { probes++; done(true); });
display.emit('notify::focus-window');
display.emit('pointer-motion');
win.emit('size-changed');
advance(1000);
transfer(2);
advance(1000);
transfer(1);
advance(100);
transfer(2);
advance(1000);
check(!changes.length && !probes && !timers.size, 'unnecessary fullscreen transition');
""")

    def test_mode_change_on_current_monitor_only(self):
        self.run_case("""
const layout = Main.layoutManager;
start();
layout.monitors[2].width = 1280;
layout.emit('monitors-changed');
advance(1200);
check(!changes.length, 'reacted to a different display');
for (const property of ['width', 'height', 'geometry_scale']) {
    const before = changes.length;
    layout.monitors[0][property] = {width:1600, height:900, geometry_scale:1.25}[property];
    layout.emit('monitors-changed');
    advance(100);
    layout.emit('monitors-changed');
    advance(1200);
    check(changes.slice(before).join() === 'leave0,enter0', 'wrong cycle on '+property);
    layout.monitors = layout.monitors.map(m => ({...m}));
    layout.emit('monitors-changed');
    advance(1200);
    check(changes.length === before+2 && !timers.size, 'loop on '+property);
}
""")

    def test_mode_change_during_drag_and_rejected_owner(self):
        self.run_case("""
const layout = Main.layoutManager;
let allow = false;
start((_pid, done) => done(allow));
layout.monitors[0].width = 1600;
layout.emit('monitors-changed');
advance(1200);
check(!changes.length, 'unauthenticated resize');
allow = true;
display.emit('grab-op-begin', win, Meta.GrabOp.MOVING);
layout.monitors[0].height = 900;
layout.emit('monitors-changed');
advance(1200);
check(!changes.length, 'resize during drag');
display.emit('grab-op-end', win, Meta.GrabOp.MOVING);
advance(1200);
check(changes.join() === 'leave0,enter0' && !timers.size, 'missed final dimensions');
""")

    def test_overview_defers_and_disable_restores_fullscreen(self):
        self.run_case("""
start();
transfer(1);
Main.overview.visible = true;
Main.overview.emit('showing');
advance(1000);
check(!changes.length, 'transition in overview');
Main.overview.visible = false;
Main.overview.emit('hidden');
advance(320);
check(!fullscreen, 'missed delayed transition');
finish();
advance(500);
check(fullscreen && changes.join() === 'leave1,enter1', 'disable left game windowed');
""")

    def test_never_refresh_unverified_or_ineligible_clients(self):
        self.run_case("""
start((_pid, done) => done(false));
transfer(1);
advance(1200);
check(!changes.length, 'title alone authorized a refresh');
finish();
start();
fullscreen = false;
transfer(0);
advance(1200);
fullscreen = true;
busy = true;
transfer(1);
advance(1200);
busy = false;
win.minimized = true;
transfer(0);
advance(1200);
check(!changes.length, 'changed windowed, manually restored or minimized game');
""")

    def test_stale_identity_callback_and_destruction(self):
        self.run_case("""
let reply;
start((_pid, done) => {reply = done;});
transfer(1);
advance(500);
check(typeof reply === 'function', 'missing ownership check');
const first = reply;
transfer(0);
first(true);
check(!changes.length, 'used stale destination');
advance(500);
finish();
reply(true);
advance(1000);
check(!changes.length && !timers.size, 'changed game after disable');
""")

    def test_bounds_cover_only_authenticated_fullscreen_cycle(self):
        self.run_case("""
start((_pid, done) => done(false), bounds);
transfer(1);
advance(1000);
finish();
check(!changes.length, 'unverified bounds');
start(undefined, bounds);
transfer(0);
advance(320);
check(changes.join() === 'begin,leave0', 'missing bounds before unmake');
advance(1000);
check(changes.join() === 'begin,leave0,enter0,end', 'bounds order '+changes);
transfer(2);
advance(320);
finish();
check(changes.slice(4).join() === 'begin,leave2,enter2,end', 'bounds on disable');
""")

    def test_bounds_released_on_unmanage_or_identity_change(self):
        for cancel in ["win.emit('unmanaged');", "win.get_pid = () => 302;"]:
            with self.subTest(cancel=cancel):
                self.run_case("""
start(undefined, bounds);
transfer(1);
advance(320);
""" + cancel + """
advance(1000);
finish();
check(changes.join() === 'begin,leave1,end', 'leaked or duplicate bounds '+changes);
""")

    def test_bounds_released_on_fullscreen_error(self):
        for method in ["unmake_fullscreen", "make_fullscreen"]:
            with self.subTest(method=method):
                self.run_case("""
start(undefined, bounds);
win['""" + method + """'] = () => { throw Error('interrupted'); };
transfer(1);
try { advance(1000); } catch (e) { check(e.message === 'interrupted', 'unexpected error'); }
finish();
check(changes.filter(v => v !== 'leave1').join() === 'begin,end', 'bounds after error');
""")

    def test_only_new_attested_game_moves_once_to_primary(self):
        self.run_case("""
global.window_manager = signals();
global.get_window_actors = () => [];
Main.layoutManager.primaryIndex = 2;
let calls = 0;
win.move_to_monitor = i => {changes.push('move'+i); transfer(i);};
controller = new IsolatedScale((pid,done)=>done(true), ()=>busy, null,
    (pid,done)=>done(pid===301 && ++calls===2));
check(!changes.length, 'touched existing game');
global.window_manager.emit('map', {meta_window:win});
advance(1500);
check(changes.join() === 'move2,leave2,enter2', 'initial move ' + changes);
transfer(1); advance(900);
global.window_manager.emit('map',{meta_window:win}); advance(900);
check(monitor===1 && calls===2, 'pinned game after manual transfer');
""")

    def test_cancel_primary_placement_on_drag_denial_or_disable(self):
        self.run_case("""
global.window_manager = signals();
global.get_window_actors = () => [];
Main.layoutManager.primaryIndex = 2;
let reply;
win.move_to_monitor = () => {throw Error('unexpected placement');};
controller = new IsolatedScale((pid,done)=>done(false), ()=>busy, null,
    (pid,done)=>{reply=done;});
controller.placeGame(win, (pid,done)=>{reply=done;});
reply(false); advance(400); reply(false);
check(!controller.starting.size, 'unattested app retained');
controller.placeGame(win, (pid,done)=>{reply=done;});
display.emit('grab-op-begin',win); display.emit('grab-op-end',win);
reply(true);
controller.placeGame(win, (pid,done)=>{reply=done;});
win.emit('unmanaged'); reply(true);
controller.placeGame(win, (pid,done)=>{reply=done;});
finish(); reply(true); advance(500);
""")

    def test_unmanaged_before_settling(self):
        self.run_case("""
start();
transfer(1);
win.emit('unmanaged');
advance(1000);
check(!changes.length, 'used closed game');
""")


STUBS = """
let next = 0, now = 0, monitor = 0, fullscreen = true, busy = false, controller;
const events = new Map(), timers = new Map(), changes = [];
function check(ok, message) { if (!ok) throw Error(message); }
function signals(values = {}) {
    return {...values,
        connect(name, cb) { events.set(++next, {obj:this, name, cb}); return next; },
        disconnect(id) { check(events.delete(id), 'unknown signal'); },
        emit(name, ...args) {
            for (const e of [...events.values()])
                if (e.obj === this && e.name === name) e.cb(this, ...args);
        },
    };
}
const GLib = {
    PRIORITY_DEFAULT:0, SOURCE_REMOVE:false, SOURCE_CONTINUE:true,
    get_monotonic_time:()=>now*1000,
    timeout_add(_p, ms, cb) { timers.set(++next, {due:now+ms, cb}); return next; },
    Source: {remove(id) {timers.delete(id);}},
};
function advance(ms) {
    const until = now+ms;
    while (now < until) {
        now += 10;
        for (const [id, t] of [...timers])
            if (now >= t.due && timers.delete(id)) check(!t.cb(), 'unexpected repeating timer');
    }
}
const Meta = {WindowType:{NORMAL:1}, WindowClientType:{WAYLAND:1}, GrabOp:{MOVING:1}};
const Main = {overview:signals({visible:false}), sessionMode:signals({currentMode:'user'}),
    layoutManager:signals({monitors:[
        {width:1920,height:1080,geometry_scale:1},
        {width:1536,height:960,geometry_scale:2.5},
        {width:1366,height:768,geometry_scale:1},
    ]})};
const display = signals({get_monitor_scale:i=>Main.layoutManager.monitors[i].geometry_scale});
const win = signals({get_pid:()=>301, get_client_type:()=>1, get_window_type:()=>1,
    get_transient_for:()=>null, minimized:false, get_monitor:()=>monitor,
    get_title:()=> 'KDE Wayland Compositor WL-0 — Press right control key to grab pointer',
    is_fullscreen:()=>fullscreen,
    unmake_fullscreen() { changes.push('leave'+monitor); fullscreen = false; },
    make_fullscreen() { changes.push('enter'+monitor); fullscreen = true; },
});
const bounds = {
    begin(w) { check(w === win, 'wrong begin'); changes.push('begin'); },
    end(w) { check(w === win, 'wrong end'); changes.push('end'); },
};
const global = {display, get_window_actors:()=>[{meta_window:win}]};
function transfer(to) {
    display.emit('window-left-monitor', monitor, win);
    monitor = to;
    display.emit('window-entered-monitor', monitor, win);
}
function start(identify = (pid, done)=>done(pid===301), bounds = null) {
    controller = new IsolatedScale(identify, ()=>busy, bounds);
}
function finish() {
    controller?.destroy();
    controller = null;
    check(!events.size && !timers.size, 'signals or timers leaked');
}
"""
