"""4.7 support mechanics. Run from solver with python -m unittest test_support."""
import unittest
from unittest.mock import patch

from kits.support import KITS
from kits.testing import make_sim
from pommy import BOSS_TOUGH


def _battle(cid, rank=0, **options):
    """Keep the actual boss and stats, isolate one target and remove kill gains."""
    s = make_sim(cid, rank, **options)
    s.adds.clear()
    s.energy[:] = [0.] * 4
    return s, s.kits[0]


def _turn(s, j, extra=False):
    s.emit("turn_start", actor=j, extra=extra, kind="basic")
    s.emit("turn_end", actor=j, extra=extra, kind="basic")


class SupportSmoke(unittest.TestCase):
    def test_registry_and_all_eidolons(self):
        for cid, cls in KITS.items():
            for e in range(7):
                with self.subTest(cid=cid, eidolon=e):
                    s = make_sim(cid, e, tech=True)
                    k = s.kits[0]
                    self.assertIs(type(k), cls)
                    self.assertEqual(k.e, e)
                    self.assertTrue(any(a == "basic" for a, _, _ in k.actions(s)))
                    sub = s.clone()
                    sub.kits[0].put("isolation", 1, 2)
                    self.assertFalse(k.active("isolation", 1))
                    for kind in ("basic", "skill"):
                        sim = s.clone()
                        kit = sim.kits[0]
                        a = next(a for a in kit.actions(sim) if a[0] == kind)
                        kit.act(sim, kind, a[2])
                        self.assertTrue(0 <= sim.sp <= sim.sp_cap)
                        self.assertLessEqual(sim.energy[0], sim.units[0].max_energy)
                    s.energy[0] = s.units[0].max_energy
                    self.assertTrue(k.ult_ready(s))
                    k.ult(s, k.ult_targets(s)[0])
                    self.assertFalse(k.ult_ready(s))

    def test_level_changes_and_novaflare_selection(self):
        # No fixed E3/E5 order is shared between all the kits.
        checks = (
            ("1412", 3, 2, .792), ("1414", 5, 2, .212), ("1217", 5, 2, .256),
            ("1106", 5, 3, 1), ("1303", 3, 3, .27), ("1306", 5, 2, .264),
            ("1004", 3, 2, .792), ("8009", 3, 2, .66), ("8010", 5, 3, .54),
        )
        for cid, e, skill, expected in checks:
            with self.subTest(cid=cid, e=e):
                self.assertAlmostEqual(KITS[cid](0, cid, e).p(skill), expected)
        self.assertEqual(KITS["1004"](0, "1004", 0).params(3)[4:], (.04, 8, 2))
        self.assertEqual(KITS["1306"](0, "1306", 0).params(3), (2, 6, .06, 3, 10))
        self.assertEqual(KITS["1217"](0, "1217", 0).p(4), 3)


