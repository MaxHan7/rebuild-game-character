"""Small projected squares exercise the signed edge measurement without a renderer."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import silhouette_check as curve


class Silhouette(unittest.TestCase):
    square = [[0, 0], [10, 0], [10, 10], [0, 10]]
    edges = curve.edges([[0, 1, 2], [0, 2, 3]])

    def test_signed_outward_normals(self):
        for x, side, expected in [(8, 1, 2), (12, 1, -2), (2, -1, 2), (-2, -1, -2)]:
            guide = [[x, 2], [x, 5], [x, 8]]
            result = curve.measure(self.square, self.edges, guide, curve.arc_normals(guide, side))
            np.testing.assert_allclose(result, [expected] * 3)

    def test_outermost_out_of_range_is_missing(self):
        # At y=5 the internal diagonal is in range. The true rim is too far away.
        guide = [[5, 5], [5, 6]]
        normal = curve.arc_normals(guide)
        result = curve.measure(self.square, self.edges, guide, normal, radius=4)
        self.assertTrue(np.isnan(result).all())
        with self.assertRaises(ValueError):
            curve.summary(result)
        guide = [[5, 5], [5, 12]]
        summary = curve.summary(curve.measure(self.square, self.edges, guide, normal, radius=5))
        self.assertEqual(summary, dict(valid=1, missing=1, mean_abs_px=5, worst_abs_px=5,
                                       signed_px=[5, None]))

    def test_malformed_geometry(self):
        for guide in ([[1, 1], [1, 1]], [[0, 0], [1, 0], [0, 0]]):
            with self.assertRaises(ValueError):
                curve.arc_normals(guide)
        for bad in ([[-1, 0]], [[0, 4]], [[1, 1, 0]], [[1.5, 2.5]]):
            with self.assertRaises(ValueError):
                curve.measure(self.square, np.asarray(bad), [[8, 1]], [[1, 0]])


if __name__ == '__main__':
    unittest.main()
