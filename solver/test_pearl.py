"""Pearl 1503 checks using the same legacy slot, queue and gauges as search."""
import unittest
from unittest.mock import patch

from kits.memory import _memo_event
from universal_sim import UnitSpec, UniversalSim


MIXED = ("1202", "1106", "1004")
ELATION = ("1501", "1511", "8009")


def battle(e=0, allies=MIXED, *, starter=0, tech=False, cone=0, aha=0, defense=2160., err=100, dream=False):
    team = []
    for slot, cid in enumerate(("1503", *allies)):
        u = UnitSpec.from_ui(slot, dict(
            char_id=cid, eidolon=e if not slot else aha if cid == "1511" else 0,
            cone_id="23055" if not slot and cone else "20000",
            superimposition=cone or 1, cavern_id="133" if not slot and dream else "102", planar_id="301",
            spd=100., err=err if not slot else 100., defense=defense,
            cr=0., cd=50., hp=5000.))
        team.append(u)
    s = UniversalSim(team, use_tech=[tech, False, False, False], tech_starter=starter)
    s.init_battle()
    s.p1_opening_pending = False
    s.record = True
    return s


def king_hits(s):
    return [(actor, kind, coeff) for actor, tgt, kind, coeff, *_ in s.hit_log if tgt == "King"]


class PearlInputs(unittest.TestCase):
    def test_technique_and_party_leader(self):
        for tech, leader, cb, learn, target, refund in (
                (False, 1, 20., 0, -1, -1), (True, 0, 40., 0, -1, -1),
                (True, 1, 40., 2, 1, 1), (True, 2, 40., 2, 2, -1)):
            s = battle(allies=("1501", "1106", "1004"), tech=tech, starter=leader)
            self.assertEqual((s.cb(0), s.learn, s.archetype, s.firewall), (cb, learn, target, refund))
            self.assertIsNone(s.kits[0])

    def test_living_character_targets_only(self):
        s = battle()
        s.energy[0] = 180.
        s.ally_hp[2] = 0.
        self.assertEqual(s.legal_actions(), [("ult", 0, 1), ("ult", 0, 3), ("wait", -1, -1)])
        for target in (0, 2, 11, -10):
            with self.assertRaises(ValueError):
                s.step(("ult", 0, target))
            self.assertEqual(s.energy[0], 180.)
        s.ally_hp[1:] = [0.] * 3
        self.assertFalse(s.can_ult(0))

    def test_basic_replacement_preserves_skill(self):
        s = battle(tech=True, starter=1)
        s.active_unit = 0
        self.assertEqual(set(s.legal_actions()), {("eba", 0, -1), ("skill", 0, -1)})
        with self.assertRaises(ValueError):
            s.step(("basic", 0, -10))
        s.step(("skill", 0, -1))
        self.assertEqual((s.sp, s.energy[0], s.learn, s.cb(0)), (2, 120., 2, 50.))
        self.assertEqual(s.generic_team_dmg, 0.)
        self.assertEqual(s.ally_shield, [0.] * 4)
        for charge in (1, 0):
            s.active_unit = 0
            s.step(("eba", 0, -1))
            self.assertEqual(s.learn, charge)
        self.assertEqual((s.sp, s.energy[0], s.archetype), (4, 180., -1))
        self.assertEqual(king_hits(s), [(0, "ordinary", 1.)] * 2)
        s.energy[0] = s.sp = 0
        s.active_unit = 0
        self.assertEqual(s.legal_actions(), [("basic", 0, code) for code in s._enemy_target_options()])
        with self.assertRaises(ValueError):
            s.step(("eba", 0, -1))
        s.step(("basic", 0, -10))
        self.assertEqual((s.sp, s.energy[0], king_hits(s)[-1]), (1, 20., (0, "ordinary", .9)))

    def test_advance_retarget_and_pre_turn_limit(self):
        for n, delta in ((1, 1000), (2, 1500), (3, 3000), (4, 3000)):
            allies = ELATION[:n - 1] + MIXED[n - 1:]
            for e in (0, 2):
                s = battle(e, allies)
                s.gauge = [10000.] * 4
                s.energy[0] = 180
                s.step(("ult", 0, 3))
                expected = [10000 - delta if j == 3 or (e and 0 < j < n) else 10000 for j in range(4)]
                self.assertEqual(s.gauge, expected)
                self.assertEqual((s.learn, s.archetype, s.energy[0], s.cb(0)), (3, 3, 5., 40.))
                self.assertEqual(s.inserts.count("pearl"), int(n == 4))
        s = battle(2, ELATION)
        s._start_turn(1)
        s.cast_ult(0, 1)
        self.assertEqual(s.gauge[1], 0.)
        s.settle(.001)
        self.assertEqual(s.av, 0.)
        self.assertEqual((s.active_unit, s.active_kind), (1, "pearl"))
        s.energy[0] = 180.
        self.assertFalse(s.can_ult(0))

    def test_firewall_no_stack_no_err_and_survives_last_charge(self):
        s = battle(allies=("1501", "1502", "1004"), starter=1, tech=True, err=150)
        s.cast_ult(0, 2)
        self.assertEqual((s.energy[0], s.firewall), (7.5, 2))
        s.learn = 1
        s._pearl_action("eba", -1)
        self.assertEqual((s.archetype, s.firewall), (-1, 2))
        s.energy[0] = 0.
        s.cast_ult(2, 2)
        self.assertEqual((s.energy[0], s.firewall), (90., -1))
        s.cast_ult(2, 2)
        self.assertEqual(s.energy[0], 90.)
        s.cast_ult(0, 3)
        self.assertEqual(s.firewall, -1)


