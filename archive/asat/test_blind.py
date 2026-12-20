import unittest

import audit
import blind
from encounter import NAMES, SW, YG, Battle, P, read_build, speeds, variant


class FullSearch(unittest.TestCase):
    def test_fixed_build(self):
        b = read_build()
        self.assertEqual(speeds(b, "sheet"), (185, 211, 172, 172))
        x = Battle(variant(b, "eagle"), 0)
        self.assertAlmostEqual(x.speed[P], 166.06)
        self.assertTrue(x.pearl_eagle)
        self.assertFalse(x.pearl_dreamlit)
        self.assertEqual(b["units"][P]["cavern"], "Dreamlit Actor")

    def test_hit_unlocks_and_streams(self):
        x = Battle(read_build(), 5, record=True)
        x.energy = (0, 170, 170, 0)
        y = x.clone()
        for _ in range(15):
            y.random()
        self.assertEqual(x.single(range(4)), y.single(range(4)))
        x.hit((P,), 10, 0, "test")
        y.hit((P,), 10, 0, "test")
        self.assertEqual(x.g, y.g)
        self.assertTrue(x.hit_log[0]["unlocked"])
        self.assertIn((P, "ult", SW), x.menu())
        self.assertNotIn((YG, "ult", -1), x.menu())
        self.assertNotEqual(x.rng.getstate(), y.rng.getstate())

    def test_incomplete_and_illegal(self):
        r = blind.search(limit=1)
        self.assertEqual(r["status"], "INCOMPLETE")
        self.assertTrue(r["verified"])
        self.assertEqual(r["states"], 1)
        with self.assertRaisesRegex(RuntimeError, "Illegal decision"):
            blind.replay(read_build(), 5, YG, [(YG, "ult", -1)])

    def test_boundary(self):
        x = Battle(read_build(), 5)
        x.phase = 4
        x.t = x.deadline
        self.assertFalse(blind.victory(x))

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
