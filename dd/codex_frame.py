"""One-shot XWayland adjustment, confined to one visible Codex window."""
import ctypes as c
import os
import re
import subprocess


class Hints(c.Structure):
    # XSizeHints from X11/Xutil.h. Aspect ratios are pairs of integers.
    _fields_ = [('flags', c.c_long)] + [(name, c.c_int) for name in
        'x y width height min_w min_h max_w max_h inc_w inc_h ax ay bx by base_w base_h gravity'.split()]


def prop(*args):
    return subprocess.check_output(['/usr/bin/xprop', *args], timeout=2,
                                   env=dict(os.environ, LC_ALL='C'), stderr=subprocess.DEVNULL)


def candidate():
    clients = re.findall(rb'0x[0-9a-f]+', prop('-root', '_NET_CLIENT_LIST'))
    if len(clients) > 128:
        return None
    found = []
    for xid in clients:
        try:
            data = prop('-id', xid.decode(), 'WM_CLASS', 'WM_STATE', '_NET_WM_STATE')
        except subprocess.CalledProcessError:
            continue
        if (b'/.config/Codex)", "Chatgpt"' in data and b'window state: Normal' in data
                and b'MAXIMIZED' not in data and b'FULLSCREEN' not in data):
            found.append(int(xid, 16))
    return found[0] if len(found) == 1 else None


def target(logical, width, height):
    displays = [(x, y, w, h) for name, x, y, w, h in logical if name.startswith('Meta-')]
    if len(displays) != 1:
        return None
    scale, rem = divmod(width, max(x+w for _, x, y, w, h in logical))
    if rem or not 1 <= scale <= 4 or height != scale * max(y+h for _, x, y, w, h in logical):
        return None
    x, y, w, h = displays[0]
    if w < 1280 or h < 720 or x < 0 or y < 0:
        return None
    return scale, (x+60)*scale, (y+60)*scale, (w-120)*scale, (h-120)*scale


def layout():
    from gi.repository import Gio
    name = 'org.gnome.Mutter.DisplayConfig'
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    _, monitors, logical, _ = bus.call_sync(name, '/' + name.replace('.', '/'), name,
        'GetCurrentState', None, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()
    modes = {spec[0]: (mode[1], mode[2]) for spec, choices, _ in monitors
             for mode in choices if mode[-1].get('is-current')}
    result = []
    for x, y, scale, transform, _, outputs, _ in logical:
        if len(outputs) != 1 or transform or outputs[0][0] not in modes:
            return []
        connector = outputs[0][0]
        w, h = modes[connector]
        result.append((connector, x, y, round(w/scale), round(h/scale)))
    return result


def fit():
    if not os.getenv('DISPLAY') or not os.access('/usr/bin/xprop', os.X_OK):
        return 'missing'
    window = candidate()
    if not window:
        return 'ambiguous'
    lib = c.CDLL('libX11.so.6')
    lib.XOpenDisplay.restype = c.c_void_p
    display = c.c_void_p(lib.XOpenDisplay(None))
    if not display:
        return 'missing'
    try:
        screen = lib.XDefaultScreen(display)
        rect = target(layout(), lib.XDisplayWidth(display, screen), lib.XDisplayHeight(display, screen))
        if not rect:
            return 'layout'
        scale, x, y, width, height = rect
        hints, supplied = Hints(), c.c_long()
        win = c.c_ulong(window)
        if (not lib.XGetWMNormalHints(display, win, c.byref(hints), c.byref(supplied))
                or not hints.flags & 16 or hints.flags & 32):
            return 'ambiguous'
        hints.min_w = min(hints.min_w, 580*scale)
        hints.min_h = min(hints.min_h, 580*scale)
        lib.XSetWMNormalHints(display, win, c.byref(hints))
        lib.XMoveResizeWindow(display, win, x, y, width, height)
        lib.XSync(display, 0)
        return 'requested'
    finally:
        lib.XCloseDisplay(display)
