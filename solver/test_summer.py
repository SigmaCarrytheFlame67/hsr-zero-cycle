"""4.7 combat regressions for 1512, 1513 and 1321. No video-derived inputs."""
import unittest
from unittest.mock import patch

from kits.summer import KITS
from pommy import BOSS_TOUGH
from universal_sim import UnitSpec, UniversalSim


def _battle(cid, e=0, *, allies=("1201", "1105", "1002"), starter=0, tech=False,
            adds=False, dimension=-1, ally_e=0, seed=1, **config):
    units = []
    for i, key in enumerate((cid, *allies)):
        row = dict(char_id=key, eidolon=e if not i else ally_e, cone_id="20000",
                   superimposition=1, cavern_id="mixed", planar_id="301", spd=100., err=100.)
        if i == 0:
            row.update(config)
        units.append(UnitSpec.from_ui(i, row))
    enabled = tech if isinstance(tech, list) else [tech, False, False, False]
    s = UniversalSim(units, use_tech=enabled, tech_starter=starter, seed=seed,
                     active_dim_slot=dimension, as_buff="magic")
    s.init_battle()
    s.p1_opening_pending = False
    if not adds:
        s.adds.clear()
    s.record = True
    return s, s.kits[0]


def _turn(s, j):
    s._start_turn(j)
    s._end_turn(j)
    s.refresh_stats()


def _drain(s):
    for _ in range(20):
        if not s.inserts.abilities:
            return
        s._fire_ability(s.inserts.abilities.pop(0))
        s._finish_action()
    raise AssertionError("Inserts did not quiesce")


def _attack(s, j, tag="basic"):
    s.emit("attack", actor=j, targets=["boss"], tag=tag, spent_sp=False,
           is_summon=False, elation=False)


def _fever(s, k):
    k.act(s, "skill", -1)
    k._grant(s, 1, 12 - k.vibes, ability=False)
    _drain(s)


class RegistryTests(unittest.TestCase):
    def test_all_investments_and_clone_state(self):
        for cid, cls in KITS.items():
            for e in range(7):
                with self.subTest(cid=cid, e=e):
                    s, k = _battle(cid, e, tech=True, adds=True)
                    self.assertIs(type(k), cls)
                    self.assertEqual(k.e, e)
                    self.assertEqual({x[0] for x in k.actions(s)}, {"basic", "skill"})
                    for kind in ("basic", "skill"):
                        cp = s.clone()
                        branch = cp.kits[0]
                        branch.put("isolation", 1, 2)
                        self.assertFalse(k.active("isolation", 1))
                        act = next(a for a in branch.actions(cp) if a[0] == kind)
                        branch.act(cp, kind, act[2])
                        self.assertTrue(0 <= cp.sp <= cp.sp_cap)
                        self.assertTrue(0 <= cp.energy[0] <= cp._summer_energy_cap(0))
                    s.energy[0] = s.units[0].max_energy
                    self.assertTrue(k.ult_ready(s))
                    s.cast_ult(0, k.ult_targets(s)[0])
                    self.assertFalse(k.ult_ready(s))

    def test_max_trace_levels_not_max_database_rows(self):
        for cid, rank, sid, n, expected in (
            ("1512", 0, 1151203, 4, .16), ("1512", 3, 1151203, 4, .176),
            ("1512", 5, 1151201, 1, 1.65), ("1512", 5, 3, 2, .216),
            ("1513", 3, 2, 0, 2.64), ("1513", 5, 3, 0, 4.32),
            ("1513", 3, 20, 0, .63), ("1513", 5, 21, 1, .231),
            ("1321", 3, 3, 2, .20), ("1321", 5, 4, 4, .66),
        ):
            with self.subTest(cid=cid, rank=rank, skill=sid):
                self.assertAlmostEqual(KITS[cid](0, cid, rank).p(sid, n), expected)


