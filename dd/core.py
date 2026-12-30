"""Local policy, protocol invariants and crash-safe per-user state."""
import fcntl
import json
import os
import re
import secrets
import sqlite3
import tempfile
import time
from contextlib import contextmanager, nullcontext
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

GAME_MODES = ("game-720p", "game-1080p")
PROFILES = ("auto", "intel", "nvidia-prime", "mesa-secondary")
PERMISSIONS = ("catalog.list", "workspaces.list", "workspace.activate",
               "app.prepare", "view.open", "subscribe", "status", "hello")
NETWORKS = tuple(map(IPv4Network, ("192.168.0.0/16", "172.16.0.0/12",
                                   "10.0.0.0/8", "100.64.0.0/10")))
MAX_MESSAGE = 1 << 20


def _require(valid, code="INVALID_REQUEST"):
    if not valid:
        raise ValueError(code)


def _id(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.:-]{0,127}", value))


def _label(value):
    return isinstance(value, str) and value.isprintable() and 0 < len(value) <= 256


def _grants(values):
    return isinstance(values, list) and all(v in PERMISSIONS for v in values)


def check_config(data):
    _require(isinstance(data, dict) and type(data.get("schema")) is int and data["schema"] == 1,
             "INVALID_CONFIG")
    _require(isinstance(data.get("hosts"), dict) and isinstance(data.get("peer_permissions", {}), dict),
             "INVALID_CONFIG")
    _require(data.keys() <= {"schema", "hosts", "peer_permissions"}, "INVALID_CONFIG")
    for identity, grants in data.get("peer_permissions", {}).items():
        _require(_id(identity) and _grants(grants), "INVALID_CONFIG")
    for identity, host in data["hosts"].items():
        _require(_id(identity) and isinstance(host, dict) and _label(host.get("name"))
                 and _grants(host.get("permissions")), "INVALID_CONFIG")
        _require(host.keys() <= {"name", "permissions", "interface", "user", "address",
                                 "wan_enabled", "control_key", "waypipe_key", "validated_source",
                                 "allow_fallback"}, "INVALID_CONFIG")
        _require("control_key" in host and ("app.prepare" not in host["permissions"]
                 or "waypipe_key" in host), "INVALID_CONFIG")
        for field, regex in (("interface", r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}"),
                             ("user", r"[A-Za-z_][A-Za-z0-9_-]{0,63}")):
            _require(isinstance(host.get(field), str) and re.fullmatch(regex, host[field]),
                     "INVALID_CONFIG")
        _require(isinstance(host.get("address"), str), "INVALID_CONFIG")
        try:
            address = IPv4Address(host["address"])
        except ValueError:
            raise ValueError("INVALID_CONFIG") from None
        _require(any(address in net for net in NETWORKS) and type(host.get("wan_enabled", False)) is bool
                 and (address not in NETWORKS[-1] or host.get("wan_enabled")), "ROUTE_MISMATCH")
        _require(host.get("allow_fallback", False) is False, "INVALID_CONFIG")
        for key in ("control_key", "waypipe_key"):
            if key in host:
                value = host[key]
                _require(_label(value) and os.path.isabs(value) and Path(value).name
                         and ".." not in Path(value).parts and "%" not in value
                         and "$" not in value, "INVALID_CONFIG")
        if "waypipe_key" in host:
            _require(Path(host["control_key"].lstrip("/")) != Path(host["waypipe_key"].lstrip("/")),
                     "INVALID_CONFIG")
        if host.get("validated_source") != "" and "validated_source" in host:
            _require(_label(host["validated_source"]), "INVALID_CONFIG")
    return data


def _file():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config") / "distributed-desktops/config.json"


def config():
    try:
        return check_config(json.loads(_file().read_bytes()))
    except FileNotFoundError:
        return {"schema": 1, "hosts": {}, "peer_permissions": {}}
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("INVALID_CONFIG") from None


