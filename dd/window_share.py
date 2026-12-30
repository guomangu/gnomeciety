"""Share one window chosen on the source desktop, with no remote input grants."""
import os
import secrets
from gi.repository import Gio, GLib

PORTAL = "org.freedesktop.portal.Desktop"
ROOT = "/org/freedesktop/portal/desktop"
CAST = "org.freedesktop.portal.ScreenCast"
WINDOW = 2


def existing(app, bus):
    """Ask the source Shell for a boolean only. No window titles leave it."""
    try:
        result = bus().call_sync(
            "org.gnome.Shell", "/org/example/DistributedDesktops1/Bridge",
            "org.example.DistributedDesktops1.Bridge1", "HasWindow",
            GLib.Variant("(s)", (app,)), GLib.VariantType.new("(b)"),
            Gio.DBusCallFlags.NO_AUTO_START, 1500, None)
        return result.unpack() == (True,)
    except (GLib.Error, ValueError):
        return False


def stream_target(streams):
    if not isinstance(streams, (list, tuple)) or len(streams) != 1:
        raise ValueError("CAPTURE_LOOP")
    node, properties = streams[0]
    if properties.get("source_type") != WINDOW:
        raise ValueError("CAPTURE_LOOP")
    serial = properties.get("pipewire-serial")
    if type(serial) is int and 0 < serial < 2**64:
        return "target-object", str(serial)
    if serial is None and type(node) is int and 0 < node < 2**32 - 1:
        return "path", str(node)
    raise ValueError("INVALID_MESSAGE")


class WindowPortal:
    def __init__(self, bus):
        self.bus = bus
        self.session = None
        self.closed = False
        self.expired = False
        self.listener = None
        self.loop = None

    def stop(self, *_):
        self.closed = True
        if self.loop:
            self.loop.quit()

    def request(self, method, signature, args, options):
        token = "dd" + secrets.token_hex(16)
        sender = self.bus.get_unique_name()[1:].replace(".", "_")
        path = f"{ROOT}/request/{sender}/{token}"
        options["handle_token"] = GLib.Variant("s", token)
        responses = []
        self.loop = GLib.MainLoop()

        def respond(*event):
            responses.append(event[-1].unpack())
            self.loop.quit()

        # Subscribe before the call. The user can respond before it returns.
        sub = self.bus.signal_subscribe(PORTAL, "org.freedesktop.portal.Request", "Response",
                                        path, None, Gio.DBusSignalFlags.NONE, respond)
        timer = GLib.timeout_source_new_seconds(90)
        timer.set_callback(self._timeout)
        timer.attach(None)
        try:
            handle, = self.bus.call_sync(PORTAL, ROOT, CAST, method,
                GLib.Variant(signature, (*args, options)), GLib.VariantType.new("(o)"),
                Gio.DBusCallFlags.NONE, 5000, None).unpack()
            if handle != path:
                raise ValueError("INVALID_MESSAGE")
            if not responses and not self.closed:
                self.loop.run()
            if self.expired:
                self.bus.call(PORTAL, path, "org.freedesktop.portal.Request", "Close", None, None,
                              Gio.DBusCallFlags.NONE, 1500, None, None)
            if self.closed or not responses or responses[0][0] != 0:
                raise ValueError("SHARE_CANCELLED")
            return responses[0][1]
        finally:
            timer.destroy()
            self.bus.signal_unsubscribe(sub)
            self.loop = None

    def _timeout(self, *_):
        self.expired = True
        self.loop.quit()
        return GLib.SOURCE_REMOVE

    def open(self):
        result = self.request("CreateSession", "(a{sv})", (), {
            "session_handle_token": GLib.Variant("s", "dd" + secrets.token_hex(16))})
        self.session = result["session_handle"]
        self.listener = self.bus.signal_subscribe(
            PORTAL, "org.freedesktop.portal.Session", "Closed", self.session,
            None, Gio.DBusSignalFlags.NONE, self.stop)
        self.request("SelectSources", "(oa{sv})", (self.session,), {
            "types": GLib.Variant("u", WINDOW), "multiple": GLib.Variant("b", False)})
        result = self.request("Start", "(osa{sv})", (self.session, ""), {})
        target = stream_target(result.get("streams"))
        handle, fds = self.bus.call_with_unix_fd_list_sync(
            PORTAL, ROOT, CAST, "OpenPipeWireRemote", GLib.Variant("(oa{sv})", (self.session, {})),
            GLib.VariantType.new("(h)"), Gio.DBusCallFlags.NONE, 5000, None, None)
        return target, fds.get(handle.unpack()[0])

    def close(self):
        if self.listener:
            self.bus.signal_unsubscribe(self.listener)
        if self.session and not self.closed:
            try:
                self.bus.call_sync(PORTAL, self.session, "org.freedesktop.portal.Session",
                                   "Close", None, None, Gio.DBusCallFlags.NONE, 1500, None)
            except GLib.Error:
                pass
        self.stop()


def show(portal, pipeline, picture, fullscreen=False):
    """Only the viewer is a Waypipe client. Closing it leaves the source alive."""
    from gi.repository import Gst, Gtk
    sink = pipeline.get_by_name("viewer")
    picture.set_paintable(sink.get_property("paintable"))
    window = Gtk.Window(title="Fenêtre partagée · Lecture seule")
    if fullscreen:
        window.fullscreen()
    else:
        monitor = window.get_display().get_monitors().get_item(0)
        if monitor:
            rect = monitor.get_geometry()
            window.set_default_size(rect.width * 2 // 3, rect.height * 2 // 3)
    window.set_child(picture)
    portal.loop = GLib.MainLoop()
    window.connect("close-request", lambda *_: portal.loop.quit())
    bus = pipeline.get_bus()
    bus.add_signal_watch()
    failed = []

    def end(_bus, message):
        if message.type == Gst.MessageType.ERROR:
            failed.append(True)
        portal.loop.quit()

    listeners = [bus.connect("message::" + name, end) for name in ("error", "eos")]
    try:
        if pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            raise ValueError("SHARE_UNAVAILABLE")
        window.present()
        if not portal.closed:
            portal.loop.run()
    finally:
        pipeline.set_state(Gst.State.NULL)
        for listener in listeners:
            bus.disconnect(listener)
        bus.remove_signal_watch()
        window.destroy()
        portal.loop = None
    if failed:
        raise ValueError("SHARE_UNAVAILABLE")


def run(bus, *, fullscreen=False):
    import gi
    portal = WindowPortal(bus)
    fd = None
    try:
        os.environ["GDK_BACKEND"] = "wayland"
        try:
            gi.require_version("Gst", "1.0")
            gi.require_version("Gtk", "4.0")
        except ValueError as exc:
            raise ValueError("SHARE_UNAVAILABLE") from exc
        from gi.repository import Gst, Gtk
        Gst.init(None)
        if not Gtk.init_check():
            raise ValueError("SHARE_UNAVAILABLE")
        pipeline = Gst.parse_launch("pipewiresrc name=source ! queue max-size-buffers=2 leaky=downstream "
                                    "! videoconvert ! gtk4paintablesink name=viewer sync=false")
        target, fd = portal.open()
        source = pipeline.get_by_name("source")
        source.set_property("fd", fd)
        source.set_property(*target)
        show(portal, pipeline, Gtk.Picture(can_shrink=True), fullscreen)
        return 0
    except (GLib.Error, ImportError, KeyError, TypeError, OSError) as exc:
        raise ValueError("SHARE_UNAVAILABLE") from exc
    finally:
        if fd is not None:
            os.close(fd)
        portal.close()
