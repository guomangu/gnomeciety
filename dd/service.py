"""Session bus façade. Only the GLib loop mutates caches and operations."""
import random
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from gi.repository import Gio, GLib

from . import backend, core, game_isolation, waypipe_sessions

BUS = "org.example.DistributedDesktops1"
PATH = "/org/example/DistributedDesktops1"
MANAGER = BUS + ".Manager1"
SEARCH = "org.gnome.Shell.SearchProvider2"
METHODS = {
    MANAGER: {
        "GetSnapshot": ("t", "t a(sssas)"),
        "IsWaypipeClient": ("u", "b"),
        "IsIsolatedClient": ("u", "b"),
        "IsIsolatedGameClient": ("u", "b"),
        "IsIsolatedPointerClient": ("u", "b"),
        "SetIsolatedPointer": ("u b", "s"),
        "ListApps": ("s s s", "a(ss) s"),
        "ListWorkspaces": ("s", "s t a(ssbu)"),
        "RestoreWaypipe": ("b", "a(sss)"),
        "ForgetWaypipe": ("s s", "b"),
        "Launch": ("s s s s s", "s"),
        "ActivateWorkspace": ("s s s t s", "s"),
        "OpenView": ("s s s s", "s"),
        "Status": ("s", "s s"),
        "Cancel": ("s", "b"),
        "CloseView": ("s", "b"),
        "RevokeHost": ("s", "s"),
    },
    SEARCH: {
        "GetInitialResultSet": ("as", "as"),
        "GetSubsearchResultSet": ("as as", "as"),
        "GetResultMetas": ("as", "aa{sv}"),
        "ActivateResult": ("s as u", ""),
        "LaunchSearch": ("as u", ""),
    },
}
RESTORABLE = ("current", "app-isolated", "app-isolated-pointer", "game-isolated")
SIGNALS = dict(HostsChanged="t", CatalogChanged="s", WorkspacesChanged="s",
               OperationChanged="sss", ViewClosed="s", RevealWorkspace="sss",
               SearchLaunchFailed="s")


def introspection():
    parts = ["<node>"]
    for name, methods in METHODS.items():
        parts.append(f'<interface name="{name}">')
        for method, signatures in methods.items():
            parts.append(f'<method name="{method}">')
            for direction, signature in zip(("in", "out"), signatures):
                for arg in signature.split():
                    parts.append(f'<arg type="{arg}" direction="{direction}"/>')
            parts.append("</method>")
        if name == MANAGER:
            for signal, signature in SIGNALS.items():
                parts.append(f'<signal name="{signal}">')
                parts.extend(f'<arg type="{arg}"/>' for arg in signature)
                parts.append("</signal>")
        parts.append("</interface>")
    return "\n".join(parts + ["</node>"])


XML = introspection()


def code(exc):
    if isinstance(exc, ValueError) and re.fullmatch("[A-Z_]{2,64}", str(exc)):
        return str(exc)
    return "UNKNOWN_OUTCOME"


def remote(host, request, *, isolated=False):
    result = backend.call(host, request, isolated=isolated) if isolated else backend.call(host, request)
    if result.get("error") or result.get("ok") is False:
        raise ValueError(result.get("error", "DENIED"))
    return result


def request(op, **kwargs):
    return dict(v=1, id=uuid.uuid4().hex, op=op, **kwargs)


def shell_sender(bus, sender):
    """Check the current unique owner. Never activate Shell or trust a supplied PID."""
    if not sender or not sender.startswith(":"):
        return False
    try:
        owner, = bus.call_sync(
            "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
            "GetNameOwner", GLib.Variant("(s)", ("org.gnome.Shell",)),
            GLib.VariantType.new("(s)"), Gio.DBusCallFlags.NO_AUTO_START, 150, None).unpack()
        return owner == sender
    except GLib.Error:
        return False


