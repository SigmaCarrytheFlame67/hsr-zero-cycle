"""Phase 1 from the build alone must match the video's on-screen damage."""
import unittest

import phase1_check as P


class Phase1MatchesVideo(unittest.TestCase):
    def test_every_phase1_hit_within_half_a_percent(self):
        for t, label, target, name, pred, video in P.rows():
            with self.subTest(t=t, hit=name):
                self.assertAlmostEqual(video / pred, 1.0, delta=0.005)

    def test_all_but_ult2_within_a_tenth_of_a_percent(self):
        # Ult 2 (1:12) runs 0.43% high: about 14 less Certified Banger held than the transcript has.
        for t, label, target, name, pred, video in P.rows():
            if label != "Phase 1 Ult 2":
                with self.subTest(t=t, hit=name):
                    self.assertAlmostEqual(video / pred, 1.0, delta=0.001)


if __name__ == "__main__":
    unittest.main()
