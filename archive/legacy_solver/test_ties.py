"""Deterministic turn-order regression tests for Battle.clock.

These tests do not search and do not depend on a particular seed finding a
clear. Each one builds a fresh Battle, silences the enemy clocks and the
scheduled Instant, then sets gauges and speeds directly so that exactly one
ordering question is being asked.

Rules under test (see encounter.Battle.clock):
  * Ally ties within EPS AV are broken by slot order SW, YG, Pearl, Aha.
  * Enemy clocks within EPS of an ally win; then the scheduled Instant; then allies.

Slot order and enemy/Instant priority are MODEL ASSUMPTIONS. They have not
been confirmed against the game. Tests asserting them are named *_assumed so
they are easy to find and change once the real priority is known.
"""

import unittest
from math import inf

from encounter import EPS, WAIT, Battle, A, P, SW, YG, put, read_build

SHEET = (185.0, 211.0, 172.0, 172.0)


def quiet(speed=SHEET, g=(9000.0, 9000.0, 9000.0, 9000.0)):
    """A Battle with no enemy clock and no scheduled Instant due before 300 AV."""
    x = Battle(read_build(), 5)
    x.king_times = (inf,) * 7
    x.ig = 1e12
    x.fixed = ()
    x.extras = ()
    x.active = -1
    x.bonus = False
    x.speed = tuple(float(v) for v in speed)
    x.g = tuple(float(v) for v in g)
    return x


def finish_turn(x):
    """Stand-in for the active ally completing an ordinary action."""
    x.g = put(x.g, x.active, 10000.0)
    x.active = -1


def old_pick(x):
    """Pre-fix rule: exact floating-point minimum. Kept only as a diagnostic."""
    dt_all = tuple(g / v for g, v in zip(x.g, x.speed))
    return dt_all.index(min(dt_all))


class AllyTies(unittest.TestCase):
    def test_exact_tie_uses_slot_order_assumed(self):
        x = quiet(g=(9000, 9000, 3000, 3000))
        x.clock()
        self.assertEqual(x.active, P)
        self.assertEqual(x.g[A], 0.0)

    def test_second_tied_ally_acts_next_at_same_av(self):
        x = quiet(g=(9000, 9000, 3000, 3000))
        x.clock()
        t = x.t
        finish_turn(x)
        x.clock()
        self.assertEqual(x.active, A)
        self.assertAlmostEqual(x.t, t, delta=EPS)

    def test_roundoff_does_not_change_winner(self):
        # The same 3000 gauge reached by two arithmetic paths differs by ulps.
        drift = (0.1 + 0.2) * 10000
        self.assertNotEqual(drift, 3000.0)
        for gp, ga in ((drift, 3000.0), (3000.0, drift)):
            with self.subTest(pearl=gp, aha=ga):
                x = quiet(g=(9000, 9000, gp, ga))
                x.clock()
                self.assertEqual(x.active, P)

    def test_sub_eps_gauge_offset_is_a_tie(self):
        x = quiet(g=(9000, 9000, 3000 + 1e-9, 3000))
        x.clock()
        self.assertEqual(x.active, P)

    def test_legitimate_fractional_speed_difference(self):
        # 172.5 vs 172.0 SPD at 3000 gauge: about 0.05 AV apart.
        x = quiet(speed=(185, 211, 172.0, 172.5), g=(9000, 9000, 3000, 3000))
        x.clock()
        self.assertEqual(x.active, A)
        self.assertGreater(x.g[P], 0.0)

    def test_difference_just_above_eps_is_respected(self):
        x = quiet(g=(9000, 9000, 3000, 3000 - 172 * 1e-6))
        x.clock()
        self.assertEqual(x.active, A)


class OldRuleDiagnostic(unittest.TestCase):
    """Preserved failure: exact comparison flips with the direction of roundoff.

    The seed-17 route hit this at 69.767442 AV (Aha first) and later (Pearl
    first). The fixed clock gives the same answer for both directions.
    """

    def test_exact_comparison_was_inconsistent(self):
        drift = (0.1 + 0.2) * 10000
        a = quiet(g=(9000, 9000, drift, 3000.0))
        b = quiet(g=(9000, 9000, 3000.0, drift))
        self.assertEqual(old_pick(a), A)
        self.assertEqual(old_pick(b), P)
        a.clock()
        b.clock()
        self.assertEqual(a.active, b.active)


class Advances(unittest.TestCase):
    def test_full_advance_creates_exact_tie_assumed(self):
        x = quiet(g=(5000, 9000, 9000, 2000))
        x.advance(A, 1.0)
        x.advance(SW, 1.0)
        self.assertEqual((x.g[SW], x.g[A]), (0.0, 0.0))
        x.clock()
        self.assertEqual(x.active, SW)
        self.assertEqual(x.t, 0.0)

    def test_advance_all_order_assumed(self):
        # Himeko's assist. Slot order decides the whole final window, so this
        # is the most consequential tie in the fight. Confirm against the game.
        x = quiet(g=(5000, 6000, 7000, 8000))
        x.advance_all()
        order = []
        for _ in range(4):
            x.clock()
            order.append(x.active)
            finish_turn(x)
        self.assertEqual(order, [SW, YG, P, A])
        self.assertAlmostEqual(x.t, 0.0, delta=EPS)


class ClockPriority(unittest.TestCase):
    def test_enemy_before_tied_ally_assumed(self):
        # Aha is due at exactly 30 AV (5160 / 172). So is Asat's turn.
        x = quiet(g=(9000, 9000, 9000, 5160))
        x.king_times = (30.0,) + (inf,) * 6
        x.clock()
        self.assertEqual(x.last, "Enemy event")
        self.assertEqual(x.active, -1)
        # Farce hits every living ally, so Aha's turn was pushed back.
        self.assertGreaterEqual(x.g[A], 500 - 1e-6)

    def test_instant_before_tied_ally_assumed(self):
        x = quiet(g=(9000, 9000, 9000, 5160))
        x.ig = x.ispd * 30.0
        x.clock()
        self.assertEqual(x.last, "Scheduled Instant")
        self.assertEqual(x.active, -1)
        x.clock()
        self.assertEqual(x.active, A)
        self.assertAlmostEqual(x.t, 30.0, delta=EPS)


class UltDuringActiveTurn(unittest.TestCase):
    def test_pearl_ult_queues_extra_turn_behind_active_ally(self):
        x = quiet(g=(9000, 9000, 9000, 0.0))
        x.energy = (0, 0, 180.0, 0)
        x.mmr = 0
        x.wish = 0
        x.clock()
        self.assertEqual(x.active, A)
        menu = x.menu()
        self.assertIn((P, "ult", YG), menu)
        self.assertNotIn(WAIT, menu)
        x.step((P, "ult", YG))
        # The ult resolves at once, but the active turn is not given up.
        self.assertEqual(x.active, A)
        self.assertEqual(x.extras, ((YG, "pearl"),))
        self.assertEqual(x.g[YG], 6000.0)
        self.assertIn((A, "basic", 0), x.menu())
        x.step((A, "basic", 0))
        self.assertEqual(x.active, -1)
        self.assertEqual(x.g[A], 10000.0)
        self.assertIn(WAIT, x.menu())
        x.step(WAIT)
        self.assertEqual(x.active, YG)
        self.assertTrue(x.bonus)
        # The extra turn leaves YG's natural gauge alone.
        self.assertEqual(x.g[YG], 6000.0)


if __name__ == "__main__":
    unittest.main()