def native_pointer_request(pid, capture):
    from .waypipe_sessions import owns_isolated_pointer
    if not owns_isolated_pointer(pid):
        return "denied"
    try:
        from .native_pointer import request as control
    except ModuleNotFoundError as exc:
        return "unavailable" if exc.name == __package__ + ".native_pointer" else "error"
    result = control(pid, capture)
    return result if result in ("unavailable", "pending", "locked", "free", "denied", "error") else "error"


class _Launch:
    """One trusted Shell request. Never use an RPC result as proof of a live child."""

    def __init__(self, manager, fields, automatic):
        self.manager = manager
        self.fields = fields
        self.key = fields[:2]
        self.automatic = automatic
        self.live = False
        self.cancelled = False
        self.epoch = manager.restore_epoch

    def validate(self):
        if not self.automatic:
            return
        if (self.cancelled or self.epoch != self.manager.restore_epoch
                or not self.manager.restore.valid(*self.fields)):
            raise ValueError("PAUSED")
        if not backend.session_ready():
            raise ValueError("SESSION_LOCKED")
        if self.cancelled or self.epoch != self.manager.restore_epoch:
            raise ValueError("PAUSED")

    def started(self, pid):
        # Worker thread. Storage failures cannot orphan the launcher or its watcher.
        if self.cancelled:
            return
        try:
            store = self.manager.restore
            if self.automatic:
                store.finish(*self.key, pid=pid)
                self.live = True
            else:
                self.live = store.remember(*self.fields, pid=pid)
                if self.live and self.cancelled:
                    store.forget(*self.key)
        except Exception:
            print("Waypipe RESTORE_STORAGE_UNAVAILABLE", flush=True)

    def _clean_exit(self):
        # A remote logout can close both the app and KWin with status zero.
        # Require evidence from both sessions before dropping the intent.
        if not backend.session_ready():
            return False
        host = self.key[0]
        try:
            if "app.prepare" not in core.hosts().get(host, {}).get("permissions", ()):
                return True
            peer = remote(host, request("hello", restore_probe=True))
            return peer.get("restore_ready") is not False
        except (ValueError, OSError):
            return False

    def exited(self, stopped, interrupted):
        if not self.live and not self.automatic:
            return
        try:
            if self.cancelled or self.key in waypipe_sessions.active_apps():
                return
            closed = stopped or (not interrupted and self._clean_exit())
            # The network probe can overlap a manual relaunch or an explicit forget.
            if self.cancelled or self.key in waypipe_sessions.active_apps():
                return
            if closed:
                self.manager.restore.forget(*self.key)
            else:
                self.manager.restore.disconnected(*self.key)
        finally:
            GLib.idle_add(self.manager.launches.discard, self)


