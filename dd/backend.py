"""Transport de session. Aucun service TCP, aucune commande fournie par le pair."""
import asyncio
from contextlib import contextmanager, nullcontext
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import select
import stat
import shutil
import subprocess as sp
import sys
import threading

from gi.repository import Gio, GLib
from . import core, inbox, game, game_isolation, steam_launch

LIMIT = 1024 * 1024
APPS = {
    'org.gnome.Calculator.desktop': ['gnome-calculator'],
    'steam.desktop': ['steam'],
}
GPU = {
    'auto': {},
    'intel': {'DRI_PRIME': '0'},
    'mesa-secondary': {'DRI_PRIME': '1'},
    'nvidia-prime': {'__NV_PRIME_RENDER_OFFLOAD': '1',
                     '__GLX_VENDOR_LIBRARY_NAME': 'nvidia',
                     '__VK_LAYER_NV_optimus': 'NVIDIA_only'},
}


def _session_bus():
    """Respect an explicit local session. Never autolaunch or search other sessions."""
    unavailable = 'SESSION_BUS_UNAVAILABLE'
    address = os.environ.get('DBUS_SESSION_BUS_ADDRESS')
    try:
        if address is not None:
            local = r'unix:(?:path=/|abstract=)[^,;\s]+(?:,guid=[0-9a-fA-F]{32})?'
            if not re.fullmatch(local, address) or not Gio.dbus_is_supported_address(address):
                raise ValueError(unavailable)
            return Gio.bus_get_sync(Gio.BusType.SESSION, None)

        if not (os.getenv('SSH_CONNECTION') or os.getenv('SSH_CLIENT')):
            raise ValueError(unavailable)
        uid = os.getuid()
        runtime = Path('/run/user') / str(uid)
        directory = runtime.lstat()
        if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != uid
                or stat.S_IMODE(directory.st_mode) != 0o700):
            raise ValueError(unavailable)
        endpoint = runtime / 'bus'
        info = endpoint.lstat()
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != uid:
            raise ValueError(unavailable)
        flags = (Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT |
                 Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION)
        return Gio.DBusConnection.new_for_address_sync(
            f'unix:path={endpoint}', flags, None, None)
    except (GLib.Error, OSError):
        raise ValueError(unavailable) from None


_BRIDGE_ERRORS = {
    'org.freedesktop.DBus.Error.ServiceUnknown': 'SHELL_UNAVAILABLE',
    'org.freedesktop.DBus.Error.NameHasNoOwner': 'SHELL_UNAVAILABLE',
    'org.freedesktop.DBus.Error.UnknownMethod': 'BRIDGE_UNAVAILABLE',
    'org.freedesktop.DBus.Error.UnknownObject': 'BRIDGE_UNAVAILABLE',
    'org.freedesktop.DBus.Error.UnknownInterface': 'BRIDGE_UNAVAILABLE',
    'org.freedesktop.DBus.Error.AccessDenied': 'DENIED',
    'org.freedesktop.DBus.Error.NoReply': 'BRIDGE_TIMEOUT',
    'org.freedesktop.DBus.Error.Timeout': 'BRIDGE_TIMEOUT',
    'org.freedesktop.DBus.Error.TimedOut': 'BRIDGE_TIMEOUT',
    'org.example.DistributedDesktops1.STALE_WORKSPACE': 'STALE_WORKSPACE',
    'org.example.DistributedDesktops1.SESSION_LOCKED': 'SESSION_LOCKED',
    'org.example.DistributedDesktops1.DENIED': 'DENIED',
}


def session_ready():
    """Require the currently running Shell extension. Never activate it."""
    try:
        ready, = _session_bus().call_sync(
            'org.gnome.Shell', '/org/example/DistributedDesktops1/Bridge',
            'org.example.DistributedDesktops1.Bridge1', 'SessionReady', None,
            GLib.VariantType.new('(b)'), Gio.DBusCallFlags.NO_AUTO_START, 1000, None).unpack()
        return ready is True
    except (GLib.Error, ValueError, OSError):
        return False


