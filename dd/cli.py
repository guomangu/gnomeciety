"""Command line entry point for both ends of a connection."""
import argparse
import json
import os
import tempfile
import sys
import subprocess
import uuid

from . import __version__

BUS = "org.example.DistributedDesktops1"


def invoke(method, signature, *args):
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    return bus.call_sync(BUS, "/" + BUS.replace(".", "/"), BUS + ".Manager1",
                         method, GLib.Variant("(" + signature + ")", args),
                         None, Gio.DBusCallFlags.NONE, 15000, None).unpack()


def parser():
    root = argparse.ArgumentParser(prog="distributed-desktops")
    root.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = root.add_subparsers(dest="cmd", required=True)
    def command(name, *fields):
        p = sub.add_parser(name)
        for field in fields:
            p.add_argument(field)
        return p

    command("input-peers")
    command("input-recent")
    command("input-layout", "host", "initial")
    group = command("input-share", "host", "side").add_mutually_exclusive_group()
    group.add_argument("--resume")
    group.add_argument("--preset")
    group.add_argument("--paired")
    command("input-forget", "profile")
    command("identity").description = "Identité locale à communiquer uniquement au poste de confiance"
    p = command("extend-display", "host")
    p.add_argument("--sync-rdp", action="store_true")
    p.add_argument("--remember", action="store_true")
    p.add_argument("--restore-pin")
    p.add_argument("--alongside", action="store_true")
    command("display-probe", "host", "pin")
    command("rdp-sync", "host").add_argument("action", choices=("allow", "deny"))
    command("screen-client", "address").add_argument("--saved-only", action="store_true")
    p = command("display-access", "peer")
    p.add_argument("action", choices=("show", "allow", "deny"))
    p.add_argument("--address")
    command("link-stats", "host").add_argument("--seconds", type=float, default=2)
    command("screen-addresses")
    command("suggest-interface", "address")
    p = command("doctor")
    p.add_argument("--json", action="store_true")
    p.add_argument("--bridge", action="store_true", help="Interroger le pont GNOME local en lecture seule")
    p.add_argument("--route", nargs=2, metavar=("IP", "INTERFACE"))
    command("diagnostics").add_argument("action", choices=["export"])
    command("check-host", "host").add_argument("--connect", action="store_true",
        help="Tester explicitement le protocole de contrôle SSH, sans lancement")
    command("backup", "file")
    command("demo")
    command("configure", "file").add_argument("--apply", action="store_true")
    command("profiles")
    command("window-tools").add_argument("action", choices=("fit-codex", "float-game", "exclude-blur"))
    command("trust").add_argument("action", choices=("public", "pin"))
    command("waypipe-check", "host")
    command("waypipe-tools")
    command("pair").add_argument("action", choices=(
        "key", "list", "invite", "send", "dismiss", "inspect", "accept", "rights", "revoke"))
    p = command("workspace-access")
    p.add_argument("direction", choices=("incoming", "outgoing"))
    p.add_argument("identity", metavar="ID")
    p.add_argument("action", choices=("show", "allow", "deny"))
    p = command("save-host", "host")
    p.allow_abbrev = False
    p.add_argument("--replace", action="store_true")
    command("daemon")
    command("peer").add_argument("--stdio", action="store_true", required=True)
    command("redeem", "ticket")
    for name in ("hosts", "apps", "workspaces"):
        p = command(name)
        p.add_argument("action", choices=["list"])
        if name != "hosts":
            p.add_argument("host")
        if name == "workspaces":
            p.add_argument("--diagnose", action="store_true", help="Résumé JSON sans identifiants")
        if name == "apps":
            p.add_argument("--filter", default="")
            p.add_argument("--cursor", default="")
    p = command("launch", "host", "app")
    p.add_argument("--profile", default="auto")
    p.add_argument("--target", default="")
    p.add_argument("--request-id")
    p = command("switch", "host")
    p.allow_abbrev = False
    p.add_argument("number", type=int, help="Position du bureau à partir de 1")
    p.add_argument("--apply", action="store_true",
                   help="Demander confirmation et vérifier le changement. Aperçu par défaut.")
    p = command("activate", "host", "session", "workspace")
    p.add_argument("revision", type=int)
    p.add_argument("--request-id")
    command("view", "host", "mode", "source").add_argument("--request-id")
    for name in ("disconnect", "stop", "status", "revoke"):
        command(name, "id")
    command("logs")
    return root