class DreamlitActor(unittest.TestCase):
    def test_cb_is_checked_before_ult_and_refresh_is_per_recipient(self):
        s = battle(dream=True)
        s.pearl_cb = 9.9
        s.cast_ult(0, 2)
        self.assertEqual(s.dream_turns, [0, 0, 3, 0])
        self.assertFalse(any(s.dream_cd_turns))
        self.assertGreater(s.cb(0), 10.)
        s._start_turn(1)
        s.cast_ult(0, 1)
        self.assertEqual(s.dream_cd_turns[:4], [3] * 4)
        s._end_turn(1)
        self.assertEqual(s.dream_turns, [0, 3, 3, 0])
        self.assertEqual(s.dream_cd_turns[:4], [3] * 4)
        s._start_turn(2)
        s.cast_ult(0, 1)  # refresh CD for everyone, Elation only for slot 1
        s._end_turn(2)
        self.assertEqual((s.dream_turns[2], s.dream_cd_turns[2]), (2, 3))
        for _ in range(3):
            s._start_turn(1)
            s._end_turn(1)
        self.assertEqual((s.dream_turns[1], s.dream_cd_turns[1]), (0, 0))
        self.assertEqual(s.dream_cd_turns[0], 3)

    def test_extra_does_not_tick_and_ascended_echo_skips_current_turn(self):
        s = battle(0, ELATION, dream=True)
        s._start_turn(1)
        s.cast_ult(0, 1)
        s.ascend = 1
        s._start_turn(1, True, "pearl")
        s._end_turn(1, True, "pearl")
        self.assertEqual(s.dream_turns[1], 3)
        self.assertEqual(s.dream_cd_turns[1], 3)
        s._end_turn(1)
        self.assertEqual(s.cb_layers[1][-1], [3., 2])
        self.assertEqual((s.dream_turns[1], s.dream_cd_turns[1]), (3, 3))

    def test_last_stack_survives_buffer_and_refresh_cancels_expiry(self):
        s = battle(dream=True)
        s.dream_turns[1] = s.dream_cd_turns[1] = 1
        s._start_turn(1)
        s._end_turn(1, followups=True)
        self.assertEqual((s.dream_turns[1], s.dream_cd_turns[1]), (1, 1))
        fresh = s.clone()
        fresh.cast_ult(0, 1)
        fresh._pearl_expire_dream()
        self.assertEqual((fresh.dream_turns[1], fresh.dream_cd_turns[1]), (3, 3))
        s.settle(.001)
        self.assertEqual((s.dream_turns[1], s.dream_cd_turns[1]), (0, 0))