def _bridge(q):
    activating = q['op'] == 'workspace.activate'
    bus = _session_bus()
    try:
        result = bus.call_sync(
            'org.gnome.Shell', '/org/example/DistributedDesktops1/Bridge',
            'org.example.DistributedDesktops1.Bridge1',
            'Activate' if activating else 'List',
            GLib.Variant('(sst)', (q['session'], q['workspace'], q['revision']))
            if activating else None,
            GLib.VariantType.new('(b)' if activating else '(sta(ssbu))'),
            Gio.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()
    except GLib.Error as e:
        # A lost reply does not mean Activate failed. Never submit it twice.
        remote = Gio.DBusError.get_remote_error(e)
        code = _BRIDGE_ERRORS.get(remote, 'BRIDGE_ERROR')
        if not remote and e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.TIMED_OUT):
            code = 'BRIDGE_TIMEOUT'
        raise ValueError(code) from None
    if activating:
        if not result[0]:
            raise ValueError('STALE_WORKSPACE')
        return {'active': q['workspace']}
    session, revision, rows = result
    return {'session': session, 'revision': revision, 'workspaces': [
        dict(id=i, name=n, active=a, windows=w) for i, n, a, w in rows]}


def _require_app(app):
    if not any(row['id'] == app for row in core.catalog()):
        raise ValueError('APP_NOT_FOUND')
    if app in APPS:
        return APPS[app], None
    from .catalog_launch import resolve
    return resolve(app)


def _dispatch(q, sync=None):
    op = q['op']
    permissions = core.peer_permissions()
    if op in ('hello', 'status'):
        from . import __version__
        grants = set(permissions) & {'catalog.list', 'workspaces.list', 'workspace.activate', 'app.prepare'}
        if 'app.prepare' in permissions:
            grants.add('window.share')
        if 'workspaces.list' in permissions:
            grants.add('display.connect')
        if inbox.eligible(permissions):
            grants.add('pair.request')
        return {'version': __version__, 'capabilities': sorted(grants)}
    if op == 'pair.request':
        return inbox.receive(q['invitation'])
    if op == 'display.connect':
        from . import display_link
        if 'workspaces.list' not in permissions:
            raise ValueError('DENIED')
        if sync is not None and q.get('restore'):
            raise ValueError('DENIED')
        def connect():
            if q.get('restore'):
                return display_link.receive(restore=True)
            if sync is not None:
                from . import rdp_sync
                rdp_sync.save(sync)
            return display_link.receive()
        return core.once(os.environ.get('DD_PEER_ID', ''), q, connect)
    if op not in permissions:
        raise ValueError('DENIED')
    if op == 'catalog.list':
        return {'apps': core.catalog()}
    if op == 'workspaces.list':
        return _bridge(q)

    def action():
        if op == 'workspace.activate':
            return _bridge(q)
        if op == 'app.prepare':
            if q.get('restore_session') is True and not session_ready():
                raise ValueError('SESSION_LOCKED')
            if q.get('window_request'):
                from . import window_share
                app = q['app']
                if not any(row['id'] == app for row in core.catalog()):
                    raise ValueError('APP_NOT_FOUND')
                steam = app.lower() in ('steam.desktop', 'com.valvesoftware.steam.desktop')
                if (q['window_request'] == 'only' or (steam and steam_launch.running() is True)
                        or ('workspaces.list' in permissions and window_share.existing(app, _session_bus))):
                    # A mirror ticket cannot launch a second instance or restart Steam.
                    video = game.video_available()
                    ticket = core.prepare(dict(q, window_request='only'))
                    return {'ticket': ticket, 'window_share': True, 'use_xwls': False,
                            'game_video': video, 'video_supported': video}
            argv, _ = _require_app(q['app'])
            shortcut = steam_launch.borderlands(argv)
            restart = q.get('restart_steam') is True
            if (restart or q.get('without_mangohud')) and not shortcut:
                raise ValueError('DENIED')
            if shortcut:
                if q.get('allow_xwls') is not True:
                    raise ValueError('GAME_XWAYLAND_MISSING')
                active = steam_launch.check_ready(restart)
                restart = restart and active
            satellite = (q['app'] not in APPS and q.get('allow_xwls') is True
                         and bool(shutil.which('xwayland-satellite')))
            video = q.get('game_video') is True and game.video_available()
            return {'ticket': core.prepare(dict(q, use_xwls=satellite, steam_shortcut=shortcut, restart_steam=restart)), 'use_xwls': satellite,
                    'video_supported': video, 'game_video': video and game.is_game(q['app']),
                    'restart_supported': shortcut, 'plain_supported': shortcut,
                    'guarded_restart': shortcut, 'game_mode': q.get('game_mode')}
        raise ValueError('DENIED')

    return core.once(os.environ.get('DD_PEER_ID', ''), q, action)


