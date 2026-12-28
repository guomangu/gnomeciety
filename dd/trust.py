"""Offline, explicit Ed25519 host pinning for a configured LAN profile."""
import fcntl
import ipaddress
import os
from pathlib import Path
import stat
import subprocess

from . import core, pair_keys


def parse(key):
    if not isinstance(key, str) or len(key) > 512:
        raise ValueError("INVALID_PUBLIC_KEY")
    words = key.strip().split()
    if len(words) != 2 or words[0] != "ssh-ed25519":
        raise ValueError("INVALID_PUBLIC_KEY")
    value = " ".join(words)
    try:
        return dict(key=value, fingerprint=pair_keys.fingerprint(value))
    except ValueError:
        raise ValueError("INVALID_PUBLIC_KEY") from None


def public():
    try:
        key = Path("/etc/ssh/ssh_host_ed25519_key.pub").read_text().split()[:2]
    except (OSError, UnicodeError):
        raise ValueError("HOST_KEY_UNAVAILABLE") from None
    return parse(" ".join(key))


def pin(data):
    if os.getenv("DD_SIMULATE") == "1":
        raise ValueError("DENIED")
    name = data.get("host")
    host = core.hosts().get(name) if isinstance(name, str) else None
    if not host or host.get("wan_enabled") or host["address"] != data.get("address"):
        raise ValueError("PROFILE_MISMATCH")
    address = str(ipaddress.IPv4Address(host["address"]))
    key = parse(data.get("key"))
    if data.get("fingerprint") != key["fingerprint"]:
        raise ValueError("FINGERPRINT_MISMATCH")
    directory = Path.home() / ".ssh"
    directory.mkdir(mode=0o700, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise ValueError("UNSAFE_PATH")
    path = directory / "known_hosts"
    fd = os.open(path, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(fd, "a+b") as stream:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or info.st_mode & 0o022):
            raise ValueError("UNSAFE_PATH")
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            result = subprocess.run(["/usr/bin/ssh-keygen", "-F", address, "-f", str(path)],
                                    capture_output=True, timeout=4)
        except subprocess.TimeoutExpired:
            raise ValueError("CHECK_FAILED") from None
        if result.returncode == 0:
            rows = [line.split() for line in result.stdout.splitlines()
                    if line.strip() and not line.startswith(b"#")]
            existing = [row[1:3] for row in rows if len(row) >= 3 and row[1] == b"ssh-ed25519"]
            if (not existing or any(row != key["key"].encode().split() for row in existing)
                    or any(row[0].startswith(b"@") for row in rows)):
                raise ValueError("HOST_KEY_CHANGED")
            return {"added": False}
        if result.returncode != 1 or result.stderr or path.lstat().st_ino != info.st_ino:
            raise ValueError("CHECK_FAILED")
        size = stream.seek(0, os.SEEK_END)
        prefix = b"\n" if size and os.pread(fd, 1, size - 1) != b"\n" else b""
        stream.write(prefix + f"{address} {key['key']}\n".encode())
        stream.flush()
        os.fsync(fd)
    return {"added": True}