def read_profile(stream):
    def unique_object(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("INVALID_CONFIG")
        return result

    raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("INVALID_CONFIG")
    try:
        host = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        raise ValueError("INVALID_CONFIG") from None
    if not isinstance(host, dict) or "simulated" in host:
        raise ValueError("INVALID_CONFIG")
    return host


def run(a):
    if a.cmd == "window-tools":
        from . import window_tools
        try:
            return window_tools.run(a.action)
        except (OSError, ValueError, RecursionError, subprocess.SubprocessError) as error:
            raise ValueError("CONFIG_IO_ERROR") from error
    if a.cmd == "trust":
        from . import trust
        return trust.public() if a.action == "public" else trust.pin(read_profile(sys.stdin.buffer))
    if a.cmd in ("waypipe-check", "waypipe-tools"):
        from . import waypipe_check
        return waypipe_check.inspect(a.host) if a.cmd == "waypipe-check" else waypipe_check.tools()
    if a.cmd == "pair":
        from . import pairing
        payload = {} if a.action == "list" else read_profile(sys.stdin.buffer)
        return pairing.run(a.action, payload)
    if a.cmd == "rdp-sync":
        from . import rdp_sync
        return rdp_sync.consent(a.host, a.action)
    if a.cmd == "display-probe":
        from .display_link import probe
        return probe(a.host, a.pin)
    if a.cmd in ("extend-display", "screen-client"):
        from . import display_link
        return (display_link.request(a.host, a.sync_rdp, remember=a.remember,
                                     restore_pin=a.restore_pin, alongside=a.alongside) if a.cmd == "extend-display"
                else display_link.start(a.address, saved_only=a.saved_only))
    if a.cmd == "display-access":
        from .display_link import access
        return access(a.peer, a.action, a.address)
    if a.cmd == "link-stats":
        from .link_stats import sample
        return sample(a.host, a.seconds)
    if a.cmd == "screen-addresses":
        from . import core, identity
        return identity.screen_addresses(core.hosts())
    if a.cmd == "suggest-interface":
        from .doctor import direct_interface
        return {"interface": direct_interface(a.address)}
    if a.cmd == "identity":
        from .identity import report
        return report()
    if a.cmd == "switch":
        from . import switch
        return switch.run(a, invoke)
    if a.cmd == "workspace-access":
        from . import core
        return core.workspace_access(a.direction, a.identity, a.action)
    if a.cmd in ("profiles", "save-host"):
        from . import core
        if a.cmd == "profiles":
            return {"hosts": core.config()["hosts"]}
        if os.getenv("DD_SIMULATE") == "1":
            raise ValueError("DENIED")
        host = read_profile(sys.stdin.buffer)
        # A blank optional entry from an editor means no Waypipe identity.
        if isinstance(host.get("waypipe_key"), str) and not host["waypipe_key"].strip():
            del host["waypipe_key"]
        core.save_host(a.host, host, replace=a.replace)
        return {"saved": True}
    if a.cmd == "check-host":
        from .readiness import inspect
        return inspect(a.host, a.connect)
    if a.cmd in ("doctor", "diagnostics"):
        from .doctor import report, route
        if getattr(a, "bridge", False):
            from . import bridge_doctor
            return bridge_doctor.report()
        data = report()
        if getattr(a, "route", None):
            data["route"] = route(*a.route)
        return data
    if a.cmd == "demo":
        from . import backend, core
        with tempfile.TemporaryDirectory() as tmp:
            os.environ.update(DD_SIMULATE="1", XDG_RUNTIME_DIR=tmp, XDG_CONFIG_HOME=tmp)
            def simulate(op, **fields):
                return backend.call("acer", dict(v=1, id=uuid.uuid4().hex, op=op, **fields))
            before = simulate("workspaces.list")
            after = simulate("workspace.activate", session=before["session"],
                             revision=before["revision"], workspace="w2")
            return dict(simulation=True, hosts=list(core.hosts()), before=before["active"],
                        after=after["active"], apps=simulate("catalog.list")["apps"])
    if a.cmd == "configure":
        from . import core
        with open(a.file, "rb") as source:
            data = core.check_config(json.load(source))
        if a.apply:
            core.save_config(data)
        return dict(valid=True, applied=a.apply, hosts=list(data["hosts"]))
    if a.cmd == "backup":
        from .core import config
        content = json.dumps(config(), ensure_ascii=False, indent=2)
        with open(a.file, "x", opener=lambda path, flags: os.open(path, flags, 0o600)) as out:
            out.write(content)
        return {"saved": True}
    if a.cmd == "logs":
        os.execlp("journalctl", "journalctl", "--user", "-u", "distributed-desktops.service",
                  "-n", "40", "--no-pager")
    rid = getattr(a, "request_id", None) or uuid.uuid4().hex
    match a.cmd:
        case "hosts":
            rev, hosts = invoke("GetSnapshot", "t", 0)
            return dict(revision=rev, hosts=hosts)
        case "apps":
            apps, cursor = invoke("ListApps", "sss", a.host, a.filter, a.cursor)
            return dict(apps=apps, cursor=cursor)
        case "workspaces":
            if a.diagnose:
                from gi.repository import Gio, GLib
                from .bridge_doctor import failure
                try:
                    _, _, cards = invoke("ListWorkspaces", "s", a.host)
                except GLib.Error as exc:
                    name = Gio.DBusError.get_remote_error(exc) or ""
                    return failure(name.removeprefix(BUS + ".Error."))
                return dict(ready=True, workspace_count=len(cards))
            session, rev, cards = invoke("ListWorkspaces", "s", a.host)
            return dict(session=session, revision=rev, workspaces=cards)
        case "launch":
            op, = invoke("Launch", "sssss", a.host, a.app, a.profile, a.target, rid)
        case "activate":
            op, = invoke("ActivateWorkspace", "sssts", a.host, a.session, a.workspace, a.revision, rid)
        case "view":
            op, = invoke("OpenView", "ssss", a.host, a.mode, a.source, rid)
        case "status":
            state, detail = invoke("Status", "s", a.id)
            return dict(state=state, detail=detail)
        case _:
            method = {"disconnect":"CloseView", "stop":"Cancel", "revoke":"RevokeHost"}[a.cmd]
            return {"result": invoke(method, "s", a.id)[0]}
    return dict(operation=op, request_id=rid)


def main():
    a = parser().parse_args()
    from gi.repository import GLib
    try:
        if a.cmd == "input-layout":
            from . import input_layout
            return input_layout.choose(a.host, a.initial)
        if a.cmd in ("input-peers", "input-share", "input-forget", "input-recent"):
            from . import input_share
            try:
                if a.cmd == "input-forget":
                    input_share.input_profiles.forget(a.profile)
                    return 0
                if a.cmd == "input-recent":
                    print(json.dumps(input_share.input_profiles.recent(input_share.core.config())))
                    return 0
                if a.cmd == "input-peers":
                    for peer, _ in input_share.incoming():
                        print(peer)
                    return 0
                return input_share.run(a.host, a.side, a.resume, a.preset, a.paired)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                return 1
        if a.cmd == "daemon":
            from .service import run as serve
            return serve()
        if a.cmd in ("peer", "redeem"):
            from . import backend
            return backend.peer() if a.cmd == "peer" else backend.redeem(a.ticket)
        result = run(a)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if isinstance(result, dict) and result.get("ready") is False:
            return 2
    except (OSError, ValueError, OverflowError, GLib.Error) as exc:
        message = str(exc)
        if a.cmd in ("rdp-sync", "display-probe", "display-access", "extend-display", "screen-client", "screen-addresses", "profiles", "save-host", "workspace-access", "pair", "trust", "waypipe-check") and not (
                message.isascii() and message.isupper() and message.replace("_", "").isalpha()):
            message = "CONFIG_IO_ERROR" if isinstance(exc, OSError) else "INVALID_CONFIG"
        print(message, file=sys.stderr)
        return 1
    return 0
