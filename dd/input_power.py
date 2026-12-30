"""One-shot logind interruption for a single SSH input relay."""
from contextlib import contextmanager
import os

_SERVICE = 'org.freedesktop.login1'
_PATH = '/org/freedesktop/login1'
_MANAGER = _SERVICE + '.Manager'


@contextmanager
def power_watch():
    """Poll from the relay loop, without running unrelated GLib callbacks."""
    if 'LAB_ROOT' in os.environ or os.getenv('DD_SIMULATE') == '1':
        yield lambda: False
        return

    try:
        from gi.repository import Gio, GLib
    except ImportError:
        yield lambda: False
        return

    context = GLib.MainContext.new()
    subscriptions = []
    stopped = False

    def prepare(_bus, _sender, _path, _iface, _signal, args, _data):
        nonlocal stopped
        # A resume or a cancelled shutdown must never reopen the channel.
        if args.unpack() == (True,):
            stopped = True

    def interrupted():
        if not stopped and subscriptions:
            context.iteration(False)
        return stopped

    context.push_thread_default()
    try:
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            for signal in ('PrepareForSleep', 'PrepareForShutdown'):
                subscriptions.append(bus.signal_subscribe(
                    _SERVICE, _MANAGER, signal, _PATH, None,
                    Gio.DBusSignalFlags.NONE, prepare, None))
            # Subscribe first so a transition during the initial read is queued.
            properties, = bus.call_sync(
                _SERVICE, _PATH, 'org.freedesktop.DBus.Properties', 'GetAll',
                GLib.Variant('(s)', (_MANAGER,)), GLib.VariantType.new('(a{sv})'),
                Gio.DBusCallFlags.NO_AUTO_START, 300, None).unpack()
            stopped = any(properties.get(key) is True for key in
                          ('PreparingForSleep', 'PreparingForShutdown'))
        except GLib.Error:
            # Minimal SSH environments may have no system bus or no logind.
            # Keep any successful subscriptions and the existing relay timeout.
            pass
    finally:
        context.pop_thread_default()

    try:
        yield interrupted
    finally:
        for subscription in subscriptions:
            bus.signal_unsubscribe(subscription)
