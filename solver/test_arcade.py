"""Live E0–E6 dispatch, meter boundaries, split attacks, inserts and both cones."""
import unittest
from unittest.mock import patch

from action_priority import priority_of
from input_windows import describe
from kits.arcade import SilverWolf999, Sparxie
from light_cones import get_lc_effect
from universal_sim import UnitSpec, UniversalSim, format_path, punchline_mult


def fight(cid="1506", e=0, *, allies=("1001", "1002", "1003"), cone="20000", sup=1,
          tech=False, aha_e=0, starter=0, seed=4, adds=False, buff="magic", err=100.):
    units = []
    for slot, key in enumerate((cid, *allies)):
        units.append(UnitSpec.from_ui(slot, dict(
            char_id=key, eidolon=e if slot == 0 else aha_e if key == "1511" else 0,
            cone_id=cone if not slot else "20000", superimposition=sup if not slot else 1,
            cavern_id="102", planar_id="mixed", spd=160., err=err if not slot else 100.,
            cr=100., cd=100., atk=3000.,
        )))
    s = UniversalSim(units, tech_starter=starter, use_tech=[tech, False, False, False],
                     seed=seed, as_buff=buff)
    s.record = True
    s.init_battle()
    s.p1_opening_pending = False
    if not adds:
        s.adds = []
        s.boss_hp = 1e10
        s.boss_tough = 1000.
    return s


def use(s, action):
    s.settle(1.)
    if action not in s.legal_actions():
        raise AssertionError((s.av, s.legal_actions(), action))
    s.step(action)


def ready(s, actor=0):
    s._adv_gauge(actor, 10000.)


def enter(s, points=60):
    s.gain_mmr(points - s.mmr)
    use(s, ("ult", 0, 0))


def ability(s):
    name = s.inserts.abilities.pop(0)
    s._fire_ability(name)
    s._finish_action()
    return name


