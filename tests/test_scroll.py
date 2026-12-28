"""Drive the actual ScrollSection handlers in GJS with no compositor or bus."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_menu import STUBS


class ScrollTests(unittest.TestCase):
    def exercise(self, scenario):
        source = Path(__file__).resolve().parents[1] / "extension/extension.js"
        body = "\n".join(line for line in source.read_text().splitlines()
                         if not line.startswith("import "))
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            script = Path(tmp) / "scroll.js"
            script.write_text(STUBS + body + FIXTURE + scenario)
            result = subprocess.run(["gjs", "-m", script], timeout=5, capture_output=True,
                                    text=True, env={"HOME": tmp, "PATH": "/usr/bin"})
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_wheel_and_touchpad(self):
        self.exercise("""
function wheel(direction, dx = 0, dy = 0) {
    return view['scroll-event'](view, {
        get_scroll_direction: () => Clutter.ScrollDirection[direction],
        get_scroll_delta: () => [dx, dy],
    });
}
check(wheel('UP') === Clutter.EVENT_PROPAGATE && adj.value === 0, 'outer menu at top');
check(wheel('DOWN') === Clutter.EVENT_STOP && adj.value >= 24, 'wheel down');
wheel('UP');
check(adj.value === 0, 'wheel up');
wheel('SMOOTH', 0, 0.5);
check(adj.value > 0, 'touchpad');
const saved = adj.value;
wheel('SMOOTH', 1, 0);
check(adj.value === saved, 'horizontal only');
adj.value = adj.upper - adj.page_size - 1;
wheel('DOWN');
check(adj.value === 900, 'lower edge');
check(wheel('DOWN') === Clutter.EVENT_PROPAGATE, 'outer menu at bottom');
adj.value = 1;
wheel('UP');
check(adj.value === 0, 'upper edge');
adj.upper = 75;
check(wheel('DOWN') === Clutter.EVENT_PROPAGATE && adj.value === 0, 'short list');
""")

    def test_hover_does_not_snap_clipped_edges(self):
        self.exercise("""
let event = null;
Clutter.EventType = {MOTION: 1, KEY_PRESS: 2};
Clutter.get_current_event = () => event;
// Smooth scrolling leaves the first and last visible rows partly clipped.
view['scroll-event'](view, {
    get_scroll_direction: () => Clutter.ScrollDirection.SMOOTH,
    get_scroll_delta: () => [0, 0.5],
});
const offset = adj.value;
check(offset > 0 && offset < 25, 'partial rows');
for (const index of [0, 4, 0, 4]) {
    event = index === 0 ? null : {type: () => Clutter.EventType.MOTION};
    rows[index].hover = true;
    rows[index].grab_key_focus();
    check(adj.value === offset, 'hover snapped to partial row ' + index);
    rows[index].hover = false;
}
// Some catalog-only rows do not advertise hover during focus changes.
event = null;
rows[4].grab_key_focus();
check(adj.value === offset, 'focus without keyboard changed position');
// A keyboard event can move focus under a stationary pointer.
event = {type: () => Clutter.EventType.KEY_PRESS, get_key_symbol: () => Clutter.KEY_Up};
rows[0].hover = true;
rows[0].grab_key_focus();
check(adj.value === 0, 'keyboard focus hidden by stationary pointer');
""")

    def test_focus_and_navigation(self):
        self.exercise("""
function key(name) {
    return view['key-press-event'](view, {get_key_symbol: () => Clutter['KEY_' + name]});
}
rows[1].reactive = false;
rows[2].can_focus = false;
rows[3].visible = false;
rows[0].grab_key_focus();
check(key('Down') === Clutter.EVENT_STOP && focused === 4, 'skip nonselectable');
key('Up');
check(focused === 0, 'previous');
key('End');
check(focused === 39 && adj.value === 900, 'last row visible');
key('Page_Up');
check(focused === 35 && adj.value === 875, 'previous page');
key('Page_Down');
check(focused === 39 && adj.value === 900, 'next page');
key('Home');
check(focused === 0 && adj.value === 0, 'first row visible');
check(key('Escape') === Clutter.EVENT_PROPAGATE, 'escape reaches parent');
Clutter.EventType = {KEY_PRESS: 2};
Clutter.get_current_event = () => ({type: () => Clutter.EventType.KEY_PRESS});
rows[17].grab_key_focus();
check(adj.value === 350, 'focus scrolls into view');
section.removeAll();
check(adj.value === 0 && section.rows.length === 0, 'reset');
""")

    def test_height_recalculated_on_mapping(self):
        self.exercise("""
check(view.style.includes('max-height: 250px'), 'scaled height');
monitor.height = 800;
view.mapped = true;
view['notify::mapped']();
check(view.style.includes('max-height: 100px'), 'resized height');
check(view.policy.join() === '0,1', 'vertical overflow');
""")


FIXTURE = """
function check(condition, detail) { if (!condition) throw Error(detail); }
const global = {stage: {}};
const monitor = {height: 2000};
Main.layoutManager = {primaryMonitor: monitor};
St.ThemeContext = {get_for_stage: () => ({scale_factor: 2})};
Object.assign(Clutter, {EVENT_STOP: true, EVENT_PROPAGATE: false,
    ScrollDirection: {UP: 0, DOWN: 1, LEFT: 2, RIGHT: 3, SMOOTH: 4}});
['Home', 'End', 'Page_Down', 'Page_Up', 'Down', 'Up', 'Escape'].forEach(
    (name, index) => Clutter['KEY_' + name] = 100 + index);
const section = new ScrollSection(0.25);
const view = section.actor;
const adj = view.vadjustment;
Object.assign(adj, {value: 0, lower: 0, upper: 1000, step_increment: 1,
    page_size: 100, page_increment: 100, clamp_page(top, bottom) {
        if (top < this.value) this.value = top;
        if (bottom > this.value + this.page_size) this.value = bottom - this.page_size;
    }});
let focused = null;
const rows = Array.from({length: 40}, (_, index) => {
    const row = new Item('Entry ' + index);
    Object.assign(row, {can_focus: true, reactive: true, visible: true, height: 25,
        get_allocation_box: () => ({y1: index * 25, y2: index * 25 + 25}),
        grab_key_focus() { focused = index; this['key-focus-in'](this); },
    });
    section.addMenuItem(row);
    return row;
});
"""
