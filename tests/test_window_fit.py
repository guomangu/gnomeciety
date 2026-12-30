"""Exercise Waypipe window placement in GJS without a compositor."""
from pathlib import Path
import subprocess
import unittest


class WindowFit(unittest.TestCase):
    def check_fit(self, scenario):
        source = Path(__file__).resolve().parents[1] / "extension/windowFit.js"
        code = source.read_text().replace("export function ", "function ")
        result = subprocess.run(["gjs", "-c", code + FIXTURE + scenario], timeout=5,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_preserve_and_clamp(self):
        self.check_fit("""
expect(fitFrame(rect(10, 30, 480, 320), work), null);
expect(fitFrame(rect(-15, 0, 480, 320), work), rect(0, 30, 480, 320));
expect(fitFrame(rect(960, 710, 480, 320), work), rect(520, 410, 480, 320));
const left = rect(-1600, -120, 1600, 900);
expect(fitFrame(rect(-1400, -110, 400, 300), left), null);
expect(fitFrame(rect(0, -250, 400, 300), left), rect(-400, -120, 400, 300));
""")

    def test_fit_and_restore(self):
        self.check_fit("""
const preferred = Object.freeze({width: 1920, height: 1080});
const small = fitFrame(rect(0, 30, 1920, 1080), work);
expect(small, rect(0, 30, 1000, 563));
expect(fitFrame(small, work, preferred), null);
const larger = rect(0, 30, 2560, 1440);
expect(fitFrame(small, larger), null);
expect(fitFrame(small, larger, preferred), rect(0, 30, 1920, 1080));
expect(fitFrame(rect(0, 30, 600, 1200), work), rect(0, 30, 350, 700));
""")

    def test_nested_compositor_owns_its_temporary_windowed_frame(self):
        self.check_fit("""
if (!managesOwnFrame({get_title: () => 'KDE Wayland Compositor WL-3'}) ||
    managesOwnFrame({get_title: () => 'Text Editor'}))
    throw Error('wrong resize policy');
""")

    def test_invalid_geometry(self):
        self.check_fit("""
const valid = rect(0, 0, 1200, 800);
for (const broken of [null, {}, rect(0, 0, 0, 10), rect(0, 0, 10, -1),
    rect(1.25, 0, 100, 100), rect(0, NaN, 100, 100),
    rect(0, 0, 100.5, 100), rect(0, 0, 100, Infinity)]) {
    expect(fitFrame(broken, work), null);
    expect(fitFrame(valid, broken), null);
}
expect(fitFrame(valid, work, {width: 0, height: 20}), null);
""")


FIXTURE = """
const rect = (x, y, width, height) => Object.freeze({x, y, width, height});
const work = rect(0, 30, 1000, 700);
function expect(actual, expected) {
    if (expected === null ? actual !== null :
        !actual || Object.keys(expected).some(k => expected[k] !== actual[k]))
        throw Error(JSON.stringify({expected, actual}));
}
"""