class SilverWolfTests(unittest.TestCase):
    def test_all_eidolons_ordinary_and_skill(self):
        for e in range(7):
            with self.subTest(e=e):
                s = fight(e=e)
                k = s.kits[0]
                self.assertIsInstance(k, SilverWolf999)
                self.assertEqual((s.mmr, s.energy[0], s.cb(0)), (1, 0., 20))
                s.gain_energy(0, 120)
                self.assertEqual(s.energy[0], 0.)
                ready(s)
                use(s, ("skill", 0, -1))
                self.assertEqual((s.sp, s.points, s.mmr), (2, 6, 6))
                self.assertEqual([h[3] for h in s.hit_log], [1.76 if e >= 3 else 1.6,
                                                           .44 if e >= 5 else .4])
                self.assertEqual(s.boss_tough, 990)
                k.act(s, "basic", -10)
                self.assertEqual(s.sp, 3)
                self.assertEqual(s.hit_log[-2][3], 1.1 if e >= 3 else 1.)
                self.assertEqual(k.p(8), 2.64 if e >= 3 else 2.4)
                self.assertEqual(k.p(3, 2), .99 if e >= 5 else .9)

    def test_technique_is_bean_without_rng_or_starter_and_no_second_wave(self):
        s = fight(tech=True, starter=1, adds=True)
        self.assertEqual(s.inserts.abilities, ["kit:0:-1:sw_bean"])
        self.assertEqual(s.points, 1)
        with patch.object(s, "_deal_hit", wraps=s._deal_hit) as hits:
            ability(s)
        self.assertTrue(hits.call_args_list)
        self.assertTrue(all(c.kwargs["points"] == 99 for c in hits.call_args_list))
        self.assertEqual((s.sp, s.points, s.mmr, s.box_rate), (3, 4, 4, 1.))
        self.assertEqual(s.item_weights, [1., 1., 1.])
        s._spawn_phase(2)
        self.assertNotIn("kit:0:-1:sw_bean", s.inserts.abilities)

    def test_meter_cap_temp_gain_and_aha_ascension(self):
        for e, cap, score in ((0, 360, 2), (2, 999, 5)):
            with self.subTest(aha=e):
                s = fight(allies=("1511", "1001", "1002"), aha_e=e)
                s.gain_punchline(60, temp=True)
                self.assertEqual(s.mmr, 62)
                s.gain_mmr(500)
                self.assertEqual(s.mmr, 300)
                s.ascend = 3
                s.gain_cb(0, 13)
                self.assertEqual(s.mmr, 300 + score)
                s.gain_mmr(1000)
                self.assertEqual(s.mmr, cap)
                s.ascend = 0
                s.gain_mmr(1)
                self.assertEqual(s.mmr, cap)

    def test_crit_and_spd_conversion_and_e5_scalars(self):
        for e, chance, damage in ((0, .004, .008), (5, .0044, .0088)):
            s = fight(e=e)
            k = s.kits[0]
            s.mmr = 100
            cr, cd = k.crit(s, 1 - 23.1 * chance, 1.)
            self.assertEqual(cr, 1.)
            self.assertAlmostEqual(cd, 1 + 76 * damage)
            s.ascend = 1
            self.assertAlmostEqual(k.crit(s, 1., 1.)[1], 1.4 + 100 * damage)
            for speed, value in ((159.99, 0.), (160., .5), (161.9, .52), (300, 2.5)):
                s.spd[0] = speed
                self.assertAlmostEqual(k.elation_bonus(s), value)

    def test_ultimate_60_spent_then_cone_and_trace_e2_boundary(self):
        for initial, final, pending in ((139, 119, 0), (140, 120, 1), (260, 240, 1)):
            s = fight(e=2, cone="23057")
            s.respen[0] = s.dream_turns[0] = s.aha_cd_turns[0] = 2
            enter(s, initial)
            self.assertEqual((s.mmr, s.god, s.e2_bank), (final, 3, final))
            self.assertEqual(s.inserts.count("e2"), pending)
            self.assertEqual((s.respen[0], s.dream_turns[0], s.aha_cd_turns[0]), (3, 3, 3))
            self.assertEqual(s.cb_layers[0][0][1], 3)
            self.assertFalse(s.city_ready)
            self.assertEqual(s.gauge[0], 0.)
            self.assertFalse(s.can_ult(0))
            if pending:
                s.settle(1.)
                self.assertEqual((s.god, s.e2_bank, s.active_kind), (4, final - 120, "e2"))
                self.assertEqual(s.legal_actions(), [("eba", 0, -1)])
                use(s, ("eba", 0, -1))
                self.assertEqual((s.god, s.av), (3, 0.))
                self.assertEqual(s.inserts.count("e2"), int(final == 240))

    def test_e2_extends_only_the_recipients_positive_clocks(self):
        s = fight(e=2, allies=("1202", "1224", "1306"))
        _, tingyun, march, sparkle = s.kits
        tingyun.act(s, "skill", 0)
        sparkle.put("cipher", 0, 2)
        sparkle.put("cipher", 3, 2)
        march.buffs[0] = 2
        before = tingyun.bene_turns
        enter(s)
        self.assertEqual((tingyun.bene_turns, march.buffs[0], sparkle.timers["cipher", 0]),
                         (before + 1, 3, 3))
        self.assertEqual((tingyun.ult_turns[0], sparkle.timers["cipher", 3]), (0, 2))

    def test_e4_counted_points_and_e6_merry_have_distinct_damage_effects(self):
        elation, enhanced = {}, {}
        for e in (3, 4, 5, 6):
            s = fight(e=e)
            enter(s)
            s.trigger_elation(0, 20)
            elation[e] = s.hit_log[0][5]
            use(s, ("eba", 0, -1))
            enhanced[e] = s.hit_log[6][5]
        self.assertAlmostEqual(elation[4] / elation[3], punchline_mult(120) / punchline_mult(20))
        self.assertAlmostEqual(enhanced[4] / enhanced[3], 1.)
        self.assertAlmostEqual(elation[6] / elation[5], 1.2)
        self.assertAlmostEqual(enhanced[6] / enhanced[5], 1.2 * 1.5)

    def test_exit_priority_retention_and_three_basics_rearm_cone(self):
        for e in (0, 1):
            s = fight(e=e, cone="23057", sup=5)
            enter(s, 132)
            self.assertEqual(s.mmr, 132)
            k = s.kits[0]
            with patch.object(k, "_roll_item", return_value=1):
                for remaining in (2, 1, 0):
                    ready(s)
                    use(s, ("eba", 0, -1))
                    self.assertEqual(s.god, remaining)
            self.assertTrue(s.city_ready)
            self.assertTrue(k.in_godmode)
            self.assertFalse(s._ult_ready(0))
            s.inserts.request("fox")
            s.inserts.request("field_Fire")
            self.assertEqual(s.inserts.abilities, ["field_Fire", "kit:0:-1:sw_exit", "fox"])
            self.assertEqual(priority_of("kit:0:-1:sw_exit"), 85)
            self.assertEqual(priority_of("kit:0:-1:sw_box"), 95)
            s.inserts.abilities.pop(0)
            ability(s)
            self.assertFalse(k.in_godmode)
            self.assertEqual(s.mmr, 26 if e else 0)

    def test_elation_thresholds_before_and_after_godmode(self):
        for e in range(7):
            s = fight(e=e)
            for n, delta in ((19, 15), (20, 35), (39, 35), (40, 55)):
                before = s.mmr
                s.trigger_elation(0, n)
                self.assertEqual(s.mmr - before, delta)
            self.assertEqual(s.hit_log, [])
            enter(s, 141)
            before = s.mmr
            s.box_rate = .04
            with patch.object(s, "_deal_hit", wraps=s._deal_hit) as hits:
                s.trigger_elation(0, 20)
            self.assertEqual(s.mmr - before, 20)
            self.assertEqual(s.box_rate, 1)
            self.assertEqual(len(hits.call_args_list), 6)
            self.assertEqual(s.boss_tough, 940)
            self.assertEqual(hits.call_args.kwargs["points"], 120 if e >= 4 else 20)
            self.assertAlmostEqual(s.hit_log[-1][3], (.99 if e >= 5 else .945 if e >= 3 else .9))

    def test_box_rate_uses_success_only_and_real_or_virtual_costs(self):
        s = fight()
        enter(s)
        with patch.object(s.rng, "random", side_effect=(.9, .1, .05, .01)):
            s.spend_sp(1, -2)
            self.assertEqual(s.inserts.abilities, ["kit:0:-1:sw_box"])
            self.assertAlmostEqual(s.box_rate, .2)
            s.spend_sp(1, -3, virtual=True)
        self.assertEqual((s.sp, len(s.inserts.abilities)), (1, 3))
        self.assertAlmostEqual(s.box_rate, .008)
        s.cb_layers[0] = []
        s.spend_sp(1, -1)
        self.assertEqual(len(s.inserts.abilities), 3)

    def test_weighted_items_and_direct_true_damage(self):
        s = fight(e=5)
        k = s.kits[0]
        s.sp, s.mmr = 1, 59
        self.assertEqual(k.weights(s), [1., 10., 10.])
        s.sp, s.mmr = 5, 300
        self.assertEqual(k.weights(s), [1., .001, .001])
        with patch.object(s.rng, "random", return_value=0.):
            k._box(s)
        self.assertEqual(s.item_weights, [.01, 1., 1.])
        self.assertEqual([h[2] for h in s.hit_log], ["elation", "true"])
        self.assertAlmostEqual(s.hit_log[1][5], .2 * s.hit_log[0][5])

    def test_enhanced_packets_are_one_attack_and_50_toughness(self):
        s = fight(e=6)
        enter(s, 160)
        k = s.kits[0]
        with patch.object(k, "_roll_item", return_value=1), \
                patch.object(s, "_deal_hit", wraps=s._deal_hit) as hits, \
                patch.object(s, "_post_attack_procs", wraps=s._post_attack_procs) as post:
            use(s, ("eba", 0, -1))
        self.assertEqual(post.call_count, 1)
        self.assertEqual(hits.call_count, 104)
        for c in hits.call_args_list:
            self.assertAlmostEqual(c.kwargs["merry"], .5)
            self.assertAlmostEqual(c.kwargs["original"], 1.3)
        self.assertEqual([j for j, h in enumerate(s.hit_log) if h[3] == .99], [34, 69, 102])
        self.assertEqual(s.hit_log[-1][3], 1.1)
        self.assertAlmostEqual(s.boss_tough, 950)
        self.assertEqual(s.sp, 5)
        self.assertEqual(s.box_rate, 1.)

    def test_enhanced_shots_without_cb_stay_ordinary_but_boxes_are_elation(self):
        s = fight()
        s.cb_layers[0] = []
        enter(s)
        with patch.object(s.kits[0], "_roll_item", return_value=2):
            use(s, ("eba", 0, -1))
        self.assertEqual(sum(h[2] == "ordinary" for h in s.hit_log), 101)
        self.assertEqual(sum(h[2] == "elation" for h in s.hit_log), 3)
        self.assertEqual((s.sp, s.points, s.mmr), (3, 10, 29))

    def test_interrupted_attack_resumes_remaining_shots_at_zero_av(self):
        s = fight()
        enter(s)
        s.boss_hp = 1.
        s.respen[0] = 2
        use(s, ("eba", 0, -1))
        self.assertEqual((s.phase, s.god, s.kits[0].chain, s.respen[0]), (2, 3, (99, 3), 2))
        self.assertEqual(s.inserts.actions[0][0], "kit_extra:sw_chain")
        s.adds = []
        s.p2_opening_pending = False
        with patch.object(s.kits[0], "_roll_item", return_value=1):
            use(s, ("eba", 0, -1))
        self.assertIsNone(s.kits[0].chain)
        self.assertEqual((s.av, s.god, s.respen[0]), (0., 2, 2))
        self.assertEqual(sum(abs(h[3] - .024) < 1e-9 for h in s.hit_log), 100)

    def test_e6_weakness_and_res_do_not_bypass_field(self):
        a, b = fight(e=5), fight(e=6)
        self.assertFalse(a.has_weakness("boss", "Ice"))
        self.assertTrue(b.has_weakness("boss", "Ice"))
        for elem, ratio in (("Ice", 2.5), ("Fire", 1.2)):
            d0, d1 = (s._deal_hit(1, "boss", 1., kind="ordinary", elem=elem, tough_dmg=10)
                      for s in (a, b))
            self.assertAlmostEqual(d1 / d0, ratio)
        self.assertEqual((a.boss_tough, b.boss_tough), (990, 980))
        s = fight(e=6, adds=True)
        self.assertEqual(s._deal_hit(1, "boss", 1., kind="ordinary", elem=s.adds[0].elem), 0.)
        self.assertTrue(s.boss_weakness_protected())


