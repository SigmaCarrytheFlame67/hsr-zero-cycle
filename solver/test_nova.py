"""4.7 Starblazer and ally checks against the live encounter dispatch."""
from __future__ import annotations

import unittest
from unittest.mock import patch

import roster
from kits.nova import HimekoNova
from skill_data import skill_level
from universal_sim import UniversalSim, UnitSpec


def fight(cid="1510", e=0, allies=("1001", "1002", "1003"), *, tech=False, cone="20000",
          sup=1, seed=4, err=100.):
    ids = (cid, *allies)
    party = [UnitSpec.from_ui(i, dict(
        char_id=key, eidolon=e if not i else 0, cone_id=cone if not i else "20000",
        superimposition=sup if not i else 1, cavern_id="102", planar_id="301",
        spd=100., err=err if i == 0 else 100., cr=100., cd=100., atk=3000.,
    )) for i, key in enumerate(ids)]
    switches = list(tech) if isinstance(tech, tuple) else [tech, False, False, False]
    s = UniversalSim(party, seed=seed, tech_starter=0, use_tech=switches)
    s.record = True
    s.init_battle()
    # Isolate inserted entry actions and decision clocks in component tests.
    s.p1_opening_pending = False
    while s.inserts.actions and s.inserts.actions[0][0] == "kit_auto:nova_entry":
        s._insert_action(s.inserts.actions.pop(0))
    return s


def post(s, actor, targets, tag="basic"):
    s.emit("attack", actor=actor, targets=targets, tag=tag, spent_sp=False, elation=False)


def perform(s, actor, kind, arg):
    s.emit("before_action", actor=actor, kind=kind, arg=arg)
    if kind == "ult":
        s.emit("before_ultimate", actor=actor, arg=arg)
        s.kits[actor].ult(s, arg)
    else:
        s.kits[actor].act(s, kind, arg)
    s.emit("after_action", actor=actor, kind=kind, arg=arg)


def tick(s, actor, extra=False):
    s._start_turn(actor, extra)
    s._end_turn(actor, extra)


def inserts(s):
    return [entry[0] for entry in s.inserts.actions]


def automatic(s):
    action = s.inserts.actions.pop(0)
    s._insert_action(action)
    return action


class DispatchTests(unittest.TestCase):
    def test_saved_e6_opening_no_forced_roll_or_manual_refill(self):
        team = next(p for p in roster.presets() if [u["char_id"] for u in p["units"]]
                    == ["1510", "1224", "1403", "1202"])
        units = [UnitSpec.from_ui(i, raw) for i, raw in enumerate(team["units"])]
        s = UniversalSim(units, seed=12, tech_starter=0, use_tech=[True] * 4, as_buff=team["as_buff"])
        s.record = True
        s.settle(1.)
        self.assertEqual((s.av, s.hit_seq), (0., [2]))
        self.assertEqual((s.energy[0], s.energy[3]), (106.5, 130))
        self.assertNotIn(("ult", 0, 0), s.legal_actions())
        for act in (("ult", 3, 0), ("ult", 0, 0)):
            self.assertIn(act, s.legal_actions())
            self.assertEqual(s.av, 0)
            s.step(act)
            if act[1] == 3:
                s.settle(1.)
        h = s.kits[0]
        self.assertEqual((h.protocol, h.sail, h.remaining, h.uses), ("", 0, 3, 2))
        self.assertEqual((s.energy[0], s.av), (5.25, 0))
        self.assertEqual(h.last_sequence, ("P3", "B", "B", "B", "P6", "B", "B", "B", "P6"))
        self.assertTrue(any("[ULT] Himeko" in line for line in s.timeline))

    def test_rank_breakpoints_and_all_21_live_turns(self):
        for cid, e3 in (("1510", (7, 10, 12, 10)), ("1224", (7, 12, 10, 10)),
                        ("1202", (7, 10, 12, 10))):
            for rank in range(7):
                with self.subTest(cid=cid, rank=rank):
                    levels = tuple(skill_level(cid, rank, i) for i in (1, 2, 3, 4))
                    want = (6, 10, 10, 10) if rank < 3 else e3 if rank < 5 else (7, 12, 12, 12)
                    self.assertEqual(levels, want)
                    s = fight(cid, rank)
                    s._adv_gauge(0, 10000)
                    s.settle(1.)
                    act = ("skill", 0, -1 if cid == "1510" else 1)
                    self.assertIn(act, s.legal_actions())
                    s.step(act)
                    self.assertEqual(s.sp, 2)
                    s.energy[0] = s.units[0].max_energy
                    s.settle(1.)
                    action = next(a for a in s.legal_actions() if a[:2] == ("ult", 0))
                    self.assertEqual(s.av, 0.)
                    s.step(action)
                    self.assertGreaterEqual(s.energy[0], 5)
                    self.assertLess(s.energy[0], s.units[0].max_energy)


