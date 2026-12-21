"""4.7 coefficients, on-turn buff lifetimes and account-only passives."""
import unittest
import universal_sim as U
from kits.revels import coefficients


def battle(e=0, y=0, *, ids=("1505", "1502", "1002", "1201"), cones=None, panels=None, **settings):
    raw = [dict(char_id=cid, cone_id="20000", superimposition=1, eidolon=rank,
                cavern_id="102", planar_id="301", spd=spd, err=100, cr=0, cd=.5)
           for cid, rank, spd in zip(ids, (e, y, 0, 0), (110., 140., 191., 185.))]
    for j, (cid, tier) in (cones or {}).items():
        raw[j].update(cone_id=cid, superimposition=tier)
    for j, panel in (panels or {}).items():
        raw[j].update(panel)
    units = U.units_from_payload(dict(units=raw, speed_mode="fixed", **settings))
    s = U.UniversalSim(units, seed=7, use_tech=[False] * 4)
    s.init_battle()
    s.p1_opening_pending = False
    s.adds.clear()
    s.record = True
    s.hit_log.clear()
    return s


class Revels(unittest.TestCase):
    def test_fortune_grants_once_at_entry_and_ignores_err(self):
        for tier in (1, 5):
            s = battle(cones={1: ("23054", tier)})
            self.assertEqual(s.energy[1], 90. + 15.)
            s.init_battle()
            self.assertEqual(s.energy[1], 105.)
        self.assertEqual(battle().energy[1], 90.)
        self.assertEqual(battle(cones={2: ("23054", 1)}).energy[2],
                         battle().energy[2])

    def test_team_relic_bonuses_and_mixed_sets(self):
        base = battle()
        lushaka = {"planar_id": "317"}
        leader = battle(panels={0: lushaka})
        self.assertEqual(leader.raw_stat(0, "atk"), base.raw_stat(0, "atk"))
        pair = battle(panels={0: lushaka, 2: lushaka, 3: lushaka})
        self.assertAlmostEqual(pair.raw_stat(0, "atk") - base.raw_stat(0, "atk"),
                               .24 * pair.units[0].base_atk)
        self.assertEqual(pair.raw_stat(1, "atk"), base.raw_stat(1, "atk"))
        shared = battle(panels={0: {"planar_id": "312"}})
        self.assertEqual(shared.penacony, (0., .10, 0., 0.))
        mixed = battle(panels={2: {"planar_id": "mixed", "cavern_id": "mixed"}})
        self.assertEqual(mixed.crit_stats(2), base.crit_stats(2))
        self.assertEqual(mixed.crit_stats(0), base.crit_stats(0))

    def test_diviner_requires_wearers_elation_skill(self):
        s = battle(panels={0: {"cavern_id": "130", "spd": 160}})
        self.assertAlmostEqual(s.crit_stats(0)[0] - battle().crit_stats(0)[0], .18)
        s._elation_cones(1)
        self.assertFalse(s.diviner)
        s._elation_cones(0)
        self.assertTrue(s.diviner)

    def test_punklorde_remembers_peak_per_branch(self):
        s = battle(panels={1: {"planar_id": "325", "spd": 80}})
        self.assertAlmostEqual(s.elation_stat(1), .38)
        self.assertEqual(s.punk_cd[1], 0.)
        # An Elation increase can unlock the first tier before a critical hit.
        s.dream_turns[1] = 1
        s._observe_planars()
        self.assertEqual(s.punk_cd[1], .20)
        later = s.clone()
        later.spd[1] = 180.
        later._observe_planars()
        self.assertEqual(later.punk_cd[1], .32)
        self.assertEqual(s.punk_cd[1], .20)
        later.spd[1] = 80.
        later.dream_turns[1] = 0
        later._observe_planars()
        self.assertLess(later.elation_stat(1), .40)
        self.assertEqual(later.punk_cd[1], .32)

    def test_joy_checks_actual_entry_elation_once(self):
        slow = battle(panels={1: {"planar_id": "329", "spd": 80}})
        fast = battle(panels={1: {"planar_id": "329", "spd": 130}})
        self.assertEqual(slow.gauge[1], 10000.)
        self.assertEqual(fast.gauge[1], 6000.)
        slow.spd[1] = 180.
        slow.init_battle()
        fast.init_battle()
        self.assertEqual(slow.gauge[1], 10000.)
        self.assertEqual(fast.gauge[1], 6000.)

    def test_ascension_and_ranks(self):
        self.assertEqual(coefficients("1505", 2).ult[:3], (1.6, 5, 1.2))
        self.assertEqual(coefficients("1505", 3).ult[:3], (1.76, 5, 1.296))
        self.assertEqual(coefficients("1505", 3).basic, (1.1,))
        self.assertEqual(coefficients("1505", 5).talent[:2], (1.1, .275))
        self.assertEqual(coefficients("1505", 5).skill[1:3], (3.3, 1.65))
        self.assertEqual(coefficients("1505", 6).elation[1], 1.21)
        self.assertEqual(coefficients("1502", 3).basic, (.99, .33))
        self.assertEqual(coefficients("1502", 3).skill[1], .22)
        self.assertEqual(coefficients("1502", 5).ult[1], .22)
        self.assertEqual(coefficients("1502", 5).talent, (.22,))

    def test_eva_e2_e4_e6(self):
        base = battle(1)
        s = battle(6)
        self.assertAlmostEqual(s.crit_stats(0)[1] - base.crit_stats(0)[1], .36)
        self.assertAlmostEqual(s.eva_ignore, .15)
        self.assertEqual(base.eva_ignore, 0.)
        s.cb_layers[0] = [[20., 2]]
        self.assertAlmostEqual(s._eva_merry(), .15)
        s.gain_cb(0, 2000, couple=False)
        self.assertAlmostEqual(s._eva_merry(), .35)
        self.assertEqual(s.cb_layers[0][-1][1], 3)
        for index in range(1, 10):
            s.energy[0] = 0.
            s._eva_after_ultimate()
            self.assertEqual(s.energy[0], 120 if index in (1, 5, 9) else 0)

    def test_eva_recycles_and_shares_once(self):
        for e, first, second in [(1, 20, 10), (2, 30, 20)]:
            s = battle(e)
            s.energy[0] = 0.
            before, donor = s.cb(0), s.cb(1)
            s.gain_cb(1, 40)
            self.assertEqual(s.cb(1) - donor, 20)
            self.assertEqual(s.cb(0) - before, first)
            s._recycle_cb(1, 20)
            self.assertEqual(s.cb(0) - before, first + second)
            self.assertEqual(s.energy[0], first + second)

    def test_cb_expires_after_queued_window_and_new_layers_survive(self):
        s = battle()
        s.cb_layers[0] = [[55., 1]]
        s._start_turn(0)
        s.gain_cb(0, 17., couple=False)
        s._end_turn(0, followups=True)
        self.assertEqual(s.cb(0), 72)
        s.gain_cb(0, 5., couple=False)
        s._expire_echo()
        self.assertEqual(s.cb(0), 22)
        self.assertEqual(s.cb_layers[0], [[17., 2], [5., 2]])
        s._end_turn(0, extra=True, kind="assist")
        s._end_turn(0)
        self.assertEqual(s.cb(0), 22)
        s._end_turn(0)
        self.assertEqual(s.cb(0), 0)

    def test_yao_zone_e2_and_instant_clock(self):
        s = battle(y=2)
        # The two fastest members in this example are not on Elation.
        base = tuple(s.spd)
        before = s.aha_spd
        self.assertAlmostEqual(before, 80 + .20 * base[1] + .10 * base[0])
        gauge = s.aha_gauge
        s._set_zone(3)
        for i, u in enumerate(s.units):
            self.assertAlmostEqual(s.spd[i] - base[i], .12 * u.base_spd)
        self.assertAlmostEqual(s.aha_spd, 80 + .20 * s.spd[1] + .10 * s.spd[0])
        self.assertEqual(s.aha_gauge, gauge)
        s._set_zone(0)
        self.assertEqual(tuple(s.spd), base)
        self.assertAlmostEqual(s.aha_spd, before)

    def test_yao_e4_only_on_her_own_instant(self):
        s = battle(y=4)
        s.cb_layers[1] = []
        t = s.clone()
        s.do_instant(40)
        t.do_instant(40, owner=1)
        self.assertAlmostEqual(t.hit_log[0][5], 1.5 * s.hit_log[0][5])
        self.assertFalse(t.yao_instant)
        a = battle(y=6)
        self.assertEqual(a.yao_merry, .25)
        a.trigger_elation(1, 20)
        self.assertEqual([p[3] for p in a.hit_log[:6]], [2.2] + [.44] * 5)

    def test_mixed_mushy_refreshed_per_wearer(self):
        s = battle(cones={0: ("21064", 1), 1: ("21064", 5)})
        s._elation_cones(0)
        self.assertAlmostEqual(s.mushy_bonus, .06)
        s._elation_cones(1)
        s._elation_cones(1)
        self.assertAlmostEqual(s.mushy_bonus, .16)
        self.assertEqual(s.mushy_stacks, 2)
        s._spawn_phase(2)
        self.assertEqual(s.mushy_bonus, 0.)

    def test_mushy_expires_on_the_recipient_and_refreshes_by_wearer(self):
        s = battle(cones={0: ("21064", 1), 1: ("21064", 5)})
        s.adds = U.spawn_rangers(1)
        s._elation_cones(0)
        s._elation_cones(1)
        s.enemy_end(s.adds[0])
        s._elation_cones(1)
        alternate = s.clone()
        s.enemy_end(s.adds[0])
        self.assertAlmostEqual(s._mushy_bonus_for(s.adds[0]), .10)
        self.assertAlmostEqual(s._mushy_bonus_for(s.adds[1]), .16)
        self.assertAlmostEqual(s._mushy_bonus_for("boss"), .16)
        self.assertAlmostEqual(alternate._mushy_bonus_for(alternate.adds[0]), .16)
        s.enemy_end("boss")
        s.enemy_end("boss")
        self.assertAlmostEqual(s._mushy_bonus_for("boss"), 0.)
        self.assertAlmostEqual(s._mushy_bonus_for(s.adds[0]), .10)
        s.enemy_end(s.adds[0])
        self.assertAlmostEqual(s._mushy_bonus_for(s.adds[0]), 0.)
        s._spawn_phase(2)
        self.assertTrue(all(s._mushy_bonus_for(t) == 0. for t in s.live_targets()))

    def test_flowers_vulnerability_scales(self):
        for tier, value in [(1, .15), (5, .30)]:
            s = battle(cones={0: ("23058", tier)})
            pre = s._vulnerability()
            s._elation_cones(0)
            self.assertAlmostEqual(s._vulnerability() - pre, value)


