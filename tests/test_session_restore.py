"""Exercise the shipped Shell controller and the companion's Waypipe handshake offline."""
import asyncio
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

from dd import backend, core, waypipe_sessions as sessions
from test_menu import STUBS


class Shell(unittest.TestCase):
    def test_unlocked_only_cancel_stale_and_forget(self):
        source = Path(__file__).resolve().parents[1] / 'extension/sessionRestore.js'
        controller = '\n'.join(line for line in source.read_text().splitlines()
                               if not line.startswith('import '))
        with tempfile.TemporaryDirectory() as directory:
            module = Path(directory) / 'restore.js'
            module.write_text(STUBS.replace('class SessionRestore {destroy(){}}', '') + controller + """
function check(value, reason) { if (!value) throw new Error(reason); }
let enabled = true, timer, bus = [];
const signals = {
    connect(name, cb) { this[name] = cb; return name; },
    disconnect(name) { delete this[name]; },
};
const settings = {...signals,
    get_boolean(key) { check(key === 'restore-sessions', key); return enabled; },
    set_boolean(key, value) { enabled = value; this['changed::' + key](); return true; },
};
Main.sessionMode = {...signals, currentMode: 'user'};
Main.screenShield = {_loginSession: {Active: true}};
GLib.timeout_add = (_priority, ms, cb) => {
    check(ms >= 1000 && ms <= 30000, 'retry interval'); timer = cb; return 1;
};
GLib.Source.remove = id => { if (id === 1) timer = null; };
Gio.DBusCallFlags = {NONE:0, NO_AUTO_START:1};
Gio.Cancellable = class {cancel() {this.cancelled = true;}};
Gio.DBus.session.call = (_bus, _path, _iface, method, args, type, flags, timeout, token, cb) => {
    bus.push({method, args:args.deepUnpack(), flags, token, reply(value) {
        cb({call_finish() {
            if (!value) throw new Error('companion unavailable');
            return {deepUnpack: () => [value]};
        }});
    }});
};
class Section extends Menu {actor = {};}
class Action extends Item {
    constructor(text, action) { super(text); this.action = action; this.label.clutter_text = {}; }
}
const ctrl = new SessionRestore(settings, new Menu(), Action, Section, s => s, 'bus', '/', 'iface');
function pulse(expected) {
    const request = bus.shift();
    check(request.method === 'RestoreWaypipe' && request.args[0] === expected &&
          request.flags === Number(!expected), 'unexpected authorization');
    return request;
}
const first = pulse(true);
timer();
check(!bus.length, 'duplicate request');
Main.sessionMode.isLocked = true;
Main.sessionMode.updated();
pulse(false).reply([]);
check(first.token.cancelled, 'lock must cancel pending pulse');
const rows = [['peer', 'edit.desktop', 'PENDING']];
first.reply(rows);
check(!ctrl.rows.length, 'ignored stale response');
Main.sessionMode.isLocked = false;
Main.screenShield._loginSession.Active = false;
timer();
pulse(false).reply([]);
Main.screenShield._loginSession.Active = true;
timer();
pulse(true).reply(null);
check(ctrl.offline, 'temporary companion failure');
timer();
pulse(true).reply(rows);
check(!ctrl.offline && ctrl.rows.length === 1, 'delayed activation');
ctrl.summary.action();
const outstanding = pulse(true);
ctrl.switch.toggle();
check(outstanding.token.cancelled && !enabled, 'pause during launch');
pulse(false).reply(rows);
ctrl.forget('unknown', 'edit.desktop');
Main.screenShield.locked = true;
ctrl.list.items[0].action();
check(!bus.length, 'unknown or locked forget');
Main.screenShield.locked = false;
ctrl.list.items[0].action();
ctrl.list.items[0].action();
const forget = bus.shift();
check(forget.method === 'ForgetWaypipe' && forget.args.join() === 'peer,edit.desktop' &&
      !bus.length, 'one precise forget');
forget.reply(true);
pulse(false).reply([]);
check(!ctrl.rows.length, 'stale forgotten row');
ctrl.switch.toggle();
const pending = pulse(true);
ctrl.destroy();
pending.reply(rows);
ctrl.pulse();
check(pending.token.cancelled && !timer && !Main.sessionMode.updated &&
      !settings['changed::restore-sessions'] && !ctrl.rows.length, 'teardown');
check(!pulse(false).token && !bus.length, 'final pause');
""")
            result = subprocess.run(['gjs', '-m', module], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)


