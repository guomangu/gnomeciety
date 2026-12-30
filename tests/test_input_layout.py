import unittest
from dd.input_layout import bounds, diagram, direction, DIRECTIONS


class Layout(unittest.TestCase):
    def test_each_side_and_mixed_monitors(self):
        for side in DIRECTIONS:
            local, (x, y, w, h) = diagram([(-768, -120, 768, 1024), (0, 0, 1920, 1080)],
                                          side, 480, 228)
            a, b, c, d = bounds(local)
            self.assertTrue(dict(left=x+w<a, right=x>a+c, top=y+h<b, bottom=y>b+d)[side])
            for left, top, width, height in local + [(x, y, w, h)]:
                self.assertTrue(0 <= left < left + width <= 480)
                self.assertTrue(0 <= top < top + height <= 228)
            self.assertAlmostEqual(local[0][2] / local[0][3], .75)

    def test_drag_selects_nearest_edge(self):
        for x, y, side in [(0, 100, 'left'), (490, 90, 'right'), (300, 0, 'top'), (220, 190, 'bottom')]:
            self.assertEqual(direction(x, y, 500, 200), side)
