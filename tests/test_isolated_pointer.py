"""Run isolated-game input policy under GJS with no connection to the real seat."""
from pathlib import Path
import subprocess
import unittest


class IsolatedPointerTest(unittest.TestCase):
    def run_policy(self, scenario):
        path = Path(__file__).resolve().parents[1] / "extension/isolatedPointer.js"
        source = "\n".join(line.removeprefix("export ") for line in path.read_text().splitlines()
                           if not line.startswith("import "))
        result = subprocess.run(["gjs", "-c", STUBS + source + scenario], timeout=5,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_fullsize_subsurface_routes_only_for_authenticated_game(self):
        self.run_policy("""
const surface = (width, reactive = true) => signals({x:0, y:0, width, height:600, reactive,
    constructor:{$gtype:{name:'MetaSurfaceActorWayland'}}});
const base = surface(800), child = surface(800), decoration = surface(100), off = surface(800,false);
const layers = [base, child, decoration, off];
const container = signals({constructor:{$gtype:{name:'MetaSurfaceContainerActorWayland'}},
    get_children:()=>layers});
const actor = signals({get_children:()=>[container]});
win.get_compositor_private = () => actor;
start((_pid,done)=>done(false));
check(child.reactive, 'unverified window changed');
finish();
start();
check(base.reactive && !child.reactive && decoration.reactive && !off.reactive, 'wrong input layer');
child.reactive = true;
child.emit('notify::reactive');
check(!child.reactive, 'new buffer stole pointer lock');
child.width = 400;
win.emit('size-changed');
check(child.reactive, 'partial layer remains inert');
base.width = 400;
win.emit('size-changed');
check(!child.reactive, 'new matching layer missed');
base.width = child.width = 800;
win.is_fullscreen = () => false;
win.emit('notify::fullscreen');
check(child.reactive, 'exit fullscreen failed to restore');
click();
checkToggles(0);
win.is_fullscreen = () => true;
win.emit('notify::fullscreen');
check(!child.reactive, 'return to fullscreen failed to rearm');
focus = null;
display.emit('notify::focus-window');
check(child.reactive && !off.reactive, 'focus loss failed to restore');
focus = win;
display.emit('notify::focus-window');
const late = surface(800);
layers.push(late);
click();
check(!late.reactive, 'late layer missed');
finish();
check(child.reactive && late.reactive && !off.reactive, 'disable failed to restore');
""")

    def test_subsurface_replacement_and_allocation_without_click(self):
        self.run_policy("""
const layer = width => signals({x:0, y:0, width, height:600, reactive:true,
    constructor:{$gtype:{name:'MetaSurfaceActorWayland'}}});
const base = layer(800), first = layer(800), second = layer(400);
const layers = [base, first];
const container = signals({constructor:{$gtype:{name:'MetaSurfaceContainerActorWayland'}},
    get_children:()=>layers});
const actor = signals({get_children:()=>[container]});
win.get_compositor_private = () => actor;
start();
click();
setTitle(lockedTitle);
step(0);
check(!first.reactive, 'initial layer still accepts input');
layers.pop();
container.emit('child-removed', first);
check(first.reactive, 'detached layer not restored');
layers.push(second);
container.emit('child-added', second);
check(second.reactive, 'partial layer suppressed');
second.width = 800;
second.emit('notify::allocation');
check(!second.reactive, 'replacement took pointer focus');
base.width = 900;
base.emit('notify::allocation');
check(second.reactive, 'base growth ignored');
base.width = 800;
base.emit('notify::allocation');
check(!second.reactive, 'base shrink ignored');
checkToggles(1);
finish();
check(second.reactive, 'replacement not restored on disable');
""")

    def test_native_click_and_super_do_not_emit_keyboard_events(self):
        self.run_policy("""
const requests = [];
start(undefined, (p, capture, done) => {
    check(p === pid, 'unexpected compositor');
    requests.push(capture);
    done('pending');
});
click();
setTitle(lockedTitle);
step(0, 80);
click();
step(M.SUPER_MASK);
setTitle(freeTitle);
step(0, 80);
check(requests.join() === 'true,false', 'unexpected native actions '+requests);
checkToggles(0);
finish();
""")

    def test_super_preempts_pending_native_capture_and_discards_old_reply(self):
        self.run_policy("""
const requests = [];
start(undefined, (_pid, capture, done) => requests.push({capture, done}));
click();
step(M.SUPER_MASK, 3);
check(requests.length === 2 && requests[0].capture && !requests[1].capture,
    'release did not preempt pending capture');
requests[1].done('free');
requests[0].done('unavailable');
step(0, 130);
checkToggles(0);
click();
check(requests.length === 3 && requests[2].capture, 'stale reply blocked recapture');
finish();
""")

    def test_native_state_without_english_hint_never_sends_ctrl(self):
        self.run_policy("""
title = 'KDE Wayland Compositor WL-1';
const requests = [];
start(undefined, (_pid, capture, done) => {
    requests.push(capture);
    done(capture ? 'locked' : 'free');
});
click(); click();
step(M.MOD4_MASK);
step(0);
click();
check(requests.join() === 'true,false,true', 'failed native state '+requests);
finish();
start(undefined, (_pid, _capture, done) => done('unavailable'));
click(); step(0, 120);
checkToggles(0);
finish();
""")

    def test_native_fallback_requires_explicit_unavailability_and_same_focus(self):
        self.run_policy("""
for (const result of ['denied', 'error', 'unexpected', 'unavailable']) {
    start(undefined, (_pid, _capture, done) => done(result));
    click();
    step(0, 100);
    if (result !== 'unavailable')
        checkToggles(0);
    else
        check(sent.length > 0, 'missing legacy capture');
    finish();
}
sent.length = 0;
let reply;
start(undefined, (_pid, _capture, done) => {reply = done;});
click();
focus = null;
display.emit('notify::focus-window');
reply('unavailable');
step(0, 100);
checkToggles(0);
finish();
""")

    def test_known_compositor_registering_after_three_seconds(self):
        self.run_policy("""
const started = now;
start((_pid, done) => done(now - started > 3_000_000));
step(0, 400);
checkToggles(0);
click();
checkToggles(1);
finish();
""")

    def test_dynamic_output_and_unknown_capture_scope(self):
        self.run_policy("""
title = freeTitle.replace('WL-0', 'WL-12');
start();
click();
checkToggles(1);
setTitle(lockedTitle.replace('WL-0', 'WL-12'));
step(0, 100);
checkToggles(1);
step(M.SUPER_MASK);
checkToggles(2);
finish();
for (const t of [freeTitle.replace('pointer','input'), freeTitle + ' extra',
                 freeTitle.replace('WL-0','WL-x')]) {
    title = t;
    start(); click(); finish();
}
checkToggles(2);
""")

    def test_click_capture_windows_release_and_next_click(self):
        self.run_policy("""
start();
check(sent.length === 0 && timers.size === 1, 'unexpected automatic capture');
click();
checkToggles(1);
setTitle(lockedTitle);
click(); click();
checkToggles(1);
step(M.MOD4_MASK);
step(M.MOD4_MASK);
setTitle(freeTitle);
step(0);
checkToggles(2);
step(0, 100);
checkToggles(2);
click();
setTitle(lockedTitle);
step(M.SUPER_MASK);
setTitle(freeTitle);
step(0);
checkToggles(4);
finish();
""")

    def test_outside_click_and_held_button_do_not_capture(self):
        self.run_policy("""
mask = M.BUTTON1_MASK;
start();
step(mask, 4);
step(0);
x = 9; click();
x = 810; click();
x = 60; y = 620; click();
y = 30;
checkToggles(0);
click();
checkToggles(1);
setTitle(lockedTitle);
finish();
""")

    def test_focus_click_requires_immediate_identification(self):
        self.run_policy("""
focus = null;
let reply;
start((_pid, done) => {reply = done;});
focus = win;
mask = M.BUTTON1_MASK;
display.emit('notify::focus-window');
reply(true);
step(mask, 3);
checkToggles(0);
step(0, 2);
checkToggles(1);
finish();
focus = null;
mask = M.BUTTON1_MASK;
start((_pid, done) => {reply = done;});
focus = win;
display.emit('notify::focus-window');
step(mask, 12);
reply(true);
step(mask, 4);
checkToggles(1);
step(0); click(); checkToggles(2);
finish();
""")

    def test_capture_waits_for_release_in_same_window(self):
        self.run_policy("""
start();
step(M.BUTTON1_MASK, 10);
checkToggles(0);
x = 810;
step(mask);
x = 100;
step(0);
step(M.BUTTON1_MASK);
x = 810;
step(0);
x = 100;
step(M.BUTTON1_MASK);
step(M.BUTTON1_MASK | M.MOD4_MASK);
step(0);
step(M.BUTTON1_MASK);
focus = null;
display.emit('notify::focus-window');
step(0);
focus = win;
display.emit('notify::focus-window');
step(0, 110);
checkToggles(0);
check(!notifications.length, 'cancelled clicks reported as failures');
click();
checkToggles(1);
finish();
""")

    def test_unconfirmed_capture_warns_once_and_user_can_retry(self):
        self.run_policy("""
start();
click();
step(0, 60);
checkToggles(2);
check(!notifications.length, 'warned before retry expired');
step(0, 200);
checkToggles(2);
check(notifications.length === 1 && notifications[0].includes('KWin'), 'silent refusal');
click();
checkToggles(3);
setTitle(lockedTitle);
step(0, 160);
checkToggles(3);
check(notifications.length === 1, 'warned after confirmation');
finish();
""")

    def test_retries_stop_outside_window_and_warnings_are_limited(self):
        self.run_policy("""
start();
click();
x = 900;
step(0, 100);
checkToggles(1);
check(notifications.length === 1, 'no warning when pointer escaped');
x = 100;
click();
step(0, 120);
checkToggles(3);
check(notifications.length === 1, 'warning repeated immediately');
step(0, 520);
click();
step(0, 120);
checkToggles(5);
check(notifications.length === 2, 'failure never reported again');
finish();
""")

    def test_bounded_identification_retry_never_replays_click(self):
        self.run_policy("""
let calls = 0;
start((_pid, done) => done(++calls > 1));
step(M.BUTTON1_MASK, 30);
check(calls === 2, 'second identification missing');
checkToggles(0);
step(0); click(); checkToggles(1);
finish();
calls = 0;
start((_pid, done) => { calls++; done(false); });
step(0, 500);
check(calls === 4 && timers.size === 0, 'unbounded ownership probes');
click(); checkToggles(1);
finish();
calls = 0;
start((_pid, done) => { calls++; done(false); });
focus = null;
display.emit('notify::focus-window');
step(0, 500);
check(calls === 1 && timers.size === 0, 'retried after focus loss');
finish();
""")

    def test_delayed_reply_after_focus_change_or_disable(self):
        self.run_policy("""
let reply;
start((_pid, done) => {reply = done;});
check(typeof reply === 'function', 'owner not checked');
focus = null;
display.emit('notify::focus-window');
reply(true);
click();
checkToggles(0);
focus = win;
display.emit('notify::focus-window');
finish();
reply(true);
click();
check(timers.size === 0 && sent.length === 0, 'stale identification reused');
""")

    def test_rejected_identity_inactive_and_spoofed_windows(self):
        self.run_policy("""
start((_pid, done) => done(false));
click(); finish();
for (const change of [
    () => {win.get_client_type = () => Meta.WindowClientType.X11;},
    () => {win.minimized = true;},
    () => {win.get_transient_for = () => ({});},
    () => {enabled = false;},
    () => {Main.overview.visible = true;},
    () => {Main.sessionMode.currentMode = 'unlock-dialog';},
    () => {title = 'Steam';}
]) {
    const old = {...win};
    change(); start(); click(); finish();
    Object.assign(win, old);
    enabled = true; Main.overview.visible = false; Main.sessionMode.currentMode = 'user';
    title = freeTitle;
}
checkToggles(0);
""")

    def test_shell_grab_key_focus_and_super_block_capture(self):
        self.run_policy("""
start();
stage.is_grabbed = true;
click();
stage.is_grabbed = false;
stage.get_key_focus = () => ({});
click();
stage.get_key_focus = () => null;
step(M.SUPER_MASK | M.BUTTON1_MASK); step(0);
checkToggles(0);
pid++; click(); checkToggles(0);
finish();
""")

    def test_one_retry_on_missing_ack_and_super_cancels_pending_capture(self):
        self.run_policy("""
start();
click(); step(0, 20); checkToggles(1);
step(0, 160); checkToggles(2);
click(); checkToggles(3);
step(M.SUPER_MASK); step(0, 110);
checkToggles(3);
finish();
""")

    def test_late_ack_after_super_releases_once(self):
        self.run_policy("""
start(); click(); step(M.SUPER_MASK); step(0);
setTitle(lockedTitle);
step(0, 4); checkToggles(2);
setTitle(freeTitle); step(0, 100); checkToggles(2);
finish();
""")

    def test_holding_super_never_repeats_an_unacknowledged_release(self):
        self.run_policy("""
title = lockedTitle;
start();
step(M.MOD4_MASK, 160);
checkToggles(1);
step(0, 20);
checkToggles(1);
finish();
""")

    def test_shortcuts_dialog_discards_pending_capture(self):
        self.run_policy("""
start();
click();
stage.is_grabbed = true;
step(0, 2);
stage.is_grabbed = false;
step(0, 100);
checkToggles(1);
click();
checkToggles(2);
finish();
""")

    def test_pending_capture_cannot_toggle_other_window(self):
        self.run_policy("""
start(); click(); checkToggles(1);
focus = null;
display.emit('notify::focus-window');
step(0, 160);
checkToggles(1);
finish();
""")


STUBS = """
let nextId = 0, now = 5_000_000, mask = 0, x = 100, y = 100, enabled = true;
const timers = new Map(), listeners = new Map(), sent = [];
const check = (v, reason) => { if (!v) throw Error(reason); };
function signals(extra = {}) {
    return {...extra,
        connect(name, cb) { listeners.set(++nextId, {obj:this, name, cb}); return nextId; },
        disconnect(id) { check(listeners.delete(id), 'invalid disconnect'); },
        emit(name, ...args) {
            for (const l of [...listeners.values()])
                if (l.obj === this && l.name === name) l.cb(this, ...args);
        },
    };
}
const GLib = {
    PRIORITY_DEFAULT:0, SOURCE_REMOVE:false, SOURCE_CONTINUE:true,
    get_monotonic_time:() => now,
    timeout_add(_p, ms, cb) {
        timers.set(++nextId, {ms, cb, due:now+ms*1000}); return nextId;
    },
    Source: {remove(id) {timers.delete(id);}},
};
const M = {BUTTON1_MASK:256, MOD4_MASK:64, SUPER_MASK:1<<26, CONTROL_MASK:4,
    SHIFT_MASK:1, MOD1_MASK:8, ALT_MASK:8};
const Clutter = {ModifierType:M, InputDeviceType:{KEYBOARD_DEVICE:1},
    KeyState:{PRESSED:1, RELEASED:0}};
const Meta = {WindowType:{NORMAL:1}, WindowClientType:{WAYLAND:1, X11:2}};
const _ = text => text, notifications = [];
const Main = {notify:(_title, message)=>notifications.push(message), overview:signals({visible:false}), sessionMode:signals({currentMode:'user'})};
const freeTitle = 'KDE Wayland Compositor WL-0 — Press right control key to grab pointer';
const lockedTitle = 'KDE Wayland Compositor WL-0 — Press right control to ungrab pointer';
let title = freeTitle, pid = 808;
const win = signals({get_pid:()=>pid, get_title:()=>title,
    get_frame_rect:()=>({x:10, y:20, width:800, height:600}), get_window_type:()=>1,
    get_client_type:()=>1, get_transient_for:()=>null, minimized:false, is_fullscreen:()=>true});
function setTitle(s) { title = s; win.emit('notify::title'); }
let focus = win;
const display = signals({get_focus_window:()=>focus});
const seat = {create_virtual_device(type) {
    check(type===1, 'wrong device');
    return {notify_key(_t, key, state) {
        check(key === 97, 'unexpected key');
        sent.push(state);
    }};
}};
const stage = signals({is_grabbed:false, get_key_focus:()=>null,
    get_context:()=>({get_backend:()=>({get_default_seat:()=>seat})})});
const global = {display, stage, get_pointer:()=>[x,y,mask]};
const settings = signals({get_boolean:k=>k==='game-pointer' && enabled});
let controller;
function step(value, count=1) {
    mask = value;
    for (let i=0; i<count; ++i) {
        now+=16000;
        for (const [id,t] of [...timers]) {
            if (timers.has(id) && now>=t.due) {
                t.due = now + t.ms*1000;
                if (!t.cb()) timers.delete(id);
            }
        }
    }
}
function click() {step(M.BUTTON1_MASK, 2); step(0, 2);}
function checkToggles(n) {
    check(sent.length === n*2 && sent.every((v,i)=>v===1-i%2),
        'expected '+n+' right-Control pairs, got '+sent);
}
function start(identify = (p,done)=>done(p===808), native = undefined) {
    controller = new IsolatedPointer(settings, identify, native);
    step(mask, 2);
}
function finish() {
    controller.destroy();
    check(!listeners.size && !timers.size, 'signals or timers leaked');
}
"""