class WaypipeHandshake(unittest.TestCase):
    request = dict(v=1, id='one', op='app.prepare', app='steam.desktop', profile='auto')

    def test_peer_only_probes_for_authorized_restores(self):
        for probe, allowed in ((False, True), (True, False), (True, True)):
            hello = dict(v=1, id='one', op='hello')
            if probe:
                hello['restore_probe'] = True
            with (self.subTest(probe=probe, allowed=allowed),
                  patch.object(core, 'peer_permissions', return_value=['app.prepare'] * allowed),
                  patch.object(backend.sys, 'stdin', buffer=io.BytesIO(backend._line(hello))),
                  patch.object(backend.sys, 'stdout', buffer=io.BytesIO()) as out,
                  patch.object(backend, 'session_ready', return_value=False) as ready):
                backend.peer()
                response = json.loads(out.buffer.getvalue())
                self.assertTrue(response['ok'])
                self.assertEqual(ready.call_count, int(probe and allowed))
                self.assertEqual('restore_ready' in response, probe and allowed)
                if probe and allowed:
                    self.assertIs(response['restore_ready'], False)

    def test_handshake_fails_closed_before_prepare(self):
        for automatic, reply, error in (
                (False, {}, None),
                (True, {}, 'PEER_UPGRADE_REQUIRED'),
                (True, dict(ok=False, id='', error='INVALID_MESSAGE'), 'PEER_UPGRADE_REQUIRED'),
                (True, dict(capabilities=[]), 'WAYPIPE_INVITATION_REQUIRED'),
                (True, dict(restore_ready=False), 'SESSION_LOCKED'),
                (True, dict(restore_ready=1), 'SESSION_LOCKED'),
                (True, dict(restore_ready=True), None)):
            hello = dict(v=1, id='hello', ok=True, capabilities=['app.prepare'])
            hello.update(reply)
            proc = Mock(returncode=0, communicate=AsyncMock())
            proc.stdin.drain = AsyncMock()
            proc.stdout.readline = AsyncMock(side_effect=[
                backend._line(hello), backend._line(dict(v=1, id='one', ok=True))])
            with (self.subTest(reply=reply, automatic=automatic),
                  patch.object(asyncio, 'create_subprocess_exec', return_value=proc),
                  patch.object(backend.secrets, 'token_hex', return_value='hello'),
                  sessions.observing(Mock(automatic=automatic))):
                task = backend._exchange([], self.request)
                if error:
                    with self.assertRaisesRegex(ValueError, error):
                        asyncio.run(task)
                else:
                    asyncio.run(task)
                writes = [json.loads(c.args[0]) for c in proc.stdin.write.call_args_list]
                self.assertEqual(writes[0].get('restore_probe', False), automatic)
                self.assertEqual(writes[1:], [] if error else [self.request])
            self.assertFalse(sessions.restoring())

    def test_prefer_never_remembers_a_mirror(self):
        observer = Mock(automatic=False)
        reply = dict(ticket='a' * 64, window_share=True, game_video=True)
        with (sessions.observing(observer),
              patch.object(core, 'hosts', return_value={'pc': {'permissions': ['app.prepare', 'view.open']}}),
              patch.object(backend, '_ssh', return_value=['pc']),
              patch.object(backend, '_exchange', AsyncMock(return_value=reply)),
              patch.object(backend, '_start_waypipe') as start):
            for mirror in (True, False):
                reply['window_share'] = mirror
                backend.call('pc', dict(self.request, window_request='prefer'))
                slot = start.call_args.kwargs['slot']
                self.assertIs(slot.observer, None if mirror else observer)

    def test_duplicate_reserved_even_before_child_exists(self):
        key = ('pc', 'editor.desktop')
        with patch.object(sessions, '_slots', {}):
            for automatic in (True, False):
                with sessions.observing(Mock(automatic=automatic)), sessions.reserve(*key):
                    self.assertEqual(sessions.active_apps(), {key})
                    with sessions.observing(Mock(automatic=not automatic)):
                        with self.assertRaisesRegex(ValueError, 'BUSY'), sessions.reserve(*key):
                            self.fail('conflicting launch accepted')
                        with sessions.reserve('other', key[1]):
                            self.assertEqual(len(sessions.active_apps()), 2)
                self.assertEqual(sessions.active_apps(), set())

    def test_recheck_lock_when_preparing_and_consuming_ticket(self):
        with (tempfile.TemporaryDirectory() as tmp,
              patch.dict(os.environ, DD_SIMULATE='0', XDG_RUNTIME_DIR=tmp, XDG_CONFIG_HOME=tmp,
                         DD_PEER_ID='pc'),
              patch.object(backend, '_require_app', return_value=(['test'], None)),
              patch.object(backend, 'session_ready', return_value=False) as ready,
              patch.object(backend.sp, 'call') as spawn):
            core.save_config(dict(schema=1, hosts={}, peer_permissions={'pc': ['app.prepare']}))
            request = dict(self.request, restore_session=True)
            core.validate(request)
            with self.assertRaisesRegex(ValueError, 'SESSION_LOCKED'):
                backend._dispatch(request)
            ready.return_value = True
            for key, value in (('window_request', 'prefer'), ('restart_steam', True)):
                with self.assertRaisesRegex(ValueError, 'DENIED'):
                    backend._dispatch(dict(request, id=key, **{key: value}))
            ticket = backend._dispatch(dict(request, id='two'))['ticket']
            ready.return_value = False
            with self.assertRaisesRegex(ValueError, 'SESSION_LOCKED'):
                backend.redeem(ticket)
            with self.assertRaisesRegex(ValueError, 'DENIED'):
                backend.redeem(ticket)
            spawn.assert_not_called()


class ExitClassification(unittest.TestCase):
    def test_remote_shutdown_with_success_status_and_manual_stop(self):
        from dd import service
        for stopped, peer, closed in [
                (False, {'restore_ready': False}, False),
                (False, ValueError('HOST_OFFLINE'), False),
                (False, {'restore_ready': True}, True),
                (True, {'restore_ready': False}, True)]:
            manager = Mock(restore_epoch=1)
            launch = service._Launch(manager, ('peer', 'app.desktop', 'auto', 'current'), True)
            with (self.subTest(peer=peer, stopped=stopped),
                  patch.object(core, 'hosts', return_value={'peer': {'permissions': ['app.prepare']}}),
                  patch.object(backend, 'session_ready', return_value=True),
                  patch.object(service, 'remote', side_effect=[peer]) as call,
                  patch.object(sessions, 'active_apps', return_value=set()),
                  patch.object(service.GLib, 'idle_add')):
                launch.exited(stopped, False)
                self.assertEqual(manager.restore.forget.called, closed)
                self.assertEqual(manager.restore.disconnected.called, not closed)
                self.assertEqual(call.called, not stopped)
