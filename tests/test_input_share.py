"""No physical devices, live portal, host keys or network."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from dd import input_engine as engine, input_share as share


class InputTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {'XDG_RUNTIME_DIR': tmp}, clear=True))
        self.tmp = Path(tmp)

    def test_bounds_and_stream_fragmentation(self):
        wire = engine.frame(b'D', b'first') + engine.frame(b'P', b'12345678')
        for i in range(len(wire)):
            buf = bytearray(wire[:i])
            result = list(engine.unpack(buf))
            buf.extend(wire[i:])
            result.extend(engine.unpack(buf))
            self.assertEqual(result, [(b'D', b'first'), (b'P', b'12345678')])
            self.assertFalse(buf)
        with self.assertRaises(ValueError):
            list(engine.unpack(bytearray(b'D\xff\xff')))

    def test_isolated_engine_only(self):
        cmd = share.engine('/usr/bin/lan-mouse', 'top')
        self.assertIn('--unshare-net', cmd)
        self.assertIn('--die-with-parent', cmd)
        self.assertNotIn('--simulate', cmd)
        self.assertNotIn('/bus', share.engine('/engine', 'top', True))
        with patch.object(engine.socket, 'if_nameindex', return_value=[(1, 'lo'), (2, 'eth')]):
            with self.assertRaises(ValueError):
                engine.main('left')

    def test_requires_live_managed_peer_and_exact_ip(self):
        self.enterContext(patch.object(os, 'write'))
        self.enterContext(patch.object(share.core, 'config', return_value={'peer_permissions': {'alice': ['catalog.list']}}))
        with patch.object(share, 'incoming', return_value=[('alice', '192.168.1.2')]):
            with self.assertRaises(ValueError):
                share.endpoint('bob')
            self.assertEqual(share.peer(), 1)
            os.environ.update(DD_PEER_ID='alice', SSH_CONNECTION='192.168.1.3 111 192.168.1.4 22')
            self.assertEqual(share.peer(), 1)
            os.environ['SSH_CONNECTION'] = '192.168.1.2 111 192.168.1.4 22'
            with patch.object(os, 'write') as write:
                self.assertEqual(share.peer(), 1)
                write.assert_called_once_with(1, b'DENIED\n')

    def test_resume_retries_missing_bridge_but_never_a_refusal(self):
        with patch.object(share, 'link', side_effect=[ValueError('REMOTE_BRIDGE'), ValueError('DENIED')]), \
                patch.object(share.select, 'select', return_value=([], [], [])) as wait, patch('builtins.print'):
            with self.assertRaisesRegex(ValueError, 'DENIED'), share.connect('pc', 'left', lambda: True, True):
                self.fail()
            wait.assert_called_once_with([0], [], [], 2)

    def test_unbounded_wait_with_bounded_intervals_until_unlock(self):
        from contextlib import nullcontext
        sequence = [ValueError('ROUTE_MISMATCH'), TimeoutError(), ValueError('REMOTE_BRIDGE')]
        sequence += [ValueError('SESSION_LOCKED') for _ in range(100)]
        sequence.append(nullcontext('ready'))
        with patch.object(share, 'link', side_effect=sequence), \
                patch.object(share.select, 'select', return_value=([], [], [])) as wait, \
                patch('builtins.print') as status, share.connect('pc', 'left', lambda: True, True) as channel:
            self.assertEqual(channel, 'ready')
        self.assertEqual([c.args[-1] for c in wait.call_args_list], [2, 4, 2, 2, 4] + [8] * 98)
        self.assertEqual([c.args[0] for c in status.call_args_list], ['RETRY', 'WAIT_GNOME', 'WAIT_UNLOCK'])

    def test_recheck_identity_before_waking_late_host(self):
        config = {'hosts': {'pc': {'permissions': ['catalog.list']}}}
        with patch.object(share, 'check_engine', return_value='engine'), \
                patch.object(share.core, 'config', return_value=config), \
                patch.object(share.input_profiles, 'binding', side_effect=['saved', 'saved', 'changed']), \
                patch.object(share, 'link', side_effect=ValueError('NOT_READY')) as attempts, \
                patch.object(share.select, 'select', return_value=([], [], [])), patch('builtins.print') as status:
            self.assertEqual(share.run('pc', 'left', resume='saved'), 1)
            self.assertEqual(attempts.call_count, 1)
            self.assertEqual([c.args[0] for c in status.call_args_list], ['RETRY', 'STALE'])

    def test_prelogin_and_cancel(self):
        os.environ.update(DD_PEER_ID='alice', SSH_CONNECTION='192.168.1.2 111 192.168.1.4 22')
        with patch.object(share, 'incoming', return_value=[('alice', '192.168.1.2')]), \
                patch.object(share, 'runtime', side_effect=FileNotFoundError), patch.object(os, 'write') as write:
            self.assertEqual(share.peer(), 1)
            write.assert_called_once_with(1, b'WAIT\n')
        with patch.object(share, 'link', side_effect=ValueError('SESSION_LOCKED')) as attempts, \
                patch.object(share.select, 'select', return_value=([0], [], [])), patch('builtins.print'):
            with self.assertRaises(InterruptedError), share.connect('pc', 'left', lambda: True, True):
                self.fail()
            self.assertEqual(attempts.call_count, 1)

    def test_only_resume_waits_for_unlock(self):
        for resume, side in [(False, 'left'), (True, 'receive')]:
            with patch.object(share, 'link', side_effect=ValueError('SESSION_LOCKED')) as attempts:
                with self.assertRaisesRegex(ValueError, 'SESSION_LOCKED'), share.connect('pc', side, lambda: True, resume):
                    self.fail()
                self.assertEqual(attempts.call_count, 1)

    def test_ssh_boot_errors_are_distinct_from_denials(self):
        for temporary in (b'Connection refused', b'Network is down', b'Connection reset by peer',
                          b'No route to host', b'kex_exchange_identification: Connection closed by remote host'):
            self.assertTrue(share.transport_pending(temporary))
        for fatal in (b'Permission denied', b'Host key verification failed', b'Unknown command', b''):
            self.assertFalse(share.transport_pending(fatal))
        self.assertFalse(share.transport_pending(b'Permission denied: Connection reset by peer'))

    def test_invitation_expires(self):
        with patch.object(share, 'incoming', return_value=[('alice', '192.168.1.2')]), \
                patch.object(share.time, 'monotonic', side_effect=[0, 91]), patch('builtins.print'):
            with self.assertRaises(TimeoutError), share.link('alice', 'receive'):
                self.fail()
        self.assertFalse(list(self.tmp.iterdir()))

    def test_revoked_invitation(self):
        with patch.object(share, 'incoming', return_value=[('alice', '192.168.1.2')]), patch('builtins.print'):
            with self.assertRaises(ValueError), share.link('alice', 'receive', lambda: False):
                self.fail()
        self.assertFalse(list(self.tmp.iterdir()))

    def test_no_wan_or_unknown_profile(self):
        for hosts in ({}, {'h': dict(wan_enabled=True)}, {'h': dict(permissions=[])}):
            with patch.object(share.core, 'config', return_value={'hosts': hosts}):
                with self.assertRaises(ValueError), share.link('h', 'left'):
                    self.fail()

    def test_no_simulation_or_invalid_direction(self):
        with self.assertRaises(ValueError):
            share.run('h', 'other')
        os.environ['DD_SIMULATE'] = '1'
        with self.assertRaises(ValueError):
            share.run('h', 'left')

    def test_no_packets_until_dual_consent(self):
        session = engine.Session('receive', Mock(), Mock())
        for kind, data in [(b'D', b'packet'), (b'F', b'bad'), (b'X', b'')]:
            with self.assertRaises(ValueError):
                session.receive(kind, data)
        fp = 'aa:' * 31 + 'aa'
        session.receive(b'F', fp.encode())
        session.event({'AuthorizedUpdated': {}})
        session.receive(b'R', b'')
        session.event({'EmulationStatus': 'Enabled'})
        session.event({'CaptureStatus': 'Enabled'})
        self.assertFalse(session.active)
        with patch.object(engine, 'status') as state:
            session.event({'AuthorizedUpdated': {fp: 'session'}})
            state.assert_not_called()
            session.receive(b'C', b'')
            state.assert_called_once_with('ARMED')
        with self.assertRaises(ValueError):
            session.event({'AuthorizedUpdated': {}})
        session.receive(b'D', b'packet')
        session.udp.send.assert_called_once_with(b'packet')
        with self.assertRaises(ValueError):
            session.event({'CaptureStatus': 'Disabled'})
        with self.assertRaises(ValueError):
            session.receive(b'F', fp.encode())

    def test_entry_report_requires_authorized_device_and_first_ping_capability(self):
        fp = 'ab:' * 31 + 'ab'
        for first in (engine.ENTER_CAP, b'12345678'):
            with self.subTest(first=first), patch.object(engine, 'status') as status:
                receiver = engine.Session('receive', Mock(), Mock())
                receiver.receive(b'P', first)
                receiver.receive(b'P', engine.ENTER_CAP)
                self.assertEqual(list(engine.unpack(receiver.out)),
                                 [(b'A', first), (b'A', engine.ENTER_CAP)])
                receiver.receive(b'F', fp.encode())
                receiver.receive(b'R', b'')
                receiver.event({'EmulationStatus': 'Enabled', 'CaptureStatus': 'Enabled'})
                receiver.event({'AuthorizedUpdated': {fp: 'session'}})
                event = {'DeviceEntered': {'fingerprint': fp}}
                with self.assertRaises(ValueError):
                    receiver.event(event)
                receiver.receive(b'C', b'')
                with self.assertRaises(ValueError):
                    receiver.event({'DeviceEntered': {'fingerprint': 'different'}})
                with self.assertRaises(ValueError):
                    receiver.receive(b'E', b'')
                status.assert_called_once_with('ARMED')
                status.reset_mock()
                receiver.event(event)
                receiver.event(event)
                status.assert_called_once_with('ENTERED')
                expected = [(b'R', b'')]
                if first == engine.ENTER_CAP:
                    expected.append((b'E', b''))
                self.assertEqual(list(engine.unpack(receiver.out)), expected)

    def test_sender_requires_explicit_entry_after_activation(self):
        sender = engine.Session('left', Mock(), Mock())
        sender.event({'PublicKeyFingerprint': 'ab:' * 31 + 'ab'})
        sender.event({'EmulationStatus': 'Enabled', 'CaptureStatus': 'Enabled'})
        sender.receive(b'R', b'')
        with self.assertRaises(ValueError):
            sender.receive(b'E', b'')
        with patch.object(engine, 'status') as status:
            sender.event({'State': [0, {}, {'active': True}]})
            status.assert_called_once_with('ARMED')
            status.reset_mock()
            with self.assertRaises(ValueError):
                sender.receive(b'E', b'unexpected')
            sender.receive(b'E', b'')
            with self.assertRaises(ValueError):
                sender.receive(b'E', b'')
            status.assert_called_once_with('ENTERED')

    def test_lost_heartbeat(self):
        session = engine.Session('receive', Mock(), Mock())
        with patch.object(engine.time, 'monotonic', side_effect=[0, 4.1]), \
                patch.object(os, 'set_blocking'), self.assertRaises(TimeoutError):
            session.run()

    def test_portal_cache_on_both_sides_and_safe_fallback(self):
        os.environ['XDG_CACHE_HOME'] = str(self.tmp)
        profile = 'd' * 64
        for side in ('receive', 'left'):
            cmd = share.engine('/engine', side, profile=profile)
            self.assertIn(str(share.input_profiles.cache(profile)), cmd)
            self.assertIn('DD_PORTAL_RESTORE', cmd)
            self.assertIn('GNOME', cmd)
            self.assertNotIn('/cache', share.engine('/engine', side, simulate=True, profile=profile))
            self.assertNotIn('/cache', share.engine('/engine', side))
        with patch.object(share.input_profiles, 'cache', side_effect=PermissionError), patch('builtins.print') as log:
            self.assertNotIn('/cache', share.engine('/engine', 'left', profile=profile))
            log.assert_called_once_with('NO_CACHE', flush=True)

    def test_clear_tokens_without_following_symlinks(self):
        os.environ['XDG_CACHE_HOME'] = str(self.tmp)
        folder = share.input_profiles.cache('d' * 64)
        outside = self.tmp / 'outside'
        outside.mkdir()
        other = outside / 'input-capture.token'
        other.write_text('private')
        (folder.parent / ('e' * 64)).symlink_to(outside)
        engine_dir = folder / 'lan-mouse'
        engine_dir.mkdir()
        for name in share.input_profiles.TOKEN_FILES:
            (engine_dir / name).write_text('test')
        share.input_profiles.forget('all')
        self.assertFalse(list(engine_dir.iterdir()))
        self.assertEqual(other.read_text(), 'private')
        (engine_dir / 'remote-desktop.token').symlink_to(other)
        with self.assertRaises(ValueError):
            share.input_profiles.cache('d' * 64)

    def test_slow_ack_during_portal_start(self):
        session = engine.Session('receive', Mock(), Mock())
        with patch.object(engine.time, 'monotonic', side_effect=[0, 0, 1, 1.1]), \
                patch.object(engine.select, 'select', side_effect=[([], [], []), ([0], [], []), ([0], [], [])]), \
                patch.object(os, 'urandom', side_effect=[b'12345678', b'abcdefgh']), patch.object(os, 'set_blocking'), \
                patch.object(os, 'read', side_effect=[engine.frame(b'A', b'12345678'), b'']):
            session.run()

    def test_recent_only_suggests_current_lan_binding_without_reading_token(self):
        p = share.input_profiles
        os.environ['XDG_CACHE_HOME'] = str(self.tmp)
        host = dict(address='192.168.1.1', interface='eth0', user='demo',
                    permissions=['app.prepare'], control_key='key')
        config = {'hosts': {'lab': host}}
        with patch.object(p, 'host_keys', return_value=['original']) as keys:
            pin = p.binding(config, 'lab', 'left', None)
            folder = p.cache(pin) / 'lan-mouse'
            folder.mkdir()
            token = folder / 'input-capture.token'
            token.write_text('test')
            token.chmod(0o600)
            with patch.object(Path, 'open', side_effect=AssertionError):
                self.assertEqual(p.recent(config), [('lab', 'left', pin)])
            host['wan_enabled'] = True
            self.assertFalse(p.recent(config))
            host['wan_enabled'] = False
            keys.return_value = ['changed']
            self.assertFalse(p.recent(config))
            keys.return_value = ['original']
            token.chmod(0o644)
            self.assertFalse(p.recent(config))
            token.unlink()
            self.assertFalse(p.recent(config))

    def test_cache_is_per_profile(self):
        from dd import input_profiles as profiles
        os.environ['XDG_CACHE_HOME'] = str(self.tmp)
        name = 'f' * 64
        cache = profiles.cache(name)
        self.assertEqual(cache.stat().st_mode & 0o777, 0o700)
        token = cache / 'lan-mouse' / 'remote-desktop.token'
        token.parent.mkdir()
        token.write_text('test')
        profiles.forget('e' * 64)
        self.assertTrue(token.exists())
        profiles.forget(name)
        self.assertFalse(token.exists())
        with self.assertRaises(ValueError):
            profiles.cache('../outside')

    def test_host_binding_tracks_keys_and_direction(self):
        from dd import input_profiles as profiles
        config = dict(hosts={'target': dict(address='192.168.2.1', interface='eth0',
            user='demo', permissions=['catalog.list'], control_key='/key')})
        with patch.object(profiles, 'host_keys', return_value=['test']) as keys:
            original = profiles.binding(config, 'target', 'right', None)
            self.assertNotEqual(original, profiles.binding(config, 'target', 'left', None))
            keys.return_value = ['changed']
            self.assertNotEqual(original, profiles.binding(config, 'target', 'right', None))

    def test_pending_sleep_prevents_acceptance(self):
        with patch('os.write') as write:
            self.assertEqual(share.relay(Mock(), lambda: True), 75)
            write.assert_called_once_with(1, b'WAIT\n')

    def test_power_watch_latches_and_unsubscribes(self):
        from dd import input_power
        from gi.repository import Gio, GLib
        for signal in ('PrepareForSleep', 'PrepareForShutdown'):
            bus = Mock()
            bus.signal_subscribe.side_effect = [1, 2]
            bus.call_sync.return_value = GLib.Variant('(a{sv})', ({},))
            with patch.object(Gio, 'bus_get_sync', return_value=bus), input_power.power_watch() as interrupted:
                callbacks = {c.args[2]: c.args[6] for c in bus.signal_subscribe.call_args_list}
                for flag, expected in [(False, False), (True, True), (False, True)]:
                    callbacks[signal](None, None, None, None, signal, GLib.Variant('(b)', (flag,)), None)
                    self.assertEqual(interrupted(), expected)
            self.assertEqual([c.args[0] for c in bus.signal_unsubscribe.call_args_list], [1, 2])

    def test_power_event_exits_peer_with_retry_status(self):
        with patch('os.write') as write, patch.object(share.select, 'select', return_value=([0], [], [])):
            self.assertEqual(share.relay(Mock(), Mock(side_effect=[False, True])), 75)
            write.assert_called_once_with(1, share.ACCEPT)

    def test_only_armed_sender_recovers_lost_transport(self):
        for lines, result, expected in [
                (b'', 255, False), (b'ARMED\n', 255, True), (b'ARMED\n', 75, True),
                (b'ARMED\n', 0, False), (b'ARMED\n', 1, False),
                (b'ARMED\n', None, False), (b'ARMED\nLINK_TIMEOUT\n', None, True),
                (b'ARMED\nLINK_TIMEOUT\n', 0, False), (b'LINK_TIMEOUT\n', 75, False)]:
            with self.subTest(lines=lines, result=result):
                ssh, child = Mock(), Mock()
                if result is None:
                    ssh.wait.side_effect = share.sp.TimeoutExpired('ssh', .4)
                else:
                    ssh.wait.return_value = result
                child.stderr.read.side_effect = [lines, b'']
                with patch.object(share.select, 'select', return_value=([child.stderr], [], [])), \
                        patch('builtins.print'):
                    self.assertIs(share.monitor(child, ssh, lambda: True), expected)
                    child.stderr.read.side_effect = [lines, b'']
                    self.assertFalse(share.monitor(child, None, lambda: True))

    def test_scheduled_setup_retries_only_confirmed_transport_loss(self):
        for code in (255, 75, 0, 1, None):
            with self.subTest(code=code):
                ssh, child = Mock(), Mock()
                if code is None:
                    ssh.wait.side_effect = share.sp.TimeoutExpired('ssh', .4)
                else:
                    ssh.wait.return_value = code
                child.stderr.read.return_value = b''
                with patch.object(share.select, 'select', return_value=([child.stderr], [], [])):
                    self.assertEqual(share.monitor(child, ssh, lambda: True, resume=True),
                                     code in (255, 75))
                    self.assertFalse(share.monitor(child, None, lambda: True, resume=True))

    def test_stop_has_priority_over_reconnect(self):
        child = Mock()
        with patch.object(share.select, 'select', return_value=([0, child.stderr], [], [])):
            with self.assertRaises(InterruptedError):
                share.monitor(child, Mock(), lambda: True)
        child.stderr.read.assert_not_called()

    def test_heartbeat_loss_reports_only_armed_sender(self):
        for side, armed in [('left', True), ('receive', True), ('left', False)]:
            session = engine.Session(side, Mock(), Mock())
            session.confirmed = armed
            with patch.object(engine, 'status') as status, patch.object(os, 'set_blocking'), \
                    patch.object(engine.time, 'monotonic', side_effect=[0, 5]), self.assertRaises(TimeoutError):
                session.run()
            if side == 'left' and armed:
                status.assert_called_once_with('LINK_TIMEOUT')
            else:
                status.assert_not_called()

    def test_only_preportal_retry_is_allowed(self):
        from contextlib import nullcontext
        with patch.object(share, 'link', side_effect=[ValueError('NOT_READY'),
                nullcontext('connected')]) as attempts, patch.object(share.select, 'select',
                return_value=([], [], [])), patch('builtins.print'):
            with self.assertRaises(TimeoutError), share.connect('target', 'right', lambda: True, True):
                raise TimeoutError
            self.assertEqual(attempts.call_count, 2)
        for reason in ('DENIED', 'REVOKED', 'REFUSED', 'REMOTE_BUSY', 'STALE', 'CONTROL_KEY_MISSING'):
            with patch.object(share, 'link', side_effect=ValueError(reason)) as attempts:
                with self.assertRaises(ValueError), share.connect('target', 'right', lambda: True, True):
                    self.fail()
                self.assertEqual(attempts.call_count, 1)
