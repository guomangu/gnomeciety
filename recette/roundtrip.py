"""Two separately confirmed workspace changes, without a blind rollback."""
import os

from gi.repository import GLib

from dd import switch


def _route(result, host):
    _, hosts = result
    matches = [row[3] for row in hosts if row[0] == host]
    if len(matches) != 1:
        raise ValueError("DENIED")
    grants = matches[0]
    routes = [p[6:] for p in grants if p.startswith("route:")]
    if len(routes) != 1 or routes[0] not in ("lan", "wan", "simulation"):
        raise ValueError("ROUTE_MISMATCH")
    if os.getenv("DD_SIMULATE") == "1" and routes[0] != "simulation":
        raise ValueError("SIMULATION_REQUIRED")
    if not {"workspaces.list", "workspace.activate"}.issubset(grants):
        raise ValueError("DENIED")
    return routes[0]


def _leg(invoke, host, route, session, source, target, number, ask):
    submitted = False

    def guarded(method, signature, *args):
        nonlocal submitted
        if method == "ActivateWorkspace":
            if submitted or args[:3] != (host, session, target):
                raise ValueError("STALE_WORKSPACE")
            # The prompt may have remained open while the profile changed.
            if _route(invoke("GetSnapshot", "t", 0), host) != route:
                raise ValueError("ROUTE_MISMATCH")
            submitted = True
        result = invoke(method, signature, *args)
        if method == "GetSnapshot" and _route(result, host) != route:
            raise ValueError("ROUTE_MISMATCH")
        if method == "ListWorkspaces" and not submitted:
            current, _, ids, active = switch.snapshot(lambda *_: result, host)
            if (current != session or active != source or number > len(ids)
                    or ids[number - 1] != target):
                raise ValueError("STALE_WORKSPACE")
        return result

    def confirm(*args):
        consent = ask(*args)
        if consent and _route(invoke("GetSnapshot", "t", 0), host) != route:
            raise ValueError("ROUTE_MISMATCH")
        return consent

    report = switch.execute(guarded, host, number, apply=True, ask=confirm)
    safe = {key: report[key] for key in
            ("state", "ready", "route", "previous", "target", "count", "active")
            if key in report}
    if safe["state"] == "ALREADY_ACTIVE":
        safe["ready"] = False
    return safe


def run(invoke, host, number, ask, record):
    stage = "outward"
    try:
        route = _route(invoke("GetSnapshot", "t", 0), host)
        session, _, ids, original = switch.snapshot(invoke, host)
        if number is None:
            if len(ids) < 2:
                record(stage, dict(state="NO_ALTERNATIVE", ready=False, count=len(ids)))
                return False
            number = 2 if original == ids[0] else 1
        if type(number) is not int or not 1 <= number <= len(ids):
            raise ValueError("INVALID_POSITION")
        target = ids[number - 1]
        outward = _leg(invoke, host, route, session, original, target, number, ask)
        record(stage, outward)
        if outward["state"] != "VERIFIED":
            return False

        stage = "return"
        if _route(invoke("GetSnapshot", "t", 0), host) != route:
            raise ValueError("ROUTE_MISMATCH")
        current, _, ids, active = switch.snapshot(invoke, host)
        if current != session or active != target or original not in ids:
            raise ValueError("STALE_WORKSPACE")
        back = _leg(invoke, host, route, session, target, original,
                    ids.index(original) + 1, ask)
        record(stage, back)
        return back["state"] == "VERIFIED"
    except (GLib.Error, OSError, EOFError, ValueError, TypeError, IndexError, KeyError) as exc:
        state = str(exc) if isinstance(exc, ValueError) else ""
        if state not in ("DENIED", "INVALID_POSITION", "ROUTE_MISMATCH", "STALE_WORKSPACE",
                         "INVALID_WORKSPACES", "SIMULATION_REQUIRED"):
            state = "UNKNOWN_OUTCOME"
        record(stage, {"state": state, "ready": False})
        return False