class PearlDefense(unittest.TestCase):
    def test_defense_steps_and_healing(self):
        for defense, bonus in ((2399., 0), (2400., .32), (2499., .32), (2500., .35), (6700., 1.40)):
            s = battle(defense=defense - 240)
            self.assertAlmostEqual(s.elation_stat(0), .2 + bonus)
            self.assertAlmostEqual(s.live_stat(0, "healing"), .20 * (.2 + bonus))

    def test_heals_cleanse_and_select_lowest_after_first_heal(self):
        for e, coef, flat in ((0, .12, 240), (5, .132, 264)):
            s = battle(e)
            s.ally_max_hp = [6000., 2000., 8000., 6000.]
            s.ally_hp = [5500., 200., 1000., 3200.]
            s.cc = [0, 1, 2, 3]
            s._pearl_action("skill", -1)
            heal = (coef * 2400 + flat) * 1.104
            self.assertEqual(s.cc, [0] * 4)
            self.assertAlmostEqual(s.ally_hp[1], 200 + heal)
            self.assertAlmostEqual(s.ally_hp[2], 1000 + 2 * heal)
            self.assertAlmostEqual(s.ally_hp[3], 3200 + heal)
            self.assertEqual(s.ally_shield, [0.] * 4)
            self.assertEqual((s.sp, s.energy[0], s.cb(0)), (2, 120., 35.))

    def test_shared_repellency_and_threshold_even_at_zero_cb(self):
        for e, low_mult in ((0, .7), (5, .67)):
            s = battle(e)
            s.pearl_cb = 1.5
            raw = 400 * (1100 + s.live_stat(1, "def")) / 1100
            self.assertAlmostEqual(s.live_stat(1, "res"), s.units[1].res + .5)
            s._enemy_hit(1, raw)
            self.assertAlmostEqual(s.ally_max_hp[1] - s.ally_hp[1], 160.)
            self.assertAlmostEqual(s.cb(0), .3)
            s.ally_hp[2] = hp = s.ally_max_hp[2] * .5
            s._enemy_hit(2, raw)
            self.assertAlmostEqual(hp - s.ally_hp[2], 400 * low_mult - 60.)
            self.assertEqual(s.cb(0), 0.)
            self.assertAlmostEqual(s.live_stat(1, "res"), s.units[1].res)
            s._enemy_hit(2, raw)
            self.assertAlmostEqual(hp - s.ally_hp[2], 800 * low_mult - 60.)

    def test_per_turn_budget_cap_and_ascension(self):
        s = battle(allies=ELATION)
        s._start_turn(0)
        self.assertEqual((s.cb(0), s.pearl_turn_cb), (25., 5.))
        s._start_turn(3, extra=True, kind="e2")
        self.assertEqual(s.pearl_turn_cb, 5.)
        for _ in range(13):
            s._start_turn(1)
        self.assertEqual((s.cb(0), s.pearl_turn_cb), (50., 50.))
        s.pearl_cb = 10.
        s._start_turn(1)
        self.assertEqual(s.cb(0), 10.)
        s._start_turn(0)
        self.assertEqual(s.cb(0), 15.)
        s.ascend = 1
        s.gain_cb(0, 100.)
        self.assertEqual(s.cb(0), 75.)
        s._start_turn(2)
        self.assertEqual((s.cb(0), s.ascend), (50., 0))

    def test_e1_two_party_saves(self):
        s = battle(1)
        for i in (1, 2):
            s.cc[i] = 1
            s._enemy_hit(i, 1e7)
            self.assertFalse(s.wiped)
            self.assertEqual(s.cc[i], 0)
            self.assertAlmostEqual(s.ally_hp[i], .5 * s.ally_max_hp[i])
        s._enemy_hit(1, 1e7)
        self.assertTrue(s.wiped)

    def test_memosprite_separate_cb_triggers_and_protection(self):
        s = battle(1, ("8007", "1106", "1004"))
        k = s.kits[1]
        k._create(s)
        _memo_event(s, "start", 1)
        self.assertEqual(s.cb(0), 25.)
        s.trigger_elation(0, 5)
        s._post_attack_procs(1, ["boss"], elation_atk=False, is_summon=True)
        self.assertEqual((s.pearl_proc[1], s.pearl_memo_proc), (True, 0))
        self.assertEqual(king_hits(s), [(1, "elation", .1)])
        k.receive_memo_hit(s, 3500., "boss")
        self.assertAlmostEqual(s.cb(0), 21.7)
        before = k.fraction
        s._pearl_action("skill", -1)
        self.assertGreater(k.fraction, before)
        k.receive_memo_hit(s, 1.e7, "boss")
        self.assertEqual((k.present, s.pearl_saves), (False, 2))

    def test_lethal_hit_order_between_blade_pearl_and_castorice(self):
        s = battle(1, ("1507", "1407", "1106"))
        blade, castorice = s.kits[1:3]
        blade.zone = True
        s._enemy_hit(1, 1.e7)
        self.assertFalse(blade.zone)
        self.assertEqual(s.pearl_saves, 2)
        self.assertTrue(castorice.moon_available)
        s._enemy_hit(1, 1.e7)
        self.assertEqual(s.pearl_saves, 1)
        self.assertTrue(castorice.moon_available)
        self.assertFalse(s.wiped)


