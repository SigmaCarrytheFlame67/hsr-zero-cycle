"""Release 4.7 Remembrance and Mortenax regression tests, no network."""
import unittest
from unittest.mock import patch

from kits.memory import KITS
from kits.testing import make_sim
import skill_data


def _s(id_, e=0, *allies, tech=False):
    if not allies:
        allies = ("1202", "1403", "1224")
    s = make_sim(id_, eidolon=e, allies=allies, tech=tech)
    return s, s.kits[0]


def _memo_action(s, k, kind, arg=-1):
    # Mimic the input boundary. Re-entering a Breath chain explicitly sets
    # summon_input again, whereas ending the action leaves it empty.
    s.summon_input = None
    k.choose_action(s, k.key, kind, arg)


class ReleaseData(unittest.TestCase):
    def test_levels_and_gender_variants(self):
        for cid in KITS:
            for e in range(7):
                with self.subTest(cid=cid, e=e):
                    k = KITS[cid](0, cid, e)
                    self.assertEqual(k.e, e)
                    self.assertEqual(skill_data.skill_level(cid, e, 1),
                                     7 if e >= (3 if cid in ("1407", "1409", "1413") else 5) else 6)
                    self.assertGreater(k.p(1), 0)
                    self.assertTrue(k.params(2))
                    self.assertTrue(k.params(3))
                    self.assertTrue(k.params(4))
        for sid in (1, 2, 3, 4, 8, 1800701, 1800703, 1800707):
            for e in range(7):
                self.assertEqual(skill_data.params("8007", e, sid),
                                 skill_data.params("8008", e, sid))

    def test_e3_e5_thresholds(self):
        for cid, sid, e, prior, after in [
            ("1407", 1140706, 3, .40, .44), ("1407", 1140701, 5, .40, .44),
            ("1409", 1140901, 3, .20, .22), ("1409", 2, 5, .08, .088),
            ("1413", 2, 3, .24, .264), ("1413", 1141307, 5, .12, .132),
            ("1415", 1141501, 3, .60, .66), ("1415", 2, 5, .24, .264),
            ("1507", 14, 3, 3.5, 3.78), ("1507", 2, 5, .72, .792),
            ("8008", 2, 3, .60, .66), ("8008", 8, 5, 1.20, 1.32),
        ]:
            with self.subTest(cid=cid, sid=sid):
                self.assertAlmostEqual(KITS[cid](0, cid, e - 1).p(sid), prior)
                self.assertAlmostEqual(KITS[cid](0, cid, e).p(sid), after)

    def test_state_forks_do_not_share_mutable_data(self):
        s, k = _s("1415", 2, "1407", "1413", "1409")
        sibling = s.clone()
        sibling.kits[0].future.clear()
        sibling.kits[1].roar[0] = 9
        sibling.kits[3].pending.add(0)
        sibling.summons[(2, "Evey")].gauge = 9876
        self.assertTrue(k.future)
        self.assertNotEqual(s.kits[1].roar[0], 9)
        self.assertNotIn(0, s.kits[3].pending)
        self.assertNotEqual(s.summons[(2, "Evey")].gauge, 9876)