class Manager:
    def __init__(self, bus):
        self.bus = bus
        self.pool = ThreadPoolExecutor(max_workers=6)
        # Preserve capture/release ordering independently of slow SSH operations.
        self.pointer_pool = ThreadPoolExecutor(max_workers=1)
        self.pointer_pending = 0
        self.rev = 1
        self.states = {}
        self.catalogs = {}
        self.desktops = {}
        self.operations = {}
        self.refreshing = set()
        self.retries = {}
        self.pending = 0
        self.generation = {}
        self.profiles = None
        self._restore = None
        self.restore_lock = threading.Lock()
        self.restore_epoch = 0
        self.launches = set()

    @property
    def restore(self):
        with self.restore_lock:
            if self._restore is None:
                from .waypipe_restore import Restore
                self._restore = Restore()
            return self._restore

    def restore_waypipe(self, enabled):
        if not enabled:
            self.restore_epoch += 1
        active = waypipe_sessions.active_apps() | {launch.key for launch in self.launches}
        for fields in self.restore.due(enabled, active):
            try:
                self.action("Launch", (*fields, uuid.uuid4().hex), automatic=True)
            except Exception as exc:
                self.restore.finish(*fields[:2], code(exc))
        return self.restore.rows()

    def forget_waypipe(self, host, app):
        for launch in self.launches:
            if launch.key == (host, app):
                launch.cancelled = True
        return self.restore.forget(host, app)

    def current_hosts(self):
        hosts = core.hosts()
        previous, self.profiles = self.profiles, hosts
        if previous is not None and previous != hosts:
            for host in previous.keys() | hosts.keys():
                if previous.get(host) != hosts.get(host):
                    self.clear_retry(host)
                    self.catalogs.pop(host, None)
                    self.desktops.pop(host, None)
                    self.states.pop(host, None)
                    self.generation[host] = self.generation.get(host, 0) + 1
            self.rev += 1
            self.signal("HostsChanged", self.rev)
        return hosts

    def signal(self, name, *args):
        self.bus.emit_signal(None, PATH, MANAGER, name,
                             GLib.Variant("(" + SIGNALS[name] + ")", args))

    def submit(self, task, callback):
        if self.pending >= 64:
            raise ValueError("BUSY")
        self.pending += 1
        future = self.pool.submit(task)

        def complete():
            self.pending -= 1
            callback(future)

        future.add_done_callback(lambda _: GLib.idle_add(complete))
        return future

    def state(self, host, value):
        if self.states.get(host) != value:
            self.states[host] = value
            self.rev += 1
            self.signal("HostsChanged", self.rev)

    def action(self, name, args, *, search=False, trusted=False, automatic=False):
        host, *fields, rid = args
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", rid):
            raise ValueError("INVALID_REQUEST")
        now = time.monotonic()
        self.operations = {k: v for k, v in self.operations.items()
                           if v["expires"] > now or v["state"] == "PENDING"}
        for key, prior in self.operations.items():
            if prior["host"] == host and prior["rid"] == rid:
                if prior["input"] != (name, args):
                    raise ValueError("DENIED")
                return key
        if len(self.operations) >= 4096:
            raise ValueError("BUSY")
        isolated = False
        launch = None
        if name == "Launch":
            app, profile, target = fields
            canonical = {"": "current", "prefer-direct": "current",
                         "prefer-isolated": "app-isolated"}.get(target, target)
            if automatic and (canonical != target or canonical not in RESTORABLE):
                raise ValueError("DENIED")
            if (trusted or automatic) and canonical in RESTORABLE:
                launch = _Launch(self, (host, app, profile, canonical), automatic)
            window = {"window-direct": "only", "window-isolated": "only",
                      "prefer-direct": "prefer", "prefer-isolated": "prefer"}.get(target)
            if window:
                if target.endswith("-isolated"):
                    isolated = game_isolation.APPLICATION
            elif target == "app-isolated-pointer":
                isolated = game_isolation.POINTER_APPLICATION
            elif target == "app-isolated":
                isolated = game_isolation.APPLICATION
            elif target == "game-isolated":
                isolated = True
                target = "game-1080p"
            req = request("app.prepare", app=app, profile=profile)
            if window:
                req["window_request"] = window
            if target in core.GAME_MODES:
                req.update(game_mode=target, without_mangohud=True)
            elif target.startswith("game-") or (target.startswith("app-") and not isolated):
                raise ValueError("INVALID_REQUEST")
            if target == "restart-steam-plain":
                req["without_mangohud"] = True
            if target in ("restart-steam", "restart-steam-plain"):
                req["restart_steam"] = True
        elif name == "ActivateWorkspace":
            session, workspace, revision = fields
            req = request("workspace.activate", session=session, workspace=workspace,
                          revision=revision)
        else:
            mode, source = fields
            req = request("view.open", mode=mode, source=source)
        req["id"] = rid
        key = uuid.uuid4().hex
        entry = dict(host=host, rid=rid, input=(name, args), state="PENDING",
                     detail="", expires=now + 600)

        def finish(future):
            try:
                result = future.result()
                detail = result.get("viewId", "")
                if name == "OpenView" and result.get("state") == "PROFILE_OPENED":
                    detail = "PROFILE_OPENED"
                if name == "Launch":
                    detail = result.get("state")
                    if detail not in ("START_REQUESTED", "WINDOW_REQUESTED"):
                        detail = "SIMULATED"
                entry.update(state="DONE", detail=detail)
                if name == "ActivateWorkspace":
                    self.signal("WorkspacesChanged", host)
            except Exception as exc:
                entry.update(state="CANCELLED" if future.cancelled() else "FAILED",
                             detail="" if future.cancelled() else code(exc))
                if name == "Launch" and entry["state"] == "FAILED":
                    reason = entry["detail"]
                    if reason in {"DENIED", "WAYPIPE_INVITATION_REQUIRED", "WAYPIPE_KEY_MISSING",
                                  "CONTROL_KEY_MISSING", "PAIR_WAYPIPE_FIRST", "APP_NOT_FOUND",
                                  "UNSUPPORTED_APP", "WAYPIPE_START_FAILED", "SSH_AUTH_DENIED",
                                  "SSH_REFUSED", "HOST_KEY_CHANGED", "ROUTE_MISMATCH"}:
                        print("Waypipe", reason, flush=True)
                    if search:
                        self.signal("SearchLaunchFailed", reason)
            if launch and not launch.live:
                self.launches.discard(launch)
                if automatic:
                    error = entry["detail"] if entry["state"] == "FAILED" else "UNKNOWN_OUTCOME"
                    self.restore.finish(*launch.key, error)
            self.signal("OperationChanged", key, entry["state"], entry["detail"])

        def run():
            if launch:
                launch.validate()
            with waypipe_sessions.observing(launch):
                return remote(host, req, isolated=isolated) if isolated else remote(host, req)

        entry["future"] = self.submit(run, finish)
        if launch:
            self.launches.add(launch)
        self.operations[key] = entry
        return key

    def retry_catalog(self, host):
        start, attempt, timer = self.retries.get(host, (time.monotonic(), 0, None))
        if timer or time.monotonic() - start >= 300:
            return
        delay = min(30, 2 ** min(attempt, 5)) * random.uniform(.9, 1.1)

        def retry():
            self.retries[host] = start, attempt + 1, None
            if time.monotonic() - start < 300 and host not in self.refreshing:
                try:
                    self.read(host, "catalog.list")
                except ValueError:
                    self.retry_catalog(host)
            return GLib.SOURCE_REMOVE

        timer = GLib.timeout_add(int(delay * 1000), retry)
        self.retries[host] = start, attempt, timer

    def clear_retry(self, host):
        timer = self.retries.pop(host, (None, None, None))[2]
        if timer:
            GLib.source_remove(timer)

    def read(self, host, op, reply=None, fail=None, query="", cursor=""):
        self.current_hosts()
        version = self.generation.get(host, 0)
        apps = op == "catalog.list"
        req = request(op)

        def finish(future):
            if apps:
                self.refreshing.discard(host)
            try:
                if version != self.generation.get(host, 0):
                    raise ValueError("DENIED")
                value = future.result()
                if apps:
                    self.clear_retry(host)
                    rows = [(a["id"], a["name"]) for a in value["apps"]]
                    if self.catalogs.get(host, (None,))[0] != rows:
                        self.signal("CatalogChanged", host)
                    self.catalogs[host] = rows, time.monotonic()
                    filtered = [row for row in rows if query.casefold() in row[1].casefold()]
                    start = int(cursor or 0)
                    if start < 0:
                        raise ValueError("INVALID_REQUEST")
                    if reply:
                        reply(filtered[start:start+100],
                              str(start+100) if start+100 < len(filtered) else "")
                else:
                    cards = [(w["id"], w["name"], w["active"], w["windows"])
                             for w in value["workspaces"]]
                    reply(value["session"], value["revision"], cards)
                    self.desktops[host] = (value["session"], cards, time.monotonic())
                self.state(host, "online")
            except Exception as exc:
                if version == self.generation.get(host, 0):
                    self.state(host, code(exc))
                    if apps and code(exc) == "HOST_OFFLINE":
                        self.retry_catalog(host)
                    elif apps:
                        self.clear_retry(host)
                if fail:
                    fail(exc)

        self.submit(lambda: remote(host, req), finish)
        if apps:
            self.refreshing.add(host)

    def search(self, name, args, reply, *, trusted=False):
        matches = {}
        destinations = {}
        for host, config in self.current_hosts().items():
            if "workspaces.list" in config["permissions"]:
                # Search never switches a desktop. The Shell re-reads the list
                # before offering the usual confirmation for a cached identity.
                key = "desktop/" + host
                matches[key] = ("Bureaux — " + config["name"], host, None)
                destinations[key] = (host, "", "")
                session, cards, updated = self.desktops.get(host, ("", [], 0))
                if time.monotonic() - updated < 60:
                    for identity, label, _, _ in cards:
                        key = f"desktop/{host}/{session}/{identity}"
                        matches[key] = (f"{label} — {config['name']} · Bureaux", host, None)
                        destinations[key] = (host, session, identity)
            if not {"catalog.list", "app.prepare"}.issubset(config["permissions"]):
                continue
            rows, updated = self.catalogs.get(host, ([], -100))
            stale = time.monotonic() - updated > 60 or self.states.get(host) != "online"
            if stale and host not in self.refreshing and host not in self.retries and name.endswith("ResultSet"):
                self.read(host, "catalog.list")
            for app, label in rows:
                route = "simulation" if config.get("simulated") else "WAN" if config.get("wan_enabled") else "LAN"
                title = f"{label} — {config['name']} · Waypipe · {route}" + (" (cache)" if stale else "")
                matches[host + ":" + app] = title, host, app
        if name.endswith("ResultSet"):
            terms = [term.casefold() for term in args[-1]]
            reply([key for key, (title, _, app) in matches.items()
                   if all(term in title.casefold() or
                          (app == "org.gnome.Calculator.desktop" and term in "calculator calculatrice")
                          for term in terms)][:30])
        elif name == "GetResultMetas":
            reply([{"id": GLib.Variant("s", key),
                    "name": GLib.Variant("s", matches[key][0]),
                    "gicon": GLib.Variant("s", "computer-symbolic")}
                   for key in args[0] if key in matches])
        else:
            if name == "ActivateResult" and args[0] in matches:
                _, host, app = matches[args[0]]
                if app is None:
                    self.signal("RevealWorkspace", *destinations[args[0]])
                else:
                    self.action("Launch", (host, app, "auto", "", uuid.uuid4().hex), search=True, trusted=trusted)
            reply()

    def set_pointer(self, pid, capture, reply):
        if self.pointer_pending >= 4:
            reply("error")
            return
        expires = time.monotonic() + 0.25

        def control():
            if capture and time.monotonic() >= expires:
                return "error"
            return native_pointer_request(pid, capture)

        def complete(future):
            self.pointer_pending -= 1
            reply("error" if future.cancelled() or future.exception() else future.result())
            return GLib.SOURCE_REMOVE

        future = self.pointer_pool.submit(control)
        self.pointer_pending += 1
        future.add_done_callback(lambda f: GLib.idle_add(complete, f))

    def dispatch(self, bus, sender, path, interface, name, params, invocation):
        args = params.unpack()

        def reply(*values):
            signature = METHODS[interface][name][1].replace(" ", "")
            invocation.return_value(GLib.Variant("(" + signature + ")", values))

        def fail(exc):
            invocation.return_dbus_error(BUS + ".Error." + code(exc), code(exc))

        try:
            if interface == SEARCH:
                self.search(name, args, reply, trusted=name == "ActivateResult" and shell_sender(bus, sender))
            elif name in ("RestoreWaypipe", "ForgetWaypipe"):
                if not shell_sender(bus, sender):
                    raise ValueError("DENIED")
                reply(self.restore_waypipe(*args) if name == "RestoreWaypipe" else self.forget_waypipe(*args))
            elif name == "GetSnapshot":
                rows = []
                for host, config in self.current_hosts().items():
                    route = ("simulation" if config.get("simulated") else
                             "wan" if config.get("wan_enabled") else "lan")
                    rights = list(config["permissions"])
                    if "app.prepare" in rights:
                        if "view.open" in rights:
                            rights.append("window.share")
                        rights.append("game.modes")
                        rights.extend(backend.steam_launch.PROFILE_HINTS)
                        if game_isolation.available(require_xwls=False):
                            rights.extend(("app.isolated", "app.safe", "app.pointer"))
                        if game_isolation.available():
                            rights.append("game.isolated")
                    rows.append((host, config["name"], self.states.get(host, "unknown"),
                                 [*rights, "route:" + route]))
                reply(self.rev, rows)
            elif name == "IsIsolatedClient":
                from .waypipe_sessions import owns_isolated_client
                reply(owns_isolated_client(args[0]))
            elif name == "IsIsolatedGameClient":
                from .waypipe_sessions import owns_isolated_game
                reply(owns_isolated_game(args[0]))
            elif name == "IsIsolatedPointerClient":
                from .waypipe_sessions import owns_isolated_pointer
                reply(owns_isolated_pointer(args[0]))
            elif name == "SetIsolatedPointer":
                if shell_sender(bus, sender):
                    self.set_pointer(*args, reply)
                else:
                    reply("denied")
            elif name == "IsWaypipeClient":
                from .waypipe_sessions import owns_client
                reply(owns_client(args[0]))
            elif name == "ListApps":
                self.read(args[0], "catalog.list", reply, fail, *args[1:])
            elif name == "ListWorkspaces":
                self.read(args[0], "workspaces.list", reply, fail)
            elif name in ("Launch", "ActivateWorkspace", "OpenView"):
                trusted = name == "Launch" and shell_sender(bus, sender)
                if name == "Launch" and args[3] == "app-isolated-pointer" and not trusted:
                    raise ValueError("DENIED")
                reply(self.action(name, args, trusted=trusted))
            elif name == "Status":
                entry = self.operations.get(args[0], {})
                reply(entry.get("state", "UNKNOWN_OUTCOME"), entry.get("detail", ""))
            elif name == "Cancel":
                entry = self.operations.get(args[0])
                reply(bool(entry and entry["future"].cancel()))
            elif name == "CloseView":
                closed = backend.close(args[0])
                if closed:
                    self.signal("ViewClosed", args[0])
                reply(bool(closed))
            elif name == "RevokeHost":
                host = args[0]
                core.revoke(host)
                for launch in self.launches:
                    if launch.key[0] == host:
                        launch.cancelled = True
                if self._restore is not None:
                    for peer, app, _ in self.restore.rows():
                        if peer == host:
                            self.forget_waypipe(peer, app)
                self.generation[host] = self.generation.get(host, 0) + 1
                self.clear_retry(host)
                self.catalogs.pop(host, None)
                self.desktops.pop(host, None)
                for entry in self.operations.values():
                    if entry["host"] == host:
                        entry["future"].cancel()
                self.state(host, "revoked")
                reply("REMOTE_PENDING")
        except Exception as exc:
            fail(exc)


def run():
    loop = GLib.MainLoop()
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    manager = Manager(bus)
    for interface in Gio.DBusNodeInfo.new_for_xml(XML).interfaces:
        bus.register_object(PATH, interface, manager.dispatch, None, None)
    owner = Gio.bus_own_name_on_connection(
        bus, BUS, Gio.BusNameOwnerFlags.DO_NOT_QUEUE, None, lambda *_: loop.quit())
    try:
        loop.run()
    finally:
        manager.restore_epoch += 1
        Gio.bus_unown_name(owner)
        manager.pointer_pool.shutdown(wait=False, cancel_futures=True)
        manager.pool.shutdown(wait=False, cancel_futures=True)
    return 0
