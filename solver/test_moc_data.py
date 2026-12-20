"""Mechanics-only checks for the pinned MoC 12 Hoolay encounter."""
from copy import deepcopy
import pickle
import unittest

import moc_data as m


class MocDataTests(unittest.TestCase):
    def test_identity_and_phases(self):
        self.assertEqual((m.GROUP_ID, m.MAZE_ID, m.FLOOR, m.STAGE_ID, m.LEVEL),
                         (1036, 5512, 12, 30126121, 95))
        self.assertEqual(m.WAVES, ((5013010, 800304016), (2034010,)))
        self.assertEqual(m.SUMMONS, (203201003, 203202004))
        self.assertEqual({i for wave in m.WAVES for i in wave}, set(m.ENEMIES) - set(m.SUMMONS))
        self.assertEqual(m.ENEMIES[m.HOOLAY].phase_hp, (6241196, 6241196))
        self.assertEqual(sum(sum(m.ENEMIES[i].phase_hp) for wave in m.WAVES for i in wave),
                         19971827)

    def test_stage_scaling(self):
        for mid, hp, speed, tough, resistance in (
            (m.REBEL, 4085146, 174.24, 120, .3),
            (m.SHADOW, 3404289, 227.04, 100, .3),
            (m.HOOLAY, 6241196, 264, 240, .3),
            (m.WOLF_1, 453905, 158.4, 30, .2),
            (m.WOLF_2, 453905, 158.4, 30, .2),
        ):
            e = m.ENEMIES[mid]
            with self.subTest(mid=mid):
                self.assertEqual((e.hp, e.spd, e.toughness, e.effect_res, e.defense),
                                 (hp, speed, tough, resistance, 1150))
                self.assertAlmostEqual(e.atk, 417.0080085039 if mid in m.SUMMONS else 625.5117)
                self.assertLessEqual(abs(e.raw_hp - hp), .5)
        self.assertAlmostEqual(m.ENEMIES[m.SHADOW].raw_hp, 3404288.59875)

    def test_first_gauges(self):
        rebel, shadow = (m.ENEMIES[i] for i in m.WAVES[0])
        self.assertAlmostEqual(rebel.initial_av(), 14.34802571166)
        self.assertAlmostEqual(rebel.initial_av(.5), 43.04407713499)
        self.assertAlmostEqual(shadow.initial_av(.5), 66.06765327696)
        self.assertAlmostEqual(m.ENEMIES[m.HOOLAY].initial_av(), 37.87878787879)

    def test_resistance_and_weakness(self):
        elements = {"Physical", "Fire", "Ice", "Wind", "Lightning", "Quantum", "Imaginary"}
        for e in m.ENEMIES.values():
            with self.subTest(enemy=e.name):
                self.assertEqual(set(e.res), elements - e.weaknesses)
                self.assertEqual(set(e.res.values()), {.2})
        self.assertEqual(m.ENEMIES[m.SHADOW].weaknesses, {"Fire", "Lightning", "Wind"})
        self.assertEqual(m.ENEMIES[m.WOLF_1].weaknesses, {"Fire", "Imaginary"})
        self.assertEqual(m.ENEMIES[m.WOLF_2].weaknesses, {"Physical", "Wind"})
        self.assertEqual(m.ENEMIES[m.HOOLAY].debuff_res["STAT_Confine"], .75)
        self.assertFalse(m.ENEMIES[m.REBEL].debuff_res)

    def test_skill_trigger_keys_and_energy(self):
        self.assertEqual(len(m.SKILLS), 25)
        for e in m.ENEMIES.values():
            for k, s in e.skills.items():
                self.assertIs(m.SKILLS[s.id], s)
                self.assertEqual(s.key, k)
                self.assertTrue(all(1 <= p <= e.phases for p in s.phases))
        h = m.ENEMIES[m.HOOLAY].skills
        self.assertEqual((h["Skill04"].id, h["Skill04"].phases, h["Skill04"].energy),
                         (203401003, (2,), 0))
        self.assertEqual((h["Skill03"].id, h["Skill03"].energy), (203401004, 15))
        self.assertEqual(h["Skill02"].params, (1.8, 1.5))
        self.assertEqual(m.ENEMIES[m.SHADOW].skills["Skill05"].delay_ratio, 2)
        self.assertEqual(m.ENEMIES[m.SHADOW].skills["Skill04"].energy, 5)
        self.assertEqual(m.ENEMIES[m.REBEL].skills["Skill04"].energy, 20)

    def test_conditional_ai(self):
        self.assertEqual(m.ONE_MORE, {m.REBEL, m.HOOLAY})
        for mid, graph in m.AI.items():
            for options in graph.values():
                for edge in options:
                    self.assertIn(edge.skill, m.ENEMIES[mid].skills)
                    self.assertTrue(edge.next_flag is None or edge.next_flag in graph)
        self.assertEqual(m.AI[m.SHADOW][1][0].skill, "Skill02")
        self.assertEqual({d.skill for d in m.AI[m.SHADOW][5]}, {"Skill04", "Skill06"})
        self.assertEqual({d.next_flag for d in m.AI[m.REBEL][3]}, {4, 5, None})
        self.assertEqual(m.AI[m.HOOLAY][4][0], m.Decision("Skill03", 1))
        self.assertEqual(m.AI[m.HOOLAY][10][0], m.Decision("Skill03", 5))

    def test_separate_events(self):
        self.assertEqual((m.EVENT_ID, m.PUNCHLINE_PER_ULT, m.AHA_PUNCHLINE,
                          m.AHA_CONSUMES_PUNCHLINE), (30149, 5, 20, False))
        self.assertEqual((m.SUMMON_EVENT_ID, m.SUMMON_EVENT_SPD, m.SUMMON_EVENT_INITIAL_RATIO),
                         (20008, 105, 0))
        self.assertEqual(m.SUMMON_REQUESTS, {1: 1, 2: 2})
        self.assertEqual(m.WOLF_DELAYS, (.15, .33))
        self.assertEqual(m.RAGE_SPEED_BONUS, {1: .4, 2: .8})
        self.assertEqual((m.RAGE_ATTACK_LIMIT, m.BLOOD_RAGE_LIMIT), (6, 8))

    def test_independent_state_and_estimates(self):
        for e in m.ENEMIES.values():
            self.assertTrue(e.kill_energy_inferred)
            self.assertEqual(pickle.loads(pickle.dumps(e)), e)
        e = deepcopy(m.ENEMIES[m.HOOLAY])
        e.res["Fire"] = .1
        self.assertNotIn("Fire", m.ENEMIES[m.HOOLAY].res)


if __name__ == "__main__":
    unittest.main()
