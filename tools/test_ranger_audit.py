"""Run python -m unittest discover -s tools -p test_ranger_audit.py."""
import unittest
from math import floor

if __package__:
    from . import ranger_audit as r
else:
    import ranger_audit as r

K, P, I, Q, F = r.K, r.P, r.I, r.Q, r.F


class RangerTests(unittest.TestCase):
    def test_hp_from_release_predicts_field_loss_and_heal(self):
        self.assertEqual([floor(r.HP[t] * r.FIELD_LOSS) for t in r.RANGERS],
                         [943_702, 798_517, 798_517, 943_702])
        self.assertEqual(r.CORRUPTED, {1: (F,), 2: (P, Q)})
        self.assertEqual(floor(r.purple(F, 0)), 2_516_540)
        self.assertAlmostEqual(r.purple(F), 2_076_145.57147, places=4)
        self.assertAlmostEqual(r.purple(Q), 1_756_738.56048, places=4)

    def test_all_instant_splits_conserve_damage_including_king(self):
        for cast in r.ia.cast_inputs():
            rolls = r.ia.matching(cast, r.ia.OBSERVED[cast.number])
            for row in rolls:
                split = sum(r.instant_split(cast, row, t) for t in cast.targets)
                self.assertAlmostEqual(split, sum(row.amounts), places=6)
        self.assertEqual([len(r.instant_rows(i)) for i in (1, 2, 3)], [4, 2, 270])

    def test_aha_p1_survival_across_allocations(self):
        hp, physical = r.aha_survival()
        self.assertEqual(physical, {2})
        self.assertGreater(hp[F][0], 302_000)
        self.assertLess(hp[F][1], 377_000)
        self.assertGreater(hp[P][0], 1_032_000)
        self.assertLess(hp[P][1], 1_106_000)
        self.assertLess(hp[F][1], 722_945)
        self.assertGreater(hp[P][0], 722_946 + 216_884)
        self.assertLess(hp[P][1], 722_945 + 2 * 216_883)

    def test_protected_and_exposed_hits(self):
        self.assertEqual(len(r.skill21()), 3)
        self.assertEqual({floor(sum(row)) for row in r.skill21()}, {186_727})
        for n, readout in enumerate((59_745, 217_274, 137_137), 1):
            self.assertIn(readout, {floor(sum(v)) for v in r.protected(n)})
        for t, expected in ((K, (5_365, 73_692)), (P, (17_884, 235_427)),
                            (Q, (20_864, 274_665))):
            self.assertEqual(tuple(map(floor, r.packet(5, t, "fox"))), expected)
        self.assertEqual(floor(sum(r.packet(5, t, "fox").damage for t in r.TARGETS[5])
                               + r.packet(5, Q, "boon").damage), 1_344_818)
        self.assertEqual({(len(targets), t) for targets, t, dmg in r.fox6()
                          if floor(dmg) == 1_344_818}, {(5, Q), (5, I), (5, F)})

    def test_all_grouped_hud_matches(self):
        self.assertEqual([r.ult_cb(n) for n in r.TARGETS], [603, 1370, 1392, 1413])
        self.assertEqual([len(list(r.allocations(n))) for n in r.TARGETS], [16, 1050, 84, 16])
        self.assertEqual([len(r.matches(n)) for n in r.TARGETS], [1, 84, 1, 1])
        for n, sequence in [(2, (K,) * 5 + (F,) * 2), (6, (K, K, P, P, P, Q)),
                            (7, (K,) * 6 + (P,))]:
            roll, = r.matches(n)
            self.assertEqual((roll.bounces, roll.boon), (sequence, K))
        self.assertTrue(all(not {K, P}.intersection(a.bounces + (a.boon,)) for a in r.matches(5)))

    def test_u5_survival_is_more_restrictive_than_the_counter(self):
        viable = r.joint()
        self.assertEqual(len(viable), 3)
        self.assertEqual({w.u5.bounces for w in viable}, {(I, I, Q, F, F, F)})
        self.assertEqual({w.u5.boon for w in viable}, {I, Q, F})
        self.assertEqual({w.fox_boon for w in viable}, {Q})
        # Q survives Fox but even a plain E1 #6 hit forces the HP lock.
        # P must take all three of U6's bounces before that same lock.
        primary = r.packet(6, P, "aoe").damage
        bounce = r.packet(6, P, "bounce").damage
        for w in viable:
            self.assertGreater(w.vectors, 0)
            self.assertGreater(w.quantum_before_e1[0], 0)
            self.assertLess(w.quantum_before_e1[1], 736_617)
            self.assertGreater(w.physical_before_u6[0], primary + 2 * bounce)
            self.assertLess(w.physical_before_u6[1], primary + 3 * bounce)

    def test_counterfactual_no_debt_or_excess_debt(self):
        lo, hi = r.debt_window()
        self.assertAlmostEqual(lo, .159078, places=6)
        self.assertAlmostEqual(hi, .239992, places=6)
        self.assertLess(lo, r.FIRST_DEBT)
        self.assertLess(r.FIRST_DEBT, hi)
        self.assertGreater(r.purple(P, 0), r.depletion(7, P, 1))  # U7 would fail
        self.assertLess(r.purple(F, .25), r.depletion(2, F, 1))  # U2 would kill early
        for n, t, count in ((2, F, 2), (6, Q, 1), (7, P, 1)):
            self.assertLess(r.depletion(n, t, count - 1), r.purple(t))
            self.assertGreater(r.depletion(n, t, count), r.purple(t))
            self.assertGreater(r.suppression(n, t, count), r.GATE)


if __name__ == "__main__":
    unittest.main()
