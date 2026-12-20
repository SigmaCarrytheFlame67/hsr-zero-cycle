"""Aeon ★ Aha unit, cross-kit and account-global regressions."""
import unittest
from unittest.mock import patch

from pommy import BOSS_HP
from universal_sim import UniversalSim, punchline_mult, units_from_payload


# Non-interacting party. Every check starts with a real battle entry.
def battle(e=0, *, allies=("1201", "1105", "1002"), adds=False, tech=False,
           dimension=-1, cone="20000", sup=1, spd=100., actor="1511",
           global_aha=False, global_aha_base_spd=94):
    party = []
    for i, key in enumerate((actor, *allies)):
        config = dict(char_id=key, eidolon=e if not i else 0,
                      cone_id=cone if not i else "20000",
                      superimposition=sup if not i else 1, cavern_id="102",
                      planar_id="301", spd=spd if not i else 100., err=100.,
                      cr=0., cd=.5)
        party.append(config)
    units = units_from_payload(dict(units=party, speed_mode="fixed", global_aha=global_aha,
                                    global_aha_base_spd=global_aha_base_spd))
    s = UniversalSim(units, seed=2, tech_starter=0, active_dim_slot=dimension,
                     use_tech=[tech, False, False, False])
    s.init_battle()
    s.p1_opening_pending = False
    if not adds:
        s.adds.clear()
    s.record = True
    return s


def act(s, kind, arg, i=0):
    s._start_turn(i)
    s.active_unit = i
    s.step((kind, i, arg))


def fire(s):
    s._fire_ability(s.inserts.abilities.pop(0))
    s._finish_action()


class GlobalTests(unittest.TestCase):
    def test_on_team_base_speed_and_signature(self):
        for cone, rank, base in (("20000", 1, 94), ("23065", 1, 106),
                                 ("23065", 3, 110), ("23065", 5, 114)):
            with self.subTest(rank=rank, cone=cone):
                s = battle(cone=cone, sup=rank, spd=181)
                self.assertEqual(s.units[0].base_spd, base)
                self.assertEqual(s.spd[0], 193)  # specified panel + stage
                self.assertEqual(s._aeon_base_spd(), base)
                self.assertAlmostEqual(s.aha_spd, base + .2 * 193)

    def test_off_team_only_speeds_up_an_existing_instant(self):
        s = battle(actor="1502", adds=True)
        old = s.aha_spd
        self.assertEqual(s._aeon_base_spd(), 80)
        s = battle(actor="1502", adds=True, global_aha=True)
        self.assertAlmostEqual(s.aha_spd, old + 14)
        s = battle(actor="1502", adds=True, global_aha=True, global_aha_base_spd=106)
        self.assertAlmostEqual(s.aha_spd, old + 26)
        self.assertEqual((s.n_elation, s.aha_slot, s.elation_order), (1, -1, (0,)))
        s.gain_punchline(50)
        s._apply_dmg("boss", BOSS_HP[1] * .50, killer=0)
        s._apply_dmg(s.adds[0], 40., killer=0)
        self.assertEqual((s.elation_debt, s.adds[0].debt), (0., 0.))
        self.assertNotIn("aha_crit", s.inserts.abilities)
        self.assertEqual((s.aha_wish, s.ascend, s.aha_cone_def_ign), (0, 0, 0.))
        s._spawn_phase(2)
        self.assertEqual(s.boss_hp, BOSS_HP[2])

    def test_off_team_no_elation_no_instant(self):
        s = battle(actor="1202", global_aha=True)
        self.assertEqual(s.elation_order, ())
        self.assertEqual(s.aha_gauge, float("inf"))
        self.assertEqual(s.aha_wish, 0)

    def test_payload_owner_precedence_and_clone(self):
        s = battle(global_aha=True, global_aha_base_spd=114)
        self.assertEqual(s._aeon_base_spd(), 94)
        cp = battle(actor="1502", global_aha=True, global_aha_base_spd=114).clone()
        self.assertTrue(cp.global_aha)
        self.assertEqual(cp._aeon_base_spd(), 114)
        self.assertEqual(cp.aha_slot, -1)
        self.assertAlmostEqual(cp.aha_spd, 114 + .20 * cp.spd[0])

    def test_wrong_path_gets_no_base_or_aura(self):
        a = battle(actor="1202", cone="23065", sup=5)
        b = battle(actor="1202")
        self.assertEqual(a.units[0].base_spd, b.units[0].base_spd)
        self.assertEqual(a.aha_cone_def_ign, 0.)

    def test_signature_requires_ally_skill_and_trigger_gap(self):
        for sup, gain, ignore in ((1, 10, .16), (5, 18, .24)):
            with self.subTest(rank=sup):
                s = battle(cone="23065", sup=sup)
                start = s.points
                act(s, "basic", -10)
                self.assertEqual((s.points, s.aha_cone_def_ign), (start, 0.))
                for ally, count in ((1, 1), (2, 1), (3, 2)):
                    act(s, "skill", ally)
                    self.assertEqual(s.points, start + gain * count)
                    self.assertEqual(s.aha_cone_def_ign, ignore)
                    fire(s)
                s._spawn_phase(2)
                self.assertEqual(s.aha_cone_def_ign, ignore)


