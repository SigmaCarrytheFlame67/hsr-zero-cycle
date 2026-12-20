"""Phase 2 from the build alone must match every on-screen floating number and counter reading."""
import unittest

import phase2_check as P2


class Phase2MatchesVideo(unittest.TestCase):
    def test_every_phase2_hit_within_three_tenths_of_a_percent(self):
        for t, label, target, name, pred, video in P2.rows():
            with self.subTest(t=t, action=label, hit=name):
                self.assertAlmostEqual(video / pred, 1.0, delta=0.003)

    def test_every_regular_hit_within_a_tenth_of_a_percent(self):
        for t, label, target, name, pred, video in P2.rows():
            if "regular (" in name or "regular part" in name or "1st hit" in name:
                with self.subTest(t=t, action=label, hit=name):
                    self.assertAlmostEqual(video / pred, 1.0, delta=0.001)


if __name__ == "__main__":
    unittest.main()
