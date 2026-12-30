"""SDL2 X11 probe for isolated-lab.sh. Only software buffers and virtual input."""
import ctypes as c
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dd import backend


def probe(*, native=False):
    sdl = c.CDLL("libSDL2-2.0.so.0")
    sdl.SDL_GetError.restype = c.c_char_p
    sdl.SDL_CreateWindow.restype = sdl.SDL_GetWindowSurface.restype = c.c_void_p
    if sdl.SDL_Init(32):  # SDL_INIT_VIDEO
        raise RuntimeError(sdl.SDL_GetError())
    try:
        window = c.c_void_p(sdl.SDL_CreateWindow(b"Lab", 0, 0, 640, 480, 0x1005))
        if not window or not sdl.SDL_GetWindowSurface(window):
            raise RuntimeError(sdl.SDL_GetError())
        sdl.SDL_UpdateWindowSurface(window)
        if sdl.SDL_SetRelativeMouseMode(1):
            raise RuntimeError(sdl.SDL_GetError())
        event = (c.c_int * 20)()
        sizes = []
        clicks = moves = 0
        # Do not start sending clicks while SDL is still creating the surface.
        (Path.home() / "sdl-ready").touch()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            while sdl.SDL_PollEvent(event):
                if event[0] == 0x400 and event[7:9] == ([5, 3] if native else [50, 30]):
                    moves += 1
                if event[0] == 0x401:
                    clicks += 1
                if event[0] == 0x200 and event[3] in (5, 6):
                    size = tuple(event[4:6])
                    if not sizes or size != sizes[-1]:
                        sizes.append(size)
            # Present real frames so KWin keeps committing new buffers.
            sdl.SDL_GetWindowSurface(window)
            sdl.SDL_UpdateWindowSurface(window)
            time.sleep(.015)
        print("SDL", sizes, clicks, moves, flush=True)
        if native and moves >= 4:
            print("NATIVE PASS", moves, flush=True)
        elif (sizes == [(1280, 720), (768, 1024), (1280, 720)] and clicks >= 2 and moves >= 6):
            print("LAB PASS", sizes, clicks, moves, flush=True)
    finally:
        sdl.SDL_Quit()


if __name__ == "__main__":
    if os.getenv("DD_TEST_HOME") != os.getenv("HOME") or not backend._waypipe_game_session():
        raise SystemExit("Use tests/isolated-lab.sh")
    with backend._game_geometry(os.environ.copy()) as initial:
        if initial != (1280, 720):
            raise RuntimeError(f"Unexpected initial mode {initial}")
        probe(native=sys.argv[1:] == ["--native"])