class CastoriceTests(unittest.TestCase):
    def test_newbud_cap_per_healed_target(self):
        s, k = _s("1407")
        self.assertAlmostEqual(k.bud, 10200.)
        s.gain_energy(0, 200)
        self.assertAlmostEqual(k.bud, 10200.)
        # Full HP still counts toward the conversion allowance.
        s.heal_unit(1, 9000)
        s.heal_unit(1, 9000)
        self.assertAlmostEqual(k.bud, 10200 + 4080)
        s.heal_unit(2, 9000)
        s.emit("after_action", actor=1, kind="basic", arg=-10)
        s.heal_unit(1, 9000)
        self.assertAlmostEqual(k.bud, 10200 + 3 * 4080)
        s.drain_unit(1, 100, 0)
        self.assertAlmostEqual(k.bud, 10200 + 3 * 4080 + 100)

    def test_cost_and_stacks(self):
        s, k = _s("1407")
        before = tuple(s.ally_hp)
        prior_sp = s.sp
        k.act(s, "skill", -10)
        self.assertEqual(s.sp, prior_sp)
        for x, y in zip(before, s.ally_hp):
            self.assertAlmostEqual(.70 * x, y)
        self.assertEqual(k.stacks, 3)
        self.assertAlmostEqual(k.stats(s, 0, None, "panel")["dmg"], .60)

    def test_technique_and_free_breath_charges(self):
        s, k = _s("1407", 2, tech=True)
        self.assertTrue(k.present)
        self.assertFalse(k.ult_ready(s))
        self.assertGreater(k.memo_hp(s), .50 * 34000)
        self.assertEqual(k.free_breaths, 2)
        self.assertEqual(s.gauge[0], 0)
        k.summon_turn(s, k.key)
        old = k.memo_hp(s)
        for _ in range(2):
            _memo_action(s, k, "breath")
            self.assertAlmostEqual(k.memo_hp(s), old)
            self.assertEqual(s.summon_input, (0, k.key))
        _memo_action(s, k, "breath")
        self.assertAlmostEqual(k.memo_hp(s), old - .25 * 34000)
        _memo_action(s, k, "claw")
        self.assertIsNone(s.summon_input)
        self.assertEqual(k.chain, 0)
        self.assertEqual(k.breaths, 3)
        k.act(s, "skill", -1)
        self.assertAlmostEqual(k.bud, .30 * k.CAP)

    def test_e1_e4_e6_and_wings(self):
        s, k = _s("1407", 6)
        k.activate_ultimate(s)
        k.ult(s, 0)
        self.assertEqual(k.memo_hp(s), 34000.)
        self.assertNotIn(10, s.aggro_weights())
        self.assertTrue(k.memo_friendly(s))
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["heal_taken"], .20)
        self.assertTrue(k._mods(s, "boss")["ignore_weakness"])
        s.boss_hp /= 2
        self.assertAlmostEqual(k._mods(s, "boss")["final"], .40)
        k.summon_turn(s, k.key)
        with patch.object(k, "_memo_hit", return_value=1.) as attack, patch.object(k, "finish") as finish:
            for _ in range(6):
                _memo_action(s, k, "breath")
        self.assertEqual(finish.call_count, 1)
        self.assertEqual(attack.call_count, 6 * 10 * len(s.live_targets()) + 9)
        self.assertNotIn((0, k.key), s.summons)
        self.assertFalse(k.present)
        self.assertEqual(k.bud, 0)

    def test_dragon_payment_and_mooncocoon(self):
        s, k = _s("1407")
        k.activate_ultimate(s)
        k.ult(s, 0)
        packet = {"damage": s.ally_hp[1] + 9}
        s.emit("before_damage", actor=1, source="boss", packet=packet)
        self.assertAlmostEqual(packet["damage"], s.ally_hp[1] - 1)
        self.assertAlmostEqual(k.memo_hp(s), 34000 - 50)
        s.ally_hp[1] = 11.
        s.ally_shield[1] = 400.
        s.drain_unit(1, 40, 0)
        # Costs bypass shields. Redirected 30 costs 150, owner's loss heals 10.
        self.assertAlmostEqual(k.memo_hp(s), 34000 - 50 - 150 + 10)
        self.assertAlmostEqual(s.ally_hp[1], 1.)
        s.ally_shield[1] = 0.
        k._retire(s)
        for j in (1, 2):
            s.ally_hp[j] = 0.
            s.emit("fatal", actor=j, source="boss")
            self.assertEqual(s.ally_hp[j], 1)
        s.heal_unit(1, 50)
        self.assertNotIn(1, k.moon)
        for _ in range(2):
            k.event(s, "turn_start", actor=2, extra=False)
        self.assertTrue(s.wiped)

    def test_castorice_speed_tracks_health(self):
        s, k = _s("1407")
        fast = s.spd[0]
        s.drain_unit(0, s.ally_hp[0] * .60, 0)
        s.refresh_stats()
        self.assertAlmostEqual(fast - s.spd[0], .40 * s.units[0].base_spd)