class CerydraTests(unittest.TestCase):
    def test_grant_switch_charge_and_first_ultimate(self):
        s, k = _battle("1412", 1)
        k.act(s, "skill", 1)
        self.assertEqual((s.sp, s.energy[:2], k.charge), (2, [30, 2], 1))
        self.assertAlmostEqual(s.live_stat(1, "atk"), s.raw_stat(1, "atk") + .24 * s.live_stat(0, "atk"))
        for _ in range(2):
            s.emit("before_action", actor=1, kind="ult", arg=1)
        self.assertEqual(k.charge, 2)
        k.ult(s, 0)
        self.assertEqual(k.charge, 4)
        s.cc[1] = 1
        s.emit("before_action", actor=1, kind="basic", arg=-10)
        s.emit("before_action", actor=1, kind="basic", arg=-10)
        self.assertTrue(k.peerage)
        self.assertFalse(s.cc[1])
        self.assertAlmostEqual(k.stats(s, 1, "boss", "skill")["ignore"], .36)
        self.assertAlmostEqual(k.stats(s, 1, "boss", "basic")["ignore"], .16)
        k.act(s, "skill", 2)
        self.assertEqual((k.charge, k.merit), (1, 2))
        self.assertFalse(k.peerage)

    def test_copy_only_on_already_upgraded_enemy_skill(self):
        s, k = _battle("1412", 6, allies=("1106", "1202", "1403"))
        k.act(s, "skill", 1)
        k.ode(s, True, (.30, 1))
        k.charge = 5
        with patch.object(s, "repeat_skill", wraps=s.repeat_skill) as copied:
            s.emit("before_action", actor=1, kind="skill", arg=-10)
            self.assertTrue(k.peerage)
            copied.assert_not_called()
            s.emit("before_action", actor=1, kind="skill", arg=2)
            copied.assert_not_called()
            s.emit("before_action", actor=1, kind="skill", arg=-10)
            copied.assert_called_once_with(1, -10)
            self.assertTrue(k.copying and k.peerage)
            self.assertEqual((s.sp, s.energy[1]), (2, 2))
            self.assertAlmostEqual(k.stats(s, 1, "boss", "skill")["cd"], .792 + .30)
            self.assertAlmostEqual(k.stats(s, 1, "boss", "skill")["pen"], .104 + .2)
            s.emit("after_action", actor=1, kind="skill", arg=-10)
        self.assertEqual(k.charge, 2)  # Seven before the copy, minus six, plus Ode
        self.assertFalse(k.copying or k.peerage)
        self.assertEqual(s.energy[0], 50)  # 30 Skill, 2 uses plus the double cast at five each

    def test_additional_attacks_budget_and_ultimate_refill(self):
        s, k = _battle("1412", 6)
        k.act(s, "skill", 1)
        with patch.object(k, "hit") as hit:
            for _ in range(23):
                s.emit("attack", actor=1, targets=["boss"], tag="skill")
            self.assertEqual(hit.call_count, 20)
            self.assertAlmostEqual(hit.call_args.args[2], .66 + 3.)
            k.ult(s, 0)
            self.assertAlmostEqual(hit.call_args.args[2], 2.592 + 2.4)
        self.assertEqual(k.procs_left, 20)
        self.assertEqual(k.stats(s, 0, "boss", "ult")["dmg"], 1.6)


class DanHengTests(unittest.TestCase):
    def test_summon_clock_shield_stack_and_expiry(self):
        s, k = _battle("1414")
        self.assertEqual(s.gauge[0], 6000.)
        k.act(s, "skill", 1)
        expected = .20 * s.live_stat(0, "atk") + 400
        self.assertAlmostEqual(s.ally_shield[1], expected)
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["flat_atk"], .15 * s.live_stat(0, "atk"))
        dragon = s.summons[0, k.DRAGON]
        self.assertEqual(dragon.spd, 165)
        s.emit("attack", actor=1, targets=["boss"], tag="basic")
        self.assertEqual((s.energy[0], dragon.gauge), (36, 8500))
        s.sp = 5
        for _ in range(3):
            k.act(s, "skill", 2)
        self.assertIs(dragon, s.summons[0, k.DRAGON])
        self.assertEqual(dragon.gauge, 8500)
        self.assertAlmostEqual(s.ally_shield[2], 3 * expected)
        _turn(s, 2, extra=True)
        for _ in range(3):
            _turn(s, 2)
        self.assertEqual(s.ally_shield[2], 0.)
        self.assertGreater(s.ally_shield[1], 0.)
        s.ally_hp[2] = 0.
        s.emit("attacked", actor=2, damage=1.)
        self.assertFalse(s.summons)
        self.assertEqual(k.bond, -1)

    def test_dragon_empowerment_and_ode_free_action(self):
        s, k = _battle("1414", 6)
        k.act(s, "skill", 1)
        s.cc[2] = 1
        k.ult(s, 0)
        self.assertEqual((k.enhanced, s.sp, s.summons[0, k.DRAGON].gauge), (4, 3, 0))
        stats = k.stats(s, 1, "boss", "skill")
        self.assertEqual((stats["pen"], stats["dr"], stats["vuln"], stats["ignore"]),
                         (.18, .20, .20, .12))
        k.ode(s, True, (.24, 2, 3, .8, 1.5))
        with patch.object(k, "hit") as hit:
            k.summon_turn(s, k.DRAGON)
            self.assertEqual(hit.call_count, 7)  # four packets, two Bondmate riders and Ode
            self.assertAlmostEqual(hit.call_args_list[4].args[2], .88 * 2)
            self.assertAlmostEqual(hit.call_args_list[5].kwargs["flat"], .8 * s.ally_shield[1])
            self.assertAlmostEqual(hit.call_args_list[6].args[2], .4 * 2)
        self.assertEqual((k.enhanced, k.ode_hits, s.cc[2]), (4, 2, 0))
        k.summon_turn(s, k.DRAGON)
        self.assertEqual(k.enhanced, 3)
        k.ult(s, 0)
        self.assertEqual(k.enhanced, 7)  # Remaining charges survive a second Ultimate.


