"""Pair personal devices by exchanging public keys with manual confirmation."""
import json
import os
from ipaddress import IPv4Address

from . import core, pair_keys
from .core import _require


def _source(value):
    _require(isinstance(value, str))
    try:
        ip = IPv4Address(value)
    except ValueError:
        raise ValueError("INVALID_SOURCE") from None
    _require(any(ip in network for network in core.NETWORKS[:3]), "INVALID_SOURCE")
    return value


def _inspect(invite):
    _require(isinstance(invite, dict) and set(invite) == {"v", "source", "control", "waypipe"})
    _require(type(invite["v"]) is int and invite["v"] == 1)
    source = _source(invite["source"])
    _require(isinstance(invite["control"], str))
    control = pair_keys.fingerprint(invite["control"])
    waypipe = None
    if invite["waypipe"] is not None:
        _require(isinstance(invite["waypipe"], str))
        waypipe = pair_keys.fingerprint(invite["waypipe"])
        _require(control != waypipe, "SHARED_IDENTITY")
    return dict(source=source, control_fingerprint=control, waypipe_fingerprint=waypipe)


def _decode(raw):
    def unique(pairs):
        obj = dict(pairs)
        _require(len(obj) == len(pairs))
        return obj

    _require(isinstance(raw, str) and len(raw) <= 16384)
    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise ValueError("INVALID_INVITATION") from None


def _invite(payload):
    host = payload.get("host")
    _require(core._id(host) and type(payload.get("waypipe")) is bool)
    source = _source(payload.get("source"))
    with core._edit(skip_unchanged=True) as data:
        profile = data["hosts"].get(host)
        _require(profile is not None, "HOST_NOT_CONFIGURED")
        path, control = pair_keys.ensure(host, "control", profile["control_key"])
        profile["control_key"] = path
        waypipe = None
        if payload["waypipe"]:
            path, waypipe = pair_keys.ensure(host, "waypipe", profile.get("waypipe_key"))
            profile["waypipe_key"] = path
            if "app.prepare" not in profile["permissions"]:
                profile["permissions"].append("app.prepare")
        invite = dict(v=1, source=source, control=control, waypipe=waypipe)
        report = _inspect(invite)
    return dict(report, invitation=json.dumps(invite, separators=(",", ":")))


def run(action, payload):
    _require(os.getenv("DD_SIMULATE") != "1", "DENIED")
    if action == "list":
        return {"peers": core.config().get("peer_permissions", {})}
    if action == "key":
        host = payload.get("host")
        _require(core._id(host))
        existing = core.config()["hosts"].get(host, {}).get("control_key")
        path, _ = pair_keys.ensure(host, "control", existing)
        return {"control_key": path}
    if action == "invite":
        return _invite(payload)
    if action in ("inspect", "accept"):
        invite = _decode(payload.get("invitation"))
        report = _inspect(invite)
        if action == "inspect":
            return report
        _require(payload.get("source") == report["source"], "SOURCE_MISMATCH")
        for key in ("control_fingerprint", "waypipe_fingerprint"):
            _require(payload.get(key) == report[key], "FINGERPRINT_MISMATCH")
        shell = invite["waypipe"] is not None
        _require(payload.get("allow_shell") is shell, "DENIED")

    peer = payload.get("peer")
    _require(core._id(peer) and action in ("accept", "rights", "revoke"))
    grants = payload.get("permissions")
    if action != "revoke":
        _require(core._grants(grants))
        grants = list(dict.fromkeys(grants))
        _require("workspace.activate" not in grants or "workspaces.list" in grants, "DENIED")
    with core._edit(skip_unchanged=True) as data:
        peers = data.setdefault("peer_permissions", {})
        old = peers.get(peer, [])
        if action == "accept":
            _require(("app.prepare" in grants) == shell, "DENIED")
            pair_keys.authorize(peer, invite["source"], invite["control"], invite["waypipe"])
            peers[peer] = list(dict.fromkeys(old + grants))
        else:
            _require(peer in peers, "HOST_NOT_CONFIGURED")
            if action == "revoke":
                pair_keys.revoke(peer)
                del peers[peer]
            else:
                _require("app.prepare" not in grants or "app.prepare" in old, "DENIED")
                if "app.prepare" in old and "app.prepare" not in grants:
                    pair_keys.revoke(peer, waypipe_only=True)
                peers[peer] = grants
    return {"saved": True}
