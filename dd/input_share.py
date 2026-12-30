"""One-shot input sharing between explicitly consenting GNOME sessions."""
import fcntl
import os
from pathlib import Path
import select
import shutil
import socket
import stat
import subprocess as sp
import sys
import time
from contextlib import contextmanager

from . import backend, core, pair_keys
from .input_engine import SIDES

REQUEST = b'{"v":1,"op":"input.session"}\n'
ACCEPT = b'DD-INPUT-1\n'


def runtime():
    directory = Path(os.getenv('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
    info = directory.lstat()
    if not directory.is_absolute() or info.st_mode != stat.S_IFDIR | 0o700 or info.st_uid != os.getuid():
        raise ValueError('DENIED')
    return directory


def incoming():
    for peer, grants in core.config().get('peer_permissions', {}).items():
        if grants:
            try:
                yield peer, pair_keys.control_source(peer)
            except (ValueError, OSError):
                continue


def endpoint(peer):
    if peer not in dict(incoming()):
        raise ValueError('DENIED')
    return str(runtime() / ('dd-input-' + peer))


def peer():
    """Only a managed forced command can redeem the live local invitation."""
    identity = os.environ.get('DD_PEER_ID')
    source = os.environ.get('SSH_CONNECTION', '').split()
    if len(source) != 4 or dict(incoming()).get(identity) != source[0]:
        return 1
    with socket.socket(socket.AF_UNIX) as channel:
        channel.connect(endpoint(identity))
        os.write(1, ACCEPT)
        channel.settimeout(.5)
        while True:
            ready = select.select([0, channel], [], [], 3)[0]
            if not ready:
                return 1
            for fd in ready:
                block = os.read(0, 65536) if fd == 0 else channel.recv(65536)
                if not block:
                    return 0
                if fd == 0:
                    channel.sendall(block)
                else:
                    sys.stdout.buffer.write(block)
                    sys.stdout.buffer.flush()


def engine(binary, side, simulate=False):
    cmd = ['/usr/bin/bwrap', '--unshare-net', '--unshare-pid', '--die-with-parent',
           '--new-session', '--ro-bind', '/usr', '/usr', '--symlink', 'usr/lib64', '/lib64',
           '--symlink', 'usr/lib', '/lib', '--proc', '/proc', '--dev', '/dev',
           '--tmpfs', '/tmp', '--chdir', '/tmp', '--clearenv',
           '--setenv', 'HOME', '/tmp', '--setenv', 'XDG_RUNTIME_DIR', '/tmp',
           '--setenv', 'PATH', '/usr/bin', '--setenv', 'RUST_LOG', 'off',
           '--ro-bind', str(binary), '/engine',
           '--ro-bind', str(Path(__file__).with_name('input_engine.py')), '/adapter.py']
    if not simulate:
        cmd += ['--ro-bind', str(runtime() / 'bus'), '/bus',
                '--setenv', 'DBUS_SESSION_BUS_ADDRESS', 'unix:path=/bus']
    return cmd + ['/usr/bin/python3', '-I', '/adapter.py', side] + (['--simulate'] if simulate else [])


@contextmanager
def child(cmd, **kwargs):
    proc = sp.Popen(cmd, bufsize=0, **kwargs)
    try:
        yield proc
    finally:
        proc.terminate()
        try:
            proc.wait(.4)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()
        for stream in (proc.stdin, proc.stderr, proc.stdout):
            if stream:
                stream.close()


def wait_for(fd, limit):
    active, _, _ = select.select([0, fd], [], [], limit)
    if 0 in active:
        raise InterruptedError
    if not active:
        raise TimeoutError


@contextmanager
def link(identity, side, validate=lambda: True):
    if side == 'receive':
        path = endpoint(identity)
        with socket.socket(socket.AF_UNIX) as server:
            if Path(path).is_socket() and not Path(path).is_symlink():
                Path(path).unlink()
            server.bind(path)
            try:
                server.listen(1)
                print('WAITING', flush=True)
                deadline = time.monotonic() + 90
                while validate():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError
                    try:
                        wait_for(server, min(remaining, 1))
                        break
                    except TimeoutError:
                        continue
                else:
                    raise ValueError('REVOKED')
                conn, _ = server.accept()
            finally:
                Path(path).unlink(missing_ok=True)
            with conn:
                yield conn, conn, lambda: conn.shutdown(socket.SHUT_RDWR)
    else:
        host = core.config()['hosts'].get(identity)
        if not host or host.get('wan_enabled') or not host['permissions']:
            raise ValueError('DENIED')
        cmd = ['ssh', *backend._ssh(host, operation='input.session'), 'distributed-desktops', 'peer', '--stdio']
        with child(cmd, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL) as ssh:
            ssh.stdin.write(REQUEST)
            wait_for(ssh.stdout, 12)
            answer = bytearray()
            while len(answer) < len(ACCEPT):
                wait_for(ssh.stdout, 1)
                data = ssh.stdout.read(len(ACCEPT) - len(answer))
                if not data:
                    break
                answer.extend(data)
            if answer != ACCEPT:
                raise ValueError('REFUSED')
            yield ssh.stdout, ssh.stdin, ssh.terminate


@contextmanager
def worker(cmd, reader, writer, close):
    with child(cmd, stdin=reader, stdout=writer, stderr=sp.PIPE) as proc:
        try:
            yield proc
        finally:
            # EOF lets the adapter stop both portal sessions via Lan Mouse's SIGINT handler.
            try:
                close()
                proc.wait(.6)
            except (OSError, sp.TimeoutExpired):
                pass


def run(identity, side):
    if os.getenv('DD_SIMULATE') == '1' or side not in (*SIDES, 'receive'):
        raise ValueError
    with (runtime() / 'dd-input.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        binary = shutil.which('lan-mouse') or Path.home() / '.local/bin/lan-mouse'
        if not Path(binary).is_file() or not Path('/usr/bin/bwrap').is_file():
            print('MISSING', flush=True)
            return 1
        version = sp.run([binary, '-V'], capture_output=True, timeout=3)
        if version.returncode or not version.stdout.startswith(b'lan-mouse 0.12.0\n'):
            print('VERSION', flush=True)
            return 1
        before = core.config()
        pin = pair_keys.control_binding(identity) if side == 'receive' else None

        def validate():
            return before == core.config() and (not pin or pin == pair_keys.control_binding(identity))

        with link(identity, side, validate) as (reader, writer, close):
            if not validate():
                return 1
            print('PORTAL', flush=True)
            with worker(engine(binary, side), reader, writer, close) as proc:
                pending = b''
                check = time.monotonic()
                while True:
                    ready = select.select([0, proc.stderr], [], [], .4)[0]
                    if 0 in ready:
                        return 0
                    if proc.stderr in ready:
                        block = proc.stderr.read(4096)
                        if not block or len(pending) > 4096:
                            return 1
                        pending += block
                        while b'\n' in pending:
                            line, pending = pending.split(b'\n', 1)
                            if line in (b'ARMED', b'ENTERED'):
                                print(line.decode(), flush=True)
                    if time.monotonic() >= check:
                        if not validate():
                            return 1
                        check = time.monotonic() + 1