def _line(obj):
    data = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode() + b'\n'
    if len(data) > LIMIT:
        raise ValueError('MESSAGE_TOO_LARGE')
    return data


def peer():
    stream = sys.stdin.buffer
    while raw := stream.readline(LIMIT + 1):
        rid = ''
        try:
            if len(raw) > LIMIT or not raw.endswith(b'\n'):
                return 2
            if raw == b'{"v":1,"op":"input.session"}\n':
                from . import input_share
                return input_share.peer()
            q = json.loads(raw.decode('utf8'))
            sync = None
            if isinstance(q, dict) and q.get('op') == 'display.connect':
                sync = q.pop('rdp', None)  # Never include in the idempotency database.
            probe = isinstance(q, dict) and q.get('op') == 'hello' and q.pop('rdp_probe', False) is True
            restore = isinstance(q, dict) and q.get('op') == 'hello' and q.pop('restore_probe', False) is True
            core.validate(q)
            rid = q['id']
            if probe:
                from . import rdp_sync
                result = rdp_sync.prepare()
            else:
                result = _dispatch(q, sync) if sync is not None else _dispatch(q)
                if restore and 'app.prepare' in result.get('capabilities', ()):
                    result['restore_ready'] = session_ready()
            out = _line(dict(v=1, id=rid, ok=True, **result))
        except (ValueError, TypeError, KeyError, RecursionError, OSError) as e:
            code = str(e) if re.fullmatch('[A-Z_]{2,48}', str(e)) else 'INVALID_MESSAGE'
            out = _line(dict(v=1, id=rid, ok=False, error=code))
        sys.stdout.buffer.write(out)
        sys.stdout.buffer.flush()
    return 0


def _route(h):
    addr = ipaddress.IPv4Address(h['address'])
    iface = h['interface']
    lan = ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')
    networks = lan + (('100.64.0.0/10',) if h.get('wan_enabled') else ())
    if (not any(addr in ipaddress.ip_network(n) for n in networks)
            or not re.fullmatch(r'[\w][\w.-]{0,14}', iface, re.ASCII)):
        raise ValueError('ROUTE_MISMATCH')
    route = sp.run(['ip', '-j', 'route', 'get', str(addr)], timeout=3,
                   stdout=sp.PIPE, stderr=sp.DEVNULL)
    rows = json.loads(route.stdout) if route.returncode == 0 else []
    if not rows or rows[0].get('dev') != iface or rows[0].get('gateway'):
        raise ValueError('ROUTE_MISMATCH')
    if not h.get('wan_enabled') and not os.path.exists('/sys/class/net/' + iface + '/device'):
        raise ValueError('ROUTE_MISMATCH')


def identity(path):
    try:
        info = Path(path).stat()
    except OSError:
        return "missing"
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        return "unsafe"
    return "available" if os.access(path, os.R_OK) else "unreadable"


def _planner():
    root = Path(__file__).resolve().parents[1]
    binary = root / 'dd-preflight'
    if not binary.exists() and (root / 'Cargo.toml').is_file():
        binary = root / 'target/release/dd-preflight'
    return binary


def _ssh(h, interactive=False, operation='app.prepare'):
    control, waypipe = h.get('control_key', ''), h.get('waypipe_key', '')
    if not control or identity(control) != "available":
        raise ValueError('CONTROL_KEY_MISSING')
    if interactive or operation == 'app.prepare':
        if not waypipe or identity(waypipe) != "available":
            raise ValueError('WAYPIPE_KEY_MISSING')
        try:
            if os.path.samefile(control, waypipe):
                raise ValueError('WAYPIPE_KEY_MISSING')
        except OSError:
            raise ValueError('WAYPIPE_KEY_MISSING') from None
    binary = _planner()
    if not binary.is_file():
        raise ValueError('BACKEND_MISSING')
    fields = ['waypipe' if interactive else 'control', h['address'], h['interface'],
              h['user'], 'wan' if h.get('wan_enabled') else 'lan', control, waypipe,
              operation, ','.join(h['permissions'])]
    if any('\0' in field for field in fields):
        raise ValueError('DENIED')
    payload = ('\0'.join(fields) + '\0').encode('utf8')
    try:
        result = sp.run([binary, 'ssh-plan'], input=payload, capture_output=True, timeout=3)
    except (OSError, sp.TimeoutExpired):
        raise ValueError('BACKEND_MISSING') from None
    if result.returncode:
        raise ValueError('ROUTE_MISMATCH' if result.stderr.strip() == b'ROUTE_MISMATCH'
                         else 'DENIED')
    if not result.stdout.endswith(b'\0'):
        raise ValueError('DENIED')
    args = result.stdout[:-1].decode('utf8').split('\0')
    if not all(args) or args[-1] != h['user'] + '@' + h['address']:
        raise ValueError('DENIED')
    _route(h)
    return args


