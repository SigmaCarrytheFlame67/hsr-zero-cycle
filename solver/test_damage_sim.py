"""Checks of the buff/debuff damage simulation against the video's damage counter. Run: python -m unittest test_damage_sim"""
import unittest

import damage_sim as S
from damage_transcript import D, D4, EXTRA

AS_WRITTEN, KEPT, NO_PEN = (S.SCENARIOS[k] for k in ("as written", "CB kept", "CB kept, no P1 RES PEN"))


class Phase1(unittest.TestCase):
    def test_safeguard_and_breach_explain_the_break_jump_on_direct_hits(self):
        # Ult 3 -> Ult 4, x2.5 removed: Toughness 1/0.9, Safeguard 1/0.5, Breach (1+0.43+1)/(1+0.43)
        st3 = S.ults()["Phase 1 Ult 3"][1]
        st4 = S.ults()["Phase 1 Ult 4"][1]
        pred = S.factors(st4)["direct"] / S.factors(st3)["direct"]
        self.assertAlmostEqual(pred / (D4 / D), 1, delta=0.001)

    def test_extra_hit_scales_like_an_unboosted_elation_hit(self):
        p = S.predict("Phase 1 Ult 4")
        self.assertAlmostEqual(p["extra"] / 161_579, 1, delta=0.0001)
        self.assertAlmostEqual(S.predict("Phase 1 Ult 2")["extra"], EXTRA, delta=1)

    def test_phase1_ult4_total_matches_the_counter_in_every_scenario(self):
        for sc in S.SCENARIOS.values():
            self.assertAlmostEqual(S.predict("Phase 1 Ult 4", sc=sc)["lone_total"] / 11_115_260, 1, delta=0.001)

    def test_phase1_ult2_bounce_within_one_percent(self):
        self.assertAlmostEqual(S.predict("Phase 1 Ult 2")["bounce"] / 116_366, 1, delta=0.01)

    def test_safeguard_is_off_only_while_broken(self):
        for label, (t, st) in S.ults().items():
            self.assertEqual(st["safeguard"], not st["broken"], label)


class Phase2(unittest.TestCase):
    def test_documented_rules_cannot_reach_phase2_ult3_even_at_the_punchline_ceiling(self):
        # With Evanescia's Punchline at 6.0 (any CB rule at all), a phase-2 factor of more than x1.05 is still missing.
        self.assertGreater(165_175 / S.ceiling_bounce("Phase 2 Ult 3", AS_WRITTEN), 1.05)

    def test_yg_respen_is_up_at_phase1_ults_as_written(self):
        for label in ("Phase 1 Ult 2", "Phase 1 Ult 3", "Phase 1 Ult 4"):
            self.assertIn("yg_respen", S.ults()[label][1]["effects"])

    def test_contradicted_no_p1_respen_diagnostic_still_reproduces_numbers(self):
        p = S.predict("Phase 2 Ult 3", sc=NO_PEN)
        self.assertAlmostEqual(165_175 / p["bounce"], 1, delta=0.02)
        self.assertAlmostEqual(60_298 / p["extra"], 1, delta=0.025)
        self.assertGreaterEqual(S.predict("Phase 2 Ult 4", sc=NO_PEN)["lone_total"], S.P2_NEED)

    def test_as_written_finisher_falls_short(self):
        self.assertLess(S.predict("Phase 2 Ult 4", sc=AS_WRITTEN)["lone_total"], S.P2_NEED)


if __name__ == "__main__":
    unittest.main()
