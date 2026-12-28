"""Read-only host checks. The default never opens a connection to a peer."""
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess

from . import backend, core, doctor

REMOTE = {"catalog.list", "workspaces.list", "workspace.activate", "app.prepare"}
ERRORS = {"SSH_AUTH_DENIED", "SSH_REFUSED", "HOST_OFFLINE", "HOST_KEY_CHANGED", "ROUTE_MISMATCH", "BACKEND_MISSING",
          "DENIED", "INVALID_MESSAGE", "UNKNOWN_OUTCOME", "SESSION_LOCKED"}


def known_host(address):
    file = Path.home() / ".ssh/known_hosts"
    if not file.is_file():
        return "missing"
    result = doctor.run("ssh-keygen", "-F", address, "-f", str(file))
    if result is None or result.returncode not in (0, 1):
        return "unknown"
    return "listed" if result.returncode == 0 else "missing"


def inspect(host_id, connect=False):
    result = {"schema": 1, "peer": "not_contacted", "checks": {}, "ready": False, "control_ready": False}
    if connect:
        result["peer_version"] = None
    try:
        host = core.hosts().get(host_id)
    except (ValueError, OSError):
        return dict(result, error="INVALID_CONFIG")
    if not host:
        return dict(result, error="HOST_NOT_CONFIGURED")
    simulated = host.get("simulated", False)
    result["simulation"] = simulated
    result["mode"] = "simulation" if simulated else "private_wan" if host.get("wan_enabled") else "lan"
    requested = REMOTE.intersection(host["permissions"])
    result["requested"] = sorted(requested)
    checks = result["checks"]
    if not simulated:
        checks["ssh"] = "available" if shutil.which("ssh") else "missing"
        checks["control_key"] = backend.identity(host["control_key"])
        checks["known_hosts"] = known_host(host["address"])
        if "app.prepare" in requested:
            checks["waypipe"] = "available" if shutil.which("waypipe") else "missing"
            checks["waypipe_key"] = backend.identity(host["waypipe_key"]) if host.get("waypipe_key") else "missing"
            if checks["control_key"] == checks["waypipe_key"] == "available":
                try:
                    if os.path.samefile(host["control_key"], host["waypipe_key"]):
                        checks["waypipe_key"] = "shared_identity"
                except OSError:
                    checks["waypipe_key"] = "unknown"
        try:
            backend._ssh(host, operation="status")
            checks["transport"] = "available"
        except (ValueError, OSError, subprocess.SubprocessError, TimeoutError, KeyError, TypeError, IndexError):
            checks["transport"] = "unavailable"
    failed = {key for key, value in checks.items() if value not in ("listed", "available")}
    # Shared credentials invalidate isolation even for a control-only probe.
    if failed - {"waypipe", "waypipe_key"} or checks.get("waypipe_key") == "shared_identity":
        return dict(result, error="CONTROL_KEY_MISSING" if "control_key" in failed else
                    "WAYPIPE_KEY_MISSING" if checks.get("waypipe_key") == "shared_identity" else
                    "PREREQUISITES")
    if not connect:
        result["control_ready"] = True
        if failed:
            return dict(result, error="WAYPIPE_KEY_MISSING" if "waypipe_key" in failed else
                        "LOCAL_WAYPIPE_MISSING")
        return dict(result, ready=True)
    try:
        response = backend.call(host_id, {"op": "status", "id": secrets.token_hex(12), "v": 1})
        caps = response.get("capabilities")
        if (response.get("ok") is not True or not isinstance(caps, list)
                or not all(isinstance(cap, str) for cap in caps)):
            raise ValueError("INVALID_MESSAGE")
    except (ValueError, OSError, subprocess.SubprocessError, TimeoutError) as exc:
        code = str(exc)
        return dict(result, peer="failed", error=code if code in ERRORS else "UNKNOWN_OUTCOME")
    version = response.get("version")
    if isinstance(version, str) and re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,3}){2}", version):
        result["peer_version"] = version
    missing = sorted(requested.difference(caps))
    result.update(peer="simulated" if simulated else "responded",
                  effective=sorted(requested.intersection(caps)), missing=missing)
    result["control_ready"] = not set(missing).difference({"app.prepare"})
    if "app.prepare" in missing:
        return dict(result, error="WAYPIPE_INVITATION_REQUIRED")
    if missing:
        return dict(result, error="MISSING_PERMISSIONS")
    if failed:
        return dict(result, error="WAYPIPE_KEY_MISSING" if "waypipe_key" in failed else
                    "LOCAL_WAYPIPE_MISSING")
    return dict(result, ready=True)
