"""Launch environment, game frame pacing and Waypipe video negotiation."""
import re
import shutil
import subprocess

from .game_isolation import VIDEO_OPTIONS
from .shell_settings import settings

RATES = tuple(VIDEO_OPTIONS)


def preferences():
    config = settings()
    if config is None or not config.props.settings_schema.has_key("game-fps"):
        return 60
    fps = config.get_uint("game-fps")
    return fps if fps in RATES else 60


def is_game(app):
    name = app.casefold()
    return (name in ("steam.desktop", "com.valvesoftware.steam.desktop") or
            name.startswith("borderlands") or bool(re.fullmatch(r"steam[_-](app[_-])?\d+\.desktop", name)))


def video_available():
    try:
        p = subprocess.run(["waypipe", "--version"], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=2, text=True, check=False)
        return p.returncode == 0 and any(
            line.strip() == "video: true" for line in p.stdout.splitlines())
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return False


def prepare(request, *, application=False):
    if not video_available():
        raise ValueError("VIDEO_UNAVAILABLE")
    prepared = dict(request, game_video=True)
    # Pacing can add a MangoHud wrapper on older hosts. The generic isolated
    # mode must never request it, including when launching Steam itself.
    if not application and is_game(request["app"]):
        prepared["game_fps"] = preferences()
    return prepared


def video_args(request, reply):
    # Older companions report game_video=False for non-games, even on a
    # video-capable host. Always require the H.264 option from Waypipe.
    if (request.get("game_video") is not True or
            reply.get("video_supported", True) is not True or
            (is_game(request["app"]) and reply.get("game_video", True) is not True)):
        raise ValueError("VIDEO_UNAVAILABLE")
    return [VIDEO_OPTIONS[request.get("game_fps", 60)]]


_HUD_KEYS = ("MANGOHUD", "MANGOHUD_NEXT", "MANGOHUD_CONFIG", "MANGOHUD_CONFIGFILE", "MANGOHUD_PRESETSFILE")


def isolation_env_args() -> list[str]:
    # Fixed arguments only, including when redeem runs on an older host.
    return ["env", *(part for key in _HUD_KEYS for part in ("-u", key)), "DISABLE_MANGOHUD=1"]


def disable_mangohud(env: dict[str, str]) -> None:
    for key in _HUD_KEYS:
        env.pop(key, None)
    env["DISABLE_MANGOHUD"] = "1"
    # Preserve unrelated preloads and layers, including graphics drivers.
    for key, separator, pattern in (
        ("LD_PRELOAD", r"[: ]+", r"(?:.*/)?libMangoHud(?:_opengl|_dlsym|_next)?\.so(?:\.\d+)*"),
        ("VK_INSTANCE_LAYERS", ":", r"VK_LAYER_MANGOHUD_overlay(?:_x86(?:_64)?)?"),
    ):
        if key not in env:
            continue
        parts = re.split(separator, env[key])
        keep = [part for part in parts if not re.fullmatch(pattern, part, re.I)]
        if len(keep) != len(parts):
            if any(keep):
                env[key] = ":".join(keep)
            else:
                env.pop(key)


def limit(request, command, env):
    plain = request.get("without_mangohud") is True or env.get("DISABLE_MANGOHUD") == "1"
    if plain:
        disable_mangohud(env)
    fps = request.get("game_fps")
    if not is_game(request["app"]) or fps not in RATES:
        return command
    env["DXVK_FRAME_RATE"] = str(fps)
    env["VKD3D_FRAME_RATE"] = str(fps)
    overrides = [f"{key}.maxFrameRate = {fps}" for key in ("dxgi", "d3d9", "dxvk")]
    env["DXVK_CONFIG"] = "; ".join(filter(None, [env.get("DXVK_CONFIG"), *overrides]))
    # Avoid injecting libraries by hand. The local wrapper handles OpenGL and Vulkan.
    if plain:
        return command
    wrapper = shutil.which("mangohud")
    if wrapper:
        config = env.get("MANGOHUD_CONFIG", "")
        env["MANGOHUD_CONFIG"] = (config + "," if config else "no_display,") + f"fps_limit={fps}"
        return [wrapper, *command]
    return command