class SparxieTests(unittest.TestCase):
    def test_basic_bloom_and_ultimate_progression(self):
        for e in range(7):
            with self.subTest(e=e):
                s = fight("1501", e)
                k = s.kits[0]
                self.assertIsInstance(k, Sparxie)
                ready(s)
                self.assertEqual(s.energy[0], 80.)
                with patch.object(s.rng, "random", return_value=.99):
                    use(s, ("farm", 0, 1))
                self.assertEqual((s.sp, s.points, s.energy[0]), (3, 2, 120.))
                self.assertEqual(k.last_clicks, 1)
                self.assertEqual(s.boss_tough, 985.)
                self.assertEqual(len(s.hit_log), 3)
                self.assertAlmostEqual(s.hit_log[0][3], 1.32 if e >= 3 else 1.2)
                self.assertAlmostEqual(s.hit_log[1][3], .44 if e >= 5 else .4)
                self.assertAlmostEqual(s.hit_log[2][3], .22 if e >= 5 else .2)
                s.energy[0] = 160.
                use(s, ("ult", 0, 0))
                self.assertEqual((s.energy[0], s.thrill, s.points), (5., 1, 11 if e >= 4 else 6))
                self.assertEqual(s.boss_tough, 965.)
                self.assertAlmostEqual(s.hit_log[-2][3],
                                       (.54 if e >= 5 else .5) + .6 * s.elation_stat(0))
                self.assertAlmostEqual(s.hit_log[-1][3], .528 if e >= 5 else .48)
                self.assertEqual(k.e4_turns, 3 if e >= 4 else 0)

    def test_basic_earns_sp_and_bloom_without_cb_has_no_elation(self):
        s = fight("1501", 3)
        ready(s)
        use(s, ("basic", 0, -10))
        self.assertEqual((s.sp, s.energy[0]), (4, 100.))
        self.assertEqual([x[3] for x in s.hit_log], [1.1])
        s.cb_layers[0] = []
        ready(s)
        with patch.object(s.rng, "random", return_value=.98):
            use(s, ("farm", 0, 20))
        self.assertEqual((s.sp, s.energy[0], s.kits[0].last_clicks), (1, 140., 4))
        self.assertEqual([x[2] for x in s.hit_log], ["ordinary", "ordinary"])
        self.assertTrue(any("4/20 Engagement Farming" in line for line in s.timeline))

    def test_gift_pool_and_seventh_click_protection(self):
        s = fight("1501")
        s.thrill = 20
        k = s.kits[0]
        with patch.object(s.rng, "random", return_value=.99) as rolls:
            for _ in range(6):
                k._gift(s)
            self.assertEqual((k.grand, k.minor, k.minor_streak), (3, 19, 6))
            k._gift(s)
            self.assertEqual(rolls.call_count, 6)
        self.assertEqual((k.grand, k.minor, k.minor_streak), (2, 19, 0))
        self.assertEqual((s.points, s.thrill, s.sp), (9, 13, 5))
        with patch.object(s.rng, "random", return_value=0.):
            k._gift(s)
            k._gift(s)
            k._gift(s)
        self.assertEqual((k.grand, k.minor), (0, 18))
        k._reset_gifts()
        self.assertEqual((k.grand, k.minor, k.minor_streak), (3, 25, 1))

    def test_livestream_targets_and_unreal_banger_bounce_group(self):
        s = fight("1501", adds=True)
        s._spawn_phase(2)
        s.p2_opening_pending = False
        s.all_targets = True
        for a in s.adds:
            a.ff = False
        ready(s)
        s.settle(1.)
        farm = [t for t in s.legal_actions() if t[0] == "farm"]
        self.assertEqual(len(farm), 20 * len(s.live_targets()))
        self.assertIn(("farm", 0, 102), farm)
        tag = describe(s, ("farm", 0, 102))
        self.assertIn(f"2 Engagement Farming clicks + Bloom -> {s.adds[0].elem} Daybreak", tag)
        self.assertNotIn("102", tag)
        display = format_path(s.units, [("farm", 0, 102), ("farm", 0, 0)])
        self.assertIn("2 Engagement Farming clicks + Bloom -> Ranger 1", display[0])
        self.assertIn("Basic -> King Pom-Pom", display[1])
        with patch.object(s.rng, "random", return_value=.99):
            use(s, ("farm", 0, 102))
        self.assertEqual({h[1] for h in s.hit_log}, {a.elem for a in s.adds[:2]})
        self.assertEqual([h[3] for h in s.hit_log], [1.4, .7, .4, .2, .2, .2])

    def test_elation_packets_toughness_energy_and_e6_limit(self):
        for e, count, scale in ((0, 20, .25), (3, 20, .2625), (5, 20, .275), (6, 28, .275)):
            s = fight("1501", e, err=120.)
            s.trigger_elation(0, 8)
            self.assertEqual((len(s.hit_log), s.thrill), (1 + count, 2))
            self.assertAlmostEqual(s.energy[0], 86.)
            self.assertAlmostEqual(1000 - s.boss_tough, (20 + count * 5) / 3)
            self.assertEqual(s.hit_log[0][3], 2 * scale)
            self.assertTrue(all(h[3] == scale for h in s.hit_log[1:]))
            self.assertEqual(s.inserts.actions, [])
        s = fight("1501", 6)
        s.trigger_elation(0, 100)
        self.assertEqual(len(s.hit_log), 41)

    def test_e6_personal_pen_and_e2_normal_turn_counters(self):
        packets = []
        for e in (5, 6):
            s = fight("1501", e)
            s.trigger_elation(0, 10)
            packets.append(s.hit_log[0][5])
            ready(s)
            use(s, ("farm", 0, 1))
            self.assertEqual((s.kits[0].cd_turns, s.kits[0].cd_stacks), (2, 1))
        self.assertAlmostEqual(packets[1] / packets[0], 1.215 / 1.015)

    def test_instant_end_turn_and_e2_buff_duration(self):
        s = fight("1501", 2)
        k = s.kits[0]
        s.do_instant(20)
        self.assertEqual((s.points, s.thrill, s.sp), (7, 4, 3))
        self.assertEqual(s.inserts.actions, [("kit_extra:Sparxie E2", 0, 0)])
        with patch.object(s.rng, "random", return_value=.99):
            s.settle(1.)
            self.assertTrue(s.active_extra)
            self.assertFalse(s.can_ult(0))
            s.step(("farm", 0, 4))
        self.assertEqual((s.thrill, s.sp, k.cd_turns, k.cd_stacks), (0, 4, 2, 4))
        self.assertEqual((s.av, s.points, s.energy[0]), (0., 11, 125.))
        self.assertAlmostEqual(s.modifiers(0, "boss", "basic")["cd"], .40)
        self.assertAlmostEqual(s.modifiers(2, "boss", "basic")["pen"], .15)
        self.assertAlmostEqual(k.team_cd(s), .80)
        for turns in (1, 0):
            s._end_turn(0)
            self.assertEqual(k.cd_turns, turns)
        self.assertEqual(k.cd_stacks, 0)

    def test_sparxie_ult_elation_count_technique_and_trace(self):
        for others, gain, thrill in (((), 4, 1), (("1506",), 6, 1), (("1506", "1502"), 10, 4)):
            s = fight("1501", allies=others + ("1001", "1002", "1003")[len(others):],
                      tech=True, starter=3)
            self.assertEqual(s.sp, 5)
            self.assertEqual((s.hit_log[0][1], s.hit_log[0][3]), ("King", .5))
            self.assertTrue(all(row[1] == "King" for row in s.hit_log))
            self.assertAlmostEqual(s.kits[0].elation_bonus(s), .65)
            s.energy[0] = 160.
            before = s.points
            use(s, ("ult", 0, 0))
            self.assertEqual((s.points - before, s.thrill), (gain, thrill))

    def test_ascended_grand_prize_and_aha_rank2(self):
        for e, ignore, multiplier, gain in ((0, .15, 1.5, 10), (2, .20, 2.2, 14)):
            s = fight("1501", allies=("1511", "1001", "1002"), aha_e=e)
            s.ascend = 3
            s.gain_cb(0, 120)
            before = s.points
            with patch.object(s.rng, "random", return_value=.01):
                s.kits[0]._gift(s)
            self.assertEqual(s.points - before, gain)
            self.assertEqual(s.modifiers(1, "boss", "skill")["ignore"], ignore)
            s.trigger_elation(0, 12)
            self.assertAlmostEqual(s.hit_log[0][3], .5 * multiplier)
            self.assertAlmostEqual(s.hit_log[1][3], .25 * multiplier)

    def test_dazzled_by_a_flowery_world_requires_transient_and_cumulative_sp(self):
        for sup, pen, promo in ((1, .20, .20), (5, .36, .36)):
            s = fight("1501", allies=("1506", "1502", "1503"), cone="23053", sup=sup)
            k = s.kits[0]
            self.assertEqual((s.sp_cap, s.lc_team_el), (8, 0.))
            self.assertEqual(get_lc_effect("23053", sup).team_elation, 0.)
            s.spend_sp(1, -1)
            self.assertEqual(k.def_stacks, 0)
            s.spend_sp(0, -2)
            s._start_turn(1)
            s.spend_sp(0, -2, virtual=True)
            self.assertEqual(s.lc_team_el, 0.)
            self.assertAlmostEqual(k.elation_ignore(), pen)
            s.spend_sp(0, -2, virtual=True)
            self.assertAlmostEqual(s.lc_team_el, promo)
            s.spend_sp(0, -1, virtual=True)
            self.assertAlmostEqual(s.lc_team_el, promo)

    def test_sparxie_click_queues_sw_box_after_bloom_without_inline_sp(self):
        s = fight("1501", allies=("1506", "1001", "1002"))
        ready(s)
        s.settle(1.)
        self.assertEqual(s.active_unit, 0)
        s.gain_mmr(60 - s.mmr)
        use(s, ("ult", 1, 1))
        s.sp = 1
        with patch.object(s.rng, "random", return_value=.99):
            use(s, ("farm", 0, 20))
        self.assertEqual((s.sp, s.kits[0].last_clicks, s.inserts.abilities), (1, 1, ["kit:1:-1:sw_box"]))
        self.assertEqual({h[0] for h in s.hit_log}, {0})
        with patch.object(s.kits[1], "_roll_item", return_value=1):
            ability(s)
        self.assertEqual((s.sp, s.hit_log[-1][0]), (3, 1))

    def test_branch_clone_keeps_clicks_mmrs_and_rng_separate(self):
        s = fight("1501", allies=("1506", "1001", "1002"))
        ready(s)
        cp = s.clone()
        use(cp, ("farm", 0, 1))
        self.assertNotEqual(cp.mmr, s.mmr)
        self.assertEqual(s.kits[0].last_clicks, 0)
        self.assertEqual(s.kits[0].minor_streak, 0)
        self.assertEqual(s.kits[0].grand, 3)
        use(s, ("farm", 0, 1))
        self.assertEqual((cp.mmr, cp.sp, cp.points), (s.mmr, s.sp, s.points))


if __name__ == "__main__":
    unittest.main()
