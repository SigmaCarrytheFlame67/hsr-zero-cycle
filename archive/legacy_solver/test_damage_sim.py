"""Checks of the buff/debuff damage simulation against the video's damage counter. Run: python -m unittest test_damage_sim"""
import unittest

import damage_sim as S
from damage_transcript import D, D4, EXTRA

AS_WRITTEN, KEPT, NO_PEN, VERIFIED = (
    S.SCENARIOS[k] for k in ("as written", "CB kept", "CB kept, no P1 RES PEN", "verified")
)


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
    def test_phase2_ult3_needs_an_unrealistic_cb_under_every_scenario(self):
        # With the real stage buff (Go Banana, not Magic Time) the 6.0 Punchline ceiling just clears the measured
        # bounce, but only with ~11,900 CB held. Even "CB kept" (nothing expires) holds ~1,444.
        for sc in (AS_WRITTEN, S.SCENARIOS["CB kept"]):
            need = S.cb_needed("Phase 2 Ult 3", 165_175, sc)
            self.assertGreater(need, 5 * S.ults(sc)["Phase 2 Ult 3"][1]["cb"])

    def test_dreamlit_on_evanescia_only_in_phase2(self):
        for label, (t, st) in S.ults().items():
            self.assertEqual("dreamlit" in st["effects"], label.startswith("Phase 2"), label)

    def test_build_numbers_drive_the_sim(self):
        import builds
        self.assertFalse(hasattr(builds, "MAGIC_TIME_EL"))       # the run used Go Banana, not Magic Time
        self.assertAlmostEqual(builds.eva_crit_dmg(), 2.771 + 0.30 + 0.32 + 0.40 + 0.10 + 0.12)   # + Big Help 30%
        self.assertAlmostEqual(S.EL_BASE, builds.eva_elation())

    def test_yg_respen_is_up_at_phase1_ults_as_written(self):
        for label in ("Phase 1 Ult 2", "Phase 1 Ult 3", "Phase 1 Ult 4"):
            self.assertIn("yg_respen", S.ults()[label][1]["effects"])

    def test_contradicted_no_p1_respen_diagnostic_overshoots_once_dreamlit_is_in(self):
        # Before Dreamlit/Diviner this data-contradicted scenario matched phase 2 within 2%. With them it
        # overshoots the phase-2 Ult 3 bounce, so that match was a coincidence.
        p = S.predict("Phase 2 Ult 3", sc=NO_PEN)
        self.assertLess(165_175 / p["bounce"], 0.98)

    def test_as_written_finisher_falls_short(self):
        # Measured: the counter reaches 12,973,435 at the kill; the boss had 55% (12.78M) left.
        self.assertLess(S.predict("Phase 2 Ult 4", sc=AS_WRITTEN)["lone_total"], S.P2_NEED)

    def test_verified_scenario_matches_phase2_ult3_and_ult4(self):
        # With CB kept and MonsterAllDamageReduce absent on the Phase-2 boss (lost when Phase 1 ends while broken),
        # both Phase-2 Ult 3 (165,175 bounce) and Phase-2 Ult 4 (12,973,435 kill) match within 0.3%.
        p3 = S.predict("Phase 2 Ult 3", sc=VERIFIED)
        p4 = S.predict("Phase 2 Ult 4", sc=VERIFIED)
        self.assertAlmostEqual(165_175 / p3["bounce"], 1.0, delta=0.003)
        self.assertAlmostEqual(12_973_435 / (p4["aoe"] + 9 * p4["bounce"]), 1.0, delta=0.003)
        self.assertGreater(p4["aoe"] + 9 * p4["bounce"], S.P2_NEED)


if __name__ == "__main__":
    unittest.main()
