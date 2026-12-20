"""Independent HUD checks for Alloy Pommy in BV1ThsT6aE5P."""
import math
import unittest

from pommy import (BOSS_HP, BOSS_TOUGH, enhanced_basic, reduce_toughness,
                   skill_toughness, toughness_multiplier)


VULNERABILITY = 0.16 + 0.12 + 0.15  # Woe, Fox and Evanescia's cone


class PommyTests(unittest.TestCase):
    def test_ten_enhanced_basics(self):
        # Time, phase, entering Toughness, Antibac, Quantum immunity, break
        # group, counter, separate exit counter. P1 rows 2 and 3 use one
        # admissible bounce split. The adjacent alternative is checked below.
        cases = [
            ("0:47", 1, 460, 2, False, None, 292835, 0),
            ("1:09", 1, 270, 1, False, None, 301877, 1935799),
            ("1:22", 1,  50, 0, False,    4, 351549, 0),
            ("1:51", 2, 840, 4, True,  None, 348443, 0),
            ("2:32", 2, 740, 3, False, None, 356206, 0),
            ("2:41", 2, 610, 2, False, None, 361229, 0),
            ("2:45", 2, 490, 1, False, None, 366252, 2322959),
            ("2:52", 2, 360, 0, False, None, 371275, 0),
            ("2:59", 2, 210, 0, False, None, 371275, 0),
            ("3:03", 2,  90, 0, False,    5, 394414, 0),
        ]
        for time, phase, t, stacks, immune, group, display, exit_display in cases:
            with self.subTest(time=time):
                shot = enhanced_basic(phase, t, stacks, quantum_immune=immune,
                                      vulnerability=VULNERABILITY, inherited_break=phase == 2)
                self.assertEqual(shot.display, display)
                self.assertEqual(math.floor(shot.exit_damage), exit_display)
                self.assertEqual(shot.stacks_after, max(0, stacks - 1))
                self.assertEqual(shot.break_group, group)
                self.assertEqual(shot.toughness_after, max(0, t - 100))
                self.assertEqual([g.toughness_damage for g in shot.groups], [20, 10, 10, 10, 50])

    def test_first_phase_break_timing(self):
        for entering in (45, 50):
            shot = enhanced_basic(1, entering, 0, vulnerability=VULNERABILITY)
            self.assertEqual(shot.display, 351549)
            self.assertEqual(shot.break_group, 4)
            self.assertAlmostEqual(shot.groups[3].quantum_damage, 2054.83615945)
            self.assertAlmostEqual(shot.groups[3].break_damage, 12107.62141875)
            self.assertAlmostEqual(shot.groups[4].quantum_damage, 38797.60580775)
            self.assertEqual(shot.groups[4].break_damage, 0)
        self.assertEqual(enhanced_basic(1, 265, 1, vulnerability=VULNERABILITY).display, 301877)

    def test_phase_one_bounce_constraint(self):
        # Vary all three bounce counts independently. The third Pommy
        # counter constrains their sum, leaving the exact split open.
        t = BOSS_TOUGH[1] - skill_toughness(150507)
        t = enhanced_basic(1, t, 2).toughness_after
        sums = set()
        for yao in range(6):
            for aha in range(6):
                instant = (skill_toughness(150320) + skill_toughness(150220, boss_bounces=yao)
                           + skill_toughness(150520) + skill_toughness(151120))
                before = t - instant - skill_toughness(151103, boss_bounces=aha)
                after = enhanced_basic(1, before, 1).toughness_after
                for eva in range(8):
                    remaining = (after - skill_toughness(150503, boss_bounces=eva)
                                 - skill_toughness(150504) - skill_toughness(150503, boss_bounces=9))
                    shot = enhanced_basic(1, remaining, 0, vulnerability=VULNERABILITY)
                    if shot.display == 351549:
                        sums.add(yao + aha + eva)
        self.assertEqual(sums, {9, 10})

    def test_boundaries_and_already_broken(self):
        for entering, group in [(0, None), (1, 1), (20, 1), (21, 2), (30, 2),
                                (31, 3), (40, 3), (41, 4), (50, 4), (51, 5),
                                (100, 5), (101, None)]:
            with self.subTest(entering=entering):
                shot = enhanced_basic(1, entering, 0)
                self.assertEqual(shot.break_group, group)
                self.assertEqual(sum(g.break_damage > 0 for g in shot.groups), int(group is not None))

    def test_immunity_and_inherited_reduction_are_independent(self):
        immune = enhanced_basic(2, 840, 4, quantum_immune=True)
        self.assertEqual(immune.toughness_after, 740)
        self.assertTrue(all(g.quantum_damage == 0 for g in immune.groups))
        self.assertAlmostEqual(immune.total, 348443.9684397, places=6)
        with_carry = enhanced_basic(2, 90, 0, vulnerability=VULNERABILITY, inherited_break=True)
        fresh = enhanced_basic(2, 90, 0, vulnerability=VULNERABILITY)
        self.assertEqual(with_carry.groups[4].true_damage, fresh.groups[4].true_damage)
        self.assertAlmostEqual(with_carry.groups[4].break_damage, 23139.0098225)
        self.assertAlmostEqual(fresh.groups[4].break_damage, with_carry.groups[4].break_damage * 0.9)
        self.assertNotEqual(fresh.display, 394414)
        self.assertEqual(toughness_multiplier(False), 0.9)
        self.assertEqual(toughness_multiplier(True), 1)

    def test_phase_two_toughness_from_skills(self):
        self.assertEqual(BOSS_TOUGH, {1: 480, 2: 840})
        self.assertAlmostEqual(BOSS_HP[1], 19357998.24664992)
        self.assertAlmostEqual(BOSS_HP[2], 23229597.895979904)
        t = BOSS_TOUGH[2]
        t = reduce_toughness(t, skill_toughness(150520), protected=True)
        self.assertEqual(t, 840)  # E1 while the fields are up
        t = reduce_toughness(t, 100, protected=True, bypass=True)
        self.assertEqual(t, 740)
        # Time-ordered actions after the last field collapses. Observed bars
        # constrain the counts of boss bounces, not which Ranger took the rest.
        for skill, bounces, after in [
            (None, 0, 640), (150503, 0, 620), (150504, 0, 610),
            (None, 0, 510), (150520, 0, 490), (None, 0, 390),
            (150503, 2, 360), (None, 0, 260), (150503, 6, 210),
            (None, 0, 110), (150502, 0, 90), (None, 0, 0),
        ]:
            damage = 100 if skill is None else skill_toughness(skill, boss_bounces=bounces)
            t = reduce_toughness(t, damage)
            self.assertEqual(t, after)

    def test_skill_profiles(self):
        self.assertEqual(skill_toughness(150507), 20)
        self.assertEqual(skill_toughness(150502, adjacent=True), 10)
        self.assertEqual(skill_toughness(150201, adjacent=True), 5)
        self.assertEqual(skill_toughness(150203), 0)
        self.assertEqual(skill_toughness(150220, boss_bounces=2), 30)
        self.assertEqual(skill_toughness(150320), 0)
        self.assertEqual(skill_toughness(151102), 10)
        self.assertEqual(skill_toughness(151120), 10)
        self.assertEqual(skill_toughness(151103, boss_bounces=2), 30)
        with self.assertRaises(ValueError):
            skill_toughness(150504, boss_bounces=1)


if __name__ == "__main__":
    unittest.main()
