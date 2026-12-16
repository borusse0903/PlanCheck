import unittest
from catalog import *
from conflicts import distance


class Audit(unittest.TestCase):
    def test_arc(self):
        self.assertEqual(
            point(["c", [0, 0], [0, 2], [2, 2], [2, 0]]).tolist(), [1, 1.5]
        )

    def test_segment(self):
        self.assertEqual(
            distance(np.array([2, 0]), np.array([[0, 0]]), np.array([[1, 0]]))[0], 1
        )

    def test_turn(self):
        doc = fitz.open()
        a = doc.new_page(width=200, height=100)
        a.set_cropbox(fitz.Rect(10, 10, 190, 90))
        for angle in [0, 90, 180, 270]:
            a.set_rotation(angle)
            x = locatepoint([90, 40], a)
            self.assertTrue(np.allclose(x["normal"], [0.5, 0.5]))

    def test_isolation(self):
        b = b"0 0 m 1 1 l S\n2 2 m 3 3 l S\n"
        e = locate(
            b,
            dict(
                offsets=[[0, 0]], groups=[dict(rims=[], labels=[], ends=[], body=[1])]
            ),
        )
        self.assertEqual(min(e), b.index(b"2 2"))

    def test_mismatch(self):
        with self.assertRaises(AssertionError):
            locate(
                b"BT ET",
                dict(
                    offsets=[[0, 0]],
                    groups=[dict(rims=[], labels=[], ends=[], body=[0])],
                ),
            )


if __name__ == "__main__":
    unittest.main()