class NovaAssistTests(unittest.TestCase):
    def test_technique_and_skill_are_not_attacks(self):
        s = fight(e=6, tech=True, cone="23060")
        h = s.kits[0]
        self.assertEqual((h.semaphore, h.uses, h.sail, s.energy[0], s.sp), (3, 2, 0, 105., 3))
        self.assertEqual((h.source, h.protocol, h.co_drive, s.hit_log), (0, "", False, []))
        self.assertNotIn(("skill", 0, -1), h.actions(s))
        self.assertEqual(h.stats(s, 0, "boss", "ult")["dmg"], .22)
        h.uses = 0
        for actor in (1, 2, 3):
            tick(s, actor)
        self.assertEqual((h.uses, h.semaphore), (0, 3))
        tick(s, 0, extra=True)
        self.assertEqual((h.uses, h.semaphore), (0, 3))
        for _ in range(3):
            tick(s, 0)
        self.assertEqual((s.energy[0], h.uses, h.semaphore), (120, 2, 0))
        self.assertIn(("skill", 0, -1), h.actions(s))
        perform(s, 0, "skill", -1)
        self.assertEqual((s.sp, h.sail, s.hit_log), (2, 0, []))

    def test_one_shared_pool_and_manual_extra_turn(self):
        s = fight(e=2, allies=("1224", "1202", "1002"), tech=True)
        h = s.kits[0]
        s._adv_gauge(1, 10000)
        s.settle(1.)
        self.assertIn(("assist", 1, -1), s.legal_actions())
        s.step(("assist", 1, -1))
        self.assertEqual((h.uses, h.protocol, s.hit_log), (1, "", []))
        self.assertEqual(inserts(s), ["kit_auto:nova_manual", "himeko_assist"])
        s.settle(1.)
        self.assertEqual((h.protocol, h.decimation, s.active_unit), ("decimation", 3, 1))
        self.assertTrue(s.active_extra)
        self.assertEqual(s.energy[1], 59)
        s.step(("assist", 1, -1))
        self.assertEqual(inserts(s), ["kit_auto:nova_manual"])
        self.assertFalse(s._can_himeko_assist(2))
        self.assertTrue(s._can_himeko_assist(0))
        automatic(s)
        self.assertEqual(inserts(s), ["kit_auto:nova_decimation"])
        automatic(s)
        self.assertEqual((h.uses, h.remaining, h.decimation), (0, 2, 0))
        self.assertFalse(s.inserts.actions)

    def test_noncompanion_extra_starts_at_e2_and_self_never_needs_a_use(self):
        for rank in range(3):
            s = fight(e=rank, allies=("1202", "1002", "1224"))
            h = s.kits[0]
            self.assertEqual((h.cap, h.uses), (1 + int(rank >= 2), 1))
            s._press_himeko_assist(1)
            self.assertEqual(inserts(s).count("himeko_assist"), int(rank >= 2))
            automatic(s)
            self.assertEqual((h.protocol, h.uses, s.energy[1]), ("", 0, 69))
            s.inserts.actions.clear()
            s._press_himeko_assist(0)
            automatic(s)
            self.assertEqual((h.protocol, h.uses, s.energy[0]), ("", 0, 111))
            self.assertFalse(s.inserts.actions)

    def test_manual_and_automatic_scaling_and_light_cone(self):
        for sup in range(1, 6):
            with self.subTest(sup=sup):
                s = fight(e=6, cone="23060", sup=sup, err=120.)
                s.adds = []
                h = s.kits[0]
                s.energy[0] = 0
                self.assertAlmostEqual(s.lc_effs[0].def_ignore, .32 + (sup - 1) * .04)
                self.assertEqual((s.lc_effs[0].skill_dmg, s.lc_effs[0].ult_dmg), (0., 0.))
                rates = []
                original = h._hit

                def inspect(*args):
                    rates.append(h.stats(s, 0, "boss", "skill")["dmg"])
                    return original(*args)

                with patch.object(h, "_hit", side_effect=inspect):
                    for n in range(1, 4):
                        before = len(s.hit_log)
                        h.resolve(s, "nova_manual", 3 if n == 1 else 0)
                        row = s.hit_log[before:]
                        self.assertEqual(len(row), 4 if n == 1 else 6)
                        self.assertAlmostEqual(sum(x[3] for x in row), 1.76 + .264 * 3 if n == 1 else 2.2 + .348 * 5)
                        self.assertEqual((h.sail, h.source), (n, n))
                        self.assertAlmostEqual(s.energy[0], n * (18 + 6) * 1.2)
                        self.assertAlmostEqual(rates[-1], .75 + n * (.20 + (sup - 1) * .05))
                        self.assertAlmostEqual(h.stats(s, 0, "boss", "ult")["dmg"],
                                               0 if n < 3 else n * (.20 + (sup - 1) * .05))
                self.assertAlmostEqual(h.stats(s, 0, "boss", "skill")["pen"], .32)
                self.assertAlmostEqual(h.stats(s, 1, "boss", "skill")["pen"], .22)
                tick(s, 0)
                self.assertEqual(h.sail, 3)
                tick(s, 0)
                self.assertEqual(h.sail, 0)

    def test_protocol_activation_switch_and_counters(self):
        s = fight(e=0)
        h = s.kits[0]
        self.assertFalse(h.co_drive)
        h.resolve(s, "nova_manual", 2)  # Dan Heng
        self.assertEqual((h.protocol, h.co_drive), ("verdict", True))
        self.assertEqual(h.stats(s, 0, None, "ult")["dmg"], 2.)
        self.assertEqual(h.stats(s, 1, None, "skill")["cd"], 0.)
        for _ in range(2):
            s.emit("before_ultimate", actor=2)
        self.assertEqual(inserts(s), ["kit_auto:nova_verdict"])
        automatic(s)
        self.assertEqual((h.verdict, h.remaining), (0, 1))
        h.resolve(s, "nova_manual", 1)  # March
        self.assertEqual((h.protocol, h.decimation), ("decimation", 3))
        self.assertEqual(h.stats(s, 0, None, "ult")["dmg"], 0.)
        self.assertEqual(h.stats(s, 1, None, "skill")["cd"], 2.)
        self.assertEqual(h.stats(s, 1, None, "basic")["cd"], 1.)
        post(s, 0, s.live_targets() * 2)
        self.assertEqual(h.decimation, 6)
        post(s, 2, s.live_targets())
        automatic(s)
        self.assertEqual((h.remaining, h.decimation), (0, 0))
        post(s, 2, s.live_targets() * 4)
        self.assertFalse(s.inserts.actions)
        perform(s, 0, "ult", 0)
        self.assertEqual((h.remaining, h.decimation), (2, 6))

    def test_e1_overflow_and_automatic_skill_exclusion(self):
        s = fight(e=1)
        h = s.kits[0]
        h.resolve(s, "nova_manual", 1)
        post(s, 1, ["boss", s.adds[0]])
        post(s, 2, s.live_targets())
        self.assertEqual((h.decimation, h.remaining), (8, 3))
        automatic(s)
        self.assertEqual((h.decimation, h.remaining), (2, 2))
        h.resolve(s, "nova_manual", 2)
        s.emit("before_ultimate", actor=1)
        self.assertEqual(inserts(s), ["kit_auto:nova_verdict"])

    def test_clone_preserves_independent_queue_and_counters(self):
        s = fight(e=6, tech=True, cone="23060")
        clone = s.clone()
        clone._press_himeko_assist(1)
        automatic(clone)
        self.assertEqual((s.kits[0].uses, s.kits[0].source, s.kits[0].sail, s.kits[0].protocol),
                         (2, 0, 0, ""))
        self.assertFalse(s.inserts.actions)


