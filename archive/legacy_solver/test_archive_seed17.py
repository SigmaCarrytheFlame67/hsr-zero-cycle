"""ARCHIVED pre-tie-fix diagnostic. Not a regression test.

Seed 17 cleared only because exact float comparison gave Aha priority over
Pearl at 69.767442 AV. With the slot-order tie rule this expectation is
expected to fail. Keep it to study the divergence, never to drive the engine.
Run explicitly with:  HSR_ARCHIVE=1 python -m unittest test_archive_seed17
"""

import os
import unittest

import audit
import blind
from encounter import NAMES, YG, P


@unittest.skipUnless(os.environ.get("HSR_ARCHIVE") == "1", "archived pre-fix seed-17 claim")
class ArchivedSeed17(unittest.TestCase):
    def test_reproducible_example(self):
        r = blind.search(seed=17, width=12, seconds=120)
        self.assertEqual(r["status"], "MODEL_CLEAR")
        self.assertTrue(r["verified"])
        self.assertEqual([p for _, p in r["transitions"]], [2, 3, 4])
        self.assertLess(r["elapsed_av"], 300)
        self.assertEqual(r["remaining"], 0)
        self.assertEqual(r["gaze_targets"], [NAMES[P], NAMES[YG]])
        checks = audit.run(r)
        self.assertEqual(checks["target_successes"], 3)
        self.assertEqual(checks["target_combinations"], 16)
        self.assertTrue(
            any(row["result"]["status"] == "blocked" for row in checks["remove_one_hit_energy"])
        )


if __name__ == "__main__":
    unittest.main()