def ssh_error(stderr):
    """Expose a fixed code only, never SSH diagnostics or remote output."""
    err = stderr[:8192]
    if b'HOST IDENTIFICATION HAS CHANGED' in err or b'Host key verification failed' in err:
        return 'HOST_KEY_CHANGED'
    if b'Permission denied' in err or b'Authentication failed' in err:
        return 'SSH_AUTH_DENIED'
    if b'Connection refused' in err:
        return 'SSH_REFUSED'
    return 'HOST_OFFLINE'


async def _exchange(args, q, sync=None):
    # Until hello completes, no display request could have reached the peer.
    # Once written, a missing reply is ambiguous and must not start Remmina twice.
    display_sent = False
    proc = await asyncio.create_subprocess_exec(
        'ssh', *args, 'distributed-desktops', 'peer', '--stdio',
        stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE, limit=LIMIT, env=dict(os.environ, LC_ALL='C'))
    try:
        async with asyncio.timeout(15):
            hello = {'v': 1, 'id': secrets.token_hex(8), 'op': 'hello'}
            if sync:
                hello['rdp_probe'] = True
            if q['op'] == 'app.prepare':
                from . import waypipe_sessions
                if waypipe_sessions.restoring():
                    hello['restore_probe'] = True
            for request in [hello, q]:
                if sync and request is q:
                    from . import rdp_sync
                    proc.stdin.write(_line(dict(q, rdp=rdp_sync.outgoing(*sync))))
                else:
                    proc.stdin.write(_line(request))
                display_sent = request is q and q['op'] == 'display.connect'
                await proc.stdin.drain()
                raw = await proc.stdout.readline()
                if not raw:
                    if display_sent:
                        raise ValueError('UNKNOWN_OUTCOME')
                    raise ValueError(ssh_error(await proc.stderr.read(8192)))
                invalid = 'UNKNOWN_OUTCOME' if display_sent else 'INVALID_MESSAGE'
                if len(raw) > LIMIT or not raw.endswith(b'\n'):
                    raise ValueError(invalid)
                try:
                    reply = json.loads(raw.decode('utf8'))
                except (ValueError, RecursionError):
                    raise ValueError(invalid) from None
                if (request.get('restore_probe') and isinstance(reply, dict)
                        and reply.get('error') == 'INVALID_MESSAGE'):
                    raise ValueError('PEER_UPGRADE_REQUIRED')
                if not isinstance(reply, dict) or reply.get('id') != request['id'] or reply.get('v') != 1:
                    raise ValueError(invalid)
                if reply.get('ok') is not True:
                    code = reply.get('error')
                    raise ValueError(code if isinstance(code, str) and re.fullmatch('[A-Z_]{2,48}', code)
                                     else 'DENIED')
                if request is not q and q['op'] not in ('hello', 'status'):
                    caps = reply.get('capabilities', [])
                    if not isinstance(caps, list):
                        raise ValueError('INVALID_MESSAGE')
                    if q['op'] == 'app.prepare' and 'app.prepare' not in caps:
                        raise ValueError('WAYPIPE_INVITATION_REQUIRED')
                    if request.get('restore_probe'):
                        if 'restore_ready' not in reply:
                            raise ValueError('PEER_UPGRADE_REQUIRED')
                        if reply['restore_ready'] is not True:
                            raise ValueError('SESSION_LOCKED')
                    if q.get('window_request') == 'only' and 'window.share' not in caps:
                        raise ValueError('PEER_UPGRADE_REQUIRED')
                    if q['op'] == 'display.connect' and 'display.connect' not in caps:
                        raise ValueError('PEER_UPGRADE_REQUIRED' if 'workspaces.list' in caps else 'DENIED')
                    if sync and 'display.sync' not in caps:
                        raise ValueError('PEER_UPGRADE_REQUIRED')
                    if q['op'] not in caps:
                        raise ValueError('DENIED')
            return reply
    except (TimeoutError, ConnectionError):
        if q['op'] == 'display.connect':
            raise ValueError('UNKNOWN_OUTCOME' if display_sent else 'HOST_OFFLINE') from None
        raise
    finally:
        proc.stdin.close()
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        await proc.communicate()