class HyacineTests(unittest.TestCase):
    def test_first_summon_and_renewal(self):
        s, k = _s("1409")
        s.energy[0] = 0.
        k.act(s, "skill", -1)
        self.assertTrue(k.present)
        self.assertAlmostEqual(s.energy[0], 75 * s.units[0].err)
        first_tally = k.tally
        self.assertGreater(first_tally, 0.)
        self.assertEqual(k.heal_stacks, 3)
        k.act(s, "skill", -1)
        self.assertAlmostEqual(k.tally, first_tally * 2)
        k.receive_memo_hit(s, 1e8, "boss")
        self.assertFalse(k.present)
        s.energy[0] = 0.
        k.act(s, "skill", -1)
        self.assertAlmostEqual(s.energy[0], 45 * s.units[0].err)

    def test_damage_tally_and_rain(self):
        for e, fraction in ((0, .50), (6, .88)):
            s, k = _s("1409", e)
            before_hp = s.ally_max_hp[1]
            k.ult(s, 0)
            s.refresh_stats()
            bonus = k.p(3, 2) + (.5 if e else 0.)
            self.assertAlmostEqual(s.ally_max_hp[1], before_hp + bonus * s.units[1].base_hp + k.p(3, 3))
            self.assertEqual(k.rain, 3)
            old_tally = k.tally
            with patch.object(k, "_memo_hit", return_value=1.) as attack:
                k.resolve(s, "rainclouds", -1)
            self.assertAlmostEqual(attack.call_args.kwargs["flat"], old_tally * k.p(1140901))
            # E1 immediately heals the attacking unit after Rainclouds.
            self.assertGreaterEqual(k.tally, old_tally * fraction - 1e-6)
            if not e:
                self.assertAlmostEqual(k.tally, old_tally * fraction)
            else:
                self.assertAlmostEqual(k.stats(s, 2, None, "panel")["pen"], .20)

    def test_reactive_heals_and_speed(self):
        s, k = _s("1409", 4)
        k.act(s, "skill", -1)
        s.drain_unit(1, 500, 0)
        s.drain_unit(1, 500, 0)
        self.assertEqual(k.pending, {1})
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["spd"], .30)
        prior = s.ally_hp[1]
        k._react(s)
        self.assertGreater(s.ally_hp[1], prior)
        self.assertAlmostEqual(k.fraction, .96)
        self.assertFalse(k.pending)
        s.spd[0] = 215.
        out = k.stats(s, 0, None, "panel")
        self.assertAlmostEqual(out["healing"], .15)
        self.assertAlmostEqual(out["cd"], .30)
        self.assertAlmostEqual(out["hp"], .20)


class EvernightTests(unittest.TestCase):
    def test_entry_evey_attack_and_eidolon_bonuses(self):
        for e in (0, 2, 4, 6):
            s, k = _s("1413", e)
            self.assertEqual(s.summons[(0, "Evey")].gauge, 0.)
            self.assertAlmostEqual(k.memo_max(s), s.ally_max_hp[0] * .5)
            self.assertEqual(k.memoria, 1 if e < 2 else 3)
            self.assertEqual(k.memo_aggro(s), 500)
            with patch.object(k, "_memo_hit", return_value=1.) as attack:
                k.summon_turn(s, k.key)
                self.assertEqual(attack.call_count, 6)
            self.assertEqual(k.memoria, 5 if e < 2 else 13)
            self.assertAlmostEqual(k.fraction, .95)
            if e >= 4:
                self.assertAlmostEqual(k.memo_mods(s, 0)["wbe"], .50)
                self.assertAlmostEqual(k.memo_mods(s, 1)["wbe"], .25)
            if e >= 6:
                self.assertAlmostEqual(k.stats(s, 1, None, "panel")["pen"], .20)

    def test_dew_sp_cost_and_riddle_lifetime(self):
        s, k = _s("1413")
        k.ult(s, 0)
        self.assertEqual(k.riddle_charges, 2)
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["vuln"], .30)
        k.act(s, "skill", -1)
        self.assertGreaterEqual(k.memoria, 16)
        self.assertTrue(k.advanced)
        sp = s.sp
        k.summon_turn(s, k.key)
        self.assertEqual(k.memoria, 2)
        self.assertFalse(k.present)
        self.assertEqual(k.riddle_charges, 1)
        self.assertEqual(s.sp, sp + 1)
        self.assertGreater(k.departure_spd, .10)
        k.act(s, "skill", -1)
        k.summon_turn(s, k.key)
        self.assertEqual(k.riddle_charges, 0)
        self.assertTrue(k.riddle)
        k.event(s, "turn_start", actor=0, extra=False)
        self.assertFalse(k.riddle)
        self.assertFalse(k.departure_spd)

    def test_party_count_and_refund(self):
        s, k = _s("1413", 6, "1409", "1415", "1407", tech=True)
        self.assertEqual(k.rem_count, 4)
        self.assertGreaterEqual(k.memo_mods(s, 1)["cd"], .65)
        k.ult(s, 0)
        self.assertEqual(k.riddle_charges, 4)
        k.memoria = 23
        k.summon_turn(s, k.key)
        # 23 + 4 (HP loss) + 3 (action) = 30 consumed.
        self.assertEqual(k.memoria, 4 + 9 + 2)


