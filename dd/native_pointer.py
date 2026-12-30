"""Local, bounded control of the isolated KWin plugin. No remote input protocol."""
import os
import socket
import struct
import time


def request(pid, capture):
    """Only absence before sending permits the keyboard fallback."""
    if type(pid) is not int or not 1 < pid <= 0x7fffffff or type(capture) is not bool:
        return "denied"
    start = time.monotonic()
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as peer:
            peer.settimeout(0.1)
            try:
                peer.connect(f"\0dd-pointer-v1-{pid}")
            except ConnectionRefusedError:
                return "unavailable"
            creds = peer.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
            if struct.unpack("iII", creds)[:2] != (pid, os.getuid()):
                return "denied"
            packet = struct.pack("=Bq", capture, int(start * 1000))
            peer.settimeout(max(0, start + 0.1 - time.monotonic()))
            if peer.send(packet) != len(packet):
                return "error"
            peer.settimeout(max(0, start + 0.1 - time.monotonic()))
            reply = peer.recv(16)
            if reply in (b"pending", b"locked", b"free"):
                return reply.decode("ascii")
    except OSError:
        pass
    return "error"