class NovaUltimateTests(unittest.TestCase):
    def test_individual_beams_pulses_final_and_toughness(self):
        for e, count, total, tough in ((0, 21, 6 * .32 + 3 * .2 + 9 * .6 + 3 * .8, 48),
                                       (6, 29, 6 * .352 + 3 * .22 + 15 * .63 + 2 * 1.6 + 3 * .88, 60)):
            with self.subTest(rank=e):
                s = fight(e=e)
                s.adds = []
                before = s.boss_tough
                with patch.object(s, "_deal_hit", wraps=s._deal_hit) as packets:
                    perform(s, 0, "ult", 0)
                self.assertEqual(len(s.hit_log), count)
                self.assertAlmostEqual(sum(row[3] for row in s.hit_log), total)
                self.assertAlmostEqual(before - s.boss_tough, tough)
                self.assertEqual((s.energy[0], s.kits[0].source), (5, 0))
                self.assertTrue(all(call.kwargs["original"] == (1.3 if e >= 2 else 1.)
                                    for call in packets.call_args_list))
                self.assertEqual([row[3] for row in s.hit_log[-3:]], [.88 if e else .8] * 3)

    def test_all_64_pulse_timings_are_real_choices(self):
        s = fight(e=6)
        s.adds = []
        s.all_targets = True
        h = s.kits[0]
        choices = h.ult_targets(s)
        self.assertEqual(len(set(choices)), 64)
        self.assertIn(HimekoNova.pack_pulses(1, 3, 6), choices)
        for arg in choices:
            other = s.clone()
            perform(other, 0, "ult", arg)
            sequence = other.kits[0].last_sequence
            self.assertEqual(sequence.count("B"), 6)
            self.assertEqual(sum(t.startswith("P") for t in sequence), (-2000 - arg).bit_count() + 1)
        perform(s, 0, "ult", HimekoNova.pack_pulses(1, 2, 3))
        self.assertEqual(h.last_sequence[:6], ("P3", "B", "P2", "B", "P2", "B"))
        self.assertEqual(sum(row[3] == .33 for row in s.hit_log), 4)

    def test_ult_settles_one_attack_for_shifu_and_ranger(self):
        s = fight(e=6, allies=("1224", "1001", "1002"))
        perform(s, 1, "skill", 0)
        perform(s, 0, "ult", 0)
        self.assertEqual(s.kits[1].charge, 1)
        self.assertEqual([t.tally for t in s.adds], [1, 1])
        self.assertFalse(s.inserts.abilities)

    def test_early_phase_change_restarts_without_second_cost(self):
        s = fight(e=6)
        h = s.kits[0]
        s.adds = []
        s.boss_hp = 1
        perform(s, 0, "ult", 0)
        self.assertEqual((h.continuation, h.source, s.energy[0]), ((6, None), 0, 5))
        s._finish_action()
        self.assertEqual((s.phase, inserts(s)), (2, ["kit_auto:nova_restart"]))
        automatic(s)
        self.assertEqual(h.last_sequence, ("B", "B", "B", "P6", "B", "B", "B", "P6"))
        self.assertEqual((h.continuation, h.source, s.energy[0]), (None, 0, 5))