class SongbirdTests(unittest.TestCase):
    def test_first_skill_one_summon_second_skill_heal(self):
        s, k = _battle("1512", err=120)
        s.energy[0] = 0.
        k.act(s, "skill", -1)
        self.assertEqual((k.members, k.vibes, s.energy[0]), (1, 0, 60))
        self.assertAlmostEqual(k.memo_max(s), .70 * s.ally_max_hp[0])
        self.assertAlmostEqual(s.modifiers(1, "boss", "basic")["vuln"], .08)
        self.assertIn(10, s.aggro_weights())
        self.assertFalse(s.summons)
        k.fraction = .1
        _turn(s, 0)
        k.act(s, "skill", -1)
        # Six from the explicit Skill and one from the first heal of the turn.
        self.assertEqual((k.members, k.vibes, s.energy[0], k.fraction), (2, 7, 96, 1))
        self.assertEqual(k.groove, 0)
        self.assertAlmostEqual(s.modifiers(1, "boss", "skill")["vuln"], .12)

    def test_technique_signature_and_relic_clocks(self):
        s, k = _battle("1512", tech=True, cone_id="23063", superimposition=5,
                        cavern_id="127", planar_id="308", spd=150)
        self.assertEqual(k.vibes, 6)
        self.assertEqual(s.gauge[0], 0)
        self.assertAlmostEqual(s.spd[1], 112 + .4 * s.units[1].base_spd)
        self.assertAlmostEqual(s.modifiers(1, "boss", "basic")["dmg"], .30)
        initial = s.ally_max_hp[0]
        k.act(s, "skill", -1)
        s.refresh_stats()
        self.assertAlmostEqual(s.ally_max_hp[0], initial + .24 * s.units[0].base_hp)
        self.assertEqual((k.members, k.vibes), (2, 6))
        for _ in range(2):
            _turn(s, 1)
        self.assertAlmostEqual(s.modifiers(1, "boss", "basic")["dmg"], .15)
        self.assertGreater(s.spd[1], 112)
        for _ in range(2):
            _turn(s, 0)
        self.assertEqual(s.spd[1], 112)
        s.energy[0] = 140
        s.cast_ult(0, 1)
        self.assertEqual(s.sp, 3)

    def test_ultimate_special_guest_scope_and_own_turn_expiry(self):
        s, k = _battle("1512")
        s.energy[:2] = [140, 0]
        self.assertEqual(k.ult_targets(s), [1, 2, 3])
        s.cast_ult(0, 1)
        self.assertEqual((s.energy[0], s.gauge[1], k.members, k.vibes), (5, 0, 0, 0))
        self.assertEqual(s.energy[1], .20 * s.units[1].max_energy)
        s.gauge[1] = 10000
        s._currently_acting = 1
        s._adv_gauge(2, 3000)
        s._adv_gauge(1, 3000)
        self.assertEqual(s.gauge[1:3], [7000, 10000])
        s._currently_acting = -1
        _attack(s, 1)
        _turn(s, 1)
        _attack(s, 1)
        self.assertEqual(k.vibes, 6)
        _turn(s, 1)
        _attack(s, 1)
        self.assertEqual(k.vibes, 7)
        self.assertFalse(k.guests)

    def test_pre_attack_grants_once_per_attack_even_with_riders(self):
        s, k = _battle("1512", 2, atk=1500)
        s.units[1].atk = 3000
        for _ in range(4):
            s._deal_hit(1, "boss", .25, tag="basic", kind="ordinary")
        self.assertEqual(k.vibes, 3)
        self.assertAlmostEqual(s.live_stat(1, "atk") - s.raw_stat(1, "atk"),
                               s.ally_max_hp[0] * (.16 + .004 * 3))
        s._deal_hit(2, "boss", .2, kind="elation")  # separate stat owner, same attack
        s._post_attack_procs(1, ["boss"], tag="basic", elation_atk=False)
        self.assertFalse(k.attacking)
        self.assertEqual(k.vibes, 3)
        _attack(s, 1)
        _attack(s, 2)
        self.assertEqual(k.vibes, 7)  # each caster gets the two E2 Vibes once
        _turn(s, 3)
        _attack(s, 1)
        self.assertEqual(k.vibes, 10)
        s.units[1].atk = 1500  # equality takes the CRIT DMG branch
        _attack(s, 1)
        self.assertNotIn("flat_atk", k.chords[1])
        self.assertAlmostEqual(k.chords[1]["cd"], .40 + .015 * 11)
        for _ in range(2):
            _turn(s, 1)
        self.assertNotIn(1, k.chords)

    def test_groove_heal_shield_share_a_gate_and_restore_fixed_three(self):
        s, k = _battle("1512", err=140)
        s.energy[0] = 0.
        s.heal_unit(0, 200, 1)
        self.assertEqual((k.vibes, k.groove, s.energy[0]), (1, 11, 3))
        s.emit("shield", actor=2, source=1, amount=300)
        _attack(s, 1)
        self.assertEqual((k.vibes, k.groove, s.energy[0]), (2, 11, 3))
        s.emit("enemy_turn", target="boss")
        _attack(s, 3)
        _attack(s, 2)
        self.assertEqual((k.vibes, k.groove, s.energy[0]), (4, 10, 6))
        k.act(s, "skill", -1)
        k.restore(s, 500, 2)
        self.assertEqual((k.vibes, k.groove), (5, 12))
        s.heal_unit(0, 200, -1)
        self.assertEqual(k.vibes, 5)

    def test_fever_waits_for_insert_and_countdown_retains_half_points(self):
        s, k = _battle("1512", tech=True)
        k.act(s, "skill", -1)
        s.cc[0] = 2
        for _ in range(6):
            _attack(s, 1)
        self.assertFalse(s.cc[0])
        self.assertTrue(k.queued)
        self.assertFalse(k.fever)
        self.assertEqual(k.members, 3)
        _drain(s)
        self.assertTrue(k.fever)
        self.assertAlmostEqual(s.summons[0, k.key].spd, 1.8 * s.spd[0])
        self.assertEqual(s.summons[0, k.countdown].spd, 140)
        self.assertAlmostEqual(s.modifiers(2, "boss", "basic")["ignore"], .21)
        k._grant(s, 1, 15)
        k.summon_turn(s, k.countdown)
        self.assertEqual(k.vibes, 13.5)
        k.summon_turn(s, k.countdown)
        self.assertEqual(k.vibes, 1.5)
        k.summon_turn(s, k.countdown)
        self.assertEqual((k.vibes, k.members, s.gauge[0]), (0, 0, 3000))  # 20% entry + 50% exit
        self.assertFalse(k.present or k.fever or s.summons)

    def test_insert_during_open_robin_input_cannot_stall_scheduler(self):
        s, k = _battle("1512")
        k.act(s, "skill", -1)
        s.active_unit = 0
        s._start_turn(0)
        k._grant(s, 2, 12)
        _drain(s)
        self.assertEqual(s.active_unit, -1)
        s.settle(160)
        self.assertNotEqual(s.active_unit, 0)
        self.assertTrue(s.legal_actions())

    def test_e1_tally_current_hp_true_damage_and_normal_recovery(self):
        s, k = _battle("1512", 1, adds=True)
        s.emit("hit", actor=3, target="boss", tag="skill", damage=120, crit=False)
        self.assertEqual(k.tally, 0)
        _fever(s, k)
        s.energy[0] = 0
        s.emit("hit", actor=3, target="boss", tag="skill", damage=500, crit=False)
        s.emit("hit", actor=3, target="boss", tag="skill", damage=300, crit=False, is_true=True)
        self.assertEqual(k.tally, 500)
        s.boss_hp = 100000
        s.adds[1].hp *= .7
        with patch.object(s, "emit", wraps=s.emit) as spy:
            k.summon_turn(s, k.key)
        hits = [c.kwargs for c in spy.call_args_list if c.args == ("hit",)]
        self.assertEqual(len(hits), 4)
        self.assertTrue(hits[-1]["is_true"])
        self.assertIs(hits[-1]["target"], s.adds[0])
        subtotal = 500 + sum(h["damage"] for h in hits[:3])
        self.assertAlmostEqual(hits[-1]["damage"], (.11 + .001 * k.vibes) * subtotal, places=4)
        self.assertAlmostEqual(k.tally, subtotal / 2)
        self.assertEqual(s.energy[0], 20)

    def test_e4_speed_and_e6_bank_two_casts_and_countdown(self):
        s, k = _battle("1512", 6)
        s.energy[0] = 90
        _fever(s, k)
        self.assertEqual((k.vibes, s.energy[0]), (24, 280))
        self.assertAlmostEqual(s.summons[0, k.key].spd, 112 * 1.8 * 1.32)
        k._grant(s, 2, 100)
        self.assertEqual(k.vibes, 70)
        self.assertAlmostEqual(s.summons[0, k.key].spd, 112 * 1.8 * 1.55)
        s.cast_ult(0, 1)
        self.assertEqual(s.energy[0], 145)
        self.assertTrue(k.ult_ready(s))
        s.cast_ult(0, 2)
        self.assertEqual(s.energy[0], 10)
        self.assertEqual(set(k.guests), {1, 2})
        k.summon_turn(s, k.countdown)
        self.assertEqual((k.vibes, s.energy[0]), (35, 150))
        with patch.object(k, "_memo_hit", wraps=k._memo_hit) as hit:
            k.summon_turn(s, k.key)
        self.assertAlmostEqual(hit.call_args.kwargs["flat"], 1.65 * 2 * .70 * s.ally_max_hp[0])
        k._die(s)
        self.assertEqual(s.energy[0], 140)
        s.energy[0] = 0
        k.act(s, "skill", -1)
        _drain(s)
        self.assertTrue(k.fever)
        self.assertEqual(s.energy[0], 50)  # no second first-entry payment

    def test_guest_can_only_advance_their_own_summon(self):
        s, k = _battle("1512")
        k.summon(s, "clock", 100)
        k.guests[1] = 2
        s._currently_acting = 1
        k.advance_summon(s, "clock", .5)
        self.assertEqual(s.summons[0, "clock"].gauge, 10000)
        s._currently_acting = 0
        k.advance_summon(s, "clock", .5)
        self.assertEqual(s.summons[0, "clock"].gauge, 5000)


