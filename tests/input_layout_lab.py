"""Exercise the staged GTK placement window on a private display."""
import os
import sys
from pathlib import Path
from unittest.mock import patch
import gi

gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib

sys.path.insert(0, str(Path('build/usr/libexec/distributed-desktops').resolve()))
from dd import input_layout as layout


def widgets(root):
    yield root
    child = root.get_first_child()
    while child:
        yield from widgets(child)
        child = child.get_next_sibling()


def exercise():
    win = Gtk.Application.get_default().get_active_window()
    controls = [w for w in widgets(win) if isinstance(w, Gtk.Button)]
    positions = [w for w in controls if isinstance(w, Gtk.ToggleButton)]
    assert len(positions) == 4
    assert positions[1].get_active()
    positions[0].set_active(True)
    assert not positions[1].get_active()
    confirm = next(w for w in controls if w.has_css_class('suggested-action'))
    assert confirm.get_sensitive()
    option = next(w for w in widgets(win) if isinstance(w, Gtk.CheckButton))
    assert not option.get_active()
    option.set_active(True)
    confirm.emit('clicked')
    return False


with patch.object(layout.core, 'config', return_value={'hosts': {
        'lab': {'name': 'Acer', 'permissions': ['catalog.list']}}}):
    GLib.timeout_add(1200, exercise)
    sys.exit(layout.choose('lab', 'right'))
