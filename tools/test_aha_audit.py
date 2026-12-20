"""Run python -m unittest discover -s tools -p test_aha_audit.py."""
import unittest
from math import floor

if __package__:
    from . import aha_audit as audit
else:
    import aha_audit as audit


class AhaTests(unittest.TestCase):
    def test_panel_and_ledger_inputs(self):
        state = audit.inputs()
        self.assertEqual((state.aha_cb, state.yao_cb, floor(state.eva_cb)), (50, 50, 1165))
        self.assertAlmostEqual(state.aha.crit_dmg, 2.73260)
        self.assertAlmostEqual(state.aha.elation, 2.11)
        self.assertAlmostEqual(state.aha.def_ignore, .80)
        self.assertAlmostEqual(state.eva.crit_dmg, 4.01184)
        self.assertAlmostEqual(state.eva.elation, 1.672368)
        self.assertAlmostEqual(state.eva.def_ignore, .44)

    def test_first_ultimate_bounces_from_damage_and_bar_independently(self):
        outcomes = list(audit.ultimates(1))
        self.assertEqual(len(outcomes), 1344)
        self.assertEqual({r.king_bounces for r in outcomes}, set(range(6)))
        match, = [r for r in outcomes if r.display == 2_400_288]
        self.assertEqual(match.king_bounces, audit.king_bounces(300, 270))
        self.assertEqual(match.king_bounces, 2)
        self.assertEqual(match.noncrits, 0)
        self.assertEqual(match.boon_targets, (audit.KING,))
        self.assertAlmostEqual(match.boon, 24439.5218, places=4)
        self.assertAlmostEqual(match.total, 2400288.9505, places=4)
        with self.assertRaises(ValueError):
            audit.king_bounces(300, 251)

    def test_second_ultimate_has_no_living_boon_target(self):
        outcomes = list(audit.ultimates(2))
        self.assertEqual(len(outcomes), 12)
        match, = [r for r in outcomes if r.display == 2_653_009]
        self.assertEqual((match.noncrits, match.king_bounces), (0, 5))
        self.assertEqual((match.boon_targets, match.boon), ((), 0))
        self.assertAlmostEqual(match.bounces / match.primary, 5 * .60 / 2)
        self.assertAlmostEqual(match.total, 2653009.3115, places=4)

    def test_emanator_has_two_stat_sources_and_one_effective_boon(self):
        outcomes = list(audit.followups())
        self.assertEqual(len(outcomes), 288)
        matches = [r for r in outcomes if r.display == 186_727]
        self.assertEqual(len(matches), 15)
        self.assertEqual({len(r.boon_targets) for r in matches}, {1, 2})
        immune = {audit.KING, audit.instant.Q}
        for r in matches:
            self.assertEqual(sum(t not in immune for t in r.boon_targets), 1)
            self.assertEqual(r.noncrits, 0)
            self.assertAlmostEqual(r.primary, 80833.8775, places=4)
            self.assertAlmostEqual(r.emanator, 90804.3174, places=4)
            self.assertAlmostEqual(r.boon, 15088.9905, places=4)
            self.assertAlmostEqual(r.total, 186727.1853, places=4)
            self.assertEqual(floor(r.primary + r.emanator), 171638)
            self.assertEqual(floor(r.total + r.boon), 201816)

    def test_fractional_cb_does_not_reproduce_the_followup(self):
        displays = {r.display for r in audit.followups(fractional_cb=True)}
        self.assertNotIn(186_727, displays)
        self.assertEqual(min(displays, key=lambda d: abs(d - 186_727)), 186_736)

    def test_floating_numbers_independent_of_the_followup_counter(self):
        # Three visible numbers on the archived 2-00.jpg. Only the total
        # truncates after summing the fractional damage of all seven hits.
        sample = next(r for r in audit.followups()
                      if not r.noncrits and r.boon_targets == (audit.instant.P,))
        packets = (floor(sample.primary / 3), floor(sample.emanator / 3), floor(sample.boon))
        self.assertEqual(packets, (26_944, 30_268, 15_088))
        self.assertNotEqual(3 * (packets[0] + packets[1]) + packets[2], sample.display)


if __name__ == "__main__":
    unittest.main()
