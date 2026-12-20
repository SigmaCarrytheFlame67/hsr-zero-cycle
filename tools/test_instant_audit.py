"""Run python -m unittest discover -s tools -p test_instant_audit.py."""
import unittest
from math import floor

if __package__:
    from . import instant_audit as audit
else:
    import instant_audit as audit


class InstantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.casts = audit.cast_inputs()
        cls.matches = [list(audit.matching(c, audit.OBSERVED[c.number])) for c in cls.casts]

    def test_build_and_pre_settlement_cb(self):
        first, second, third = self.casts
        self.assertEqual([c.ally_cb for c in self.casts], [20, 30, 50])
        self.assertEqual([floor(c.eva_cb) for c in self.casts], [311, 481, 1227])
        self.assertAlmostEqual(audit.profile(first, audit.EVA).crit_dmg, 3.49184)
        self.assertAlmostEqual(audit.profile(second, audit.AHA).crit_dmg, 2.7326)
        self.assertAlmostEqual(audit.profile(third, audit.EVA).elation, 1.832368)
        self.assertAlmostEqual(audit.profile(third, audit.YAO).elation, 1.86)

    def test_enumeration_prior_to_observations(self):
        # Unordered 5-bounce counts times each possible Great Boon target.
        # Aha has three damageable targets each time. Two sets of eight
        # CRIT masks multiply the number of observable Boon outcomes.
        for c, counts in zip(self.casts, [(63, 3, 384), (63, 3, 384), (630, 5, 512)]):
            actors = (audit.YAO, audit.EVA, audit.AHA)
            self.assertEqual(tuple(len(list(audit.attacks(c, a))) for a in actors), counts)

    def test_all_three_instants_close_with_separate_flooring(self):
        expected = [(32908, 70950, 132465, 236324),
                    (673691, 1240195, 831586, 2745473),
                    (171229, 493632, 350627, 1015489)]
        self.assertEqual([len(rows) for rows in self.matches], [104, 2, 1620])
        for rows, counters in zip(self.matches, expected):
            self.assertEqual({x.counters for x in rows}, {counters})
            self.assertEqual(sum(counters[:3]) + 1, counters[3])

    def test_first_instant_has_multiple_possible_bounce_counts(self):
        rows = self.matches[0]
        self.assertEqual({x.yao.bounces.count(audit.F) for x in rows}, {1, 2})
        for x in rows:
            self.assertEqual(x.yao.bounces.count(audit.F) + int(x.yao.boon_target == audit.F), 2)
            self.assertIn(x.eva.boon_target, (audit.P, audit.K))
            self.assertIn(audit.K, x.aha.main_crits)
            self.assertEqual(len(x.aha.main_crits), 2)
            self.assertEqual(len(x.aha.pearl_crits), 3)
            self.assertIn(x.aha.boon_target, (audit.P, audit.F))
            self.assertTrue(x.aha.boon_crit)
            self.assertAlmostEqual(x.true_damage, 31378.9802, places=3)

    def test_second_instant_identifies_targets_up_to_one_ranger(self):
        rows = self.matches[1]
        for x in rows:
            self.assertEqual(x.yao.bounces, (audit.P, audit.K, audit.K, audit.F, audit.F))
            self.assertEqual(x.yao.boon_target, audit.F)
            self.assertEqual(x.eva.boon_target, audit.P)
            self.assertEqual(x.aha.main_crits, (audit.P, audit.F))
            self.assertIn(audit.K, x.aha.pearl_crits)
            self.assertEqual(len(x.aha.pearl_crits), 2)
            self.assertEqual(x.aha.boon_target, audit.K)
            self.assertTrue(x.aha.boon_crit)
            self.assertAlmostEqual(x.true_damage, 436283.1191, places=3)
        self.assertEqual(len({x.aha.pearl_crits for x in rows}), 2)

    def test_third_instant_accounts_for_immunity_and_ascending(self):
        for x in self.matches[2]:
            self.assertEqual(sum(t in (audit.I, audit.Q, audit.F) for t in x.yao.bounces), 3)
            self.assertIn(x.yao.boon_target, (audit.P, audit.K))
            self.assertIn(x.eva.boon_target, (audit.I, audit.Q, audit.F))
            self.assertEqual(len(x.aha.main_crits), 2)
            self.assertEqual(x.aha.pearl_crits, (audit.P, audit.I, audit.F))
            self.assertIn(x.aha.boon_target, (audit.P, audit.I, audit.F))
            self.assertTrue(x.aha.boon_crit)
            self.assertAlmostEqual(x.true_damage, 151251.9781, places=3)

    def test_fractional_cb_hypothesis_fails_for_every_instant(self):
        for cast in self.casts:
            reads = audit.OBSERVED[cast.number]
            self.assertFalse(list(audit.matching(cast, reads, fractional_cb=True)))

    def test_true_packet_excludes_ahas_own_riders(self):
        for rows in self.matches:
            r = rows[0]
            self.assertAlmostEqual(r.true_damage, .20 * (r.yao.damage + r.eva.damage + r.aha.primary))
            self.assertGreater(.20 * (r.yao.damage + r.eva.damage + r.aha.damage), r.true_damage)


class StandaloneTests(unittest.TestCase):
    def test_all_six_standalone_skills_and_compatible_targets(self):
        self.assertEqual(audit.live_punchline(), (11, 49, 83, 103, 179, 189))
        cases = (("0:24", 32927, {audit.P, audit.K}),
                 ("0:53", 318862, {audit.P, audit.K}),
                 ("1:29", 834901, {audit.K}),
                 ("1:47", 241014, {audit.I, audit.Q, audit.F}),
                 ("2:26", 466505, {audit.P, audit.K}),
                 ("2:43", 1769134, {audit.Q}))
        for number, (time, counter, targets) in enumerate(cases, 1):
            with self.subTest(time=time):
                predicted = list(audit.standalone(number))
                self.assertEqual({x.boon_target for x in predicted if floor(x.damage) == counter},
                                 targets)
                self.assertTrue(all(x.pearl == 0 for x in predicted))

    def test_carried_skill_uses_new_wave_debuffs(self):
        fourth = {x.boon_target: x for x in audit.standalone(4)}
        self.assertAlmostEqual(fourth[audit.I].primary, 224603.8691, places=3)
        self.assertAlmostEqual(fourth[audit.I].boon, 16410.3120, places=3)
        self.assertEqual(fourth[audit.K].boon, 0)

    def test_steam_wash_does_not_restore_toughness_reduction(self):
        before = {x.boon_target: x for x in audit.standalone(6)}
        other = {x.boon_target: x for x in audit.standalone(6, inherited_break=False)}
        self.assertAlmostEqual(before[audit.Q].damage, 1769134.5310, places=3)
        self.assertAlmostEqual(other[audit.Q].damage, 1741607.1178, places=3)
        self.assertNotIn(1769134, {floor(x.damage) for x in other.values()})


if __name__ == "__main__":
    unittest.main()
