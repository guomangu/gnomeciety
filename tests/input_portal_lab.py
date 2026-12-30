"""Exercise the packaged Lan Mouse on private D-Bus. No real portal or devices."""
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time
from gi.repository import Gio, GLib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dd import input_share as share

DESKTOP = '/org/freedesktop/portal/desktop'
PORTAL = 'org.freedesktop.portal.'
V = GLib.Variant


class Portal:
    def __init__(self, address):
        self.bus = Gio.DBusConnection.new_for_address_sync(
            address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT |
            Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        self.bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                           'RequestName', V('(su)', ('org.freedesktop.portal.Desktop', 0)),
                           None, Gio.DBusCallFlags.NONE, 2000, None)
        self.calls = []
        self.tokens = {}
        self.deny = False
        self.persist = True
        for name in ('InputCapture', 'RemoteDesktop'):
            xml = Path('/usr/share/dbus-1/interfaces', PORTAL + name + '.xml').read_text()
            info = Gio.DBusNodeInfo.new_for_xml(xml).interfaces[0]
            self.bus.register_object(DESKTOP, info, self.call, self.prop, None)

    def prop(self, conn, sender, path, iface, name):
        return V('u', 2 if name == 'version' else 7)

    def call(self, conn, sender, path, interface, method, args, reply):
        name = interface.split('.')[-1]
        opts = args.unpack()[-1]
        owner = sender[1:].replace('.', '_')
        self.calls.append((name, method, opts))
        data = {}
        if method in ('CreateSession', 'CreateSession2'):
            session = DESKTOP + '/session/' + owner + '/' + opts['session_handle_token']
            data['session_handle'] = V('o' if method == 'CreateSession2' else 's', session)
            if method == 'CreateSession2':
                reply.return_value(V('(a{sv})', (data,)))
                return
        elif method == 'Start':
            if name == 'InputCapture':
                data['capabilities'] = V('u', opts['capabilities'])
            else:
                data['devices'] = V('u', 3)
            if not self.deny and self.persist:
                self.tokens[name] = 'test-' + str(len(self.calls))
                data['restore_token'] = V('s', self.tokens[name])
        elif method != 'SelectDevices':
            reply.return_dbus_error('org.freedesktop.DBus.Error.NotSupported', 'No real devices')
            return
        request = DESKTOP + '/request/' + owner + '/' + opts['handle_token']
        reply.return_value(V('(o)', (request,)))
        denied = self.deny and method == 'Start'
        conn.emit_signal(sender, request, PORTAL + 'Request', 'Response',
                         V('(ua{sv})', (1 if denied else 0, {} if denied else data)))


def exercise(tmp, binary):
    portal = Portal('unix:path=' + str(tmp / 'bus'))
    profile = 'd' * 64
    cache = share.input_profiles.cache(profile) / 'lan-mouse'
    for name, side, token, method in [('InputCapture', 'right', 'input-capture.token', 'Start'),
                                      ('RemoteDesktop', 'receive', 'remote-desktop.token', 'SelectDevices')]:
        for attempt in range(4):
            portal.persist = attempt != 3
            portal.deny = attempt == 2
            previous = portal.tokens.get(name)
            first = len(portal.calls)
            cmd = share.engine(binary, side, profile=profile)
            cmd = cmd[:cmd.index('/usr/bin/python3')] + [
                '/engine', '--cert-path', '/tmp/session.pem',
                '--capture-backend', 'input-capture-portal' if side == 'right' else 'dummy',
                '--emulation-backend', 'libei' if side == 'receive' else 'dummy', 'daemon']
            with share.child(cmd, stdout=sp.DEVNULL, stderr=sp.DEVNULL) as child:
                deadline = time.monotonic() + 6
                context = GLib.MainContext.default()
                while time.monotonic() < deadline and child.poll() is None:
                    context.iteration(False)
                    time.sleep(.005)
                    if portal.deny:
                        if any(c[:2] == (name, 'Start') for c in portal.calls[first:]):
                            time.sleep(.15)
                            break
                    elif not portal.persist and not (cache / token).exists():
                        break
                    elif (cache / token).exists() and (cache / token).read_text() != previous:
                        break
                seen = portal.calls[first:]
                opts = [o for n, m, o in seen if n == name and m == method]
                assert len(opts) == 1, [(n, m) for n, m, o in seen]
                assert opts[0].get('persist_mode') == 2 and opts[0].get('restore_token') == previous
                if not portal.persist:
                    assert not (cache / token).exists()
                    continue
                assert (cache / token).read_text() == portal.tokens[name]
                assert (cache / token).stat().st_mode & 0o777 == 0o600
                if not portal.deny:
                    assert previous != portal.tokens[name]
        print(name, 'first grant, renewal, refusal and session-only grant verified')
    share.input_profiles.forget(profile)
    assert not list(cache.iterdir())


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir='/tmp', prefix='dd-portal-') as directory:
        tmp = Path(directory)
        os.environ.update(XDG_RUNTIME_DIR=directory, XDG_CACHE_HOME=directory, HOME=directory)
        with share.child(['dbus-daemon', '--session', '--nofork', '--address=unix:path=' + str(tmp / 'bus'),
                          '--print-address=1'], stdout=sp.PIPE) as daemon:
            assert daemon.stdout.readline()
            exercise(tmp, Path(sys.argv[1]).resolve())