class HuohuoTests(unittest.TestCase):
    def test_enemy_atk_reduction_tracks_enemy_identity(self):
        s = make_sim("1217")
        k = s.kits[0]
        k.debuff(s, "boss", "Horror-Struck", 2, float("inf"))
        packet = {"damage": 100.}
        s.emit("before_damage", actor=1, source=-1, target=s.adds[0], packet=packet)
        self.assertEqual(packet["damage"], 100.)
        s.emit("before_damage", actor=1, source=-1, target="boss", packet=packet)
        self.assertEqual(packet["damage"], 75.)

    def test_heal_passes_and_energy_per_talent_packet(self):
        s, k = _battle("1217")
        s.cc[1] = 1
        s.ally_hp[1] = 1
        before = s.ally_max_hp[0] * .045 + 120
        _turn(s, 1)
        self.assertAlmostEqual(s.ally_hp[1], 1 + 3 * before)
        self.assertEqual((s.energy[0], k.cleanses, s.cc[1]), (3, 5, 0))
        s.ally_hp[:] = s.ally_max_hp.copy()
        s.emit("before_ultimate", actor=1, arg=1)
        self.assertEqual(s.energy[0], 5)  # two packets on a full party
        self.assertEqual(k.cleanses, 5)

    def test_skill_blast_and_max_energy_threshold(self):
        s, k = _battle("1217", 1, allies=("8009", "1202", "1224"))
        self.assertEqual(k.provision, 2)
        s.ally_hp[:] = [1.] * 4
        k.act(s, "skill", 1)
        self.assertEqual(k.provision, 4)
        self.assertEqual(s.ally_hp[3], 1.)
        self.assertAlmostEqual(s.ally_hp[0], 1 + (s.ally_max_hp[0] * .192 + 512) * 1.2)
        self.assertAlmostEqual(s.ally_hp[1], 1 + (s.ally_max_hp[0] * .24 + 640) * 1.2)
        s.units[1].err = 1.2
        k.ult(s, 0)
        self.assertEqual(s.energy[1], 32)
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["atk"], .64)
        self.assertAlmostEqual(k.stats(s, 2, None, "panel")["atk"], .4)
        self.assertAlmostEqual(k.stats(s, 3, None, "panel")["spd"], .12)

    def test_two_fatal_saves_and_e4_e6(self):
        s, k = _battle("1217", 6)
        s.ally_hp[2] *= .5
        initial = s.ally_hp[2]
        k._restore(s, 2, 0., 100)
        self.assertAlmostEqual(s.ally_hp[2], initial + 160)
        self.assertEqual(k.stats(s, 2, None, "panel")["dmg"], .5)
        for _ in range(2):
            s.ally_hp[1] = 0.
            s.emit("fatal", actor=1, source="boss")
            self.assertAlmostEqual(s.ally_hp[1], s.ally_max_hp[1] / 2)
        self.assertEqual((k.revives, k.provision), (0, 0))
        k._renew()
        s.ally_hp[1] = 0.
        s.emit("fatal", actor=1, source="boss")
        self.assertEqual(s.ally_hp[1], 0.)


