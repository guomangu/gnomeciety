"""Dedicated Ed25519 identities and strictly scoped authorized_keys edits."""
import base64
import fcntl
import hashlib
import ipaddress
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

from . import core

EXE = Path(__file__).resolve().parents[1] / "distributed-desktops"
MARK = "distributed-desktops-"


def _require(ok, error="DENIED"):
    if not ok:
        raise ValueError(error)


def _identity(peer):
    _require(os.getenv("DD_SIMULATE") != "1" and os.geteuid() != 0)
    _require(isinstance(peer, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,48}", peer))


def _public(key):
    _require(isinstance(key, str) and len(key) < 4096, "INVALID_KEY")
    match = re.fullmatch(r"ssh-ed25519 ([A-Za-z0-9+/]{68})(?: [^\r\n\x00]+)?\n?", key)
    _require(match, "INVALID_KEY")
    blob = base64.b64decode(match[1], validate=True)
    _require(blob.startswith(b"\0\0\0\x0bssh-ed25519\0\0\0\x20"), "INVALID_KEY")
    return "ssh-ed25519 " + match[1], blob


def fingerprint(key):
    digest = hashlib.sha256(_public(key)[1]).digest()
    return "SHA256:" + base64.b64encode(digest).decode().rstrip("=")


def _verify(info, private=False, directory=False):
    _require(info.st_uid == os.getuid() and not info.st_mode & (0o077 if private else 0o022))
    if directory:
        _require(stat.S_ISDIR(info.st_mode))
    else:
        _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)


def _ssh(create=True):
    folder = Path.home() / ".ssh"
    if create:
        folder.mkdir(mode=0o700, exist_ok=True)
    _verify(folder.lstat(), directory=True)
    return folder


def _keygen(*args, pass_fds=()):
    try:
        result = subprocess.run(["/usr/bin/ssh-keygen", *args], stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=10, pass_fds=pass_fds)
    except subprocess.TimeoutExpired:
        raise ValueError("KEY_TIMEOUT") from None
    _require(result.returncode == 0, "INVALID_KEY")
    return result.stdout.decode()


def ensure(host_id, kind, existing=None):
    _identity(host_id)
    _require(kind in ("control", "waypipe"))
    if isinstance(existing, dict):
        existing = existing.get(kind + "_key")
    if existing is None:
        folder = _ssh()
        path = folder / f"{MARK}{kind}-{host_id}"
        if not os.path.lexists(path):
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                target = Path(tmp) / "key"
                _keygen("-q", "-t", "ed25519", "-N", "", "-C", path.name, "-f", str(target))
                # A hard link fails if another process has already claimed the name.
                os.link(str(target) + ".pub", str(path) + ".pub")
                try:
                    os.link(target, path)
                except OSError:
                    Path(str(path) + ".pub").unlink()
                    raise
    else:
        path = Path(existing)
    _require(path.is_absolute() and ".." not in path.parts)
    public = Path(str(path) + ".pub")
    _verify(path.lstat(), private=True)
    info = public.lstat()
    _verify(info)
    _require(info.st_size < 4096, "INVALID_KEY")
    key = _public(public.read_text())[0]
    # OpenSSH stores the public half outside the encrypted private section.
    # Read only the file header here, then ask ssh-keygen for its fingerprint.
    with path.open("rb") as stream:
        _require(stream.readline(64).strip() == b"-----BEGIN OPENSSH PRIVATE KEY-----", "INVALID_KEY")
        # Avoid ssh-keygen preferentially reading the adjacent .pub file.
        fd = stream.fileno()
        info = _keygen("-lf", f"/proc/self/fd/{fd}", "-E", "sha256", pass_fds=(fd,)).split()
    _require(len(info) >= 3 and info[1] == fingerprint(key) and info[-1] == "(ED25519)", "INVALID_KEY")
    return str(path), key


def _source(source):
    address = ipaddress.IPv4Address(source)
    _require(any(address in network for network in core.NETWORKS[:3]))
    return str(address)


def _line(peer, source, key, kind, exe=EXE):
    options = 'restrict,port-forwarding'
    if kind == "control":
        _require(re.fullmatch(r"/[a-zA-Z0-9_./-]+", str(exe)))
        options = f'restrict,command="DD_PEER_ID={peer} {exe} peer --stdio"'
    return f'from="{source}",{options} {key} {MARK}{kind}-{peer}'.encode()


def _executables():
    suffix = "libexec/distributed-desktops/distributed-desktops"
    return (EXE, EXE.parent / "packaging/distributed-desktops",
            Path("/usr") / suffix, Path.home() / ".local" / suffix)