class TrailblazerTests(unittest.TestCase):
    def test_mem_charge_and_stand_alone_buff(self):
        for cid in ("8007", "8008"):
            s, k = _s(cid, 0, "1413", "1403", "1224")
            self.assertAlmostEqual(s.gauge[0], 7000.)
            s.energy[0] = 0.
            k.act(s, "skill", -1)
            self.assertAlmostEqual(k.charge, .93)
            s.gain_energy(0, fixed=69.)
            self.assertAlmostEqual(k.charge, .99)
            s.gain_energy(0, fixed=1.)
            self.assertEqual(k.charge, 1.)
            self.assertEqual(s.summons[(0, k.key)].gauge, 0.)
            k.summon_turn(s, k.key)
            self.assertIn(("support", 0, 11), k.choices(s, k.key))
            s.summons[(1, "Evey")].gauge = 9000.
            _memo_action(s, k, "support", 11)
            self.assertAlmostEqual(s.summons[(1, "Evey")].gauge, 0.)
            self.assertEqual(k.stats(s, 1, None, "skill")["true"], 0.)
            self.assertGreaterEqual(k.memo_mods(s, 1)["true"], .28)
            self.assertLess(k.charge, .1)

    def test_charge_actual_energy_and_e2_lock(self):
        s, k = _s("8007", 2, "1413", "1403", "1224")
        k._summon_mem(s)
        s.energy[0] = s.units[0].max_energy
        s.gain_energy(0, 1000)
        self.assertAlmostEqual(k.charge, .90)
        s.energy[0] = 0.
        for _ in range(3):
            k.memo_event(s, "action", 1)
        self.assertAlmostEqual(s.energy[0], 8 * s.units[0].err)
        k.event(s, "turn_start", actor=0, extra=False)
        k.memo_event(s, "action", 1)
        self.assertAlmostEqual(s.energy[0], 16 * s.units[0].err)

    def test_e1_e4_support_and_e6_epic(self):
        s, k = _s("8008", 6, "1407", "1403", "1224")
        with patch.object(k, "_memo_hit", return_value=1.) as attack:
            k.ult(s, 0)
        self.assertTrue(attack.call_args.kwargs["mods"]["force_crit"])
        self.assertEqual(k.epic, 1)
        self.assertIn(("basic", 0, -1), k.actions(s))
        _memo_action(s, k, "support", 1)
        self.assertAlmostEqual(k.stats(s, 1, None, "skill")["crit"], .10)
        self.assertAlmostEqual(k.stats(s, 1, None, "skill")["true"], .36)
        self.assertAlmostEqual(k.memo_mods(s, 1)["true"], 0.)
        initial = k.charge
        k.event(s, "before_action", actor=1, kind="skill")
        self.assertAlmostEqual(k.charge, initial + .03)
        sp = s.sp
        with patch.object(k, "finish") as finish:
            k.act(s, "basic", -1)
            self.assertEqual(finish.call_count, 2)
        self.assertEqual(k.epic, 0)
        self.assertEqual(s.sp, sp + 1)

    def test_shield_aggro_and_departure(self):
        s, k = _s("8007")
        k._summon_mem(s)
        self.assertIn(10, s.aggro_weights())
        k.memo_shield = 1000.
        k.receive_memo_hit(s, 100., "boss")
        self.assertLess(k.memo_shield, 1000.)
        self.assertEqual(k.fraction, 1.)
        before = s.gauge[0]
        k.receive_memo_hit(s, 1e8, "boss")
        self.assertNotIn(10, s.aggro_weights())
        self.assertAlmostEqual(s.gauge[0], before - 2500.)