def _start_waypipe(args, *, slot=None, isolated=False):
    # Drain continuously so a verbose application cannot block on a full pipe.
    # Keep only a fixed error code between reads and a short overlap for split tokens.
    env = dict(os.environ, LC_ALL='C')
    launcher = args
    if isolated:
        if isolated == game_isolation.POINTER_APPLICATION:
            launcher = game_isolation.command(args, env, application=True, pointer=True)
        else:
            launcher = game_isolation.command(args, env, application=isolated == game_isolation.APPLICATION)
    channel = None
    try:
        if isolated:
            channel = game_isolation.channel(env)
        child = sp.Popen(launcher, stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                         stderr=sp.PIPE, bufsize=0, start_new_session=True, env=env)
    except OSError:
        if channel is not None:
            channel.close()
        raise ValueError('WAYPIPE_START_FAILED') from None
    if slot is not None:
        slot.attach(child, isolated=isolated)
    wait = slot.wait if slot is not None else child.wait
    reason = None
    initial = 'WAYPIPE_START_FAILED'
    observer = getattr(slot, 'observer', None)
    connection_lost = False

    def drain():
        nonlocal reason, initial, connection_lost
        tail = b''
        with child.stderr as stream:
            while data := stream.read(8192 - len(tail)):
                if not isinstance(data, bytes):
                    break
                block = tail + data
                # Nested KWin may return zero even when its SSH child was lost.
                if any(marker in block for marker in (
                        b'closed by remote host', b'Connection reset by peer',
                        b'Broken pipe', b'Timeout, server ', b'Connection timed out')):
                    connection_lost = True
                if isolated:
                    for marker in (b'DD_POINTER_READY', b'DD_POINTER_LOCKED',
                                   b'DD_POINTER_FREE', b'DD_POINTER_RELATIVE'):
                        # Fixed diagnostics only. Never relay the stderr stream.
                        if marker in block[max(0, len(tail) - len(marker) + 1):]:
                            print(marker.decode('ascii'), file=sys.stderr, flush=True)
                tail = block[-64:]
                for error in ('SESSION_LOCKED', 'STEAM_EXIT_TIMEOUT', 'STEAM_EXIT_FAILED', 'STEAM_CHECK_FAILED',
                              'APP_ALREADY_RUNNING', 'GAME_ALREADY_RUNNING', 'GAME_CONFIG_INVALID', 'DISPLAY_BUSY', 'GPU_UNAVAILABLE',
                              'SHARE_CANCELLED', 'SHARE_UNAVAILABLE', 'CAPTURE_LOOP',
                              'STEAM_MISSING', 'PROFILE_CHANGED'):
                    if error.encode() in block:
                        reason = error
                        break
                if (b'Video encoding/decoding is disabled' in block or
                        b'video support is disabled' in block or b'video support not compiled' in block or
                        b"unexpected argument '--video" in block):
                    if reason != 'VIDEO_UNAVAILABLE':
                        print('Waypipe VIDEO_UNAVAILABLE', file=sys.stderr, flush=True)
                    reason = 'VIDEO_UNAVAILABLE'
                if initial == 'WAYPIPE_START_FAILED':
                    code = ssh_error(block)
                    if code != 'HOST_OFFLINE':
                        initial = code
                del data, block

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    if channel is not None:
        try:
            with channel:
                attest = slot.attest_helper if slot is not None else None
                game_isolation.deliver(channel, child.pid, args, attest=attest)
        except (OSError, ValueError):
            if slot is not None:
                from . import waypipe_sessions
                waypipe_sessions.stop(slot.host, slot.id)
            else:
                child.kill()
                child.wait()
            raise ValueError('WAYPIPE_START_FAILED') from None

    def watch_exit():
        status = wait()
        reader.join(timeout=0.2)
        stopped = getattr(slot, 'stop_requested', False) is True
        if observer:
            observer.exited(stopped, bool(status) or connection_lost)
        if status and not stopped:
            print('Waypipe late failure:', reason or 'WAYPIPE_START_FAILED', file=sys.stderr, flush=True)

    try:
        result = wait(timeout=22 if getattr(slot, 'restart', False) else 3)
    except sp.TimeoutExpired:
        if observer:
            observer.started(child.pid)
        threading.Thread(target=watch_exit, daemon=True).start()
        return
    if result or observer:
        reader.join(timeout=0.2)
        if observer and observer.automatic:
            if slot.stop_requested:
                observer.exited(True, False)
                return
            if reason:
                raise ValueError(reason)
            if connection_lost:
                raise ValueError('HOST_OFFLINE')
            if not result:
                observer.exited(False, False)
        if result:
            raise ValueError(reason or initial)