class AeonTests(unittest.TestCase):
    def test_skill_levels_every_eidolon(self):
        for e in range(7):
            with self.subTest(e=e):
                s = battle(e)
                self.assertEqual(s.aha_wish, 5 if e >= 1 else 0)
                self.assertEqual(s.energy[0], 0.)
                act(s, "basic", -10)
                self.assertEqual(s.hit_log[-1][2:4], ("elation", .55 if e >= 3 else .5))
                self.assertEqual(s.sp, 4)
                self.assertEqual(s.boss_tough, 470)
                self.assertEqual(s.aha_wish, 6 if e >= 1 else 1)
                act(s, "skill", 1)
                self.assertEqual(s.sp, 3)
                self.assertEqual(s.inserts.abilities, ["emanator"])
                fire(s)
                self.assertEqual((s.sp, s.boss_tough), (4, 460))
                self.assertEqual(s.hit_log[-2][3], .55 if e >= 5 else .50)
                self.assertEqual(s.hit_log[-1][:4], (1, "King", "elation", .20))
                self.assertEqual(s.aha_wish, 7 if e >= 1 else 2)
                s.trigger_elation(0, 18)
                self.assertEqual(s.hit_log[-1][3], .66 if e >= 5 else (.63 if e >= 3 else .60))
                self.assertEqual(s.aha_wish, 8 if e >= 1 else 3)
                s.aha_wish = 10
                s.cast_ult(0)
                self.assertEqual(s.aha_wish, 2)
                self.assertEqual(s.boss_tough, 405)
                self.assertEqual(s.hit_log[-6][3], 2.16 if e >= 3 else 2.)
                self.assertEqual([h[3] for h in s.hit_log[-5:]], [(.648 if e >= 3 else .60)] * 5)

    def test_entry_trace_is_once_and_live_spd_tiers(self):
        for speed, bonus in ((124.9, 0.), (125., 1.2), (149.99, 1.2), (150., 1.5)):
            s = battle(spd=speed - 12.)
            self.assertAlmostEqual(s.elation_stat(0), .10 + bonus)
            self.assertEqual(s.gauge[0], 7000.)
            s.init_battle()
            self.assertEqual(s.gauge[0], 7000.)
            s.spd[0] = 151.
            self.assertAlmostEqual(s.elation_stat(0), 1.60)

    def test_technique_is_fixed_and_respects_dimension(self):
        s = battle(tech=True)
        self.assertEqual(s.inserts.actions, [("instant", 0, 20)])
        s.gain_punchline(18)
        s._insert_action(s.inserts.actions.pop(0))
        self.assertEqual((s.points, s.cb(0), s.aha_wish), (20, 40, 1))
        self.assertEqual(s.aha_gauge, 10000.)
        t = battle(tech=True, dimension=2)
        self.assertFalse(t.inserts.actions)

    def test_emanator_switch_and_attack_cardinality(self):
        s = battle(5)
        other = s.elation_stat(1)
        with patch.object(s, "_post_attack_procs", wraps=s._post_attack_procs) as post:
            act(s, "skill", 1)
            self.assertAlmostEqual(s.elation_stat(1), other + .22)
            self.assertEqual(post.call_count, 0)
            fire(s)
            self.assertEqual(post.call_count, 1)
            self.assertEqual(post.call_args.kwargs["tag"], "fua")
            self.assertTrue(post.call_args.kwargs["elation_atk"])
        s._start_turn(1, extra=True, kind="test")
        self.assertEqual(s.aha_wish, 6)
        s._start_turn(1)
        self.assertEqual(s.aha_wish, 7)
        act(s, "skill", 2)
        self.assertEqual(s.emanator, 2)
        self.assertAlmostEqual(s.elation_stat(1), other)
        s._start_turn(1)
        self.assertEqual(s.aha_wish, 8)
        s._start_turn(2)
        self.assertEqual(s.aha_wish, 9)

    def test_actions_target_all_enemies_and_only_eligible_allies(self):
        s = battle(adds=True)
        s.active_unit = 0
        self.assertEqual(set(s.legal_actions()), {("basic", 0, t) for t in (-10, -11, -12)}
                         | {("skill", 0, t) for t in (1, 2, 3)})
        s.ally_hp[3] = 0
        self.assertNotIn(("skill", 0, 3), s.legal_actions())
        for target in (0, 3, -10, 11):
            with self.assertRaises(ValueError):
                s._aeon_action("skill", target)
        self.assertEqual(s.sp, 3)
        s.sp = 0
        self.assertTrue(all(a[0] == "basic" for a in s.legal_actions()))

    def test_basic_tags_only_selected_ranger_as_elation(self):
        s = battle(adds=True)
        act(s, "basic", -12)
        self.assertEqual([a.tally for a in s.adds], [0, 2])
        self.assertEqual(s.hit_log[-1][:4], (0, "Fire", "elation", .5))

    def test_wish_heals_shields_and_overflow(self):
        s = battle(allies=("1414", "1105", "1002"))
        s.aha_wish, s.aha_heal_used = 0, False
        self.assertEqual(s.gain_energy(0, base=200., fixed=200.), 0.)
        s.heal_unit(0, 5., source=0)
        s.heal_unit(0, 5., source=-1)
        self.assertEqual(s.aha_wish, 0)
        s.heal_unit(0, 5., source=1)
        s.heal_unit(0, 5., source=2)
        s.kits[1].shield(s, 0, 100)
        self.assertEqual(s.aha_wish, 1)
        for _ in range(20):
            s._aeon_wish()
        self.assertEqual(s.aha_wish, 10)
        s.cast_ult(0)
        self.assertEqual((s.aha_wish, s.aha_heal_used), (2, False))
        s.kits[1]._grant(s, 0, 300, 3)
        self.assertEqual((s.aha_wish, s.aha_heal_used), (3, True))
        s.kits[1]._grant(s, 0, 500, 3)
        self.assertEqual(s.aha_wish, 3)

    def test_ult_cannot_recycle_its_own_refill_into_bank(self):
        s = battle()
        s.boss_tough = 1.
        s.aha_wish = 10
        s.cast_ult(0)
        self.assertTrue(s.broken)
        self.assertEqual(s.aha_wish, 8)
        self.assertTrue(s._ult_ready(0))

    def test_work_wonders_reserves_but_does_not_preempt(self):
        for e, bonus in ((0, .4), (5, .44)):
            s = battle(e)
            before, initial = s.crit_stats(1)[1], s.aha_wish
            s.gain_punchline(39, temp=True)
            s.gain_punchline(1)
            self.assertEqual(s.inserts.abilities, ["aha_crit"])
            self.assertEqual(s.crit_stats(1)[1], before)
            self.assertEqual(s.aha_wish, initial)
            s.points = 2  # temporary points already expired
            fire(s)
            self.assertAlmostEqual(s.crit_stats(1)[1] - before, bonus)
            self.assertEqual(s.aha_wish, initial + 1)
            s._end_turn(1, extra=True)
            self.assertEqual(s.aha_cd_turns[1], 3)
            for _ in range(3):
                s._end_turn(1)
            self.assertEqual(s.aha_cd_turns, [3, 0, 3, 3])
            s.do_instant(fixed=20)
            s.gain_punchline(50)
            self.assertFalse(s.inserts.abilities)
            s.do_instant()
            s.gain_punchline(40)
            self.assertEqual(s.inserts.abilities, ["aha_crit"])

    def test_control_defers_or_expires_reservations(self):
        s = battle()
        s.cc[0] = 1
        s.gain_punchline(40)
        self.assertFalse(s.inserts.abilities)
        self.assertEqual(s._aeon_pending, ("aha_crit",))
        branch = s.clone()
        branch.cleanse(0)
        branch._resolve_triggers()
        self.assertEqual(branch.inserts.abilities, ["aha_crit"])
        self.assertEqual(s._aeon_pending, ("aha_crit",))
        s._aeon_reset_threshold()
        s.cleanse(0)
        s._resolve_triggers()
        self.assertFalse(s.inserts.abilities)
        act(s, "skill", 1)
        s.cc[0] = 1
        fire(s)
        self.assertEqual(s._aeon_pending, ("emanator",))
        s.cleanse(0)
        s._resolve_triggers()
        self.assertEqual(s.inserts.abilities, ["emanator"])

    def test_faces_active_for_first_hit_then_expires_at_normal_turn_start(self):
        for e, cr, ignore in ((0, .12, .30), (2, .20, .60)):
            with self.subTest(e=e):
                s = battle(e, allies=("1503", "1105", "1002"))
                s.aha_wish = 8
                before = s.crit_stats(0)[0]
                with patch.object(s, "_critical", return_value=False):
                    s.cast_ult(0)
                self.assertEqual(s.ascend, 3)
                self.assertAlmostEqual(s.crit_stats(0)[0] - before, cr)
                self.assertEqual(s._aeon_faces[1], ignore)
                self.assertEqual(s.aha_gauge, 8000.)
                s._start_turn(0, extra=True)
                self.assertEqual(s.ascend, 3)
                s._start_turn(1)
                s._start_turn(0)
                s._start_turn(0)
                self.assertEqual(s.ascend, 1)
                s.pearl_cb = 75
                s._start_turn(0)
                self.assertEqual((s.ascend, s.pearl_cb), (0, 50))
                self.assertEqual(s.crit_stats(0)[0], before)

    def test_faces_refund_only_consumed_punchline(self):
        s = battle(2)
        s.ascend, s.points = 3, 37
        s.do_instant(fixed=20)
        self.assertEqual(s.points, 38)
        s.do_instant()
        self.assertEqual(s.points, 4)
        self.assertEqual(s.cb(0), 78)

    def test_e1_merrymake_applies_to_teammates_not_ordinary_packets(self):
        results = []
        for e in (0, 1):
            s = battle(e)
            results.append([s._deal_hit(1, "boss", 1., kind=k, points=5, can_crit=False)
                            for k in ("ordinary", "elation")])
        self.assertAlmostEqual(results[0][0], results[1][0])
        self.assertAlmostEqual(results[1][1] / results[0][1], 1.15)

    def test_e4_reads_other_live_cb_per_hit_without_consuming_layers(self):
        s = battle(4)
        def hit(i):
            return s._deal_hit(i, "boss", .5, kind="elation", points=20, can_crit=False)
        first, other = hit(0), hit(1)
        s.gain_cb(1, 30.)
        s.gain_cb(2, 10.)
        s.gain_cb(3, 5., temp=True)
        self.assertAlmostEqual(hit(0) / first, punchline_mult(65) / punchline_mult(20))
        self.assertEqual(hit(1), other)
        self.assertEqual([s.cb(i) for i in range(4)], [20, 30, 10, 5])
        s.gain_cb(0, 50.)
        self.assertAlmostEqual(hit(0) / first, punchline_mult(65) / punchline_mult(20))
        s.gain_cb(2, 10.)
        self.assertAlmostEqual(hit(0) / first, punchline_mult(75) / punchline_mult(20))

    def test_aoe_true_damage_excludes_true_and_standalone(self):
        for e, ratio in ((0, .20), (4, .25)):
            s = battle(e, adds=True)
            s._instant_damage = 0.
            nontrue = s._deal_hit(1, "boss", 1., kind="ordinary")
            s._deal_hit(1, "boss", 0., kind="ordinary", stat="flat", flat=24000.,
                        can_crit=False, mods={"true_damage": True})
            self.assertEqual(s._instant_damage, nontrue)
            s.hit_log.clear()
            s.trigger_elation(0, 20, in_instant=True)
            primary = sum(h[5] for h in s.hit_log if h[2] == "elation")
            shares = [h[5] for h in s.hit_log if h[2] == "true"]
            self.assertEqual(len(shares), 3)
            self.assertAlmostEqual(shares[0], ratio * (nontrue + primary) / 3.)
            self.assertEqual(len(set(shares)), 1)
            s._instant_damage = None
            s.hit_log.clear()
            s.trigger_elation(0, 20)
            self.assertNotIn("true", [h[2] for h in s.hit_log])

    def test_instant_shares_only_among_survivors(self):
        s = battle(adds=True)
        s.adds[0].hp = .01
        s.do_instant(fixed=20)
        shares = [h[1] for h in s.hit_log if h[2] == "true"]
        self.assertEqual(shares, ["King", "Fire"])

    def test_e6_extra_punchline_and_advance_only_after_first_ult(self):
        s = battle(6)
        s.aha_wish = 8
        start = s.points
        with patch.object(s, "_post_attack_procs", wraps=s._post_attack_procs) as post:
            def during(*args, **kw):
                self.assertEqual((s.aha_gauge, s.points), (8000., start))
            post.side_effect = during
            s.cast_ult(0)
        self.assertEqual((s.points, s.aha_gauge), (start + 100, 0.))
        self.assertEqual(s.inserts.abilities, ["aha_crit"])
        fire(s)
        self.assertEqual(s.aha_wish, 1)
        s.aha_wish, s.aha_gauge = 8, 10000.
        s.cast_ult(0)
        self.assertEqual((s.points, s.aha_gauge), (start + 100, 8000.))

    def test_debt_only_from_actual_allied_damage_then_phase_cap(self):
        for e in (0, 5, 6):
            s = battle(e, adds=True)
            floor = .20 if e == 6 else 0.
            self.assertAlmostEqual(s.boss_hp / BOSS_HP[1], 1 - floor)
            for t in s.adds:
                self.assertEqual(t.debt, floor)
                self.assertAlmostEqual(t.hp / t.max_hp, 1 - floor)
            s._apply_dmg("boss", .1 * BOSS_HP[1])  # helper, no debt
            self.assertEqual(s.elation_debt, floor)
            s._apply_dmg("boss", .5 * BOSS_HP[1], killer=1)
            self.assertAlmostEqual(s.elation_debt, floor + .125)
            s._apply_dmg("boss", 2. * BOSS_HP[1], killer=1)
            self.assertAlmostEqual(s.elation_debt, floor + .25 * (.9 - floor))
            s._finish_action()
            self.assertEqual(s.phase, 2)
            self.assertEqual(s.elation_debt, .2 if e == 6 else .1)
            self.assertAlmostEqual(s.boss_hp / BOSS_HP[2], .8 if e == 6 else .9)
            self.assertTrue(all(a.debt == floor for a in s.adds))

    def test_e6_suppression_survives_voracity_refill(self):
        s = battle(6, adds=True)
        ranger = next(a for a in s.adds if a.corrupted)
        s._apply_dmg(ranger, 2 * ranger.max_hp, killer=1)
        self.assertTrue(ranger.pending_refill)
        self.assertAlmostEqual(ranger.debt, .20 + .80 * .25)
        s._settle_kills()
        self.assertTrue(ranger.second_bar)
        self.assertAlmostEqual(ranger.hp / ranger.max_hp, .60)


if __name__ == "__main__":
    unittest.main()
