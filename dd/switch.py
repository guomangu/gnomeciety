"""Select by current position, activate by immutable session-bound identity."""
import os
import sys
import time
import uuid

from gi.repository import Gio, GLib


def snapshot(invoke, host):
    session, revision, cards = invoke("ListWorkspaces", "s", host)
    ids = [item[0] for item in cards]
    active = [item[0] for item in cards if item[2]]
    if not session or not all(ids) or len(set(ids)) != len(ids) or len(active) != 1:
        raise ValueError("INVALID_WORKSPACES")
    return session, revision, ids, active[0]


def confirm(host, route, before, target):
    print(f"{host} ({route}) · bureau {before} → {target}. "
          "Remmina peut disparaître du troisième écran. "
          "Taper oui pour basculer, ou Entrée pour annuler.", file=sys.stderr)
    return sys.stdin.readline().strip().casefold() == "oui"


def execute(invoke, host, number, apply=False, ask=confirm):
    if number < 1:
        raise ValueError("INVALID_POSITION")
    _, hosts = invoke("GetSnapshot", "t", 0)
    profiles = [row[3] for row in hosts if row[0] == host]
    if len(profiles) != 1 or "workspaces.list" not in profiles[0]:
        raise ValueError("DENIED")
    permissions = profiles[0]
    routes = [p[6:] for p in permissions if p.startswith("route:")]
    if len(routes) != 1 or routes[0] not in ("simulation", "lan", "wan"):
        raise ValueError("ROUTE_MISMATCH")
    if os.getenv("DD_SIMULATE") == "1" and routes[0] != "simulation":
        raise ValueError("SIMULATION_REQUIRED")
    session, revision, ids, active = snapshot(invoke, host)
    if number > len(ids):
        raise ValueError("INVALID_POSITION")
    target = ids[number - 1]
    enabled = "workspace.activate" in permissions
    report = dict(route=routes[0], previous=ids.index(active) + 1, target=number,
                  count=len(ids), local_permission=enabled)
    if active == target:
        return dict(report, state="ALREADY_ACTIVE", ready=True)
    if not apply:
        return dict(report, state="PREVIEW", ready=True)
    if not enabled:
        return dict(report, state="DENIED", ready=False)
    if not ask(host, routes[0], report["previous"], number):
        return dict(report, state="CANCELLED", ready=False)

    # A changed list must never silently retarget a confirmed action.
    if snapshot(invoke, host) != (session, revision, ids, active):
        return dict(report, state="STALE_WORKSPACE", ready=False)
    try:
        operation, = invoke("ActivateWorkspace", "sssts", host, session, target,
                            revision, uuid.uuid4().hex)
        report["operation"] = operation
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            state, detail = invoke("Status", "s", operation)
            if state != "PENDING":
                break
            time.sleep(.15)
        else:
            return dict(report, state="UNKNOWN_OUTCOME", ready=False)
        if state != "DONE":
            if detail in ("DENIED", "SESSION_LOCKED", "STALE_WORKSPACE",
                          "HOST_KEY_CHANGED", "ROUTE_MISMATCH", "BRIDGE_UNAVAILABLE"):
                return dict(report, state=detail, ready=False)
            return dict(report, state="UNKNOWN_OUTCOME", ready=False)
        session2, _, current, observed = snapshot(invoke, host)
    except (GLib.Error, ValueError):
        return dict(report, state="UNKNOWN_OUTCOME", ready=False)
    if session2 != session or observed != target:
        return dict(report, state="NOT_CONFIRMED", ready=False)
    return dict(report, state="VERIFIED", ready=True, active=current.index(observed) + 1)


def run(args, invoke):
    try:
        return execute(invoke, args.host, args.number, args.apply)
    except GLib.Error as exc:
        name = Gio.DBusError.get_remote_error(exc) or ""
        code = name.rsplit(".", 1)[-1]
        from .bridge_doctor import failure
        return failure(code)
    except ValueError as exc:
        return {"state": str(exc), "ready": False}