def _start(args, *, slot=None):
    if args[0] == 'waypipe':
        return _start_waypipe(args, slot=slot)
    child = sp.Popen(args, stdin=sp.DEVNULL, stdout=sp.DEVNULL,
                     stderr=sp.DEVNULL, start_new_session=True)
    try:
        if child.wait(timeout=0.3):
            raise ValueError('BACKEND_MISSING')
    except sp.TimeoutExpired:
        threading.Thread(target=child.wait, daemon=True).start()


def _view(h, q):
    _route(h)
    if q['mode'] == 'remmina-target':
        from .display_link import view_command
        verified = bool(q['source'].strip()) and q['source'] == h.get('validated_source')
        cmd, connect = view_command(h['address'], verified)
        _start(cmd)
        if not connect:
            return {'ok': True, 'state': 'PROFILE_OPENED'}
        return {'ok': True, 'viewId': 'external-' + secrets.token_hex(16),
                'state': 'START_REQUESTED'}
    # Legacy CLI modes open the native chooser only.
    if q['mode'] == 'moonlight':
        cmd = ['moonlight'] if shutil.which('moonlight') else [
            'flatpak', 'run', 'com.moonlight_stream.Moonlight']
    elif q['mode'] == 'remmina':
        cmd = ['remmina']
    else:
        raise ValueError('DENIED')
    _start(cmd)
    return {'ok': True, 'viewId': 'external-' + secrets.token_hex(16),
            'state': 'CLIENT_OPENED'}


def close(view_id):
    # A native chooser may belong to an existing process with unrelated views.
    if view_id.startswith('sim-'):
        return True
    raise ValueError('MANUAL_DISCONNECT')


def require_display_host(host):
    if (not host or host.get('wan_enabled') or host.get('simulated')
            or 'workspaces.list' not in host['permissions']):
        raise ValueError('DENIED')


