"""Common random numbers: enemy luck is fixed by the game event, not by history.

A strategy must not be able to change future enemy draws by its own choices
(Meme timing, attack order, crit rolls), and a planner working on a reseeded
clone must not see the real world's future.
"""

import unittest
from math import inf

from encounter import Battle, read_build


def boss_now(seed=9, salt=0):
    x = Battle(read_build(), seed, record=True, salt=salt)
    return x


def fire_boss(x):
    """Make Asat's own turn due now with nothing else in the way, then resolve it."""
    x.king_times = (x.t,) + (inf,) * 6
    x.ig = 1e12
    x.fixed = x.extras = ()
    x.active = -1
    start = len(x.hit_log)
    x.clock()
    return [(r["move"], r["target"], r["delay"]) for r in x.hit_log[start:]]


class EnemyLuck(unittest.TestCase):
    def test_reproducible(self):
        self.assertEqual(fire_boss(boss_now()), fire_boss(boss_now()))

    def test_offensive_draws_do_not_move_enemy_luck(self):
        x, y = boss_now(), boss_now()
        for _ in range(50):
            y.random()
        self.assertEqual(fire_boss(x), fire_boss(y))

    def test_meme_timing_does_not_move_enemy_luck(self):
        x, y = boss_now(), boss_now()
        for s in (x, y):
            s.meme = (0, 1, 2, 3)
        x.step((-1, "meme 0", -1))
        self.assertGreater(x.hit_count, y.hit_count)
        rows_x, rows_y = fire_boss(x), fire_boss(y)
        self.assertTrue(rows_x)
        self.assertEqual(rows_x, rows_y)

    def test_successive_boss_turns_differ_by_key(self):
        x = boss_now()
        first = fire_boss(x)
        x.t += 1.0
        second = fire_boss(x)
        self.assertNotEqual(first, second)

    def test_reseed_hides_future_but_keeps_present(self):
        x = boss_now()
        truth = fire_boss(x.clone())
        seen = set()
        for salt in range(1, 13):
            y = x.clone().reseed(salt)
            self.assertEqual((y.hp, y.g, y.energy, y.t), (x.hp, x.g, x.energy, x.t))
            seen.add(tuple(fire_boss(y)) == tuple(truth))
        self.assertIn(False, seen)


if __name__ == "__main__":
    unittest.main()