class MarchTests(unittest.TestCase):
    def test_shifu_selection_turns_and_no_double_count_for_attacking_ult(self):
        s = fight("1224", 6, tech=True)
        m = s.kits[0]
        self.assertEqual((m.shifu, m.charge, s.energy[0]), (-1, 0, 85))
        post(s, 1, ["boss"])
        self.assertEqual(m.charge, 0)
        self.assertNotIn(("skill", 0, 0), m.actions(s))
        perform(s, 0, "skill", 1)
        s.refresh_stats()
        self.assertAlmostEqual(s.spd[0], s._initial_spd[0] + s.units[0].base_spd * .1)
        self.assertAlmostEqual(s.spd[1], s._initial_spd[1] + s.units[1].base_spd * .108)
        s.emit("before_action", actor=1, kind="ult", arg=-10)
        post(s, 1, ["boss"], "ult")
        s.emit("after_action", actor=1, kind="ult", arg=-10)
        self.assertEqual(m.charge, 1)
        s.emit("before_action", actor=1, kind="ult", arg=1)
        s.emit("after_action", actor=1, kind="ult", arg=1)
        self.assertEqual(m.charge, 2)
        self.assertFalse(s.inserts.abilities)

    def test_e2_uses_primary_target_once_and_resets_on_march_turn_end(self):
        s = fight("1224", 2)
        m = s.kits[0]
        perform(s, 0, "skill", 2)  # Dan Heng, Hunt
        s.energy[0] = 0
        s.emit("before_action", actor=2, kind="skill", arg=-12)
        post(s, 2, [s.adds[1], "boss"], "skill")
        self.assertEqual((m.charge, s.inserts.abilities), (1, ["kit:0:-12:march_shifu"]))
        s._fire_ability(s.inserts.abilities.pop(0))
        self.assertEqual((m.charge, s.energy[0]), (2, 5))
        self.assertEqual([row[1] for row in s.hit_log], [s.adds[1].elem] * 3)
        self.assertAlmostEqual(sum(row[3] for row in s.hit_log), .6 + .2)
        post(s, 2, ["boss"])
        self.assertFalse(s.inserts.abilities)
        tick(s, 0, extra=True)
        self.assertTrue(m.e2_used)
        tick(s, 0)
        self.assertFalse(m.e2_used)
        post(s, 2, ["boss"], "fua")
        self.assertFalse(s.inserts.abilities)
        post(s, 2, ["boss"])
        self.assertEqual(s.inserts.abilities, ["kit:0:-10:march_shifu"])

    def test_advance_is_an_ordinary_turn_and_enhanced_basic_does_not_restore_sp(self):
        s = fight("1224", 6)
        m = s.kits[0]
        s.adds = []
        perform(s, 0, "skill", 2)
        s.energy[0] = 0
        m._add(s, 12)
        self.assertEqual((m.charge, s.gauge[0], s.inserts.actions), (10, 0, []))
        s.settle(1.)
        self.assertEqual((s.active_unit, s.active_extra, s.energy[0]), (0, False, 5))
        self.assertEqual(s.legal_actions(), [("eba", 0, -10)])
        before = s.sp
        s.step(("eba", 0, -10))
        self.assertIn(m.last_hits, range(3, 7))
        self.assertEqual((m.charge, s.energy[0], s.sp), (3, 35, before))
        self.assertEqual(len(s.hit_log), 2 * m.last_hits)
        self.assertEqual((m.stats(s, 2, None, "panel")["cd"], m.stats(s, 2, None, "panel")["be"]),
                         (.60, .36))
        tick(s, 2, extra=True)
        tick(s, 2)
        self.assertEqual(m.buffs[2], 1)
        tick(s, 2)
        self.assertEqual(m.buffs[2], 0)

    def test_fixed_chance_chain_support_toughness_and_ultimate(self):
        for ult, rolls, count in ((False, [.6], 3), (False, [.59, .6], 4),
                                  (True, [.79, .79, .8], 7), (True, [.79] * 3, 8)):
            s = fight("1224", 6)
            m = s.kits[0]
            s.adds = []
            perform(s, 0, "skill", 1)  # Preservation
            m._add(s, 7)
            if ult:
                perform(s, 0, "ult", -10)
            before = s.boss_tough
            s.hit_log.clear()
            with patch.object(s.rng, "random", side_effect=rolls), patch.object(s, "_critical", return_value=True):
                perform(s, 0, "eba", -10)
            self.assertEqual((m.last_hits, len(s.hit_log)), (count, count))
            self.assertAlmostEqual(sum(row[3] for row in s.hit_log), .88 * count)
            self.assertAlmostEqual(before - s.boss_tough, 10 * count)
            self.assertFalse(m.enhanced_ult)
            self.assertEqual(m.charge, 0)
            self.assertTrue(s.hit_log[0][4])

    def test_e6_critical_bonus_only_on_next_enhanced_basic(self):
        s = fight("1224", 6)
        m = s.kits[0]
        s.adds = []
        perform(s, 0, "ult", -10)
        m._add(s, 7)
        self.assertNotIn("cd", m.stats(s, 0, "boss", "basic"))
        ordinary_cd = s.crit_stats(0)[1]
        perform(s, 0, "eba", -10)
        boosted = s.hit_log[-1][5]
        m._add(s, 7)
        perform(s, 0, "eba", -10)
        self.assertAlmostEqual(boosted / s.hit_log[-1][5], (1 + ordinary_cd + .5) / (1 + ordinary_cd))

    def test_swordplay_stacks_after_hit_and_resets_on_new_target(self):
        s = fight("1224", cone="21010", sup=5)
        m = s.kits[0]
        bonuses = []
        for target in ["boss"] * 7 + [s.adds[1]]:
            mods = {}
            s.emit("before_hit", actor=0, tag="basic", target=target, mods=mods)
            bonuses.append(mods["dmg"])
            s.emit("hit", actor=0, tag="basic", target=target, damage=1, crit=False)
        self.assertEqual(bonuses, [0., .16, .32, .48, .64, .8, .8, 0.])
        self.assertEqual(m.sword_stacks, 1)


