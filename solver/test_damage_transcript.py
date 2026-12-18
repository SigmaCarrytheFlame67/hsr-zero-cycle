import unittest

import damage_transcript as dt


class DamageTranscriptTests(unittest.TestCase):

    def test_steam_wash_is_ten_percent_of_max_hp_in_both_phases(self):
        assert int(dt.HP1 * 0.1) == 1_935_799
        assert int(dt.HP2 * 0.1) == 2_322_959


    def test_anchor_reproduces_phase1_ult3_exactly(self):
        aoe, bounce, extra, total = dt.predict(1, False, False)
        assert abs(aoe - 108_233) < 2 and abs(bounce - 117_650) < 2
        assert abs(total - 1_214_548) < 3


    def test_ult3_to_ult4_factor_is_far_beyond_the_break_multiplier(self):
        assert abs(dt.K_STATE - 3.7506) < 1e-3
        assert dt.K_STATE > 3 * (1 / 0.9)


    def test_counter_steps_decompose_into_bounce_plus_extra(self):
        for _, _, label, _, _, _, frames, bounce, extra, _ in dt.ULTS:
            if bounce is not None and label != "Phase 1 Ult 3":
                assert frames[-1] - frames[-2] in (bounce + extra, 2 * bounce + extra), label


if __name__ == "__main__":
    unittest.main()
