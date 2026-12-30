"""Private plugin environment and failure behavior before and after send."""
import os
import socket
import struct
import unittest
from unittest.mock import patch

from dd import game_isolation as launch, native_pointer


class NativePointer(unittest.TestCase):
    def test_private_plugin_scope(self):
        args = ["waypipe", launch.VIDEO_OPTIONS[60], "--xwls", "ssh"]
        with patch.object(launch, "available", return_value=True), patch("pathlib.Path.is_file", return_value=True):
            for app, pointer in ((False, False), (True, False), (True, True)):
                env = dict(WAYLAND_DISPLAY="test", DD_POINTER_OWNER="999", QT_PLUGIN_PATH="/tmp/foreign")
                launch.command(args, env, application=app, pointer=pointer)
                if app and not pointer:
                    self.assertNotIn("DD_POINTER_OWNER", env)
                    self.assertNotIn("QT_PLUGIN_PATH", env)
                else:
                    self.assertEqual(env["DD_POINTER_OWNER"], str(os.getpid()))
                    self.assertTrue(env["QT_PLUGIN_PATH"].endswith("/private-qt"))

    def test_refuse_wrong_peer_then_no_keyboard_retry_on_timeout(self):
        with patch.object(socket, "socket") as make:
            peer = make.return_value.__enter__.return_value
            peer.getsockopt.return_value = struct.pack("iII", 41, os.getuid(), 0)
            self.assertEqual(native_pointer.request(42, True), "denied")
            peer.send.assert_not_called()
            peer.getsockopt.return_value = struct.pack("iII", 42, os.getuid(), 0)
            peer.send.return_value = 9
            peer.recv.side_effect = TimeoutError
            self.assertEqual(native_pointer.request(42, True), "error")
            peer.connect.side_effect = ConnectionRefusedError
            self.assertEqual(native_pointer.request(42, True), "unavailable")
            peer.send.assert_called_once()

    def test_invalid_target(self):
        for pid in (True, 1, -1, None, 2**32):
            self.assertEqual(native_pointer.request(pid, False), "denied")