def _edit(transform, create):
    try:
        path = _ssh(create) / "authorized_keys"
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(path, flags | (os.O_CREAT if create else 0), 0o600)
    except FileNotFoundError:
        if not create:
            return False
        raise
    with os.fdopen(fd, "rb") as stream:
        fcntl.flock(fd, fcntl.LOCK_EX)
        info = os.fstat(fd)
        _verify(info)
        _require(os.path.samestat(info, path.lstat()), "KEY_CONFLICT")
        before = stream.read()
        after = transform(before)
        if before == after:
            return False
        fd, tmp = tempfile.mkstemp(dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as output:
                output.write(after)
                output.flush()
                os.fsync(output.fileno())
            _require(os.path.samestat(info, path.lstat()) and stream.seek(0) == 0
                     and stream.read() == before, "KEY_CONFLICT")
            os.replace(tmp, path)
        finally:
            Path(tmp).unlink(missing_ok=True)
        return True


def authorize(peer, source, control, waypipe=None, rollback=None):
    _identity(peer)
    source = _source(source)
    keys = {"control": _public(control)[0]}
    if waypipe is not None:
        keys["waypipe"] = _public(waypipe)[0]
        _require(keys["control"] != keys["waypipe"], "KEY_CONFLICT")
    _require(EXE.is_file())

    undo = None

    def append(data):
        nonlocal undo
        original = data
        for kind, key in keys.items():
            line = _line(peer, source, key, kind)
            marker = line.split()[-1]
            related = [row for row in data.split(b"\n")
                       if key.split()[1].encode() in row or marker in row.split()]
            if related:
                _require(len(related) == 1 and any(
                    related[0] == _line(peer, source, key, kind, exe)
                    for exe in _executables() if re.fullmatch(r"/[a-zA-Z0-9_./-]+", str(exe))),
                    "KEY_CONFLICT")
            if not related:
                if data and not data.endswith(b"\n"):
                    data += b"\n"
                data += line + b"\n"
        if rollback is not None and original != data:
            def undo():
                def restore(current):
                    _require(current == data, "KEY_CONFLICT")
                    return original
                _edit(restore, False)
        return data

    changed = _edit(append, True)
    if changed and undo is not None:
        rollback.callback(undo)
    return changed


def revoke(peer, waypipe_only=False):
    _identity(peer)
    _require(type(waypipe_only) is bool)

    def owned(row):
        match = re.fullmatch(
            rb'from="([0-9.]+)",restrict,(?:port-forwarding|command="DD_PEER_ID=[\w-]+ '
            rb'(/[A-Za-z0-9_./-]+/distributed-desktops) peer --stdio") '
            rb'(ssh-ed25519 [a-zA-Z0-9+/]{68}) distributed-desktops-[\w-]+', row)
        if not match:
            return False
        kind = "control" if match[2] else "waypipe"
        if kind == "control" and (waypipe_only or match[2].decode() not in map(str, _executables())):
            return False
        try:
            source = _source(match[1].decode())
            key = _public(match[3].decode())[0]
        except ValueError:
            return False
        return row == _line(peer, source, key, kind, (match[2] or b"").decode())

    def remove(data):
        return b"\n".join(row for row in data.split(b"\n") if not owned(row))

    return _edit(remove, False)


def control_source(peer):
    return control_binding(peer)[0]


def control_binding(peer, *, full=False):
    """Identify the exact managed source and control key for a temporary invitation."""
    _identity(peer)
    sources = set()
    shell_keys = []

    def inspect(contents):
        for row in contents.splitlines():
            if full and row.endswith((MARK + 'waypipe-' + peer).encode()):
                match = re.fullmatch(rb'from="([0-9.]+)",restrict,port-forwarding (ssh-ed25519 [a-zA-Z0-9+/]{68}) .+', row)
                _require(match, 'SOURCE_UNAVAILABLE')
                ip = _source(match[1].decode())
                key = _public(match[2].decode())[0]
                _require(row == _line(peer, ip, key, 'waypipe'), 'SOURCE_UNAVAILABLE')
                shell_keys.append((ip, fingerprint(key)))
            if not row.endswith((MARK + 'control-' + peer).encode()):
                continue
            match = re.fullmatch(rb'from="([0-9.]+)",restrict,command="[^"]+" (ssh-ed25519 [a-zA-Z0-9+/]{68}) .+', row)
            if match:
                ip = _source(match[1].decode())
                key = _public(match[2].decode())[0]
                if any(row == _line(peer, ip, key, 'control', exe) for exe in _executables()):
                    sources.add((ip, fingerprint(key)))
        return contents

    _edit(inspect, False)
    _require(len(sources) == 1, "SOURCE_UNAVAILABLE")
    binding = sources.pop()
    if full:
        _require(len(shell_keys) == 1 and shell_keys[0][0] == binding[0]
                 and shell_keys[0][1] != binding[1], 'SOURCE_UNAVAILABLE')
    return binding
