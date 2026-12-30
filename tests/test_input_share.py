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
        with patch.object(share, 'incoming', return_value=[('alice', '192.168.1.2')]):
            with self.assertRaises(ValueError):
                share.endpoint('bob')
            self.assertEqual(share.peer(), 1)
            os.environ.update(DD_PEER_ID='alice', SSH_CONNECTION='192.168.1.3 111 192.168.1.4 22')
            self.assertEqual(share.peer(), 1)
            os.environ['SSH_CONNECTION'] = '192.168.1.2 111 192.168.1.4 22'
            with self.assertRaises(FileNotFoundError):
                share.peer()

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

    def test_lost_heartbeat(self):
        session = engine.Session('receive', Mock(), Mock())
        with patch.object(engine.time, 'monotonic', side_effect=[0, 4.1]), \
                patch.object(os, 'set_blocking'), self.assertRaises(TimeoutError):
            session.run()
