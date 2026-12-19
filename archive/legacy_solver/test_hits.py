"""Checks against independent equations and the release coefficients."""

import random
import unittest
from types import SimpleNamespace as State

import hits


class PacketTests(unittest.TestCase):
    def test_ordinary_def_res_and_crit(self):
        s = State(atk=(1000, 2000, 3000, 4000), cr=(0.25,) * 4, cd=(2.0,) * 4)
        # A level-80 attacker against a level-100 unbroken target.
        expected = 2000 * 0.9 * (1000 / 2200) * 0.8 * 0.9
        self.assertAlmostEqual(hits.damage(s, "yg_basic", mode="low"), expected)
        self.assertAlmostEqual(hits.damage(s, "yg_adjacent", mode="low"), expected / 3)
        self.assertAlmostEqual(hits.damage(s, "yg_basic", mode="high"), expected * 3.6)
        self.assertAlmostEqual(hits.damage(s, "yg_basic"), expected * (1 + 0.43 * 2.6))

    def test_hero_instant(self):
        s = State(points=20, ascend=2, echo=True, respen=1, pearldebuff=1, woe=2)
        value = hits.damage(s, "aha_instant", vulnerability=0.1, broken=True)
        # 30% innate DEF ignore on Aha plus 16% from the cone. RES PEN cancels RES.
        expected = (
            0.6
            * 7535.107
            * 2.5
            * (1 + 5 * 20 / 260)
            * (1000 / (1000 + 1200 * 0.54))
            * 1.48
            * (1 + 0.954 * 2.216)
        )
        self.assertAlmostEqual(value, expected)
        self.assertEqual(hits.damage(s, "pearl_instant"), 0)
        self.assertEqual(hits.damage(s, "sw_instant"), 0)
        self.assertGreater(hits.damage(s, "sw_instant", enhanced=True), 0)

    def test_mmr_scaling_and_split(self):
        s = State(mmr=120, cb=(80, 0, 0, 0), punchline_total=50)
        one = hits.damage(s, "sw_bounce")
        self.assertAlmostEqual(hits.damage(s, "sw_finisher", targets=2), one / 0.024 / 2)
        self.assertAlmostEqual(hits.damage(s, "sw_box", targets=3), one * 0.9 / 0.024 / 3)
        self.assertAlmostEqual(hits.damage(s, "sw_box", enhanced=False), one * 0.9 / 0.024 / 1.3)
        self.assertAlmostEqual(
            hits.damage(s, "sw_tech"), hits.damage(s, "sw_box", enhanced=False, points=99)
        )
        rate, cd = hits.crit_stats(s, 0)
        self.assertEqual(rate, 1)
        self.assertAlmostEqual(cd, 2.735 + 0.32 + (120 - 52) * 0.008)
        self.assertEqual(hits.damage(s, "sw_bounce", mode="low"), one)

    def test_crit_extremes_and_sampling(self):
        s = State(cb=(110, 0, 0, 0), cr=(0.5,) * 4)
        low = hits.damage(s, "sw_bounce", mode="low")
        high = hits.damage(s, "sw_bounce", mode="high")
        self.assertAlmostEqual(hits.damage(s, "sw_bounce"), (low + high) / 2)
        rng = random.Random(42)
        self.assertEqual(
            {hits.damage(s, "sw_bounce", mode="sample", rng=rng) for _ in range(40)}, {low, high}
        )
        with self.assertRaises(ValueError):
            hits.damage(s, "sw_bounce", mode="sample")

    def test_banger_gate(self):
        s = State()
        self.assertEqual(hits.damage(s, "sw_extra"), 0)
        self.assertEqual(hits.damage(s, "pearl_extra"), 0)
        self.assertEqual(hits.damage(s, "yg_boon", actor=0), 0)
        self.assertAlmostEqual(hits.damage(s, "sw_bounce"), 0.024 * hits.damage(s, "sw_basic"))
        self.assertGreater(hits.damage(s, "sw_extra", points=50), 0)
        self.assertAlmostEqual(hits.damage(s, "pearl_basic"), 0.9 * hits.damage(s, "pearl_eba"))

    def test_boon_and_copy_scaling(self):
        s = State(cb=(30, 120, 40, 0), owner=0, archetype=0)
        self.assertEqual(hits.element(s, "pearl_copy"), "Ice")
        self.assertEqual(hits.element(s, "aha_extra"), "Imaginary")
        self.assertEqual(hits.element(s, "yg_boon", 1), "Physical")
        self.assertAlmostEqual(
            hits.damage(s, "aha_extra") * 2, hits.damage(s, "pearl_proc", actor=0)
        )
        self.assertAlmostEqual(
            hits.damage(s, "pearl_copy", resistance=0.0), hits.damage(s, "aha_extra") * 3
        )
        # Pearl's Elation is smaller than YG's. Great Boon uses YG's points
        # and the higher stat, while Pearl contributes the crit stats.
        expected = 0.2 * 7535.107 * (1 + 1.31) * (1 + 600 / 360) * 1000 / 2200
        self.assertAlmostEqual(
            hits.damage(s, "yg_boon", actor=2, resistance=0, mode="low", broken=True), expected
        )
        s.ascend = 1
        self.assertAlmostEqual(
            hits.damage(s, "yg_boon", actor=2, resistance=0, mode="low", broken=True),
            1.2 * expected,
        )

    def test_team_buffs(self):
        s = State(
            speed=(170.0, 160.0, 150.0, 149.0),
            zone=2,
            owner=0,
            luck=2,
            dreamlit=(2, 0, 0, 0),
            diviner=True,
            dreamcd=1,
            city=True,
            certified=2,
            fortune=1,
        )
        self.assertAlmostEqual(
            hits.elation(s, 0), 0.18 + 0.4 + 0.5 + 0.2 + 0.20 + 0.16 + 0.10 + 0.18
        )
        self.assertAlmostEqual(hits.elation(s, 1), 0.90 * 1.20)
        self.assertAlmostEqual(hits.elation(s, 3), 1.2 + 0.10 + 0.18)
        rate, cd = hits.crit_stats(s, 2)
        self.assertAlmostEqual(rate, 0.173 + 0.1)
        self.assertAlmostEqual(cd, 0.974 + 0.30 + 0.40 + 0.12 + 0.12)

    def test_true(self):
        s = State(woe=1, pearldebuff=1, ascend=3, respen=2)
        self.assertEqual(hits.damage(s, "sw_sword", total=1500, targets=3), 300)
        self.assertEqual(hits.damage(s, "aha_true", total=1500, targets=3), 100)

    def test_dreamlit_distinct_wearers_and_eagle(self):
        # Both wearers target SW. Pearl's effect reaches Aha, Aha's reaches Pearl.
        state = State(
            dreamlit=(2, 0, 1, 0),
            dreamcd=(1, 1, 1, 0),
            pearl_lit=(3, 0, 0, 2),
            pearl_cd=(2, 2, 0, 1),
            pearl_dreamlit=True,
            cb=(120, 0, 40, 20),
        )
        both = hits.damage(state, "sw_bounce")
        self.assertAlmostEqual(hits.elation(state, 0), hits.elation(State(), 0) + 0.32)
        self.assertAlmostEqual(hits.crit_stats(state, 0)[1], hits.crit_stats(State(), 0)[1] + 0.24)
        state.pearl_eagle = True
        self.assertLess(hits.damage(state, "sw_bounce"), both)
        self.assertAlmostEqual(hits.elation(state, 0), hits.elation(State(), 0) + 0.16)
        self.assertAlmostEqual(hits.crit_stats(state, 0)[1], hits.crit_stats(State(), 0)[1] + 0.12)
        self.assertAlmostEqual(hits.elation(state, 3), hits.elation(State(), 3))
        self.assertAlmostEqual(hits.elation(state, 2), hits.elation(State(), 2) + 0.16)
        self.assertAlmostEqual(hits.crit_stats(state, 3)[1], hits.crit_stats(State(), 3)[1])

    def test_individual_buff_durations(self):
        state = State(respen=(0, 1, 0, 0), certified=(0, 0, 1, 0))
        self.assertAlmostEqual(hits.crit_stats(state, 2)[1], hits.CD[2] + 0.4)
        self.assertAlmostEqual(hits.crit_stats(state, 3)[1], hits.CD[3])
        self.assertAlmostEqual(
            hits.damage(state, "yg_basic") * 0.8, hits.damage(State(), "yg_basic")
        )
        self.assertAlmostEqual(hits.damage(state, "aha_basic"), hits.damage(State(), "aha_basic"))

    def test_input_validation(self):
        for skill, kw in [
            ("bogus", {}),
            ("yg_boon", {}),
            ("sw_basic", {"targets": 0}),
            ("sw_box", {"points": -1}),
            ("aha_ult", {"mode": "fake"}),
        ]:
            with self.subTest(skill=skill), self.assertRaises(ValueError):
                hits.damage(State(), skill, **kw)


if __name__ == "__main__":
    unittest.main()
