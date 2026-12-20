"""Action advance cannot be carried over from a pending regular turn."""
import unittest

import roster
import universal_sim as U
from zero_search import HORIZON, _future_turns


# Older search result reported as zero despite requiring an advance during
# the pending normal turn. This is a negative test, never a search input.
W = ("wait", -1, -1)
E, Y, A = (("ult", i, i) for i in range(3))
OLD = (E, ("ult", 3, 1), ("basic", 1, -11), Y, W, W, A, W, E, W, E, E, W, Y, W, A,
       W, W, W, ("skill", 2, 3), W, ("ult", 3, 0), W, ("skill", 0, -10), E, W, W, W,
       E, W, W, ("skill", 0, -10), E, ("skill", 0, -10), W, E)


def battle():
    p = roster.presets()[1]
    specs = [U.UnitSpec.from_ui(i, u) for i, u in enumerate(p["units"])]
    return U.UniversalSim(specs, as_buff=p["as_buff"], tech_starter=0, seed=1, max_av=HORIZON)


class AdvanceTest(unittest.TestCase):
    def test_no_advance_before_action_even_through_pearl(self):
        s = battle()
        s.settle(HORIZON)
        snapshots = {}
        for j, act in enumerate(OLD[:33]):
            self.assertIn(act, s.legal_actions(), (j, s.ult_window))
            snapshots[j] = s.gauge[0]
            if j == 21:
                self.assertEqual(s.active_unit, 0)
                self.assertFalse(s.active_extra)
                self.assertFalse(_future_turns(s)[0])
            if j == 23:
                self.assertEqual(s.active_kind, "pearl")
                self.assertEqual(s.suspended[0][:2], (0, False))
            if j == 24:
                self.assertIn("resume", s.ult_window)
                self.assertFalse(s.active_extra)
                self.assertFalse(s.suspended)
            s.step(act)
            s.settle(HORIZON)
        # Pearl 30% and two Eagle advances occurred before committing the
        # regular action. Only Eagle after that action advances the next one.
        self.assertEqual([snapshots[k] for k in (21, 23, 24, 28, 31, 32)], [0, 0, 0, 0, 0, 10000])
        self.assertEqual(s.gauge[0], 7500)
        self.assertEqual(s.av, HORIZON)
        self.assertFalse(s.cleared)
        self.assertGreater(s.boss_tough, 0)

    def test_extra_before_regular_turn_does_not_consume_it(self):
        s = battle()
        self.assertEqual(U.replay_steps(s, list(OLD[:3]), HORIZON), 3)
        self.assertEqual(s.gauge[1], 3000)
        self.assertFalse(s.active_extra)
        self.assertFalse(s.suspended)

    def test_invalid_route_cannot_count_as_a_win(self):
        s = battle()
        n = U.replay_steps(s, list(OLD), HORIZON)
        self.assertLess(n, len(OLD))
        self.assertFalse(s.cleared)
        self.assertGreater(s.av, 0)
