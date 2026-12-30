"""Position an input-only computer beside the current GNOME desktop."""
import gettext
import math
from pathlib import Path
from . import core, input_share

DIRECTIONS = ('left', 'right', 'top', 'bottom')


def bounds(rects):
    left = min(x for x, y, w, h in rects)
    top = min(y for x, y, w, h in rects)
    return left, top, max(x + w for x, y, w, h in rects) - left, max(y + h for x, y, w, h in rects) - top


def diagram(rects, side, width, height):
    """Reserve one schematic remote tile, preserve all local aspect ratios."""
    x, y, w, h = bounds(rects)
    horizontal = side in ('left', 'right')
    rw, rh, gap = 120, 76, 24
    scale = min(max(1, width - 28 - (rw + gap if horizontal else 0)) / w,
                max(1, height - 20 - (0 if horizontal else rh + gap)) / h)
    dx = (width - w * scale) / 2
    dy = (height - h * scale) / 2
    if horizontal:
        dx += (rw + gap) / 2 * (1 if side == 'left' else -1)
        rx = dx - rw - gap if side == 'left' else dx + w * scale + gap
        ry = (height - rh) / 2
    else:
        dy += (rh + gap) / 2 * (1 if side == 'top' else -1)
        rx = (width - rw) / 2
        ry = dy - rh - gap if side == 'top' else dy + h * scale + gap
    local = [(dx + (a-x)*scale, dy + (b-y)*scale, c*scale, d*scale) for a,b,c,d in rects]
    return local, (rx, ry, rw, rh)


def direction(x, y, width, height):
    dx, dy = x / width - .5, y / height - .5
    if abs(dx) >= abs(dy):
        return 'left' if dx < 0 else 'right'
    return 'top' if dy < 0 else 'bottom'