@contextmanager
def _edit(*, skip_unchanged=False):
    path = _file()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = config()
        before = json.dumps(data) if skip_unchanged else None
        yield data
        if skip_unchanged and json.dumps(data) == before:
            return
        payload = json.dumps(check_config(data), ensure_ascii=False, indent=2)
        fd, name = tempfile.mkstemp(dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as target:
                target.write(payload)
                target.flush()
                os.fsync(fd)
            os.replace(name, path)
        finally:
            Path(name).unlink(missing_ok=True)


def save_config(data):
    with _edit() as current:
        current.clear()
        current.update(check_config(data))


def save_host(host_id, host, replace=False):
    """Change one outgoing profile, checking existence under the write lock."""
    _require(os.getenv("DD_SIMULATE") != "1", "DENIED")
    _require(_id(host_id) and type(replace) is bool, "INVALID_CONFIG")
    with _edit() as data:
        exists = host_id in data["hosts"]
        _require(not exists or replace, "HOST_EXISTS")
        _require(exists or not replace, "HOST_NOT_CONFIGURED")
        data["hosts"][host_id] = host


def workspace_access(direction, identity, action):
    """Inspect or change only workspace activation for an existing identity."""
    _require(os.getenv("DD_SIMULATE") != "1", "DENIED")
    _require(direction in ("incoming", "outgoing") and _id(identity)
             and action in ("show", "allow", "deny"))
    with (nullcontext(config()) if action == "show" else _edit(skip_unchanged=True)) as data:
        if direction == "incoming":
            grants = data.get("peer_permissions", {}).get(identity)
        else:
            grants = data["hosts"].get(identity, {}).get("permissions")
        _require(grants is not None, "HOST_NOT_CONFIGURED")
        read = "workspaces.list" in grants
        permission = "workspace.activate"
        previous = permission in grants
        if action == "allow":
            _require(read, "DENIED")
            if not previous:
                grants.append(permission)
        elif action == "deny":
            grants[:] = [grant for grant in grants if grant != permission]
        active = permission in grants
        return dict(direction=direction, identity=identity, read=read,
                    activate=active, changed=active != previous)


def hosts():
    if os.getenv("DD_SIMULATE") == "1":
        with _db() as db:
            removed = {row[0] for row in db.execute("SELECT host FROM revoked")}
        return {key: dict(name=key.title(), interface="sim", address="192.0.2." + num,
                          user="demo", simulated=True, permissions=list(PERMISSIONS),
                          validated_source="isolated", wan_enabled=False)
                for key, num in (("acer", "2"), ("dell", "1")) if key not in removed}
    return {key: dict(host, simulated=False) for key, host in config()["hosts"].items()}


def revoke(host_id):
    if os.getenv("DD_SIMULATE") == "1":
        with _db() as db:
            db.execute("INSERT OR IGNORE INTO revoked VALUES(?)", (host_id,))
        return
    with _edit() as data:
        data["hosts"].pop(host_id, None)


def peer_permissions():
    return config().get("peer_permissions", {}).get(os.environ.get("DD_PEER_ID"), [])


def validate(request):
    _require(isinstance(request, dict) and type(request.get("v")) is int and request["v"] == 1
             and _id(request.get("id")) and (request.get("op") in PERMISSIONS or request.get("op") in ("pair.request", "display.connect")))
    _require(len(json.dumps(request, ensure_ascii=False, allow_nan=False).encode()) <= MAX_MESSAGE)
    op = request["op"]
    if "restore_session" in request:
        _require(op == "app.prepare" and request["restore_session"] is True)
        _require(not request.get("restart_steam") and "window_request" not in request, "DENIED")
    if "window_fullscreen" in request:
        _require("window_request" in request and type(request["window_fullscreen"]) is bool)
    if "window_request" in request:
        _require(op == "app.prepare" and request["window_request"] in ("prefer", "only")
                 and not request.get("restart_steam") and not request.get("game_mode")
                 and not request.get("without_mangohud"))
    if "isolated_game" in request:
        _require(op == "app.prepare" and request["isolated_game"] is True
                 and request.get("game_mode") == "game-1080p"
                 and request.get("allow_xwls") is True
                 and request.get("without_mangohud") is True)
    if op == "display.connect":
        _require(set(request) == {"id", "op", "v"} or
                 (set(request) == {"id", "op", "v", "restore"} and request["restore"] is True))
    if op == "pair.request":
        _require(isinstance(request.get("invitation"), str) and len(request["invitation"]) <= 16384)
    if op == "app.prepare":
        _require(type(request.get("without_mangohud", False)) is bool)
        _require(type(request.get("restart_steam", False)) is bool)
        if "game_mode" in request:
            _require(request["game_mode"] in GAME_MODES and request.get("without_mangohud") is True
                     and not request.get("restart_steam"))
        if "game_fps" in request:
            _require(type(request["game_fps"]) is int and request["game_fps"] in (60, 90, 120))
        _require(type(request.get("game_video", False)) is bool)
        _require(_label(request.get("app")) and "/" not in request["app"]
                 and request.get("profile") in PROFILES)
    if op == "workspace.activate":
        revision = request.get("revision")
        _require(_id(request.get("session")) and _id(request.get("workspace"))
                 and type(revision) is int and 0 <= revision < 2**64)
    return request


def catalog():
    from gi.repository import Gio
    entries = (item for item in Gio.AppInfo.get_all()
               if item.should_show() and _label(item.get_id()) and "/" not in item.get_id()
               and _label(item.get_display_name()))
    return sorted((dict(id=i.get_id(), name=i.get_display_name()) for i in entries),
                  key=lambda app: (app["name"].casefold(), app["id"]))


def state_root():
    return Path(os.environ.get("XDG_RUNTIME_DIR") or os.environ.get("XDG_CACHE_HOME")
                or Path.home()/".cache") / "distributed-desktops"


@contextmanager
def _db():
    root = state_root()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    stat = root.stat()
    _require(not root.is_symlink() and stat.st_uid == os.getuid() and not stat.st_mode & 0o077, "DENIED")
    db = sqlite3.connect(root / ("demo.sqlite" if os.getenv("DD_SIMULATE") == "1" else "state.sqlite"))
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            _require(db.execute("PRAGMA user_version").fetchone()[0] in (0, 1), "INVALID_CONFIG")
            db.execute("CREATE TABLE IF NOT EXISTS tickets(token TEXT PRIMARY KEY, peer TEXT, body TEXT, expires REAL)")
            db.execute("""CREATE TABLE IF NOT EXISTS requests(
                peer TEXT, rid TEXT, body TEXT, result TEXT, expires REAL, PRIMARY KEY(peer,rid))""")
            db.execute("CREATE TABLE IF NOT EXISTS revoked(host TEXT PRIMARY KEY)")
            db.execute("CREATE TABLE IF NOT EXISTS desktops(host TEXT PRIMARY KEY, active TEXT, revision INTEGER)")
            db.execute("PRAGMA user_version=1")
            db.execute("DELETE FROM tickets WHERE expires<=?", (time.time(),))
            db.execute("DELETE FROM requests WHERE expires<=?", (time.time(),))
            yield db
    finally:
        db.close()


def once(peer_id, request, callback):
    """Commit intent before side effects. A crash leaves a non-replayable reservation."""
    body = json.dumps(validate(request), sort_keys=True)
    key = (peer_id, request["id"])
    _require(_id(peer_id), "DENIED")
    with _db() as db:
        old = db.execute("SELECT body,result FROM requests WHERE peer=? AND rid=?", key).fetchone()
        if old:
            _require(old[0] == body, "DENIED")
            _require(old[1] is not None, "UNKNOWN_OUTCOME")
            return json.loads(old[1])
        db.execute("INSERT INTO requests VALUES(?,?,?,NULL,?)", (*key, body, time.time()+600))
    result = callback()
    with _db() as db:
        db.execute("UPDATE requests SET result=? WHERE peer=? AND rid=? AND body=?",
                   (json.dumps(result), *key, body))
    return result


def prepare(request):
    _require(validate(request)["op"] == "app.prepare" and "app.prepare" in peer_permissions(), "DENIED")
    token = secrets.token_hex(32)
    with _db() as db:
        db.execute("INSERT INTO tickets VALUES(?,?,?,?)",
                   (token, os.environ["DD_PEER_ID"], json.dumps(request), time.time()+60))
    return token


def consume(ticket):
    _require(isinstance(ticket, str) and re.fullmatch("[0-9a-f]{64}", ticket), "DENIED")
    with _db() as db:
        row = db.execute("DELETE FROM tickets WHERE token=? RETURNING peer,body", (ticket,)).fetchone()
    _require(row and "app.prepare" in config().get("peer_permissions", {}).get(row[0], []), "DENIED")
    return validate(json.loads(row[1]))


def simulate(host_id, request):
    op = validate(request)["op"]
    _require(os.getenv("DD_SIMULATE") == "1" and host_id in hosts(), "DENIED")
    reply = dict(v=1, id=request["id"], ok=True, simulated=True)
    apps = [{"id": "org.gnome.Calculator.desktop", "name": "Calculatrice"},
            {"id": "steam.desktop", "name": "Steam"}]
    if op == "catalog.list":
        return dict(reply, apps=apps)
    if op == "app.prepare":
        _require(any(item["id"] == request["app"] for item in apps), "DENIED")
        return once(host_id, request, lambda: dict(reply, ticket=secrets.token_hex(32)))
    if op in ("workspaces.list", "workspace.activate"):
        def desktop():
            session = "sim-" + host_id
            with _db() as db:
                db.execute("INSERT OR IGNORE INTO desktops VALUES(?, 'w1', 1)", (host_id,))
                active, revision = db.execute("SELECT active, revision FROM desktops WHERE host=?",
                                               (host_id,)).fetchone()
                if op == "workspace.activate":
                    _require(request["session"] == session and request["revision"] == revision
                             and request["workspace"] in ("w1", "w2"), "STALE_WORKSPACE")
                    active, revision = request["workspace"], revision + 1
                    db.execute("UPDATE desktops SET active=?,revision=? WHERE host=?", (active, revision, host_id))
            cards = [dict(id=k, name=n, windows=i, active=k == active)
                     for k, n, i in (("w1", "Travail", 2), ("w2", "Jeux", 1))]
            return dict(reply, session=session, revision=revision, active=active, workspaces=cards)
        return once(host_id, request, desktop) if op == "workspace.activate" else desktop()
    if op in ("hello", "status"):
        from . import __version__
        reply["version"] = __version__
    return dict(reply, capabilities=list(PERMISSIONS))