class CyreneTests(unittest.TestCase):
    def test_recollection_future_and_cap(self):
        s, k = _s("1415", 2, "1407", "1409", "1413")
        self.assertEqual(k.recollection, 18)
        for _ in range(2):
            k.event(s, "after_action", actor=1, kind="skill")
            k.memo_event(s, "action", 3)
        self.assertEqual(k.recollection, 21)
        self.assertEqual(k.contributors, {1, 13})
        k.event(s, "after_action", actor=0, kind="skill")
        k.event(s, "after_action", actor=1, kind="skill")
        self.assertEqual(k.recollection, 22)
        self.assertFalse(k.ult_ready(s))
        s.cc[0] = 1
        k._collect(s, 100)
        self.assertEqual(k.recollection, 27)
        self.assertFalse(s.cc[0])
        self.assertTrue(k.ult_ready(s))

    def test_first_ult_cost_activation_and_odes(self):
        s, k = _s("1415", 2, "1407", "1409", "1413")
        k.activate_ultimate(s)
        k.ult(s, 1)
        self.assertEqual(k.recollection, 12)
        self.assertTrue(k.ult_ready(s))
        self.assertEqual(k.story, 2)
        self.assertTrue(k.present)
        self.assertEqual(k.memo_aggro(s), 0)
        self.assertNotIn((0, "Demiurge"), s.summons)
        for other in s.kits[1:]:
            self.assertTrue(other.ult_ready(s))
        self.assertEqual(s.kits[2].ode_time, 2)
        self.assertTrue(s.kits[1].overflow_rule)
        self.assertAlmostEqual(k.stats(s, 1, None, "basic")["true"], .30)
        k.ult(s, 3)
        self.assertEqual(k.story, 0)
        self.assertTrue(s.kits[3].ode_params)
        self.assertAlmostEqual(k.stats(s, 1, None, "basic")["true"], .36)
        self.assertFalse(any(a[0] == "skill" for a in k.actions(s)))
        self.assertFalse(k.ult_ready(s))
        with patch.object(k, "_memo_hit", return_value=1.) as attack:
            k.resolve(s, "ego", -1)
        self.assertEqual(attack.call_count, len(s.live_targets()) + len(k.contributors) + 12)
        self.assertEqual(k.recollection, 6)

    def test_minute_and_ego_are_distinct(self):
        s, k = _s("1415", 6)
        k.activate_ultimate(s)
        k.ult(s, 2)
        self.assertEqual(k.passage, 1)
        self.assertTrue(all(g == 0 for g in s.gauge))
        k.contributors.add(1)
        k._minuet(s, False)
        self.assertEqual(k.recollection, 12)
        self.assertEqual(k.egos, 0)
        with patch.object(k, "_memo_hit", return_value=1.) as attack:
            k._minuet(s, True)
        self.assertAlmostEqual(attack.call_args.args[2], .66 + .06)
        self.assertAlmostEqual(k.stats(s, 1, None, "skill")["ignore"], .2)
        s.gauge[2] = 10000
        k._minuet(s, True)
        self.assertAlmostEqual(s.gauge[2], 7600.)

    def test_genesis_and_generic_ode(self):
        s, k = _s("1415", 0, "8007", "1403", "1224")
        k.activate_ultimate(s)
        k.ult(s, 1)
        self.assertAlmostEqual(s.kits[1].genesis_atk, .16 * s.ally_max_hp[0])
        k.ult(s, 3)
        self.assertEqual(k.generic[3], 2)
        base = k.stats(s, 1, None, "panel")["dmg"]
        self.assertAlmostEqual(k.stats(s, 3, None, "panel")["dmg"] - base, .40)
        k.event(s, "turn_end", actor=3, extra=False)
        k.event(s, "turn_end", actor=3, extra=False)
        self.assertFalse(k.generic[3])

    def test_castorice_overflow(self):
        s, k = _s("1415", 0, "1407", "1409", "1413")
        k.activate_ultimate(s)
        k.ult(s, 1)
        c = s.kits[1]
        c._convert(s, 1000000)
        self.assertAlmostEqual(c.bud, 3 * c.CAP)
        c.ult(s, 1)
        self.assertAlmostEqual(c.wings_bonus, 200 * (.0072 if len(s.live_targets()) <= 2 else .0024))


