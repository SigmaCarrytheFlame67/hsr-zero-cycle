"""Run python -m unittest discover -s tools -p test_yao_audit.py."""
import unittest
from decimal import Decimal as D
from math import floor

if __package__:
    from . import yao_audit as audit
else:
    import yao_audit as audit


class BasicDamageTests(unittest.TestCase):
    def test_crit_stat_from_panel(self):
        self.assertEqual(audit.panel_cd(), D(".92768"))
        self.assertEqual(audit.held_cb(), 45)
        self.assertEqual(audit.held_cb(share_temporary=False), 60)

    def test_fire_frame_41s(self):
        # The clip displays four 75s, one 6,082, and a total of 6,386.
        # Do not sum truncated overlays or assume the hidden ATK fraction.
        result = audit.predict(audit.FIRE)
        self.assertEqual([floor(x) for x in result.split_range], [75, 75])
        self.assertEqual(floor(result.boon), 6082)
        lo, hi = result.total_range
        self.assertLess(lo, 6386)
        self.assertGreater(hi, 6386)
        self.assertEqual((floor(lo), floor(hi)), (6385, 6386))

    def test_cb_and_crit_counterfactuals(self):
        self.assertEqual(floor(audit.predict(audit.FIRE, cb=D(30)).boon), 5287)
        unshared = audit.held_cb(share_temporary=False)
        self.assertEqual(floor(audit.predict(audit.FIRE, cb=unshared).boon), 6797)
        early = audit.predict(audit.FIRE, aha_buff=True)
        self.assertEqual(floor(early.boon), 6880)
        self.assertEqual([floor(x) for x in early.split_range], [85, 85])

    def test_rolls_into_physical_immunity(self):
        for target in (audit.PHYSICAL, audit.KING):
            result = audit.predict(target)
            self.assertEqual(result.boon, 0)
            self.assertEqual([floor(x) for x in result.total_range], [303, 303])
        with self.assertRaises(ValueError):
            audit.predict(audit.QUANTUM)


class FieldTests(unittest.TestCase):
    def test_ordinary_hits_and_indirect_upgrades_commit_once(self):
        fields = {audit.PHYSICAL: 1, audit.FIRE: 2}
        touched = [audit.PHYSICAL] * 4
        self.assertEqual(audit.attack(fields, touched, [audit.FIRE]),
                         {audit.PHYSICAL: 2, audit.FIRE: 2})
        self.assertEqual(audit.attack(fields, touched, touched),
                         {audit.PHYSICAL: 3, audit.FIRE: 2})
        self.assertEqual(fields, {audit.PHYSICAL: 1, audit.FIRE: 2})

    def test_all_three_targets(self):
        for target, basic, fox in ((audit.FIRE, (13, 14), (15, 16)),
                                   (audit.PHYSICAL, (14, 13), (16, 15)),
                                   (audit.KING, (13, 13), (15, 15))):
            with self.subTest(target=target):
                rows = audit.phase_one(target)
                self.assertEqual(tuple(rows["E1 #1"].values()), (10, 10))
                self.assertEqual(tuple(rows["Ult 1"].values()), (12, 12))
                self.assertEqual(tuple(rows["Basic"].values()), basic)
                self.assertEqual(tuple(rows["Fox 2"].values()), fox)
                self.assertEqual(tuple(rows["E1 #2"].values()), (16, 16))

    def test_phase_two_blast_placement(self):
        rows = audit.phase_two()
        self.assertEqual(tuple(rows["Aha Skill"].values()), (4, 4, 4, 4))
        self.assertEqual(tuple(rows["Eva left"].values()), (6, 6, 4, 4))
        self.assertEqual(tuple(rows["Fox"].values()), (14, 14, 12, 12))
        self.assertEqual(tuple(rows["Eva right"].values()), (14, 14, 14, 14))
        self.assertEqual(tuple(rows["E1"].values()), (16, 16, 16, 16))


if __name__ == "__main__":
    unittest.main()