class PelaTests(unittest.TestCase):
    def test_exposed_before_damage_talent_once_and_ice_res(self):
        s = make_sim("1106", 6)
        k = s.kits[0]
        s.units[0].ehr = 1.
        records = []
        original = k.hit

        def capture(sim, target, coef, tag="skill", **kwargs):
            records.append((tag, k.stats(sim, 0, target, tag)))
            return original(sim, target, coef, tag, **kwargs)

        with patch.object(k, "hit", side_effect=capture):
            k.ult(s, 0)
        self.assertAlmostEqual(records[0][1]["ignore"], .42)
        self.assertEqual(sum(tag == "additional" for tag, _ in records), 3)
        self.assertEqual(s.energy[0], 16)
        s.enemy_buffs[-10] = 1
        k.act(s, "skill", -10)
        self.assertEqual(s.enemy_buffs[-10], 0)
        self.assertTrue(k.wipe)
        self.assertAlmostEqual(k.stats(s, 0, "boss", "basic")["pen"], .12)
        self.assertNotIn("pen", k.stats(s, 1, "boss", "basic"))
        self.assertEqual(k.stats(s, 0, None, "panel")["spd"], .1)
        k.act(s, "basic", -10)
        self.assertFalse(k.wipe)
        s.emit("kill", actor=3, target="boss")
        self.assertEqual(s.energy[0], 16 + 41 + 31 + 5)

    def test_def_reductions_independent_and_expire_on_enemy_turns(self):
        s, k = _battle("1106")
        self.assertAlmostEqual(k.stats(s, 2, None, "panel")["ehr"], .1)
        s.units[0].ehr = 1.
        s.use_tech = [True, False, False, False]
        k.entry(s)
        s.enemy_end("boss")
        k.ult(s, 0)
        self.assertAlmostEqual(k.stats(s, 2, "boss", "skill")["ignore"], .60)
        s.enemy_end("boss")
        self.assertAlmostEqual(k.stats(s, 2, "boss", "skill")["ignore"], .40)
        s.enemy_end("boss")
        self.assertNotIn("ignore", k.stats(s, 2, "boss", "skill"))