def call(host_id, request, *, sync_rdp=False, isolated=False):
    core.validate(request)
    if 'isolated_game' in request:
        raise ValueError('INVALID_REQUEST')
    h = core.hosts().get(host_id)
    op = request['op']
    pointer_app = isolated == game_isolation.POINTER_APPLICATION
    application = pointer_app or isolated == game_isolation.APPLICATION
    if isolated:
        if op != 'app.prepare' or (pointer_app and 'window_request' in request):
            raise ValueError('INVALID_REQUEST')
        if application:
            if any(k in request for k in ('game_mode', 'game_fps', 'game_video',
                                          'without_mangohud', 'restart_steam')):
                raise ValueError('INVALID_REQUEST')
        elif isolated is not True or request.get('game_mode') != 'game-1080p':
            raise ValueError('INVALID_REQUEST')
        if not game_isolation.available(require_xwls=not application or request['app'] == 'steam.desktop'):
            raise ValueError('BACKEND_MISSING')
    if op == 'display.connect':
        require_display_host(h)
    if op == 'pair.request' and (not h or h.get('wan_enabled') or h.get('simulated')
                                 or not inbox.eligible(h['permissions'])):
        raise ValueError('DENIED')
    if h and op == 'app.prepare' and op not in h['permissions']:
        raise ValueError('PAIR_WAYPIPE_FIRST')
    if not h or (op not in ('hello', 'status', 'pair.request', 'display.connect') and op not in h['permissions']):
        raise ValueError('DENIED')
    if request.get('window_request') and 'view.open' not in h['permissions']:
        raise ValueError('DENIED')
    if op == "view.open":
        if request.get("mode") == "remmina-target":
            if not isinstance(request.get("source"), str) or h.get("wan_enabled"):
                raise ValueError("DENIED")
        elif not request.get("source") or h.get("validated_source") != request["source"]:
            raise ValueError("CAPTURE_LOOP")
        elif request.get("mode") not in ("moonlight", "remmina"):
            raise ValueError("DENIED")
    if h.get('simulated'):
        if op == 'view.open':
            return {'ok': True, 'viewId': 'sim-' + request['id'], 'simulated': True}
        return core.simulate(host_id, request)
    preparing_restore = False
    preparing_display = op == 'display.connect'
    try:
        if op == 'view.open':
            return _view(h, request)
        if op == 'app.prepare':
            from . import waypipe_sessions
            preparing_restore = waypipe_sessions.restoring()
            request = game.prepare(request, application=application)
            if preparing_restore:
                request = dict(request, restore_session=True)
            if request.get('window_request'):
                request['window_fullscreen'] = application
        if op == 'app.prepare' and request['app'] not in APPS:
            request = dict(request, allow_xwls=bool(shutil.which('xwayland-satellite')))
        if isolated is True:
            if request.get('allow_xwls') is not True:
                raise ValueError('GAME_XWAYLAND_MISSING')
            request = dict(request, isolated_game=True)
        ssh = _ssh(h, operation=op)
        reservation = nullcontext()
        if op == 'app.prepare':
            reservation = waypipe_sessions.reserve(host_id, request['app'], request.get('restart_steam', False))
        with reservation as slot:
            preparing_display = False
            if sync_rdp and op == 'display.connect':
                response = asyncio.run(_exchange(ssh, request, (host_id, h)))
            else:
                response = asyncio.run(_exchange(ssh, request))
            if op != 'app.prepare':
                return response
            mirror = response.get('window_share') is True
            if mirror:
                slot.observer = None
            if request.get('window_request') == 'only' and not mirror:
                raise ValueError('PEER_UPGRADE_REQUIRED')
            if mirror and not request.get('window_request'):
                raise ValueError('INVALID_MESSAGE')
            if request.get('without_mangohud') and response.get('plain_supported') is not True:
                raise ValueError('STEAM_UPDATE_REQUIRED')
            if 'game_mode' in request and response.get('game_mode') != request['game_mode']:
                raise ValueError('STEAM_UPDATE_REQUIRED')
            if request.get('restart_steam') and (response.get('restart_supported') is not True or
                                                  response.get('guarded_restart') is not True):
                raise ValueError('STEAM_UPDATE_REQUIRED')
            ticket = response.get('ticket')
            if not isinstance(ticket, str) or not re.fullmatch('[0-9a-f]{64}', ticket):
                raise ValueError('INVALID_MESSAGE')
            if core.hosts().get(host_id) != h:
                raise ValueError('DENIED')
            video_args = game.video_args(request, response)
            cmd = ['waypipe', *video_args]
            if not mirror and (request['app'] == 'steam.desktop' or
                    (request.get('allow_xwls') and response.get('use_xwls') is True)):
                cmd.append('--xwls')
            cmd.extend(['ssh', *_ssh(h, True, op)])
            if isolated:
                cmd.extend(game.isolation_env_args())
            cmd.extend(['distributed-desktops', 'redeem', ticket])
            if slot.observer:
                slot.observer.validate()
            preparing_restore = False
            if isolated:
                if not application and (not request.get('allow_xwls') or response.get('use_xwls') is not True):
                    raise ValueError('GAME_XWAYLAND_MISSING')
                _start_waypipe(cmd, slot=slot, isolated=isolated)
            else:
                _start(cmd, slot=slot)
            # Report the requested transport, never the ticket or application name.
            kind = 'game fps=%s' % request['game_fps'] if 'game_fps' in request else 'app'
            if pointer_app:
                kind = 'app-pointer'
            print('Waypipe %s video=h264 mode=%s' % (
                kind, 'isolated' if isolated else 'direct'), file=sys.stderr, flush=True)
            return {'ok': True, 'state': 'WINDOW_REQUESTED' if mirror else 'START_REQUESTED'}
    except (TimeoutError, sp.TimeoutExpired, ConnectionError):
        # No application before ticket redemption and no display before SSH.
        if preparing_restore or preparing_display:
            raise ValueError('HOST_OFFLINE') from None
        raise ValueError('UNKNOWN_OUTCOME' if op in ('app.prepare', 'workspace.activate', 'display.connect')
                         else 'HOST_OFFLINE') from None
    except OSError:
        raise ValueError('BACKEND_MISSING') from None


