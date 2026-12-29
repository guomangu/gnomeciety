"""Opt-in synchronization of the four video settings in the default Proton prefix."""
import os
from pathlib import Path
import re
import stat
import tempfile

from .shell_settings import settings

PREFIX = Path('.local/share/Steam/steamapps/compatdata/49520/pfx/drive_c/users/steamuser/Documents')
CONFIG = Path('My games/Borderlands 2/WillowGame/Config/WillowEngine.ini')
MODES = {'game-720p': (1280, 720, False), 'game-1080p': (1920, 1080, True)}


def update(raw, mode):
    width, height, fullscreen = MODES[mode]
    sections = list(re.finditer(rb'(?ms)^\[SystemSettings\]\r?\n.*?(?=^\[|\Z)', raw))
    if len(sections) != 1:
        raise ValueError('GAME_CONFIG_INVALID')
    section, = sections
    body = section[0]
    for key, value in ((b'ResX', width), (b'ResY', height), (b'Fullscreen', fullscreen),
                       (b'WindowedFullscreen', False)):
        body, count = re.subn(rb'(?m)^' + key + rb'=\w+(?=\r?$)',
                              key + b'=' + str(value).encode('ascii'), body)
        if count != 1:
            raise ValueError('GAME_CONFIG_INVALID')
    return raw[:section.start()] + body + raw[section.end():]


def apply(mode):
    if mode not in MODES or os.getenv('DD_SIMULATE') == '1':
        return
    config = settings()
    if (not config or not config.props.settings_schema.has_key('sync-game-display')
            or not config.get_boolean('sync-game-display')):
        return
    save(Path.home(), mode)


def save(home, mode):
    path = home / PREFIX / CONFIG
    if not path.exists():
        return
    if path.resolve() != path or path.stat().st_uid != os.getuid():
        raise ValueError('GAME_CONFIG_INVALID')
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > 2**20:
        raise ValueError('GAME_CONFIG_INVALID')
    raw = path.read_bytes()
    updated = update(raw, mode)
    if raw == updated:
        return
    folder = home / '.local/state/distributed-desktops'
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    if folder.resolve() != folder or folder.stat().st_uid != os.getuid():
        raise ValueError('GAME_CONFIG_INVALID')
    backup = folder / 'WillowEngine-before-profiles.ini.bak'
    if not backup.exists():
        with backup.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(raw)
    if backup.is_symlink() or not backup.is_file() or not backup.stat().st_size:
        raise ValueError('GAME_CONFIG_INVALID')
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(updated)
        os.fchmod(tmp.fileno(), stat.S_IMODE(info.st_mode) & 0o777)
    try:
        if path.lstat().st_ino != info.st_ino or path.read_bytes() != raw:
            raise ValueError('GAME_CONFIG_INVALID')
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