def choose(identity, initial):
    import gi
    gi.require_version('Gtk', '4.0')
    gi.require_version('PangoCairo', '1.0')
    gi.require_foreign('cairo')
    from gi.repository import Gtk, Gio, Gdk, Pango, PangoCairo
    host = core.config()['hosts'].get(identity)
    if not host or host.get('wan_enabled') or not host['permissions']:
        raise ValueError('DENIED')
    locale = Path(__file__).resolve().parents[1] / 'locale'
    _ = gettext.translation('distributed-desktops', localedir=locale, fallback=True).gettext
    app = Gtk.Application(application_id='org.example.DistributedDesktops1.Layout',
                          flags=Gio.ApplicationFlags.NON_UNIQUE)
    chosen = []

    def activate(application):
        win = Gtk.ApplicationWindow(application=application, title=_('Clavier et souris'))
        win.set_default_size(540, -1)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                      margin_start=24, margin_end=24, margin_top=20, margin_bottom=20)
        win.set_child(box)
        def label(text, style=None):
            widget = Gtk.Label(label=text, xalign=0, wrap=True, max_width_chars=60)
            if style:
                widget.add_css_class(style)
            box.append(widget)
            return widget
        label(_('Placer le poste distant'), 'title-2')
        label(_('Déplacez la tuile verte ou choisissez le côté où se trouve son écran. Seuls le clavier et la souris passent le bord.'))
        area = Gtk.DrawingArea(content_width=370, content_height=228, hexpand=True)
        box.append(area)
        monitors = Gdk.Display.get_default().get_monitors()
        side = initial if initial in DIRECTIONS else 'right'
        drag = None
        def draw(widget, cr, width, height):
            rects = []
            for monitor in monitors:
                g = monitor.get_geometry()
                if g.width > 0 and g.height > 0:
                    rects.append((g.x, g.y, g.width, g.height))
            if not rects:
                return
            local, remote = diagram(rects, side, width, height)
            def tile(rect, text, color):
                x, y, w, h = rect
                cr.set_source_rgb(*color)
                r = max(0, min(9, (w-4)/2, (h-4)/2))
                cr.new_sub_path()
                for index, (cx, cy) in enumerate(((x+w-r-2, y+r+2), (x+w-r-2, y+h-r-2),
                                                   (x+r+2, y+h-r-2), (x+r+2, y+r+2))):
                    cr.arc(cx, cy, r, (index-1)*math.pi/2, index*math.pi/2)
                cr.close_path()
                cr.fill()
                if w < 26 or h < 22:
                    return
                layout = widget.create_pango_layout(text)
                layout.set_width(int(w-14)*Pango.SCALE)
                layout.set_ellipsize(Pango.EllipsizeMode.END)
                layout.set_alignment(Pango.Alignment.CENTER)
                cr.set_source_rgb(1, 1, 1)
                cr.move_to(x+7, y+(h-layout.get_pixel_size()[1])/2)
                PangoCairo.show_layout(cr, layout)
            for i, rect in enumerate(local, 1):
                tile(rect, _('Ici') + (f' · {i}' if len(local) > 1 else ''), (.16, .31, .55))
            tile(remote, host['name'], (.03, .43, .32))
            x, y, w, h = remote
            angle = {'left': math.pi, 'right': 0, 'top': -math.pi/2, 'bottom': math.pi/2}[side]
            cr.save()
            cr.translate(x+w/2 - math.cos(angle)*(w/2+12), y+h/2 - math.sin(angle)*(h/2+12))
            cr.rotate(angle)
            cr.set_source_rgb(.08, .57, .43)
            cr.set_line_width(2.5)
            cr.move_to(-8, 0)
            cr.line_to(8, 0)
            cr.move_to(2, -6)
            cr.line_to(8, 0)
            cr.line_to(2, 6)
            cr.stroke()
            cr.restore()
        area.set_draw_func(draw)
        signal = monitors.connect('items-changed', lambda *_: area.queue_draw())
        win.connect('unrealize', lambda *_: monitors.disconnect(signal))
        row = Gtk.Box(homogeneous=True)
        row.add_css_class('linked')
        box.append(row)
        buttons = {}
        def changed(btn, key):
            nonlocal side
            if btn.get_active():
                side = key
                area.queue_draw()
        for key, text in zip(DIRECTIONS, [_('← Gauche'), _('Droite →'), _('↑ Haut'), _('↓ Bas')]):
            btn = Gtk.ToggleButton(label=text)
            if buttons:
                btn.set_group(buttons['left'])
            btn.connect('toggled', changed, key)
            buttons[key] = btn
            row.append(btn)
        buttons[side].set_active(True)
        gesture = Gtk.GestureDrag()
        def begin(_gesture, x, y):
            nonlocal drag
            drag = (x, y)
        def move(_gesture, dx, dy):
            if drag and area.get_width() and area.get_height():
                buttons[direction(drag[0]+dx, drag[1]+dy, area.get_width(), area.get_height())].set_active(True)
        gesture.connect('drag-begin', begin)
        gesture.connect('drag-update', move)
        area.add_controller(gesture)
        area.set_cursor_from_name('grab')
        note = label(_('Le poste associé démarre la réception automatiquement. GNOME peut demander une autorisation.'))
        label(_('Retour · Ctrl + Alt + Maj + Super gauches'), 'dim-label')
        startup = Gtk.CheckButton(label=_('Lancer aussi ce partage à l’ouverture de session'))
        box.append(startup)
        actions = Gtk.Box(spacing=10, halign=Gtk.Align.END)
        box.append(actions)
        cancel = Gtk.Button(label=_('Annuler'))
        confirm = Gtk.Button(label=_('Démarrer le partage'))
        confirm.add_css_class('suggested-action')
        actions.append(cancel)
        actions.append(confirm)
        def submit(*_args):
            chosen.append(side + (' startup' if startup.get_active() else ''))
            win.close()
        cancel.connect('clicked', lambda *_: win.close())
        confirm.connect('clicked', submit)
        win.present()
        try:
            input_share.check_engine()
        except (ValueError, OSError):
            confirm.set_sensitive(False)
            note.set_text(_('Moteur indisponible. Vérifiez le RPM Ordinateurs et Bubblewrap sur les deux postes.'))
            note.add_css_class('error')
    app.connect('activate', activate)
    result = app.run([])
    if chosen:
        print(chosen[0], flush=True)
    return result