class WaveflairTests(unittest.TestCase):
    def test_technique_requires_initiator_and_cb_is_three_turns(self):
        s, k = _battle("1513", tech=True)
        self.assertEqual((s.cb(0), k.fervor, s.boss_tough), (40, 2, BOSS_TOUGH[1] - 20))
        self.assertTrue(all(turns == 3 for _, turns in s.cb_layers[0]))
        for expected in (40, 40, 0):
            s._end_turn(0)
            self.assertEqual(s.cb(0), expected)
        s, k = _battle("1513", tech=True, starter=1)
        self.assertEqual((s.cb(0), k.fervor, s.boss_tough), (20, 0, BOSS_TOUGH[1]))

    def test_ordinary_damage_has_one_optional_cb_packet(self):
        s, k = _battle("1513", 5)
        k.act(s, "basic", -10)
        self.assertEqual([x[3] for x in s.hit_log], [.275] * 4)
        s.hit_log.clear()
        k.act(s, "skill", -1)
        self.assertEqual([x[3] for x in s.hit_log], [2.64, .44])
        self.assertAlmostEqual(s.modifiers(1, "boss", "basic")["ignore"], .18)
        self.assertEqual((s.points, k.fervor), (5, 4))
        s.hit_log.clear()
        s.cast_ult(0)
        s.refresh_stats()
        self.assertEqual([x[3] for x in s.hit_log], [4.32, .792])
        self.assertEqual((s.points, k.fervor), (11, 12))
        self.assertAlmostEqual(s.spd[0], 112 + .336 * 107)
        for _ in range(3):
            _turn(s, 1)
        self.assertFalse(k.active("sunlight", 1))
        self.assertTrue(k.active("sunlight", 0))
        for _ in range(4):
            _turn(s, 0)
        self.assertEqual(s.spd[0], 112)
        s.hit_log.clear()
        k.act(s, "skill", -1)
        self.assertEqual([x[3] for x in s.hit_log], [2.64])

    def test_speed_conversion_steps_and_team_path(self):
        s, k = _battle("1513")
        for speed, expected in ((139.99, 0.), (140, .3), (140.99, .3), (141, .31),
                                (200, .9), (340, 2.3), (400, 2.3)):
            s.spd[0] = speed
            self.assertAlmostEqual(k.elation_bonus(s, 0), expected)
        self.assertAlmostEqual(k.elation_bonus(s, 1), 0)
        s, k = _battle("1513", allies=("1502", "1105", "1002"))
        self.assertAlmostEqual(k.elation_bonus(s, 0), 1)
        self.assertAlmostEqual(k.elation_bonus(s, 1), .2)
        _attack(s, 1)
        self.assertEqual((k.fervor, s.points, s.cb(0), k.aha_bonus), (1, 3, 20, 0))

    def test_attack_and_ability_gates_and_solo_instant_speed(self):
        s, k = _battle("1513")
        original = s.aha_spd
        _attack(s, 1)
        self.assertEqual((k.fervor, s.points, s.cb(0), s.aha_spd), (1, 3, 22, original + 25))
        self.assertAlmostEqual(s.modifiers(0, None, "panel")["cd"], .48)
        s.emit("after_action", actor=1, kind="basic", arg=-10)
        self.assertEqual((k.fervor, k.a6_count), (3, 1))
        self.assertAlmostEqual(s.modifiers(0, None, "panel")["cd"], .96)
        _attack(s, 2, "fua")
        self.assertEqual((k.fervor, k.a6_count, s.aha_spd), (6, 2, original + 50))
        for _ in range(8):
            s.emit("after_action", actor=2, kind="skill", arg=1)
        self.assertEqual((k.fervor, k.a6_count), (14, 6))
        k.act(s, "skill", -1)
        self.assertEqual((k.fervor, k.a6_count), (18, 0))
        for _ in range(3):
            _turn(s, 1)
        self.assertFalse(k.active("gilded", 1))
        s.emit("instant_end", points=25, fixed=0)
        self.assertEqual(s.aha_spd, original)

    def test_waveflair_bonus_survives_spd_recalculation_until_instant_end(self):
        s, k = _battle("1513", allies=("1511", "1105", "1002"))
        s.ascend = 1
        s.refresh_stats()
        for _ in range(8):
            _attack(s, 1)
        self.assertEqual(k.aha_bonus, 200)
        s.ascend = 0
        s.refresh_stats()
        speeds = sorted((s.spd[0], s.spd[1]), reverse=True)
        base = s._aeon_base_spd() + .2 * speeds[0] + .1 * speeds[1]
        self.assertAlmostEqual(s.aha_spd, base + 200)
        s.emit("instant_end", points=25, fixed=0)
        self.assertAlmostEqual(s.aha_spd, base)
        self.assertEqual(k.aha_bonus, 0)

    def test_three_card_monte_requires_ascension_and_only_aha(self):
        for eidolon, speed, extra in ((0, .15, 1), (2, .25, 2)):
            s, k = _battle("1513", allies=("1511", "1105", "1002"), ally_e=eidolon)
            self.assertEqual(k._ascended(s), ())
            s.ascend = 1
            s.refresh_stats()
            self.assertAlmostEqual(s.spd[1], 112 + speed * s.units[1].base_spd)
            _attack(s, 1)
            self.assertEqual((k.fervor, s.points, s.cb(0), k.aha_bonus),
                             (1 + extra, 4 + extra, 22, 25))
        s, k = _battle("1513", allies=("1511", "1502", "1002"))
        s.ascend = 1
        self.assertEqual(k._ascended(s), ())

    def test_threshold_banks_and_e2_cascade(self):
        for eidolon, cap, requested in ((0, 30, 1), (1, 30, 3), (2, 50, 5)):
            s, k = _battle("1513", eidolon)
            k._add(s, 100)
            k._add(s, 100)
            self.assertEqual((k.fervor, len(s.inserts.abilities)), (cap, requested))
            self.assertFalse(k.upgraded)
            _drain(s)
            self.assertEqual((k.casts, k.upgraded), (requested, True))
            self.assertEqual(s.cb(0), 20)
        s, k = _battle("1513", 2)
        k._add(s, 16)
        _drain(s)
        self.assertEqual((k.casts, k.fervor, k.next_threshold), (2, 24, 30))
        s.do_instant(fixed=17)
        self.assertEqual((k.last_skill, k.fervor, k.next_threshold), (21, 4, 10))
        self.assertFalse(k.upgraded)
        self.assertEqual(s.cb(0), 37)

    def test_standalone_versus_instant_packet_and_toughness_budgets(self):
        s, k = _battle("1513")
        s.energy[0] = 0
        k._add(s, 11)
        with patch.object(s, "trigger_elation", wraps=s.trigger_elation) as use:
            _drain(s)
        use.assert_called_once_with(0, 20)
        self.assertEqual([x[3] for x in s.hit_log], [.30] + [.18] * 10 + [.30])
        self.assertAlmostEqual(BOSS_TOUGH[1] - s.boss_tough, 10 + 10 * (10 / 3))
        self.assertEqual((s.energy[0], s.cb(0), k.fervor), (5, 20, 11))
        s.trigger_elation(0, 35)
        self.assertEqual((k.last_skill, k.upgraded, k.fervor), (20, True, 11))
        s.hit_log.clear()
        start = s.boss_tough
        s.do_instant(fixed=40)
        self.assertEqual([x[3] for x in s.hit_log], [.12] + [.18] * 10 + [.21] * 11 + [.12] * 4)
        self.assertAlmostEqual(start - s.boss_tough, 20 + 10 * 5)
        self.assertEqual((s.energy[0], s.cb(0), k.fervor, k.upgraded), (15, 60, 0, False))

    def test_e6_after_two_uses_keeps_fervor_outside_instants(self):
        s, k = _battle("1513", 6)
        s.trigger_elation(0, 20)
        s.trigger_elation(0, 20)
        self.assertEqual((k.casts, k.last_skill, k.fervor), (2, 20, 8))
        s.hit_log.clear()
        s.trigger_elation(0, 20)
        self.assertEqual((k.last_skill, k.fervor, len(s.hit_log)), (21, 12, 23))
        self.assertAlmostEqual(s.modifiers(0, "boss", "elation")["merry"], .25)
        _drain(s)
        self.assertEqual((k.casts, k.last_skill, k.fervor), (4, 21, 16))
        s.do_instant(fixed=10)
        self.assertEqual(k.fervor, 4)

    def test_surf_needs_two_different_skills_and_refunds_every_third(self):
        s, k = _battle("1513", cone_id="23064")
        self.assertEqual(s.sp, 4)
        s.trigger_elation(0, 20)
        self.assertAlmostEqual(s.spd[0], 112 + .24 * 107)
        self.assertFalse(k.uptrend)
        k._add(s, 10)
        _drain(s)
        self.assertFalse(k.uptrend)
        self.assertEqual(s.sp, 4)
        s.do_instant(fixed=20)
        self.assertTrue(k.uptrend)
        self.assertAlmostEqual(k.elation_bonus(s, 0), .4)
        self.assertEqual(s.sp, 5)


