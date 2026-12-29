"""Read-only process indicators for Steam app 49520. Never return process data."""
import os
from pathlib import Path
import re
import stat

_GAME = {"borderlands2", "borderlands2bin", "borderlands2.exe", "borderlands2.ex",
         "borderlands2.e", "borderlands2binary", "borderlands2.x86", "borderlands2.x86_64"}
_MARKERS = {b"SteamAppId=49520", b"SteamGameId=49520"}
_LIMIT = 65536


def _session(pid: Path, any_app=False) -> bool | None:
    try:
        with (pid / "environ").open("rb") as stream:
            data = stream.read(_LIMIT)
    except OSError:
        return None
    # Never match a partial value at the read boundary.
    fields = data.split(b"\0")[:-1]
    if any_app and any(re.fullmatch(rb"Steam(?:App|Game)Id=[1-9][0-9]*", field) for field in fields):
        return True
    if any(field in _MARKERS for field in fields):
        return True
    return None if len(data) == _LIMIT else False


def _names(pid: Path) -> set[str]:
    names = set()
    try:
        with (pid / "comm").open("rb") as stream:
            names.add(os.fsdecode(stream.read(256)).rstrip("\n").casefold())
    except OSError:
        pass
    try:
        names.add((pid / "exe").readlink().name.removesuffix(" (deleted)").casefold())
    except OSError:
        pass
    return names


def _program(pid: Path) -> str:
    # Wine may rename the main thread and expose only its loader via exe.
    # Check argv[0] alone on processes already carrying a game marker.
    try:
        with (pid / "cmdline").open("rb") as stream:
            program, end, _ = stream.read(4096).partition(b"\0")
    except OSError:
        return ""
    if not end:
        return ""
    return os.fsdecode(program).replace("\\", "/").rsplit("/", 1)[-1].casefold()


def probe(root: Path = Path("/proc"), *, any_app=False) -> dict[str, bool]:
    uid = os.getuid()
    try:
        entries = list(Path(root).iterdir())
    except OSError:
        return {}
    game = launcher = helper = session = False
    unknown = unknown_launcher = unknown_helper = False
    observed = False
    for pid in entries:
        if not pid.name.isdecimal():
            continue
        try:
            info = pid.lstat()
            if info.st_uid != uid or not stat.S_ISDIR(info.st_mode):
                continue
            try:
                with (pid / "stat").open("rb") as stream:
                    state = stream.read(1024).rpartition(b") ")[2][:1]
                if state in (b"Z", b"X", b"x"):
                    continue
            except FileNotFoundError:
                pass
        except OSError:
            continue
        names = _names(pid)
        linked = _session(pid, any_app)
        if linked is True and any_app:
            return {"game-session": True}
        if linked is True:
            names.add(_program(pid))
        if not names:
            continue
        observed = True
        is_game = bool(names & _GAME)
        game |= is_game
        is_launcher = "launcher.exe" in names
        is_helper = not is_game and not is_launcher
        helper |= is_helper and linked is True
        unknown_helper |= is_helper and linked is None
        unknown |= linked is None
        unknown_launcher |= is_launcher and linked is None
        session |= linked is True
        launcher |= is_launcher and linked is True
    if not observed:
        return {}
    result = {"game-executable": game}
    if not unknown or session:
        result["game-session"] = session
    if not unknown_helper or helper:
        result["game-helper"] = helper
    if not unknown_launcher or launcher:
        result["game-launcher"] = launcher
    return result