class MortenaxTests(unittest.TestCase):
    def test_energy_overflow_and_countdown(self):
        s, k = _s("1507")
        self.assertEqual(s.energy[0], 120)
        s.cc[0] = 2
        s.gain_energy(0, fixed=300.)
        self.assertEqual(s.energy[0], 160)
        self.assertEqual(k.overflow, 80)
        self.assertFalse(s.cc[0])
        k.ult(s, 0)
        self.assertTrue(k.zone)
        self.assertEqual(s.summons[(0, k.key)].spd, 70)
        self.assertEqual(s.energy[0], 85)
        self.assertEqual(k.overflow, 0)
        self.assertIn(("skill", 0, -1), k.actions(s))
        k.summon_turn(s, k.key)
        self.assertFalse(k.zone)
        self.assertEqual(s.energy[0], 120)
        self.assertNotIn(("skill", 0, -1), k.actions(s))
        self.assertIn((-10, k.bind), s.debuffs)
        s.enemy_end("boss")
        self.assertIn((-10, k.bind), s.debuffs)
        s.enemy_end("boss")
        self.assertNotIn((-10, k.bind), s.debuffs)

    def test_zone_charge_and_followup(self):
        for e, limit in ((0, 9), (1, 9), (2, 7)):
            s, k = _s("1507", e)
            s.energy[0] = 160.
            k.ult(s, 0)
            old_sp = s.sp
            before = s.energy[0]
            for _ in range(limit - 1):
                k.event(s, "attack", actor=2, targets=["boss"], tag="basic")
            self.assertFalse(k.pending)
            self.assertEqual(k.charge, limit - 1)
            k.event(s, "attacked", actor=0, damage=100., target="boss")
            self.assertTrue(k.pending)
            self.assertEqual(k.charge, 0)
            self.assertAlmostEqual(s.energy[0] - before, 25 * s.units[0].err)
            k.resolve(s, "rain", -1)
            self.assertEqual(k.charge, 1)
            self.assertAlmostEqual(s.energy[0] - before, 55 * s.units[0].err)
            self.assertEqual(s.sp, old_sp)
            self.assertAlmostEqual(s.summons[(0, k.key)].gauge, 11500. if e else 10000.)

    def test_bind_and_branch_stats(self):
        s, k = _s("1507", 4, "1106", "1403", "1224")
        self.assertTrue(k.nihility)
        k.ult(s, 0)
        out = k.stats(s, 1, "boss", "ult")
        self.assertAlmostEqual(out["pen"], .20)
        self.assertAlmostEqual(out["dmg"], .50 + .50 + .75 + .75)
        self.assertAlmostEqual(out["vuln"], k.p(3, 3))
        self.assertAlmostEqual(out["ignore"], k.p(3, 6))
        s.ally_hp[0] = 0.
        k.event(s, "fatal", actor=0, source="boss")
        self.assertAlmostEqual(s.ally_hp[0], .5 * s.ally_max_hp[0])
        self.assertFalse(k.zone)
        self.assertAlmostEqual(k.stats(s, 1, "boss", "ult")["dmg"], .75)

    def test_taunt_e6_damage_and_cooldown(self):
        s, k = _s("1507", 6, tech=True)
        self.assertEqual(s.roll_target("boss"), 0)
        self.assertAlmostEqual(k.stats(s, 0, None, "panel")["dr"], .90)
        k.ult(s, 0)
        self.assertAlmostEqual(k.stats(s, 0, None, "panel")["dr"], .95)
        for _ in range(2):
            s.drain_unit(0, 10, 0)
        self.assertEqual(k.charge, 1)
        k.event(s, "turn_end", actor=1, extra=False)
        s.drain_unit(0, 10, 0)
        self.assertEqual(k.charge, 2)
        with patch.object(k, "hit", return_value=1.) as attack:
            k.ult(s, 0)
        self.assertAlmostEqual(attack.call_args.args[2], k.p(14) * 1.50)


