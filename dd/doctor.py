"""Local, read-only diagnostics. Never include raw subprocess output."""
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from . import __version__


def run(*args):
    try:
        return subprocess.run(args, stderr=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              timeout=4, text=True, check=False)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None


def probe(*args):
    result = run(*args)
    return result.stdout.strip() if result and result.returncode == 0 else ""


def preflight(binary=None):
    if binary is None:
        root = Path(__file__).resolve().parents[1]
        binary = root / "dd-preflight"
        if not binary.exists() and (root / "Cargo.toml").is_file():
            binary = root / "target/release/dd-preflight"
    raw = probe(binary)
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    checks = ("bus", "wayland", "netlink", "render")
    tools = ("ip", "ssh", "waypipe")
    if (not isinstance(data, dict) or type(data.get("schema")) is not int
            or data["schema"] != 1 or set(data) != {"schema", "tools", *checks}
            or not isinstance(data["tools"], dict) or set(data["tools"]) != set(tools)):
        return None
    states = ("available", "blocked", "absent", "unknown")
    if all(data[key] in states for key in checks) and all(
            value in states for value in data["tools"].values()):
        return data
    return None


def service_state(unit):
    result = run("systemctl", "--user", "is-active", unit)
    if result is not None and result.returncode in (0, 3, 4):
        value = result.stdout.strip()
        if value in ("active", "reloading", "inactive", "failed", "activating",
                     "deactivating", "maintenance", "refreshing", "unknown"):
            return value
    return "unavailable"


def private_count():
    result = run("ip", "-o", "-4", "addr", "show", "scope", "global")
    if result is None or result.returncode:
        return None
    addresses = re.findall(r"\binet ([0-9.]+)/", result.stdout)
    if len(addresses) != len(result.stdout.strip().splitlines()):
        return None
    try:
        return sum(ipaddress.IPv4Address(a).is_private for a in addresses)
    except ValueError:
        return None


def graphics():
    vendors = {"0x8086": "Intel", "0x10de": "NVIDIA", "0x1002": "AMD"}
    try:
        cards = []
        for card in Path("/sys/class/drm").iterdir():
            if re.fullmatch(r"card[0-9]+", card.name):
                try:
                    vendor = (card / "device/vendor").read_text().strip()
                except (OSError, UnicodeError):
                    vendor = None
                cards.append(vendors.get(vendor, "other"))
    except OSError:
        cards = None
    try:
        nodes = sum(bool(re.fullmatch(r"renderD[0-9]+", p.name))
                    for p in Path("/dev/dri").iterdir())
    except FileNotFoundError:
        nodes = 0
    except OSError:
        nodes = None
    return cards, nodes


def link(interface, root=Path("/sys/class/net")):
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,14}", interface):
        raise ValueError("Interface invalide")
    def number(key):
        try:
            return int((root / interface / key).read_text())
        except (OSError, ValueError):
            return None
    carrier = number("carrier")
    speed = number("speed") if carrier == 1 else None
    return {"carrier": {1: True, 0: False}.get(carrier),
            "speed_mbps": speed if speed and speed > 0 else None}


def direct_interface(address):
    """Only suggest a single, directly connected private route. Never contact a peer."""
    try:
        ip = ipaddress.IPv4Address(address)
        if not any(ip in ipaddress.ip_network(block) for block in
                   ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
            return None
        rows = json.loads(probe("ip", "-j", "route", "get", str(ip)))
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            return None
        row = rows[0]
        device = row.get("dev")
        if ("gateway" in row or "via" in row or row.get("type", "unicast") != "unicast"
                or device == "lo" or not isinstance(device, str)
                or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}", device)):
            return None
        return device
    except (ValueError, TypeError):
        return None


def route(address, interface):
    ip = ipaddress.ip_address(address)
    if not (ip.is_private or ip in ipaddress.ip_network("100.64.0.0/10")):
        raise ValueError("Adresse privée requise")
    local = link(interface)
    try:
        result = json.loads(probe("ip", "-j", "route", "get", str(ip)))[0]
        return {"link": local, "interface_matches": result["dev"] == interface,
                "direct": "gateway" not in result}
    except (ValueError, KeyError, IndexError, TypeError):
        return {"link": local, "unavailable": True}


def installation():
    root = Path(__file__).resolve().parents[1]
    if root == Path("/usr/libexec/distributed-desktops"):
        return "system"
    if root == Path.home() / ".local/libexec/distributed-desktops":
        return "user"
    if (root / "Cargo.toml").is_file() and (root / "distributed-desktops").is_file():
        return "checkout"
    return "other"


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
    units = ("sunshine", "gnome-remote-desktop", "distributed-desktops")
    cards, nodes = graphics()
    moonlight = run("flatpak", "info", "--show-ref", "com.moonlight_stream.Moonlight")
    return {
        "schema": 1,
        "version": __version__,
        "installation": installation(),
        "session": session if session in ("wayland", "x11") else "unknown",
        "moonlight_flatpak": None if moonlight is None else moonlight.returncode == 0,
        "versions": versions,
        "commands": {t: bool(shutil.which(t)) for t in tools},
        "services": {unit: service_state(unit) for unit in units},
        "render_nodes": nodes,
        "gpu": cards,
        "private_ipv4_count": private_count(),
        "preflight": preflight(),
    }