class TingyunTests(unittest.TestCase):
    def test_benediction_snapshot_and_independent_ultimate(self):
        s = fight("1202", 6)
        t = s.kits[0]
        before = s.live_stat(1, "atk")
        amount = min(.55 * s.units[1].base_atk, .27 * s.live_stat(0, "atk"))
        perform(s, 0, "skill", 1)
        self.assertAlmostEqual(s.live_stat(1, "atk") - before, amount)
        s.energy[2] = 0
        perform(s, 0, "ult", 2)
        self.assertEqual((t.bene, t.bene_turns, s.energy[2]), (1, 3, 60))
        self.assertEqual(t.stats(s, 2, "boss", "skill")["dmg"], .56)
        self.assertEqual(t.stats(s, 1, "boss", "skill")["dmg"], 0)
        tick(s, 2)
        tick(s, 2)
        self.assertEqual((t.bene_turns, t.ult_turns[2]), (3, 0))
        for _ in range(3):
            tick(s, 1)
        self.assertEqual(t.bene, -1)
        self.assertAlmostEqual(s.live_stat(1, "atk"), before)

    def test_lightning_riders_belong_to_beneficiary_and_respect_targets(self):
        s = fight("1202", 6)
        perform(s, 0, "skill", 2)
        with patch.object(s, "_random_target", return_value=s.adds[1]):
            post(s, 2, ["boss", s.adds[1]], "skill")
        self.assertEqual(s.hit_log[-1][:4], (2, s.adds[1].elem, "ordinary", .64))
        perform(s, 0, "basic", -11)
        self.assertEqual(s.hit_log[-1][:4], (2, s.adds[0].elem, "ordinary", .66))
        self.assertEqual([x[0] for x in s.hit_log], [2, 0, 0, 2])
        self.assertAlmostEqual(sum(x[3] for x in s.hit_log if x[0] == 0), 1.1)

    def test_e1_e2_and_tingyun_own_trace_clocks(self):
        s = fight("1202", 2)
        t = s.kits[0]
        s.energy[0] = 0
        s._start_turn(0)
        self.assertEqual(s.energy[0], 5)
        perform(s, 0, "skill", 2)
        s._end_turn(0)
        self.assertEqual(t.stats(s, 0, None, "basic")["spd"], .2)
        tick(s, 0)
        self.assertEqual(t.haste, 0)
        s.emit("after_action", actor=2, kind="ult", arg=-10)
        self.assertEqual(t.stats(s, 2, None, "panel")["spd"], .2)
        s.energy[2] = 0
        for target in s.adds:
            s.emit("kill", actor=2, target=target)
        self.assertEqual(s.energy[2], 5)
        tick(s, 2)
        self.assertEqual(t.stats(s, 2, None, "panel")["spd"], 0)
        s.emit("kill", actor=2, target="boss")
        self.assertEqual(s.energy[2], 10)

    def test_two_techniques_feed_march_and_enable_early_ult(self):
        single = fight("1202", allies=("1224", "1001", "1003"), tech=(1, False, False, False))
        double = fight("1202", allies=("1224", "1001", "1003"), tech=True)
        self.assertEqual((single.energy[0], single.kits[1].charge), (115, 1))
        self.assertEqual((double.energy[0], double.kits[1].charge), (130, 2))
        self.assertIn(("ult", 0, 0), double.legal_actions())
        self.assertNotIn(("ult", 0, 0), single.legal_actions())


if __name__ == "__main__":
    unittest.main()