class MixedDispatchTests(unittest.TestCase):
    def test_all_eidolons_through_engine(self):
        # Exercise real windows, cooldowns, enemy choices, queued inserts,
        # transitions out of selectable summons, and the shared hit pipeline.
        lineups = {
            "1407": ("1413", "1415", "1409"),
            "1409": ("1413", "8007", "1415"),
            "1413": ("1407", "1409", "8008"),
            "1415": ("8007", "1414", "1412"),
            "1507": ("1308", "1413", "1409"),
            "8007": ("1407", "1409", "1415"),
            "8008": ("1413", "1415", "1409"),
        }
        for cid, team in lineups.items():
            for e in range(7):
                with self.subTest(cid=cid, e=e):
                    s, kit = _s(cid, e, *team, tech=True)
                    initial = s.boss_hp
                    acts = 0
                    while not s.cleared and not s.wiped and s.av < 155:
                        s.settle(155.)
                        if s.cleared or s.wiped or s.av >= 155:
                            break
                        legal = s.legal_actions()
                        self.assertTrue(legal)
                        action = next((x for x in legal if x[0] in ("breath", "ult", "skill")), legal[0])
                        s.step(action)
                        acts += 1
                        self.assertLess(acts, 80)
                    self.assertGreater(acts, 0)
                    self.assertLess(s.boss_hp, initial)
                    self.assertLessEqual(s.sp, s.sp_cap)
                    self.assertGreaterEqual(s.sp, 0)
                    for hp, cap in zip(s.ally_hp, s.ally_max_hp):
                        self.assertGreaterEqual(hp, 0)
                        self.assertLessEqual(hp, cap + 1e-7)

    def test_no_turn_or_future_between_breaths(self):
        s, k = _s("1407", 2, "1415", "1413", "1409", tech=True)
        s.settle(150.)
        # E2 schedules the character before the dragon.
        self.assertIn(("skill", 0, -1), s.legal_actions())
        s.step(("skill", 0, -1))
        s.settle(150.)
        self.assertIn(("breath", 0, -1), s.legal_actions())
        initial = s.kits[1].recollection
        for _ in range(3):
            s.step(("breath", 0, -1))
            s.settle(150.)
            self.assertEqual(s.kits[1].recollection, initial)
            self.assertTrue(all(a[0] in ("claw", "breath") for a in s.legal_actions()))
        s.step(("claw", 0, -1))
        self.assertEqual(s.kits[1].recollection, initial + 1)
        self.assertIsNone(s.summon_input)
        self.assertEqual(k.turns, 1)

    def test_cyrene_activates_acheron_and_consumes_ego_once(self):
        s, cy = _s("1415", 1, "1308", "8007", "1409")
        cy.activate_ultimate(s)
        s.settle(150.)
        s.step(("ult", 0, 2))
        self.assertTrue(s.kits[1].ult_ready(s))
        self.assertTrue(s.kits[2].ult_ready(s))
        s.step(("ult", 0, 3))
        s.settle(150.)
        self.assertEqual(cy.egos, 1)
        self.assertEqual(cy.minuets, 1)
        self.assertEqual(cy.story, 0)

    def test_special_energy_support_and_charges(self):
        s, k = _s("8007", 4, "1308", "1413", "1407")
        k._summon_mem(s)
        k.support[1] = 3
        self.assertAlmostEqual(k.stats(s, 1, None, "ult")["true"], .34)
        s.emit("before_action", actor=1, kind="basic", arg=-10)
        self.assertAlmostEqual(k.charge, .93)

    def test_mortenax_revive_preserves_castorice_protection(self):
        for order in (("1507", "1407"), ("1407", "1507")):
            s, _ = _s(order[0], 0, order[1], "1403", "1224")
            blade, cast = (s.kits[order.index(cid)] for cid in ("1507", "1407"))
            blade.ult(s, blade.i)
            s._enemy_hit(blade.i, 1e8)
            self.assertTrue(cast.moon_available)
            self.assertFalse(blade.zone)
            self.assertAlmostEqual(s.ally_hp[blade.i], .5 * s.ally_max_hp[blade.i])
            self.assertFalse(s.wiped)


if __name__ == "__main__":
    unittest.main()