def _waypipe_game_session():
    """Only a direct child of Waypipe's private Xwayland server may watch."""
    parent = Path('/proc') / str(os.getppid())
    try:
        if not os.path.samefile(parent / 'exe', '/usr/bin/waypipe'):
            return False
        with (parent / 'cmdline').open('rb') as stream:
            args = stream.read(4096).split(b'\0')[:-1]
    except OSError:
        return False
    if b'server' not in args:
        return False
    opts = args[:args.index(b'server')]
    if b'--xwls' not in opts or b'--display' not in opts:
        return False
    index = opts.index(b'--display') + 1
    return index < len(opts) and opts[index] == os.environb.get(b'WAYLAND_DISPLAY')


def _initial_mode(stream):
    """Read only the geometry helper's fixed record, with a bounded wait."""
    try:
        if select.select([stream], [], [], 1)[0]:
            match = re.fullmatch(rb'([1-9][0-9]{0,4})x([1-9][0-9]{0,4})\n', os.read(stream.fileno(), 16))
            if match:
                size = tuple(map(int, match.groups()))
                if max(size) <= 65535:
                    return size
    except (OSError, ValueError, TypeError):
        pass
    return None


@contextmanager
def _game_geometry(env):
    """Keep Xlib separate from the launcher. EOF also covers parent death."""
    script = Path(__file__).resolve().with_name('game_geometry.py')
    try:
        child = sp.Popen([sys.executable, '-I', str(script)], env=env, stdin=sp.PIPE,
                         stdout=sp.PIPE, stderr=sp.DEVNULL)
    except OSError:
        yield None
        return
    try:
        size = _initial_mode(child.stdout)
        child.stdout.close()
        yield size
    finally:
        child.stdin.close()
        try:
            child.wait(timeout=1)
        except sp.TimeoutExpired:
            child.terminate()
            try:
                child.wait(timeout=1)
            except sp.TimeoutExpired:
                child.kill()
                child.wait(timeout=1)


def redeem(ticket):
    if not re.fullmatch('[0-9a-f]{64}', ticket):
        raise ValueError('DENIED')
    q = core.consume(ticket)
    if q.get('restore_session') is True and not session_ready():
        raise ValueError('SESSION_LOCKED')
    app = q['app']
    if q.get('window_request') == 'only':
        from . import window_share
        if not os.getenv('WAYLAND_DISPLAY') or not any(row['id'] == app for row in core.catalog()):
            raise ValueError('SHARE_UNAVAILABLE')
        return window_share.run(_session_bus(), fullscreen=q.get('window_fullscreen', False))
    cmd, cwd = _require_app(app)
    if not os.getenv('WAYLAND_DISPLAY'):
        raise ValueError('BACKEND_MISSING')
    shortcut = steam_launch.borderlands(cmd)
    if bool(q.get('steam_shortcut')) != shortcut:
        raise ValueError('PROFILE_CHANGED')
    if shortcut:
        cmd = steam_launch.command(q.get('game_mode'))
    if app == 'steam.desktop' or shortcut:
        if not os.getenv('DISPLAY'):
            raise ValueError('DISPLAY_BUSY')
    env = os.environ.copy()
    if app != 'steam.desktop' and not shortcut:
        if not q.get('use_xwls') or app in APPS:
            env.pop('DISPLAY', None)
        env.pop('DBUS_SESSION_BUS_ADDRESS', None)
        if app == 'org.gnome.Calculator.desktop':
            env['GDK_BACKEND'] = 'wayland'
        cmd = ['dbus-run-session', '--', *cmd]
    if q['profile'] == 'nvidia-prime' and not os.path.exists('/dev/nvidiactl'):
        raise ValueError('GPU_UNAVAILABLE')
    env.update(GPU[q['profile']])
    cmd = game.limit(q, cmd, env)
    if shortcut and q.get('restart_steam'):
        steam_launch.request_exit()
    if (app == 'steam.desktop' or shortcut) and steam_launch.running() is not False:
        raise ValueError('APP_ALREADY_RUNNING')
    if shortcut:
        from .steam_events import mark_launch
        from . import game_display
        game_display.apply(q.get('game_mode'))
        mark_launch()
    watch = (shortcut and q.get('isolated_game') is True and q.get('use_xwls') is True
             and q.get('game_mode') == 'game-1080p' and q.get('without_mangohud') is True
             and _waypipe_game_session())
    with _game_geometry(env) if watch else nullcontext() as size:
        if size:
            # Only the authenticated, overlay-free fullscreen profile can
            # reach this path. Keep direct launches and stored profiles intact.
            cmd = steam_launch.command(q['game_mode'], output=size)
        return sp.call(cmd, env=env, cwd=cwd)