class RuanMeiTests(unittest.TestCase):
    def test_technique_and_turn_start_clocks(self):
        s = make_sim("1303", tech=True)
        k = s.kits[0]
        self.assertEqual((s.sp, s.energy[0], k.overtone), (3, 95, 3))
        s.units[0].be = 1.60
        k.ult(s, 0)
        _turn(s, 0, extra=True)
        self.assertEqual((s.energy[0], k.zone, k.overtone), (5, 2, 3))
        _turn(s, 0)
        self.assertEqual((s.energy[0], k.zone, k.overtone), (10, 1, 2))
        self.assertAlmostEqual(k.stats(s, 2, None, "panel")["spd"], .10)
        self.assertNotIn("spd", k.stats(s, 0, None, "panel"))
        self.assertAlmostEqual(k.stats(s, 2, "boss", "skill")["dmg"], .32 + .36)
        self.assertAlmostEqual(k.stats(s, 2, None, "panel")["wbe"], .50)
        _turn(s, 0)
        self.assertNotIn("pen", k.stats(s, 2, "boss", "skill"))
        _turn(s, 0)
        self.assertNotIn("dmg", k.stats(s, 2, "boss", "skill"))

    def test_chatoyant_before_ice_damage_and_rebloom_lockout(self):
        s, k = _battle("1303", 6)
        s.units[0].be = .60
        k.ult(s, 0)
        self.assertEqual(k.zone, 3)
        self.assertEqual(k.stats(s, 1, "boss", "skill")["ignore"], .20)
        self.assertNotIn("atk", k.stats(s, 1, "boss", "skill"))
        s.broken = True
        self.assertEqual(k.stats(s, 1, "boss", "skill")["atk"], .4)
        with patch.object(k, "hit") as hit:
            s.emit("break", actor=1, target="boss")
            base = 3767.5535 * (.5 + BOSS_TOUGH[1] / 40) * (1 + .60 + .20 + 1.)
            self.assertAlmostEqual(hit.call_args.kwargs["flat"], base * 3.32)
            self.assertFalse(hit.call_args.kwargs["can_crit"])
            s.emit("attack", actor=1, targets=["boss"], tag="basic")
            self.assertEqual(s.debuff_count("boss"), 1)
            s.enemy_end("boss")
            self.assertTrue(k.has_debuff(s, "boss", k.REBLOOM))
            k.zone = 0
            packet = {"delay": 0.}
            s.emit("before_recovery", target="boss", packet=packet)
            self.assertAlmostEqual(packet["delay"], .46)
            self.assertAlmostEqual(hit.call_args.kwargs["flat"], base * .54)
            self.assertFalse(k.has_debuff(s, "boss", k.REBLOOM))
            k.zone = 2
            s.emit("attack", actor=2, targets=["boss"], tag="skill")
            s.emit("before_recovery", target="boss", packet=packet)
            self.assertAlmostEqual(packet["delay"], .46)
            self.assertEqual(hit.call_count, 2)
            s.emit("attack", actor=2, targets=["boss"], tag="skill")
            self.assertTrue(k.has_debuff(s, "boss", k.REBLOOM))


class SparkleTests(unittest.TestCase):
    def test_figment_free_skill_and_overflow(self):
        s, k = _battle("1306", 4)
        self.assertEqual(s.sp_cap, 8)
        k.act(s, "skill", 1)
        self.assertEqual(s.gauge[1], 5000)
        self.assertEqual(k.stats(s, 1, "boss", "skill")["pen"], .10)
        # Sparkle has her two extra Skill levels at E3.
        self.assertAlmostEqual(k.stats(s, 1, "boss", "skill")["cd"], .264 * s.live_stat(0, "cd") + .486)
        s.sp = 7
        k.ult(s, 0)
        self.assertEqual((s.sp, k.reserve), (8, 6))
        s.emit("turn_start", actor=1, extra=False, kind="skill")
        s.spend_sp(1, -3)
        self.assertEqual((s.sp, s.energy[0], k.figment), (5, 6, 3))
        self.assertAlmostEqual(k.stats(s, 1, "boss", "skill")["ignore"], .30)
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["atk"], .85)
        s.emit("turn_end", actor=1, extra=False, kind="skill")
        self.assertEqual((k.free, s.sp, k.reserve), (True, 8, 3))
        s.sp = 0
        self.assertIn(("skill", 0, 1), k.actions(s))
        k.act(s, "skill", 1)
        self.assertFalse(k.free)
        self.assertEqual(s.sp, 0)
        self.assertFalse(any(a[0] == "skill" for a in k.actions(s)))
        _turn(s, 0)
        _turn(s, 0)
        self.assertEqual(k.figment, 0)

    def test_spread_to_cipher_without_recursive_self_conversion(self):
        s, k = _battle("1306", 6, tech=True)
        self.assertEqual(s.sp, 6)
        cd = s.live_stat(0, "cd")
        expected = (.264 + .30) * cd + .486
        k.act(s, "skill", 0)
        self.assertEqual(s.gauge[0], 10000)
        self.assertFalse(k.active("dream", 1))
        k.ult(s, 0)
        for j in range(4):
            self.assertAlmostEqual(k.stats(s, j, None, "panel")["cd"], expected)
        k.act(s, "skill", 1)
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["cd"], expected)
        self.assertAlmostEqual(k.stats(s, 1, "boss", "basic")["vuln"], 2 * (.044 + .0648))


