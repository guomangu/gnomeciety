"""Bind a saved direction to an exact SSH peer. Never persist private keys."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess


TOKEN_FILES = ('remote-desktop.token', 'input-capture.token', 'remote-desktop.tmp', 'input-capture.tmp')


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


def _directory(profile=None):
    """Validate private per-profile storage before exposing it to the engine."""
    path = Path(os.getenv('XDG_CACHE_HOME') or Path.home() / '.cache')
    if not path.is_absolute():
        raise ValueError('INVALID_PROFILE')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    for component in ['distributed-desktops-input'] + ([profile] if profile else []):
        path /= component
        path.mkdir(mode=0o700, exist_ok=True)
        info = path.lstat()
        if info.st_uid != os.getuid() or info.st_mode != stat.S_IFDIR | 0o700:
            raise ValueError('DENIED')
    return path


def cache(profile):
    if not re.fullmatch('[0-9a-f]{64}', profile):
        raise ValueError('INVALID_PROFILE')
    folder = _directory(profile)
    engine = folder / 'lan-mouse'
    if engine.is_symlink() or (engine.exists() and not engine.is_dir()):
        raise ValueError('DENIED')
    if any((engine / name).is_symlink() for name in TOKEN_FILES):
        raise ValueError('DENIED')
    return folder


def forget(profile):
    if profile == 'all':
        for path in _directory().iterdir():
            if re.fullmatch('[0-9a-f]{64}', path.name) and not path.is_symlink() and path.is_dir():
                forget(path.name)
        return
    engine = cache(profile) / 'lan-mouse'
    for name in TOKEN_FILES:
        (engine / name).unlink(missing_ok=True)
