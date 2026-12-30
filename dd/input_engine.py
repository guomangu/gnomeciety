"""Private Lan Mouse adapter. Runs inside a loopback-only network namespace.

stdin/stdout carry bounded binary frames over the authenticated channel.
stderr carries only fixed UI status codes. Never log event data.
"""
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import time

LOCAL = '127.0.0.1'
SIDES = ('left', 'right', 'top', 'bottom')
PULSE = .2
TIMEOUT = .75
SETUP_TIMEOUT = 4
MAX_PACKET = 16384
# Legacy peers echo any 8-byte P. Advertise entry reports once, separately
# from the random liveness challenges. The echo is never evidence of life.
ENTER_CAP = b'DDENTER1'


def frame(kind, data=b''):
    if len(data) > MAX_PACKET:
        raise ValueError
    return struct.pack('!cH', kind, len(data)) + data


def unpack(buf):
    while len(buf) >= 3:
        kind, size = struct.unpack_from('!cH', buf)
        if size > MAX_PACKET:
            raise ValueError
        if len(buf) < size + 3:
            break
        data = bytes(buf[3:3 + size])
        del buf[:3 + size]
        yield kind, data


def status(code):
    os.write(2, code.encode() + b'\n')


def connect_ipc(proc):
    for _ in range(100):
        if proc.poll() is not None:
            break
        sock = socket.socket(socket.AF_UNIX)
        try:
            sock.connect('/tmp/lan-mouse-socket.sock')
            return sock
        except OSError:
            sock.close()
            time.sleep(.025)
    raise RuntimeError