class WeltTests(unittest.TestCase):
    def test_five_impacts_per_target_additions_and_e2(self):
        s, k = _battle("1004", 6)
        s.units[0].ehr = 2.
        self.assertTrue(k.debuff(s, "boss", k.WEIGHTLESS, 2, float("inf")))
        with patch.object(k, "hit", wraps=k.hit) as hit:
            k.act(s, "skill", -10)
        packets = hit.call_args_list
        self.assertEqual(len(packets), 5 + 1 + 1 + 5)
        self.assertAlmostEqual(sum(c.args[2] for c in packets), 5 * .792 + .792 * 1.2 + .4 * 1.62 + 5 * 1.1)
        self.assertEqual(s.energy[0], 30 + 5 * 3)
        self.assertEqual(k.delay_count[-10], 1)
        self.assertEqual(k.retribution[0], 1)
        self.assertAlmostEqual(k.stats(s, 0, "boss", "skill")["atk"], .8)
        self.assertAlmostEqual(k.stats(s, 1, "boss", "skill")["pen"], .3)
        self.assertAlmostEqual(k.enemy_spd(s, "boss"), -.15)
        self.assertTrue(all(c.kwargs["mods"]["crit"] == .30 for c in packets))

    def test_weightless_after_ult_and_per_enemy_delay_cap(self):
        s, k = _battle("1004")
        s.units[0].ehr = 2.
        initial = s.boss_gauge
        k.ult(s, 0)
        self.assertEqual(s.energy[0], 10)
        self.assertEqual(s.boss_gauge, initial + 1200)
        self.assertEqual(k.stats(s, 1, "boss", "skill")["ignore"], .40)
        self.assertAlmostEqual(k.enemy_spd(s, "boss"), -.15)
        for _ in range(11):
            for _ in range(4):
                s.emit("before_hit", actor=2, target="boss", tag="skill", mods={})
            s.emit("attack", actor=2, targets=["boss"], tag="skill")
        self.assertEqual(s.boss_gauge, initial + 1200 + 8 * 400)
        self.assertEqual(k.retribution[2], 10)
        s.enemy_end("boss")
        self.assertAlmostEqual(k.enemy_spd(s, "boss"), -.05)
        self.assertFalse(k.delay_count)
        s.enemy_end("boss")
        self.assertAlmostEqual(k.enemy_spd(s, "boss"), 0.)
        _turn(s, 2)
        _turn(s, 2)
        self.assertEqual(k.retribution[2], 0)

    def test_first_hit_on_fresh_target_is_unboosted(self):
        s, k = _battle("1004", 2)
        s.units[0].ehr = 2.
        k.act(s, "skill", -10)
        self.assertEqual(s.energy[0], 30 + 4 * 3)


