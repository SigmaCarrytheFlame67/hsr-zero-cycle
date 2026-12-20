"""Pearl opening set timing and branch compression regression tests."""

import unittest
from dataclasses import replace
from itertools import product

import hos
from hos_tune import BEST_BASE, FILMED


def pearl(speed, eagle=False, von=False):
    return hos.Build(
        speed=(185.7, 211.74, speed, 172.62),
        pearl_eagle=eagle,
        pearl_vonwacq=von,
    )


class PearlSets(unittest.TestCase):
    def test_eagle_clamp_and_reset(self):
        for speed in (166.9, 172.84):
            b = pearl(speed, True)
            z = hos.opening(b, hos.FILM, FILMED)
            y1 = 11000 / b.speed[hos.Y]
            self.assertAlmostEqual(z.due[hos.P], y1 + 10500 / speed)
            self.assertAlmostEqual(z.pe, 50 * b.rates[1] + 10)
            self.assertEqual(sum("Pearl EBA" in line for line in z.log), 1)
            actions = [line.split()[1] for line in z.log]
            self.assertLess(
                actions.index("Pearl", actions.index("Pearl") + 1), actions.index("Gaze")
            )

    def test_eagle_unclamped(self):
        b = pearl(166.9, True)
        rolls = replace(hos.FILM, add=(10, 5, 10, 5))
        z = hos.opening(b, rolls, FILMED)
        self.assertLess(10500 / b.speed[hos.Y], 8500 / b.speed[hos.P])
        self.assertAlmostEqual(z.due[hos.P], 19000 / 166.9)

    def test_vonwacq_first_action_and_ult(self):
        for speed, eagle in product((166.9, 172.84), (False, True)):
            b = pearl(speed, eagle, True)
            self.assertAlmostEqual(b.rates[1], 1 + hos.ROPE + 0.05)
            z = hos.opening(b, hos.FILM, FILMED)
            self.assertIn("Pearl EBA", z.log[2])
            self.assertLess(b.pearl_open, hos.M)
            self.assertAlmostEqual(b.pearl_open, 6000 / speed)
            self.assertAlmostEqual(z.due[hos.P], (17000 - 2500 * eagle) / speed)
            self.assertAlmostEqual(z.pe, 20 * b.rates[1] + 10)
            self.assertEqual(sum("Pearl EBA" in line for line in z.log), 1)
            # The earlier EBA charges her in time for U1 even at a low start.
            low = replace(b, pearl_start=45)
            self.assertIsNotNone(hos.opening(low, hos.FILM, FILMED))
            self.assertIsNone(hos.opening(replace(low, pearl_vonwacq=False), hos.FILM, FILMED))

    def test_eagle_requires_ult(self):
        b = pearl(172.84, True)
        hold = hos.Plan("basic", "basic", None)
        z = hos.opening(b, hos.FILM, hold)
        self.assertAlmostEqual(z.due[hos.P], 11000 / 172.84)
        self.assertFalse(any("Pearl EBA" in line for line in z.log))

    def test_compression(self):
        for speed, sets in product((166.9, 172.84), ((True, False), (False, True), (True, True))):
            with self.subTest(speed=speed, sets=sets):
                b = pearl(speed, *sets)
                candidates = [FILMED, BEST_BASE, hos.Plan("skill Pearl", "basic", None)]
                grouped = hos.search(b, candidates=candidates)
                raw = hos.search(b, candidates=candidates, merge=False)
                for x, y in zip(grouped, raw):
                    self.assertEqual((x.plan, x.hits, x.total), (y.plan, y.hits, 2048))
                    self.assertAlmostEqual(x.mean, y.mean)


if __name__ == "__main__":
    unittest.main()
