"""Peer reboot during the read-only probe, handshake or actual RDP request."""
import asyncio
from contextlib import nullcontext
import subprocess
import unittest
from unittest.mock import AsyncMock, Mock, patch

from dd import backend, core, display_link, input_profiles, input_share


class RebootTransport(unittest.TestCase):
    request = dict(v=1, op='display.connect', id='request', restore=True)
    pin = 'a' * 64
    session = '1' * 36

    def setUp(self):
        hosts = {'pc': {'permissions': ['workspaces.list']}}
        self.enterContext(patch.object(core, 'hosts', return_value=hosts))
        self.enterContext(patch.object(core, 'config', return_value={'hosts': hosts}))
        self.enterContext(patch.object(input_share, 'seat_lock', return_value=nullcontext(True)))
        self.enterContext(patch.object(display_link, 'virtual_active', return_value=False))

    def test_display_timeout_before_ssh_is_retryable(self):
        with patch.object(backend, '_ssh', side_effect=subprocess.TimeoutExpired('ip', 3)):
            with self.assertRaisesRegex(ValueError, '^HOST_OFFLINE$'):
                backend.call('pc', self.request)

    def test_only_retry_proven_pre_request_disconnects(self):
        hello = backend._line(dict(v=1, id='hello', ok=True, capabilities=['display.connect']))
        denied = backend._line(dict(v=1, id='request', ok=False, error='DENIED'))
        for replies, expected in [
            ([TimeoutError()], 'HOST_OFFLINE'),
            ([ConnectionResetError()], 'HOST_OFFLINE'),
            ([hello, TimeoutError()], 'UNKNOWN_OUTCOME'),
            ([hello, ConnectionResetError()], 'UNKNOWN_OUTCOME'),
            ([hello, b''], 'UNKNOWN_OUTCOME'),
            ([hello, b'{"v":1'], 'UNKNOWN_OUTCOME'),
            ([hello, b'{bad}\n'], 'UNKNOWN_OUTCOME'),
            ([hello, denied], 'DENIED'),
        ]:
            with self.subTest(replies=replies):
                proc = Mock(returncode=0, communicate=AsyncMock())
                proc.stdin.drain = AsyncMock()
                proc.stdout.readline = AsyncMock(side_effect=replies)
                with (patch('asyncio.create_subprocess_exec', return_value=proc),
                      patch.object(backend.secrets, 'token_hex', return_value='hello')):
                    with self.assertRaisesRegex(ValueError, '^' + expected + '$'):
                        asyncio.run(backend._exchange([], self.request))
                self.assertEqual(proc.stdin.write.call_count, len(replies))
                proc.communicate.assert_awaited_once()

    def test_manual_request_can_recover_session_without_duplicate_display(self):
        for state in ('START_REQUESTED', 'WAITING'):
            with (self.subTest(state=state), patch.object(input_profiles, 'binding', return_value=self.pin),
                  patch.object(backend, 'call', side_effect=[ValueError('SESSION_BUS_UNAVAILABLE'),
                                                           {'state': state}, {'session': self.session}]) as send):
                self.assertEqual(display_link.request('pc', remember=True),
                                 {'state': state, 'pin': self.pin, 'session': self.session})
                self.assertEqual([c.args[1]['op'] for c in send.call_args_list],
                                 ['workspaces.list', 'display.connect', 'workspaces.list'])

    def test_failed_probe_cannot_bind_changed_endpoint_or_replay_denial(self):
        for error, state, checks in [('DENIED', 'START_REQUESTED', 1), ('HOST_OFFLINE', 'BUSY', 1),
                                     ('BRIDGE_UNAVAILABLE', 'START_REQUESTED', 2)]:
            with (self.subTest(error=error),
                  patch.object(input_profiles, 'binding', side_effect=[self.pin, 'b' * 64]) as binding,
                  patch.object(backend, 'call', side_effect=[ValueError(error), {'state': state}]) as send):
                self.assertEqual(display_link.request('pc', remember=True), {'state': state})
                self.assertEqual(binding.call_count, checks)
                self.assertEqual(send.call_count, 2)
