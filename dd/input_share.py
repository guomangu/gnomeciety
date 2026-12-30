"""On-demand and scheduled input sharing between paired GNOME sessions."""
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
from contextlib import contextmanager, ExitStack

from . import backend, core, pair_keys, input_profiles
from .input_engine import SIDES

REQUEST = b'{"v":1,"op":"input.session"}\n'
ACCEPT = b'DD-INPUT-1\n'
REPLIES = {b'WAIT\n': 'NOT_READY', b'LOCKED\n': 'SESSION_LOCKED',
           b'BUSY\n': 'REMOTE_BUSY', b'DENIED\n': 'DENIED',
           b'UPGRADE\n': 'REMOTE_BRIDGE'}


# Only automatic senders can retry. A busy peer, refusal or changed key
# must never be interpreted as an invitation to take control later.
WAIT_STATES = {'NOT_READY': 'RETRY', 'ROUTE_MISMATCH': 'RETRY',
               'REMOTE_BRIDGE': 'WAIT_GNOME', 'SESSION_LOCKED': 'WAIT_UNLOCK'}
MAX_RETRY_DELAY = 8
# Exit status of our forced peer command, distinct from an intentional EOF.
PEER_POWER_CHANGE = 75
SSH_DISCONNECTED = 255
# GNOME may release the receiver before logind broadcasts PrepareForShutdown.
# Stop forwarding immediately, but leave SSH alive briefly to report the cause.
POWER_GRACE = 1.8
SSH_WAIT_STEP = .4


def transport_pending(error):
    if backend.ssh_error(error) in ('HOST_KEY_CHANGED', 'SSH_AUTH_DENIED'):
        return False
    return any(reason in error for reason in (
        b'Connection refused', b'No route to host', b'Network is unreachable',
        b'Connection timed out', b'Cannot assign requested address', b'Network is down',
        b'Connection reset by peer', b'Connection closed by ',
        b'closed by remote host.', b'client_loop: send disconnect: Broken pipe'))