class DahliaTests(unittest.TestCase):
    def test_partner_dimension_share_and_teammate_sustain(self):
        s, k = _battle("1321", starter=3, tech=True, be=150)
        self.assertEqual((k.dancers, s.energy[0], k.zone), ((0, 3), 100, 3))
        self.assertAlmostEqual(s.live_stat(0, "be"), 1.50)
        self.assertAlmostEqual(s.live_stat(2, "be") - s.units[2].be, .86)
        _turn(s, 2)
        self.assertAlmostEqual(s.live_stat(2, "be"), s.units[2].be)
        s.heal_unit(0, 123, source=0)
        self.assertFalse(k.a2_used)
        s.heal_unit(0, 123, source=2)
        self.assertEqual(k.timers["funeral", 2], 3)
        k.timers["funeral", 2] = 2
        s.emit("shield", actor=0, source=3, amount=200)
        self.assertEqual(k.timers["funeral", 2], 2)
        _turn(s, 1)
        s.emit("shield", actor=0, source=3, amount=200)
        self.assertEqual(k.timers["funeral", 2], 3)
        for _ in range(3):
            _turn(s, 0)
        self.assertEqual(k.zone, 0)
        s, k = _battle("1321", tech=True, dimension=2)
        self.assertEqual(k.zone, 0)
        s.units[2].be = 4.
        k._set_dancers(s, first=True)
        self.assertEqual(k.dancers, (0, 2))

    def test_dimension_before_entry_toughness_and_technique_bonus(self):
        s, k = _battle("1321", tech=True)
        self.assertEqual(s.boss_tough, BOSS_TOUGH[1] - 15)
        self.assertFalse(k.entry_pending or k.stance)
        s, k = _battle("1321", starter=1, tech=[True, True, False, False],
                        allies=("1513", "1105", "1002"))
        self.assertEqual(s.boss_tough, BOSS_TOUGH[1] - 30)
        self.assertFalse(k.entry_pending or k.stance)
        self.assertEqual(s.inserts.abilities.count("kit:0:-1:dance"), 1)

    def test_skill_blast_and_unbroken_conversion_absolute_damage(self):
        s, k = _battle("1321", be=150, cr=100, cd=300, dmg_bonus=200)
        k.act(s, "skill", -10)
        self.assertEqual((s.sp, k.zone, s.energy[0]), (2, 3, 130))
        self.assertEqual(s.boss_tough, BOSS_TOUGH[1] - 15)
        self.assertEqual(len(s.hit_log), 2)
        self.assertTrue(s.hit_log[0][4])
        self.assertFalse(s.hit_log[1][4])
        expected = 3767.5535 * 1.5 * 2.5 * .6 * (1000 / 2100) * .50 * .90
        self.assertAlmostEqual(s.hit_log[1][5], expected)
        s, k = _battle("1321", adds=True)
        for target in s.adds:
            target.ff = False
        k.act(s, "skill", -11)
        self.assertEqual([x[1] for x in s.hit_log if x[3] == 1.60], ["Physical", "King"])

    def test_matching_through_mute_break_does_not_remove_a_protected_bar(self):
        s, k = _battle("1321", 1, adds=True)
        fire = next(a for a in s.adds if a.elem == "Fire")
        fire.ff = False  # Physical still protects the King, but Fire now connects.
        before = s.boss_tough
        k.act(s, "skill", -10)
        self.assertEqual(s.boss_tough, before)
        self.assertNotIn(-10, k.e1_used)
        self.assertTrue(any(x[1] == "King" and x[3] == 0 and x[5] > 0 for x in s.hit_log))
        s.adds.clear()
        k.act(s, "basic", -10)
        self.assertEqual(s.boss_tough, before - 15 - 120)
        self.assertIn(-10, k.e1_used)

    def test_e1_fixed_once_each_life_shared_between_both_dancers(self):
        s, k = _battle("1321", 1, starter=1)
        k.act(s, "basic", -10)
        self.assertEqual(s.boss_tough, BOSS_TOUGH[1] - 10 - 120)
        _attack(s, 1)
        self.assertEqual(s.boss_tough, BOSS_TOUGH[1] - 10 - 120)
        _attack(s, 2)
        self.assertEqual(s.boss_tough, BOSS_TOUGH[1] - 10 - 120)
        s._spawn_phase(2)
        s.adds.clear()
        self.assertFalse(k.e1_used)
        _attack(s, 0)
        self.assertEqual(s.boss_tough, BOSS_TOUGH[2] - 210)

    def test_dancer_and_party_super_break_coefficients(self):
        for rank, actor, expected in ((0, 1, .60), (0, 2, 0), (1, 1, 1.), (1, 2, .60),
                                      (5, 1, 1.06), (5, 2, .66)):
            with self.subTest(eidolon=rank, actor=actor):
                s, k = _battle("1321", rank, starter=1)
                k.zone = 2
                k.e1_used.add(-10)
                with patch.object(k, "_super", wraps=k._super) as convert:
                    for _ in range(4):
                        s._deal_hit(actor, "boss", .25, tag="basic", kind="ordinary", tough_dmg=2.5)
                    self.assertFalse(convert.called)
                    _attack(s, actor)
                calls = [c.args for c in convert.call_args_list if c.args[3]]
                if expected:
                    self.assertEqual(len(calls), 1)
                    self.assertEqual(calls[0][3], 15)
                    self.assertAlmostEqual(calls[0][4], expected)
                else:
                    self.assertFalse(calls)
                self.assertFalse(k.stance)

    def test_nonmatching_before_break_and_breaking_packet(self):
        s, k = _battle("1321", 1, starter=3)
        k.zone = 3
        k.e1_used.add(-10)
        s._deal_hit(3, "boss", 1., kind="ordinary", tag="basic", tough_dmg=10)
        _attack(s, 3)
        self.assertEqual(s.boss_tough, BOSS_TOUGH[1])
        self.assertEqual(len(s.hit_log), 1)
        k.zone = 0
        s.boss_tough = 5
        with patch.object(k, "_super", wraps=k._super) as convert:
            for _ in range(4):
                s._deal_hit(1, "boss", .25, kind="ordinary", tag="basic", tough_dmg=2.5)
            _attack(s, 1)
        self.assertTrue(s.broken)
        self.assertAlmostEqual(convert.call_args.args[3], 5)  # last two packets only

    def test_ultimate_split_pre_damage_wilt_and_fire_refund_ceiling(self):
        s, k = _battle("1321", starter=3, adds=True)
        for target in s.adds:
            target.ff = False
        s.cast_ult(0)
        self.assertEqual(s.energy[0], 18)
        self.assertEqual([x[3] for x in s.hit_log], [1., 1., 1.])
        self.assertEqual(s.boss_tough, BOSS_TOUGH[1] - 20 - 20)
        self.assertTrue(s.has_weakness("boss", "Wind"))
        self.assertFalse(s.has_weakness("boss", "Ice"))
        self.assertAlmostEqual(s.modifiers(2, "boss", "basic")["ignore"], .18)
        self.assertEqual([s.debuffs[k.code(s, t), "Wilt"] for t in s.live_targets()], [4] * 3)
        for _ in range(4):
            s.enemy_end("boss")
        self.assertFalse(s.has_weakness("boss", "Wind"))
        self.assertTrue(s.has_weakness(s.adds[0], "Wind"))
        for start, expected in ((60, 65), (110, 110), (0, 13)):
            s._currently_acting = 0
            s.energy[0] = start
            k.debuff(s, "boss", "Test Fire Weakness", 2, float("inf"))
            _attack(s, 0)
            self.assertEqual(s.energy[0], expected)

    def test_e2_spawns_cone_weakness_and_ultimate_reset(self):
        base, _ = _battle("1321", 3)
        s, k = _battle("1321", 3, cone_id="23050", adds=True)
        self.assertAlmostEqual(s.units[0].be - base.units[0].be, .6)
        self.assertEqual(s.sp, 4)
        self.assertAlmostEqual(s.modifiers(0, "boss", "break")["final"], .32)
        self.assertAlmostEqual(s.modifiers(1, "boss", "basic")["pen"], .20)
        self.assertAlmostEqual(s.modifiers(1, "boss", "basic")["ignore"], .20)
        self.assertEqual([s.debuffs[k.code(s, t), "Wilt"] for t in s.live_targets()], [3] * 3)
        self.assertAlmostEqual(s.spd[0], 112 + .30 * s.units[0].base_spd)
        s.cast_ult(0)
        self.assertEqual(s.sp, 5)
        s._spawn_phase(2)
        self.assertEqual([s.debuffs[k.code(s, t), "Wilt"] for t in s.live_targets()], [3] * 5)
        self.assertEqual(s.sp, 5)
        supplied, _ = _battle("1321", 3, cone_id="23050", be=185)
        self.assertAlmostEqual(supplied.units[0].be, 1.85)

    def test_five_energy_bounces_and_one_conversion_per_target_plus_per_hit(self):
        s, k = _battle("1321", starter=1)
        s.energy[0] = s.sp = 0
        k.zone = 3
        for _ in range(3):
            _attack(s, 1)
        self.assertEqual(len(s.inserts.abilities), 1)
        with patch.object(k, "_super", wraps=k._super) as convert:
            _drain(s)
        self.assertEqual([c.args[-2:] for c in convert.call_args_list],
                         [(4.5, 2.)] * 5 + [(22.5, .6)])
        self.assertEqual((s.sp, s.energy[0], k.followups), (1, 10, 1))
        self.assertEqual(len(s.hit_log), 11)
        _attack(s, 1)
        self.assertFalse(s.inserts.abilities)
        for expected in (1, 2):
            _turn(s, 0)
            _attack(s, 1)
            _drain(s)
            self.assertEqual(s.sp, expected)

    def test_e4_ten_bounces_and_e6_partner_buffs(self):
        s, k = _battle("1321", 6, starter=1, be=200)
        self.assertAlmostEqual(s.live_stat(0, "be"), 3.5)
        self.assertAlmostEqual(s.live_stat(1, "be") - s.units[1].be, 1.50 + .24 * 3.50 + .50)
        self.assertAlmostEqual(s.live_stat(2, "be") - s.units[2].be, .24 * 3.50 + .50)
        s.energy[0] = 0
        _attack(s, 1)
        _drain(s)
        self.assertEqual((s.energy[0], k.followups), (20, 1))
        self.assertEqual(s.gauge, [8000, 8000, 10000, 10000])
        self.assertEqual(len([x for x in s.hit_log if x[3] == .33]), 10)
        self.assertAlmostEqual(s.modifiers(2, "boss", "basic")["vuln"], .12)
        s.enemy_end("boss")
        s.enemy_end("boss")
        self.assertNotIn("vuln", s.modifiers(2, "boss", "basic"))


if __name__ == "__main__":
    unittest.main()
