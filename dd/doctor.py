"""Local, read-only diagnostics. Never include raw subprocess output."""
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


def probe(*args):
    try:
        return subprocess.check_output(args, stderr=subprocess.DEVNULL,
                                       timeout=2, text=True).strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return ""


def route(address, interface):
    ip = ipaddress.ip_address(address)
    if not (ip.is_private or ip in ipaddress.ip_network("100.64.0.0/10")):
        raise ValueError("Adresse privée requise")
    try:
        result = json.loads(probe("ip", "-j", "route", "get", str(ip)))[0]
        return {"interface_matches": result["dev"] == interface,
                "direct": "gateway" not in result}
    except (ValueError, KeyError, IndexError, TypeError):
        return {"unavailable": True}


def report():
    session = os.getenv("XDG_SESSION_TYPE")
    packages = "gnome-shell gjs waypipe openssh-clients xwayland-satellite remmina python3-gobject".split()
    versions = {}
    for package in packages:
        version = probe("rpm", "-q", "--qf", "%{VERSION}", package)
        if re.fullmatch(r"[0-9][0-9a-zA-Z.+~-]{0,39}", version):
            versions[package] = version
    tools = ("ssh waypipe xwayland-satellite xdpyinfo moonlight sunshine remmina "
             "nvidia-smi vainfo tailscale wg ip flatpak gjs").split()
    services = {}
    for unit in ("sunshine", "gnome-remote-desktop", "distributed-desktops"):
        state = probe("systemctl", "--user", "is-active", unit)
        services[unit] = "active" if state == "active" else "inactive-or-unavailable"
    cards = [p.read_text().strip() for p in Path("/sys/class/drm").glob("card[0-9]*/device/vendor")
             if os.access(p, os.R_OK)]
    moonlight = probe("flatpak", "info", "--show-ref", "com.moonlight_stream.Moonlight")
    return {"schema": 1, "session": session if session in ("wayland", "x11") else "unknown",
            "moonlight_flatpak": bool(moonlight), "versions": versions, "commands": {t: bool(shutil.which(t)) for t in tools},
            "services": services, "render_nodes": len(list(Path("/dev/dri").glob("renderD*"))),
            "gpu": [{"0x8086": "Intel", "0x10de": "NVIDIA", "0x1002": "AMD"}.get(v, "other")
                    for v in cards],
            "private_ipv4_count": sum(ipaddress.ip_address(a).is_private for a in
                re.findall(r"inet ([0-9.]+)/", probe("ip", "-o", "-4", "addr", "show", "scope", "global")))}
