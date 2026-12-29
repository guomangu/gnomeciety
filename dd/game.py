"""Game-only frame pacing and Waypipe video negotiation."""
import re
import shutil
import subprocess

from .shell_settings import settings

RATES = (60, 90, 120)


def preferences():
    config = settings()
    if config is None or not config.props.settings_schema.has_key("game-fps"):
        return 60, True
    fps = config.get_uint("game-fps")
    return (fps if fps in RATES else 60), config.get_boolean("game-video")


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


def prepare(request):
    if not is_game(request["app"]):
        return request
    fps, video = preferences()
    return dict(request, game_fps=fps, game_video=video and video_available())


def video_args(request, reply):
    fps = request.get("game_fps")
    if (is_game(request["app"]) and fps in RATES and request.get("game_video") is True
            and reply.get("game_video") is True):
        # Bits per encoded frame. Non-DMABUF data travels separately.
        return ["--video=h264,bpf=" + str(60_000_000 // fps)]
    return []


def limit(request, command, env):
    if request.get("without_mangohud") is True:
        env.pop("MANGOHUD", None)
        env.pop("MANGOHUD_CONFIG", None)
    fps = request.get("game_fps")
    if not is_game(request["app"]) or fps not in RATES:
        return command
    env["DXVK_FRAME_RATE"] = str(fps)
    env["VKD3D_FRAME_RATE"] = str(fps)
    overrides = [f"{key}.maxFrameRate = {fps}" for key in ("dxgi", "d3d9", "dxvk")]
    env["DXVK_CONFIG"] = "; ".join(filter(None, [env.get("DXVK_CONFIG"), *overrides]))
    # Avoid injecting libraries by hand. The local wrapper handles OpenGL and Vulkan.
    if request.get("without_mangohud") is True:
        return command
    wrapper = shutil.which("mangohud")
    if wrapper:
        config = env.get("MANGOHUD_CONFIG", "")
        env["MANGOHUD_CONFIG"] = (config + "," if config else "no_display,") + f"fps_limit={fps}"
        return [wrapper, *command]
    return command
