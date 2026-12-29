"""Replay the Dell layout in logical pixels without a graphical session."""
from pathlib import Path
import subprocess
import tempfile
import unittest


class RecoveryGeometry(unittest.TestCase):
    def check_geometry(self, scenario):
        module = Path(__file__).resolve().parents[1] / "extension/recoveryGeometry.js"
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            script = Path(tmp) / "check.js"
            script.write_text(f"import {{recoveryGeometry as recover}} from '{module.as_uri()}';\n" +
                              FIXTURE + scenario)
            result = subprocess.run(["gjs", "-m", script], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_hidden_right_controls(self):
        self.check_geometry("""
const fitted = recover(frame, screens);
check(fitted?.index === 1 && fitted.x === 1920 && fitted.y === 344, 'wrong destination');
check(fitted.width === 1246 && fitted.height === 736, 'only height should shrink');
check(recover(fitted, screens) === null, 'repeated adjustment');
check(recover(frame, screens, 0)?.index === 0, 'explicit target ignored');
check(recover(frame, screens, 99)?.index === 1, 'invalid target');
""")

    def test_drop_fits_work_area_without_distorting_other_axis(self):
        self.check_geometry("""
for (const y of [301,312,400]) {
    const tall = {x:1950,y,width:1200,height:900};
    check(recover(tall, screens) === null, 'unrequested fit');
    const fixed = recover(tall, screens, 1);
    check(fixed?.y === 344 && fixed.height === 736 && fixed.x === 1950 && fixed.width === 1200,
          'panel or bottom edge');
    check(recover(fixed, screens, 1) === null, 'second configure');
}
const wide = recover({x:1950,y:400,width:1450,height:500}, screens, 1);
check(wide?.x === 1920 && wide.width === 1366 && wide.height === 500, 'right edge');
const low = recover({x:1950,y:700,width:800,height:500}, screens, 1);
check(low?.y === 580 && low.height === 500, 'move without shrink');
check(recover({...frame, y: 400, height: 600}, screens, 1) === null, 'intentional span');
""")

    def test_virtual_left_and_negative_coordinates(self):
        self.check_geometry("""
const left = {...remote, x: -1366, area: {...remote.area, x: -1366}};
const fitted = recover({...frame, x: -812, height: 650}, [left, physical]);
check(fitted?.index === 1 && fitted.x + fitted.width <= 0, 'hidden left controls');
check(fitted.y >= 344 && fitted.height === 650 && fitted.width === 1246, 'unneeded resize');
""")

    def test_preserve_visible_spans_and_unrelated_windows(self):
        self.check_geometry("""
check(recover({...frame, y: 400, height: 600}, screens) === null, 'visible overlap');
check(recover(frame, [physical, {...remote, virtual: false}]) === null, 'physical pair');
check(recover({...frame, height: 70}, screens) === null, 'no virtual intersection');
check(recover({...frame, width: 0}, screens) === null, 'invalid frame');
check(recover(frame, []) === null, 'no displays');
""")


FIXTURE = """
function check(ok, message) { if (!ok) throw new Error(message); }
const physical = {index: 0, virtual: false, x: 0, y: 0, width: 1920, height: 1080,
                  area: {x: 0, y: 0, width: 1920, height: 1080}};
const remote = {index: 1, virtual: true, x: 1920, y: 312, width: 1366, height: 768,
                area: {x: 1920, y: 344, width: 1366, height: 736}};
const screens = [physical, remote];
const frame = {x: 1486, y: 216, width: 1246, height: 788};
"""
