"""Isolate shutdown ordering and partial boot, without devices or external SSH."""
import os
import unittest
from unittest.mock import Mock, patch

from dd import input_share as share


class RemoteReboot(unittest.TestCase):
    def test_receiver_disappears_before_logind(self):
        # The Unix socket goes away before the next logind iteration. No
        # additional read from SSH (including buffered keystrokes) is allowed.
        for failure in (b'', ConnectionResetError(), BrokenPipeError()):
            with self.subTest(failure=failure):
                channel = Mock()
                sending = isinstance(failure, BrokenPipeError)
                if sending:
                    channel.sendall.side_effect = failure
                else:
                    channel.recv.side_effect = [failure]
                interrupted = Mock(side_effect=[False, False, False, True])
                with patch.object(share.select, 'select', return_value=([0 if sending else channel], [], [])), \
                        patch.object(os, 'read', return_value=b'data') as read, patch.object(os, 'write') as write, \
                        patch.object(share.time, 'sleep') as sleep:
                    self.assertEqual(share.relay(channel, interrupted), share.PEER_POWER_CHANGE)
                    write.assert_called_once_with(1, share.ACCEPT)
                    sleep.assert_called_once()
                    self.assertEqual(read.call_count, int(sending))

    def test_explicit_stop_and_missing_power_signal_are_terminal(self):
        with patch.object(share.time, 'monotonic', side_effect=[0, share.POWER_GRACE]):
            self.assertEqual(share.receiver_closed(lambda: False), 0)
        with patch.object(share.select, 'select', return_value=([0], [], [])), \
                patch.object(os, 'read', return_value=b''), patch.object(os, 'write'), \
                patch.object(share.time, 'sleep') as sleep:
            self.assertEqual(share.relay(Mock(), lambda: False), 0)
            sleep.assert_not_called()

    def test_late_ssh_exit_beats_heartbeat_timeout(self):
        for code, retry in [(0, False), (1, False), (75, True), (255, True)]:
            ssh = Mock()
            ssh.wait.side_effect = [share.sp.TimeoutExpired('ssh', .4)] * 3 + [code]
            with patch.object(share.select, 'select', return_value=([], [], [])):
                self.assertEqual(share.interrupted_link(ssh, True), retry)
                self.assertEqual(ssh.wait.call_count, 4)

    def test_local_cancel_during_shutdown_wait(self):
        ssh = Mock()
        ssh.wait.side_effect = share.sp.TimeoutExpired('ssh', .4)
        with patch.object(share.select, 'select', return_value=([0], [], [])), \
                self.assertRaises(InterruptedError):
            share.interrupted_link(ssh, True)
        ssh.wait.assert_called_once()

    def test_boot_disconnect_and_authentication_failure(self):
        for error in [b'Connection closed by 192.0.2.1 port 22',
                      b'Connection to 192.0.2.1 closed by remote host.',
                      b'client_loop: send disconnect: Broken pipe']:
            self.assertTrue(share.transport_pending(error))
            for refusal in [b'Permission denied', b'Host key verification failed']:
                self.assertFalse(share.transport_pending(refusal + b'\n' + error))

    def test_slow_receiver_after_starting_differs_from_refusal(self):
        for status, expected in [('STARTING', b'WAIT\n'), ('BUSY', b'BUSY\n'),
                                 ('DENIED', b'DENIED\n'), ('REMOTE_BRIDGE', b'UPGRADE\n')]:
            with self.subTest(status=status), \
                    patch.dict(os.environ, DD_PEER_ID='pc', SSH_CONNECTION='192.0.2.1 1 192.0.2.2 22'), \
                    patch.object(share, 'incoming', return_value=[('pc', '192.0.2.1')]), \
                    patch.object(share, 'endpoint', return_value='/unused'), \
                    patch.object(share, 'wake', return_value=(status, None)), \
                    patch.object(share.socket, 'socket') as sock, \
                    patch.object(share.time, 'monotonic', side_effect=[0, 5]), patch.object(os, 'write') as write:
                sock.return_value.__enter__.return_value.connect.side_effect = FileNotFoundError
                self.assertEqual(share.peer(), 1)
                write.assert_called_once_with(1, expected)
