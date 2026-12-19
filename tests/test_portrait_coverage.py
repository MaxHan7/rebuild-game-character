import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from portrait_coverage import audit, LEVELS


class Coverage(unittest.TestCase):
    def setUp(self):
        self.data = {"y": [10, 16, 21, 28, 31, 36],
                     "left": {k: {"skin": [11, 10]} for k in LEVELS},
                     "right": {k: {"skin": [39, 40]} for k in LEVELS}}

    def test_outward_sign_per_side(self):
        r = audit(self.data)
        self.assertEqual(r["coverage"], "complete")
        for side in ("left", "right"):
            self.assertEqual(r["levels"][side]["mouth"]["skin"]["outward_px"], 1)

    def test_jaw_only_cannot_clear_cheek(self):
        for side in ("left", "right"):
            for name in ("eye", "cheek", "nose"):
                del self.data[side][name]
        r = audit(self.data)
        self.assertEqual(r["coverage"], "incomplete")
        self.assertEqual(len(r["missing"]), 6)

    def test_occluded_not_missing_or_interpolated(self):
        self.data["left"]["cheek"] = {"skin": None, "hair": [12, 16]}
        self.data["left"]["nose"]["hair"] = [12, 16]
        r = audit(self.data)
        self.assertEqual(r["coverage"], "limited")
        self.assertEqual(r["occluded"], ["left.cheek.skin"])
        nose = r["levels"]["left"]["nose"]
        self.assertNotIn("chords_px", nose["skin"])
        self.assertEqual(nose["hair"]["chords_px"], [5, 5])
        self.assertEqual(nose["hair"]["outward_px"], -4)

    def test_neck_cannot_replace_jaw(self):
        self.data["right"]["jaw"] = {"neck": [22, 25]}
        r = audit(self.data)
        self.assertEqual(r["missing"], ["right.jaw.skin"])
        self.assertNotIn("chords_px", r["levels"]["right"]["chin"]["skin"])

    def test_invalid_rows(self):
        for bad in ([2, 3, 4, 4, 7, 8], [1, 2], [1, 2, 3, 4, 5, float("nan")]):
            with self.assertRaises(ValueError):
                audit(dict(self.data, y=bad))

    def test_invalid_pairs(self):
        for bad in ([False, 1], [None, 2], [0, float("inf")], [1], "22"):
            self.data["left"]["eye"]["skin"] = bad
            with self.assertRaises(ValueError):
                audit(self.data)