class Session:
    def __init__(self, side, udp, ipc):
        self.sender = side in SIDES
        self.udp, self.ipc = udp, ipc
        self.addr = None
        self.ready = self.remote = self.active = False
        self.fingerprint = None
        self.authorized = self.confirmed = False
        self.entry_reports = None
        self.entered = False
        self.enabled = set()
        self.out = bytearray()
        self.events = bytearray()
        self.incoming = bytearray()
        self.request('Sync')

    def request(self, obj):
        self.ipc.sendall(json.dumps(obj).encode() + b'\n')

    def event(self, item):
        if not isinstance(item, dict) or 'Error' in item:
            raise ValueError
        for key in ('CaptureStatus', 'EmulationStatus'):
            if key in item:
                if item[key] == 'Enabled':
                    self.enabled.add(key)
                elif key in self.enabled:
                    raise ValueError
        if self.sender and 'PublicKeyFingerprint' in item and not self.fingerprint:
            self.fingerprint = item['PublicKeyFingerprint']
            self.out.extend(frame(b'F', self.fingerprint.encode()))
        if not self.sender and 'AuthorizedUpdated' in item and self.fingerprint:
            # The initial Sync reply may cross the other worker's fingerprint.
            # Never arm on the initial empty list, or tolerate a later revocation.
            if list(item['AuthorizedUpdated']) == [self.fingerprint]:
                self.authorized = True
            elif self.authorized or item['AuthorizedUpdated']:
                raise ValueError
        if self.sender and 'State' in item and self.active:
            handle, _, state = item['State']
            if handle != 0 or not state['active']:
                raise ValueError
            if not self.confirmed:
                self.confirmed = True
                self.out.extend(frame(b'C'))
                status('ARMED')
        if 'DeviceEntered' in item:
            # Lan Mouse only emits this on the receiving daemon, after it
            # authenticated the peer and acknowledged the first Enter.
            if (self.sender or not self.confirmed or not self.authorized or
                    not isinstance(item['DeviceEntered'], dict) or
                    item['DeviceEntered'].get('fingerprint') != self.fingerprint):
                raise ValueError
            if not self.entered:
                self.entered = True
                if self.entry_reports:
                    self.out.extend(frame(b'E'))
                status('ENTERED')
        if 'IncomingDisconnected' in item:
            raise ValueError
        if len(self.enabled) == 2 and not self.ready and (
                self.authorized or (self.sender and self.fingerprint)):
            self.ready = True
            self.out.extend(frame(b'R'))
        self.activate()

    def activate(self):
        if self.ready and self.remote and not self.active:
            self.active = True
            if self.sender:
                self.request({'Activate': [0, True]})

    def receive(self, kind, data):
        if kind == b'P' and len(data) == 8:
            if not self.sender and self.entry_reports is None:
                self.entry_reports = data == ENTER_CAP and not self.confirmed
            self.out.extend(frame(b'A', data))
        elif kind == b'F' and not self.sender and not self.fingerprint:
            if not re.fullmatch(rb'(?:[0-9a-f]{2}:){31}[0-9a-f]{2}', data):
                raise ValueError
            self.fingerprint = data.decode()
            self.request({'AuthorizeKey': ['session', self.fingerprint]})
        elif kind == b'R' and not data and not self.remote:
            self.remote = True
            self.activate()
        elif kind == b'C' and not data and self.active and not self.sender and not self.confirmed:
            self.confirmed = True
            status('ARMED')
        elif kind == b'E' and not data and self.sender and self.confirmed and not self.entered:
            self.entered = True
            status('ENTERED')
        elif kind == b'D' and self.confirmed and data:
            if self.sender:
                if not self.addr:
                    raise ValueError
                self.udp.sendto(data, self.addr)
            else:
                self.udp.send(data)
        else:
            raise ValueError

    def run(self):
        os.set_blocking(1, False)
        self.ipc.settimeout(.25)
        self.udp.setblocking(False)
        start = last = time.monotonic()
        tick = 0
        pending = {}
        cap_echo = self.sender
        if self.sender:
            self.out.extend(frame(b'P', ENTER_CAP))
        while True:
            now = time.monotonic()
            limit = TIMEOUT if self.confirmed else SETUP_TIMEOUT
            if now - last > limit or (not self.confirmed and now - start > 90):
                if self.confirmed and self.sender:
                    status('LINK_TIMEOUT')
                raise TimeoutError
            if now >= tick:
                token = os.urandom(8)
                pending = {k: v for k, v in pending.items() if now - v <= limit}
                pending[token] = now
                self.out.extend(frame(b'P', token))
                tick = now + PULSE
            if len(self.out) > 262144:
                raise BufferError
            readers, writers, _ = select.select([0, self.ipc] + ([self.udp] if self.confirmed else []),
                                                 [1] if self.out else [], [], .05)
            if writers:
                del self.out[:os.write(1, self.out)]
            if 0 in readers:
                block = os.read(0, 65536)
                if not block:
                    return
                self.incoming.extend(block)
                for kind, data in unpack(self.incoming):
                    if kind == b'A' and cap_echo and data == ENTER_CAP:
                        cap_echo = False
                    elif kind == b'A' and data in pending:
                        last = pending.pop(data)
                    else:
                        self.receive(kind, data)
            if self.ipc in readers:
                block = self.ipc.recv(65536)
                if not block or len(self.events) > 65536:
                    raise ValueError
                self.events.extend(block)
                while b'\n' in self.events:
                    line, _, self.events = self.events.partition(b'\n')
                    self.event(json.loads(line))
            if self.udp in readers and self.confirmed:
                data, addr = self.udp.recvfrom(MAX_PACKET + 1)
                if data:
                    if self.sender:
                        self.addr = addr
                    self.out.extend(frame(b'D', data))


def main(side, simulated=False):
    if side not in (*SIDES, 'receive') or socket.if_nameindex() != [(1, 'lo')]:
        raise ValueError
    sender = side in SIDES
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.bind((LOCAL, 0))
        # Each namespace contains only one daemon and one adapter.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as reserve:
            reserve.bind((LOCAL, 0))
            port = reserve.getsockname()[1]
        config = Path('/tmp/session.toml')
        config.write_text(f'port = {port}\n' + (f'[[clients]]\nposition = "{side}"\n'
                          f'ips = ["{LOCAL}"]\nport = {udp.getsockname()[1]}\n' if sender else ''))
        if not sender:
            udp.connect((LOCAL, port))
        cmd = ['/engine', '-c', str(config), '--cert-path', '/tmp/session.pem',
               '--capture-backend', 'dummy' if simulated else 'input-capture-portal',
               '--emulation-backend', 'dummy' if simulated or sender else 'libei', 'daemon']
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        try:
            with connect_ipc(proc) as ipc:
                Session(side, udp, ipc).run()
        finally:
            proc.send_signal(signal.SIGINT)
            try:
                proc.wait(.25)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == '__main__':
    try:
        main(sys.argv[1], sys.argv[2:] == ['--simulate'])
    except Exception:
        sys.exit(1)