def runtime():
    directory = Path(os.getenv('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))
    info = directory.lstat()
    if not directory.is_absolute() or info.st_mode != stat.S_IFDIR | 0o700 or info.st_uid != os.getuid():
        raise ValueError('DENIED')
    return directory


@contextmanager
def seat_lock():
    """Serialize both directions of input sharing and outgoing display requests."""
    fd = os.open(runtime() / 'dd-input.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
            raise ValueError('DENIED')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True
    finally:
        os.close(fd)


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


def request_receiver(identity, pin):
    """Wake the visible GNOME controller, never start a session from SSH."""
    from gi.repository import Gio, GLib
    try:
        result = backend._session_bus().call_sync(
            'org.gnome.Shell', '/org/example/DistributedDesktops1/Bridge',
            'org.example.DistributedDesktops1.Bridge1', 'RequestInput',
            GLib.Variant('(ss)', (identity, pin)), GLib.VariantType.new('(s)'),
            Gio.DBusCallFlags.NO_AUTO_START, 2500, None)
        return result.unpack()[0]
    except GLib.Error as exc:
        error = backend._BRIDGE_ERRORS.get(Gio.DBusError.get_remote_error(exc))
        return error if error in ('DENIED', 'SESSION_LOCKED') else 'REMOTE_BRIDGE'
    except ValueError:
        return 'REMOTE_BRIDGE'


def wake(identity, source):
    """Only an already paired full-account peer can request a fresh portal."""
    try:
        config = core.config()
        if 'app.prepare' not in config.get('peer_permissions', {}).get(identity, []):
            return 'DENIED', None
        pin = pair_keys.control_binding(identity, full=True)
        if pin[0] != source:
            return 'DENIED', None
        binding = input_profiles.binding(config, identity, 'receive', pin)
        return request_receiver(identity, binding), pin
    except (OSError, ValueError):
        return 'DENIED', None


def peer():
    identity = os.environ.get('DD_PEER_ID')
    source = os.environ.get('SSH_CONNECTION', '').split()
    if len(source) != 4 or dict(incoming()).get(identity) != source[0]:
        os.write(1, b'DENIED\n')
        return 1
    try:
        path = endpoint(identity)
    except FileNotFoundError:
        # SSH may already accept the key before logind creates the user runtime.
        os.write(1, b'WAIT\n')
        return 1
    with socket.socket(socket.AF_UNIX) as channel:
        try:
            channel.connect(path)
        except (FileNotFoundError, ConnectionRefusedError):
            result, pin = wake(identity, source[0])
            if result != 'STARTING':
                os.write(1, {'SESSION_LOCKED': b'LOCKED\n', 'BUSY': b'BUSY\n',
                             'REMOTE_BRIDGE': b'UPGRADE\n'}.get(result, b'DENIED\n'))
                return 1
            deadline = time.monotonic() + 4
            while True:
                try:
                    channel.connect(path)
                    break
                except (FileNotFoundError, ConnectionRefusedError):
                    if time.monotonic() >= deadline:
                        # STARTING was accepted. A slow receiver is distinct
                        # from a BUSY reply, which always terminates the request.
                        os.write(1, b'WAIT\n')
                        return 1
                    if select.select([0], [], [], .05)[0]:
                        return 1
            if ('app.prepare' not in core.peer_permissions() or
                    pin != pair_keys.control_binding(identity, full=True)):
                os.write(1, b'DENIED\n')
                return 1
        from .input_power import power_watch
        with power_watch() as interrupted:
            return relay(channel, interrupted)


def receiver_closed(interrupted):
    # No more reads or writes. Never reuse a queued packet after a restart.
    deadline = time.monotonic() + POWER_GRACE
    while not interrupted():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return 0
        time.sleep(min(.05, remaining))
    return PEER_POWER_CHANGE


def relay(channel, interrupted):
    if interrupted():
        os.write(1, b'WAIT\n')
        return PEER_POWER_CHANGE
    os.write(1, ACCEPT)
    channel.settimeout(.5)
    while True:
        ready = select.select([0, channel], [], [], 3)[0]
        if interrupted():
            return PEER_POWER_CHANGE
        if not ready:
            return 1
        for fd in ready:
            if fd == 0:
                block = os.read(0, 65536)
                if not block:
                    return 0
                try:
                    channel.sendall(block)
                except (BrokenPipeError, ConnectionResetError):
                    return receiver_closed(interrupted)
            else:
                try:
                    block = channel.recv(65536)
                except ConnectionResetError:
                    return receiver_closed(interrupted)
                if not block:
                    return receiver_closed(interrupted)
                sys.stdout.buffer.write(block)
                sys.stdout.buffer.flush()


def engine(binary, side, simulate=False, profile=None):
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
        cmd += ['--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME']
        if profile:
            try:
                cache = input_profiles.cache(profile)
            except (OSError, ValueError):
                # A private cache is optional. Never use an unsafe fallback.
                print('NO_CACHE', flush=True)
            else:
                cmd += ['--bind', str(cache), '/cache', '--setenv', 'XDG_CACHE_HOME', '/cache',
                        '--setenv', 'DD_PORTAL_RESTORE', '1']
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
def link(identity, side, validate=lambda: True, resume=False):
    if side == 'receive':
        path = endpoint(identity)
        with socket.socket(socket.AF_UNIX) as server:
            if Path(path).is_socket() and not Path(path).is_symlink():
                Path(path).unlink()
            server.bind(path)
            try:
                server.listen(1)
                print('STANDBY' if resume else 'WAITING', flush=True)
                deadline = time.monotonic() + 90
                while validate():
                    remaining = deadline - time.monotonic()
                    if resume:
                        remaining = 2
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
                yield conn, conn, lambda: conn.shutdown(socket.SHUT_RDWR), None
    else:
        host = core.config()['hosts'].get(identity)
        if not host or host.get('wan_enabled') or not host['permissions']:
            raise ValueError('DENIED')
        cmd = ['ssh', *backend._ssh(host, operation='input.session'), 'distributed-desktops', 'peer', '--stdio']
        with child(cmd, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE,
                   env=dict(os.environ, LC_ALL='C')) as ssh:
            try:
                ssh.stdin.write(REQUEST)
            except BrokenPipeError:
                # SSH may terminate before the request. Still classify stderr.
                pass
            wait_for(ssh.stdout, 12)
            answer = bytearray()
            while len(answer) < len(ACCEPT):
                wait_for(ssh.stdout, 1)
                data = ssh.stdout.read(len(ACCEPT) - len(answer))
                if not data:
                    break
                answer.extend(data)
                if bytes(answer) in REPLIES:
                    raise ValueError(REPLIES[bytes(answer)])
            if not answer:
                if select.select([ssh.stderr], [], [], .3)[0]:
                    error = ssh.stderr.read(8192)
                    if transport_pending(error):
                        raise ValueError('NOT_READY')
            if answer != ACCEPT:
                raise ValueError('REFUSED')
            yield ssh.stdout, ssh.stdin, ssh.terminate, ssh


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


@contextmanager
def connect(identity, side, validate, resume):
    # Retry transient failures only while establishing a fresh transport.
    last_status = None
    delay = 2
    with ExitStack() as stack:
        while validate():
            try:
                channel = stack.enter_context(link(identity, side, validate, resume))
            except (ValueError, TimeoutError) as exc:
                reason = 'NOT_READY' if isinstance(exc, TimeoutError) else str(exc)
                status = WAIT_STATES.get(reason)
                if not resume or side == 'receive' or not status:
                    raise
                if status != last_status:
                    delay = 2
                    last_status = status
                    print(status, flush=True)
                if select.select([0], [], [], delay)[0]:
                    raise InterruptedError
                delay = min(MAX_RETRY_DELAY, delay * 2)
                continue
            yield channel
            return
        raise ValueError('REVOKED')


def check_engine():
    binary = Path(__file__).resolve().parents[1] / 'lan-mouse'
    if not binary.is_file():
        binary = Path(shutil.which('lan-mouse') or Path.home() / '.local/bin/lan-mouse')
    if not os.access(binary, os.X_OK) or not os.access('/usr/bin/bwrap', os.X_OK):
        raise ValueError('MISSING')
    try:
        version = sp.run([binary, '-V'], capture_output=True, timeout=3)
    except (OSError, sp.TimeoutExpired):
        raise ValueError('MISSING') from None
    if version.returncode or not version.stdout.startswith(b'lan-mouse 0.12.0\n'):
        raise ValueError('VERSION')
    return binary


def run(identity, side, resume=None, preset=None, paired=None):
    try:
        return _run(identity, side, resume, preset, paired)
    except InterruptedError:
        return 0
    except ValueError as exc:
        if str(exc) not in (*REPLIES.values(), 'ROUTE_MISMATCH', 'REFUSED', 'REVOKED', 'STALE'):
            raise
        print(str(exc), flush=True)
        return 1


def _run(identity, side, resume, preset, paired):
    if os.getenv('DD_SIMULATE') == '1' or side not in (*SIDES, 'receive'):
        raise ValueError
    from . import display_link
    with seat_lock() as acquired:
        # The production engine binds the runtime bus into its sandbox even
        # when a CLI caller has dropped DBUS_SESSION_BUS_ADDRESS.
        has_bus = (runtime() / 'bus').is_socket() or os.getenv('DBUS_SESSION_BUS_ADDRESS')
        if not acquired or (has_bus and (display_link.virtual_active() or display_link.transition_pending())):
            print('BUSY', flush=True)
            return 1
        try:
            binary = check_engine()
        except ValueError as exc:
            print(str(exc), flush=True)
            return 1
        before = core.config()
        if paired is not None:
            if side != 'receive':
                raise ValueError('DENIED')
            preset = paired
        full = side == 'receive' and (resume is not None or preset is not None)
        if full and 'app.prepare' not in before.get('peer_permissions', {}).get(identity, []):
            raise ValueError('DENIED')
        pin = pair_keys.control_binding(identity, full=full) if side == 'receive' else None

        try:
            binding = input_profiles.binding(before, identity, side, pin)
        except (OSError, ValueError, sp.TimeoutExpired):
            binding = None
        expected = resume if resume is not None else preset
        if expected is not None and (not binding or binding != expected):
            print('STALE', flush=True)
            return 1

        def validate():
            current = core.config()
            if pin:
                return (before.get('peer_permissions', {}).get(identity) ==
                        current.get('peer_permissions', {}).get(identity) and
                        pin == pair_keys.control_binding(identity, full=full))
            return before['hosts'].get(identity) == current['hosts'].get(identity)

        reconnecting = False

        def before_attempt():
            if not validate():
                return False
            # A machine may be offline for hours. Recheck the saved identity
            # before waking its GNOME session, even when the route just returned.
            if (resume or reconnecting) and side != 'receive':
                try:
                    current_binding = input_profiles.binding(before, identity, side, None)
                except (OSError, ValueError, sp.TimeoutExpired):
                    raise ValueError('STALE') from None
                if current_binding != binding:
                    raise ValueError('STALE')
            return True

        delay = 2
        while True:
            started = time.monotonic()
            with connect(identity, side, before_attempt, bool(resume or reconnecting)) as channel:
                if not validate():
                    return 1
                if binding:
                    if input_profiles.binding(before, identity, side, pin) != binding:
                        print('STALE', flush=True)
                        return 1
                    print('PROFILE ' + binding, flush=True)
                print('PORTAL', flush=True)
                cmd = engine(binary, side, profile=binding)
                reader, writer, close, ssh = channel
                with worker(cmd, reader, writer, close) as proc:
                    if not monitor(proc, ssh, validate, resume=bool(resume or reconnecting)):
                        return 1
            # Both workers and the old SSH transport are gone. No queued
            # keyboard events, datagrams or old process handles are reused.
            if not binding or side == 'receive' or not validate():
                return 1
            reconnecting = True
            print('RECONNECT', flush=True)
            if time.monotonic() - started >= MAX_RETRY_DELAY:
                delay = 2
            if select.select([0], [], [], delay)[0]:
                raise InterruptedError
            delay = min(MAX_RETRY_DELAY, delay * 2)


def interrupted_link(ssh, timed_out):
    """An explicit peer stop, refusal or local engine error is terminal."""
    # A silenced adapter has already stopped capture. Allow the remote relay
    # to finish its power check before classifying a live SSH as a dead link.
    # A plain EOF (no heartbeat timeout) still requires a confirmed SSH loss.
    attempts = 2 + int(POWER_GRACE / SSH_WAIT_STEP) if timed_out else 1
    for _ in range(attempts):
        try:
            return ssh.wait(timeout=SSH_WAIT_STEP) in (SSH_DISCONNECTED, PEER_POWER_CHANGE)
        except sp.TimeoutExpired:
            if 0 in select.select([0], [], [], 0)[0]:
                raise InterruptedError
    return timed_out


def monitor(proc, ssh, validate, resume=False):
    """Retry lost transport during setup only for a scheduled or resuming sender."""
    pending = b''
    armed = False
    timed_out = False
    check = time.monotonic()
    while True:
        ready = select.select([0, proc.stderr], [], [], .4)[0]
        if 0 in ready:
            raise InterruptedError
        if proc.stderr in ready:
            block = proc.stderr.read(4096)
            if not block:
                # Before ARMED, require an explicit SSH disconnect or peer
                # power transition. Never retry a portal failure on silence.
                return bool((armed or resume) and ssh is not None and
                            interrupted_link(ssh, armed and timed_out))
            pending += block
            if len(pending) > 4096:
                return False
            while b'\n' in pending:
                line, pending = pending.split(b'\n', 1)
                if line == b'LINK_TIMEOUT':
                    timed_out = True
                if line == b'ARMED':
                    armed = True
                if line in (b'ARMED', b'ENTERED'):
                    print(line.decode(), flush=True)
        if time.monotonic() >= check:
            if not validate():
                return False
            check = time.monotonic() + 1
