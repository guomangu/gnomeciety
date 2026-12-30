"""Bind a saved direction to an exact SSH peer. Never persist private keys."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess


def host_keys(address):
    path = Path.home() / '.ssh/known_hosts'
    result = subprocess.run(['/usr/bin/ssh-keygen', '-F', address, '-f', str(path)],
                            capture_output=True, timeout=4)
    if result.returncode:
        raise ValueError('UNKNOWN_HOST')
    rows = [line.split() for line in result.stdout.decode().splitlines()
            if line.strip() and not line.startswith('#')]
    if not rows or any(len(row) < 3 or row[0].startswith('@') for row in rows):
        raise ValueError('UNKNOWN_HOST')
    return sorted({(row[1], row[2]) for row in rows})


def binding(config, identity, side, incoming):
    if side == 'receive':
        if not incoming or not config.get('peer_permissions', {}).get(identity):
            raise ValueError('DENIED')
        target = incoming
    else:
        host = config['hosts'].get(identity)
        if not host or not host['permissions'] or host.get('wan_enabled'):
            raise ValueError('DENIED')
        target = (host['address'], host['interface'], host['user'], host['control_key'],
                  host_keys(host['address']))
    value = json.dumps([identity, side, target], separators=(',', ':')).encode()
    return hashlib.sha256(value).hexdigest()


def cache(profile):
    """Private XDG cache for the receiving portal's optional restore token."""
    if not re.fullmatch('[0-9a-f]{64}', profile):
        raise ValueError('INVALID_PROFILE')
    path = Path(os.getenv('XDG_CACHE_HOME') or Path.home() / '.cache')
    if not path.is_absolute():
        raise ValueError('INVALID_PROFILE')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    for component in ('distributed-desktops-input', profile):
        path /= component
        path.mkdir(mode=0o700, exist_ok=True)
        info = path.lstat()
        if info.st_uid != os.getuid() or info.st_mode != stat.S_IFDIR | 0o700:
            raise ValueError('DENIED')
    return path


def forget(profile):
    folder = cache(profile)
    engine = folder / 'lan-mouse'
    if not engine.exists() or engine.is_symlink():
        return
    (engine / 'remote-desktop.token').unlink(missing_ok=True)