class GlobalSkills(unittest.TestCase):
    def test_account_cache_identity_and_clones(self):
        a = battle()
        b = battle(global_castorice=True, global_sw=True, global_aha=True)
        self.assertNotEqual(U._units_key(a.units), U._units_key(b.units))
        self.assertAlmostEqual(b.aha_spd - a.aha_spd, 14)
        self.assertEqual(b.aha_slot, -1)
        c = b.clone()
        c._enemy_hit(1, 1e8)
        self.assertFalse(b.offteam_moon.moon)
        self.assertTrue(b.offteam_moon.moon_available)
        self.assertIn(1, c.offteam_moon.moon)
        with self.assertRaises(ValueError):
            battle(global_aha_base_spd=160)
        with self.assertRaises(ValueError):
            battle(global_sw="false")

    def test_mooncocoon_same_attack_then_deadline(self):
        s = battle(global_castorice=True)
        s._enemy_hit(1, 1e8)
        s._enemy_hit(2, 1e8)
        self.assertFalse(s.wiped)
        self.assertEqual(s.ally_hp[1:3], [1., 1.])
        s._finish_action()
        s.heal_unit(1, 2.)
        self.assertNotIn(1, s.offteam_moon.moon)
        s._start_turn(2, extra=True)
        s._start_turn(2)
        self.assertFalse(s.wiped)
        t = s.clone()
        t.ally_shield[2] = 10.
        t._finish_action()
        t._start_turn(2)
        self.assertFalse(t.wiped)
        s._start_turn(2)
        self.assertTrue(s.wiped)
        t._enemy_hit(3, 1e8)
        self.assertTrue(t.wiped)

    def test_firewall_leaves_original_control_and_does_not_refresh_at_phase(self):
        s = battle(global_sw=True)
        self.assertTrue(s.apply_cc(1))
        s._finish_action()
        self.assertEqual(s.cc[1], 1)
        self.assertFalse(s.apply_cc(2))
        s._end_turn(2, extra=True)
        self.assertFalse(s.apply_cc(2))
        s._end_turn(2)
        self.assertTrue(s.apply_cc(2))
        s._spawn_phase(2)
        self.assertFalse(s.firewall_ready)
        s._global_wave_start()
        self.assertTrue(s.firewall_ready)
        self.assertTrue(s.apply_cc(0, forced=True))
        self.assertTrue(s.firewall_ready)
