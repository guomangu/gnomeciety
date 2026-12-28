"""Explicit local pairing information, separate from anonymised diagnostics."""
from ipaddress import IPv4Address
import json
import os
import pwd
import re
import socket

from . import doctor


def _addresses():
    try:
        rows = json.loads(doctor.probe("ip", "-j", "-4", "address", "show"))
        if not isinstance(rows, list):
            return None
        results = []
        for row in rows:
            name = row["ifname"]
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}", name):
                continue
            for entry in row.get("addr_info", []):
                if entry.get("family") != "inet":
                    continue
                raw = entry.get("local")
                if not isinstance(raw, str):
                    continue
                try:
                    address = IPv4Address(raw)
                except ValueError:
                    continue
                a, b, _, _ = address.packed
                if a == 10 or (a == 172 and 16 <= b <= 31) or (a, b) == (192, 168):
                    results.append({"interface": name, "address": str(address)})
        return results
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return None


def _fingerprint():
    output = doctor.probe("ssh-keygen", "-lf", "/etc/ssh/ssh_host_ed25519_key.pub",
                          "-E", "sha256")
    match = re.fullmatch(r"256[ \t]+(SHA256:[A-Za-z0-9+/]{43})[ \t]+(?:[^\r\n]*[ \t]+)?\(ED25519\)",
                         output)
    return match.group(1) if match else None


def report():
    return {"machine": socket.gethostname(), "user": pwd.getpwuid(os.getuid()).pw_name,
            "addresses": _addresses(), "fingerprint": _fingerprint()}


def screen_addresses(hosts):
    """Local RDP destinations for configured LAN interfaces, without credentials."""
    entries = _addresses() or []
    result = []
    for name, host in sorted(hosts.items()):
        if host.get("wan_enabled") or host.get("simulated"):
            continue
        addresses = {entry["address"] for entry in entries
                     if entry["interface"] == host.get("interface")}
        if len(addresses) == 1 and host.get("address") not in addresses:
            result.append({"peer": name, "address": addresses.pop()})
    return {"destinations": result}