class TrailblazerTests(unittest.TestCase):
    def test_first_technique_roll_boundary(self):
        for roll, expected in ((59, .2), (60, .3)):
            s, k = _battle("8010")
            s.use_tech = [True, False, False, False]
            with patch.object(s.rng, "randrange", return_value=roll):
                k.entry(s)
            self.assertAlmostEqual(k.stats(s, 1, None, "panel")["elation"], expected)
            for _ in range(3):
                _turn(s, 1)
            self.assertNotIn("elation", k.stats(s, 1, None, "panel"))
            self.assertIn("elation", k.stats(s, 2, None, "panel"))

    def test_pre_grant_gate_and_fixed_energy_both_ids(self):
        for cid in ("8009", "8010"):
            with self.subTest(cid=cid):
                s, k = _battle(cid, 2)
                s.units[0].err = 1.25
                s.cb_layers[0].clear()
                start = s.points
                with patch.object(k, "hit", wraps=k.hit) as hit:
                    k.act(s, "skill", -10)
                    self.assertEqual(hit.call_count, 1)
                    self.assertEqual((s.cb(0), s.energy[0], s.points), (20, 47.5, start + 3))
                    s.cb_layers[0].clear()
                    s.gain_cb(1, 75)
                    s.emit("elation_skill", actor=1, points=20)
                    s.emit("elation_skill", actor=1, points=20)
                    k.act(s, "skill", -10)
                    self.assertEqual(hit.call_count, 3)
                    self.assertEqual(hit.call_args.kwargs["points"], 75)
                    self.assertEqual((s.cb(0), k.light), (22, 2))
                self.assertFalse(k.ready_cb)
                self.assertEqual(s.points, start + 6)

    def test_fixed_cast_and_non_elation_target(self):
        s, k = _battle("8009", 6)
        s.cc[1] = 1
        s.sp = 1
        k.light = 3
        before = s.points
        k.ult(s, 1)
        self.assertEqual((s.gauge[1], s.cc[1], s.sp), (5000, 0, 2))
        self.assertEqual(k.stats(s, 1, None, "panel")["elation"], .12)
        self.assertEqual(k.stats(s, 1, None, "panel")["cd"], .54)
        self.assertEqual(k.light, 3)
        s.cc[0] = 1
        cb = s.cb(0)
        with patch.object(k, "hit", wraps=k.hit) as hit:
            k.ult(s, 0)
        self.assertEqual(hit.call_count, 9)
        self.assertTrue(all(c.kwargs["points"] == 20 for c in hit.call_args_list))
        self.assertAlmostEqual(sum(c.args[2] for c in hit.call_args_list), 8 * .22 + .66)
        self.assertEqual((s.cb(0), k.light, s.cc[0]), (cb + 16, 0, 0))
        self.assertEqual((s.points, s.energy[0], s.sp), (before + 5 + 5 + 3, 20, 3))
        self.assertTrue(k.ready_cb)
        self.assertEqual(k.stats(s, 0, None, "panel")["cd"], 1.54)
        self.assertEqual(k.stats(s, 2, "boss", "basic")["vuln"], .1)

    def test_deferred_cast_if_last_target_defeated(self):
        s, k = _battle("8010")
        hp = s.boss_hp
        s.boss_hp = 0.
        with patch.object(s, "trigger_elation", wraps=s.trigger_elation) as cast:
            k.ult(s, 0)
            cast.assert_not_called()
            s.boss_hp = hp
            s.emit("phase", phase=2)
            cast.assert_called_once_with(0, 20)
        self.assertFalse(k.pending)

    def test_ascended_cast_before_aha_and_true_damage(self):
        s, k = _battle("8009", allies=("1511", "1202", "1403"))
        s.ascend = 2
        s.gain_cb(0, 80)
        with patch.object(s, "trigger_elation", wraps=s.trigger_elation) as cast:
            with patch.object(k, "hit", wraps=k.hit) as hit:
                k.ult(s, 1)
        self.assertEqual([a.args for a in cast.call_args_list], [(0, 100), (1, 20)])
        self.assertAlmostEqual(k.stats(s, 3, None, "panel")["cd"], .70)
        self.assertAlmostEqual(hit.call_args_list[0].args[2], .20 * 3)
        self.assertTrue(hit.call_args.kwargs["mods"]["true_damage"])
        self.assertGreater(hit.call_args.kwargs["flat"], 0.)