class PearlDamage(unittest.TestCase):
    def test_eidolons_and_zero_cb_rider(self):
        for e, ratio in enumerate((.1, .1, .1, .105, .21, .22, .22)):
            s = battle(e)
            s.trigger_elation(0, 50)
            s.trigger_elation(0, 50)
            self.assertEqual((s.energy[0], s.cb(1)), (100., 0))
            s._post_attack_procs(1, ["boss", "boss"], elation_atk=False)
            s._post_attack_procs(1, ["boss"], elation_atk=False)
            self.assertEqual(king_hits(s), [(1, "elation", ratio)])

    def test_e1_ally_buffs_e2_merry_and_e4_rider(self):
        for n, bonus, ratio in ((1, 0, .22), (2, .1, .33), (3, .2, .44), (4, .6, .88)):
            allies = ELATION[:n - 1] + MIXED[n - 1:]
            lo, mid, hi = (battle(e, allies) for e in (0, 1, 5))
            for j in range(4):
                self.assertAlmostEqual(hi.elation_stat(j) - lo.elation_stat(j), bonus)
            a = mid._deal_hit(0, "boss", 1., can_crit=False)
            b = hi._deal_hit(0, "boss", 1., can_crit=False)
            self.assertAlmostEqual(b / a, 1.15)
            hi.adds.clear()  # Sparxie's Fire packet would be immune during the Fire field.
            hi.trigger_elation(0, 50)
            hi._post_attack_procs(1, ["boss"], elation_atk=False)
            self.assertEqual(king_hits(hi)[-1], (1, "elation", ratio))

    def test_enhanced_packet_owners_last_charge_and_e6_pen(self):
        for e in range(7):
            s = battle(e, allies=("1501", "1106", "1004"), tech=True, starter=1)
            s.learn = 1
            s.cb_layers[1] = []
            with patch.object(s, "_deal_hit", wraps=s._deal_hit) as hits:
                s._pearl_action("eba", -1)
                observed = [(c.args[0], c.args[2], c.kwargs.get("stat_unit", 0),
                             c.kwargs.get("tough_dmg", 0)) for c in hits.call_args_list if c.args[1] == "boss"]
            expected = [(0, 1., 0, 30.), (0, .15, 0, 0)]
            if e == 6:
                expected.append((0, 2.4, 1, 0))
            expected.append((0, .66 if e >= 3 else .60, 1, 0))
            self.assertEqual(observed, expected)
            self.assertEqual((s.learn, s.archetype), (0, -1))
            s.adds.clear()
            prior = s._deal_hit(1, "boss", 1., elem="Fire", can_crit=False)
            s._pearl_learn(1, 1)
            boosted = s._deal_hit(1, "boss", 1., elem="Fire", can_crit=False)
            self.assertGreater(prior, 0.)
            self.assertAlmostEqual(boosted / prior, 1.2 if e == 6 else 1.)
        s = battle(6, tech=True, starter=1)
        s._pearl_action("eba", -1)
        self.assertEqual(king_hits(s), [(0, "ordinary", 1.), (0, "elation", 2.4)])

    def test_extra_receipts_retention_and_nonrecursive_energy(self):
        for e, aeon, asc, mult, keep in ((0, 0, 0, 1, 0), (0, 0, 1, 1, .1), (2, 2, 1, 2, .2)):
            s = battle(e, ELATION, aha=aeon)
            s.ascend = asc
            pl, cb = s.points, s.cb(1)
            s._start_turn(1, True, "pearl")
            self.assertEqual((s.points - pl, s.cb(1) - cb), (60 * mult, 30 * mult))
            s.gain_punchline(5)
            s.gain_cb(1, 4)
            s.ascend = 0  # retention was already sampled
            s._end_turn(1, True, "pearl")
            self.assertEqual(s.cb(1), cb + 4 + keep * 30 * mult)
            self.assertEqual(s.points, pl + 5 + keep * 60 * mult)
            self.assertEqual(s.temp_cb_unit, -1)
        s = battle(0, ("1502", "1505", "1511"))
        s.ascend = 1
        start = s.cb(1)
        s._start_turn(1, True, "pearl")
        self.assertEqual(s.cb(1), start + 15)
        eva = s.energy[2]
        s._end_turn(1, True, "pearl")
        self.assertEqual(s.cb(1), start + 1.5)
        self.assertEqual(s.energy[2], eva + 6.75)

    def test_signature_per_enemy_and_wish(self):
        for sup in range(1, 6):
            s = battle(allies=ELATION, cone=sup, err=150.)
            s.ally_hp[1] -= 2400.
            before = s.ally_hp[1]
            base = s._deal_hit(0, "boss", 1., kind="ordinary", can_crit=False)
            s.trigger_elation(0, 20)
            self.assertEqual((s.energy[0], s.aha_wish), (107.5, 1))
            self.assertAlmostEqual(s.ally_hp[1] - before, 2400 * (.1 + .025 * (sup - 1)) * 1.204)
            copy = s.clone()
            copy.trigger_elation(0, 30)
            self.assertEqual(copy.aha_wish, 1)
            for j in range(4):
                after = copy._deal_hit(0, "boss", 1., kind="ordinary", can_crit=False)
                self.assertAlmostEqual(after / base, 1 + (.22 + .055 * (sup - 1) if j < 3 else 0.))
                copy.enemy_end("boss")
            self.assertEqual(len(copy.pearl_ink), len(copy.adds))
            self.assertEqual(len(s.pearl_ink), len(s.adds) + 1)
            s._spawn_phase(2)
            self.assertFalse(s.pearl_ink)


if __name__ == "__main__":
    unittest.main()