class IntegrationTests(unittest.TestCase):
    def test_support_and_damage_copy_under_real_turn_dispatch(self):
        s, k = _battle("1412", 1, allies=("1106", "1306", "1217"))
        k.act(s, "skill", 1)
        k.charge = 6
        # Pela attacks. The copy is free, and a pair of attacks costs
        # one SP and one normal turn. Only one Skill yields on-use Energy.
        s.active_unit = 1
        s._start_turn(1)
        act = ("skill", 1, -10)
        self.assertIn(act, s.legal_actions())
        with patch.object(s.kits[1], "act", wraps=s.kits[1].act) as action:
            s.step(act)
        self.assertEqual(action.call_count, 2)
        self.assertEqual((k.charge, k.procs_left, s.sp), (0, 18, 1))
        # Sparkle's Figment is a debuff. Pela also earns one Talent payout.
        self.assertEqual(s.energy[1], 2 + 30 + 10)
        self.assertFalse(s.repeating)
        self.assertEqual(s.kits[2].figment, 2)
        # Sparkle aims at an ally and cannot trigger a copy.
        k._mark(2)
        k.charge = 6
        s.active_unit = 2
        s._start_turn(2)
        with patch.object(s, "repeat_skill", wraps=s.repeat_skill) as copy:
            s.step(("skill", 2, 1))
            copy.assert_not_called()

    def test_memo_direct_heals_blast_order_shields_and_buff_ownership(self):
        s, healer = _battle("1217", 6, allies=("8007", "1306", "1414"))
        _, mem, sparkle, dan = s.kits
        mem.act(s, "skill", -1)
        self.assertIn(("skill", 0, 11), healer.actions(s))
        self.assertIn(("skill", 2, 11), sparkle.actions(s))
        self.assertNotIn(("skill", 3, 11), dan.actions(s))
        mem.fraction = .1
        s.ally_hp[:] = [1.] * 4
        healer.act(s, "skill", 11)
        self.assertGreater(mem.fraction, .1)
        self.assertGreater(s.ally_hp[1], 1.)
        self.assertGreater(s.ally_hp[2], 1.)
        self.assertEqual((s.ally_hp[0], s.ally_hp[3]), (1., 1.))
        before = s.summons[1, mem.key].gauge
        sparkle.act(s, "skill", 11)
        self.assertEqual(s.summons[1, mem.key].gauge, max(0, before - 5000))
        self.assertNotIn("cd", sparkle.stats(s, 1, None, "panel"))
        self.assertGreater(sparkle.memo_mods(s, 1)["cd"], 0)
        s.sp = 1
        dan.act(s, "skill", 1)
        self.assertGreater(mem.memo_shield, 0.)
        self.assertLess(dan.memo_mods(s, 1)["flat_atk"], 0.)
        mem._retire(s)
        self.assertFalse(sparkle.active("dream", 11))
        self.assertNotIn(("skill", 2, 11), sparkle.actions(s))

    def test_etb_skill_counts_as_elation_only_when_bonus_hits(self):
        s = make_sim("8009")
        k = s.kits[0]
        s.cb_layers[0].clear()
        k.act(s, "skill", -1)
        self.assertEqual([a.tally for a in s.adds], [1, 1])
        k.act(s, "skill", -1)
        self.assertEqual([a.tally for a in s.adds], [3, 3])

    def test_enemy_halos_follow_their_own_source_clocks(self):
        s = make_sim("1414", 6, allies=("1306", "1106", "1202"), tech=True)
        dan, sparkle = s.kits[:2]
        self.assertTrue(all(s.debuff_count(t) == 1 for t in s.live_targets()))
        s.spend_sp(1, -1)
        self.assertTrue(all(s.debuff_count(t) == 2 for t in s.live_targets()))
        for _ in range(4):
            s.enemy_end("boss")
        self.assertEqual(s.debuff_count("boss"), 2)
        _turn(s, 1)
        _turn(s, 1)
        self.assertFalse(sparkle.has_debuff(s, "boss", sparkle.AURA))
        self.assertTrue(dan.has_debuff(s, "boss", dan.AURA))
        dan._dismiss(s)
        self.assertTrue(all(s.debuff_count(t) == 0 for t in s.live_targets()))


if __name__ == "__main__":
    unittest.main()
