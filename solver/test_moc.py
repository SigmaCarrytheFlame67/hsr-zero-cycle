"""First divergences and numerical controls for an experimental fixed route."""
from __future__ import annotations

from math import ceil, floor
import unittest

from kits.engine import KitEngine
from moc import MocSim, WAIT
from moc_builds import H, W, R, T, team
from moc_data import CYCLE_AV, HOOLAY, WOLF_2
from moc_gear import CLOCKS
from moc_replay import (ENEMY_PINS, INSTANT_PINS, MEM, OPEN, ROUTE, WOLF_PINS,
                        hit_chance, play, replay)
from moc_report import visible
from moc_web import render


class FullDispatch(MocSim):
    """Calculate every packet, panel and event from scratch as a control."""
    live_stat = KitEngine.live_stat
    _notify_kits = KitEngine.emit

    def refresh_stats(self):
        self._speed_state = None
        super().refresh_stats()

    def _deal_hit(self, *args, **kw):
        self._packet_mods.clear()
        return super()._deal_hit(*args, **kw)


class HoolayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.units = team(alternate=True)
        cls.full = replay(1, units=cls.units, condition="example",
                          carry_break=True, limbo_stance=True)
        cls.rows = cls.full.sim.trace

    def rows_for(self, name, wave=1):
        return [x for x in self.rows if x["wave"] == wave and x["label"].startswith(name)]

    def test_rehearsal_under_control_waits_for_break_and_refreshes_packet_mods(self):
        s = MocSim(self.units)
        rebel = s.enemies[0]
        rebel.flag = 4
        rebel.toughness = 20.
        s.debuffs[s.enemy_code(rebel), s.kits[W].IMPRISON] = 1
        s._instant(extra=True)
        self.assertTrue(rebel.rehearsal_armed)
        self.assertFalse(s.stop)
        self.assertEqual(rebel.exposed, 0)
        before = s.points
        s._packet_mods["sentinel"] = {}
        s._break(rebel, H, "Fire", {})
        self.assertEqual((s.points - before, rebel.flag, rebel.exposed), (10, 2, 2))
        self.assertFalse(rebel.rehearsal_armed)
        self.assertNotIn("sentinel", s._packet_mods)

    def test_rehearsal_control_recovery_retries_before_one_normal_sweep(self):
        s = MocSim(self.units)
        rebel, shadow = s.enemies
        rebel.flag = 4
        s.debuffs[s.enemy_code(rebel), s.kits[W].IMPRISON] = 1
        s._instant(extra=True)
        before, hp = s.points, shadow.hp
        self.assertTrue(rebel.rehearsal_armed)
        s._enemy_turn(rebel)
        self.assertFalse(s.stop)
        self.assertEqual((s.points - before, rebel.flag, rebel.exposed), (10, 5, 2))
        self.assertFalse(rebel.rehearsal_armed)
        self.assertEqual(shadow.hp, hp)
        s._enemy_turn(rebel)
        self.assertEqual((s.points - before, rebel.flag, rebel.exposed), (20, 3, 1))
        self.assertLess(shadow.hp, hp)

    def test_end_card_inverts_the_second_turn(self):
        end = replay(1, condition="example")
        self.assertEqual(end.completed, 12)
        self.assertEqual(end.sim.active, T)
        self.assertEqual(end.reason, "RB unavailable on T")
        self.assertAlmostEqual(end.sim.av, 87.648408, places=5)
        self.assertAlmostEqual(self.rows_for("T turn")[1]["av"], 88.520016, places=5)
        self.assertAlmostEqual(self.rows_for("R turn")[1]["av"], 88.225155, places=5)

    def test_clock_is_independent_of_closed_form(self):
        a, b = self.rows_for, lambda name: self.rows_for(name, 2)
        t1 = a("T turn")[0]
        values = [a("Team techniques")[0]["clocks"][T], a("R turn")[0]["clocks"][T],
                  t1["clocks"][W], 125 - t1["av"], a("W turn")[0]["clocks"][T],
                  a("W turn")[1]["clocks"][T], a("H turn")[1]["clocks"][T],
                  a("W turn")[2]["clocks"][T], a("R turn")[2]["clocks"][T],
                  *[row["clocks"][T] for row in b("W turn")], b("T turn")[2]["clocks"][R]]
        self.assertEqual([ceil(x) for x in values], [x[1] for x in CLOCKS])

    def test_shadow_is_required_at_this_window(self):
        for target in (H, W, R, T, MEM):
            s = MocSim(self.units, seed=1, pins=[target])
            trial = play(s, OPEN.split()[:11], finish=False)
            self.assertEqual(s.hit_seq, [target])
            odds = dict(s.first_odds)
            self.assertAlmostEqual(odds[R] + odds[MEM], 200/475)
            if target in (R, MEM):
                self.assertEqual(trial.completed, 10)
                self.assertAlmostEqual(s.kits[R].charge, .52)
            else:
                self.assertEqual(trial.completed, 9)
                self.assertAlmostEqual(s.energy[R], 80 + 60 * s.units[R].err)
                self.assertIn("151.664", trial.reason)

    def test_resource_timing(self):
        opening = self.rows_for("Shadow Skill02")[0]
        self.assertEqual(tuple(round(x, 2) for x in opening["energy"]), (46., 11.94, 160., 62.22))
        self.assertAlmostEqual(opening["mem"], 11)
        self.assertAlmostEqual(opening["remainder"], 8.109850375)
        self.assertAlmostEqual(self.rows_for("R ult")[0]["mem"], 52)
        self.assertAlmostEqual(self.rows_for("R turn")[2]["mem"], 96)
        self.assertEqual([x["dec"] for x in self.rows_for("Enter wave", 2)], [7])
        self.assertEqual(self.rows_for("Enter wave", 2)[0]["sp"], 0)

    def test_first_aha_threshold_with_the_same_wolf(self):
        self.assertAlmostEqual(hit_chance(), .1792)
        first = INSTANT_PINS[0]
        for k, expected in [(2, 158.854403995), (3, 160.)]:
            hits = (H,) * (4-k) + (R,) * k + first[4:]
            s = MocSim(self.units, seed=1, pins=ENEMY_PINS, wolves=WOLF_PINS,
                       instant_pins=(hits,))
            partial = play(s, ROUTE[:ROUTE.index("@mem")+1], finish=False)
            self.assertFalse(partial.reason)
            self.assertEqual(s.wolves, [WOLF_2])
            self.assertAlmostEqual(s.energy[R], expected)

    def test_both_instants_and_hp_checkpoints(self):
        for wave, total, count in [(1, 186806, 6), (2, 257566, 7)]:
            row, = self.rows_for("Aha", wave)
            self.assertEqual(len(row["packets"]), count)
            self.assertEqual(int(row["dmg"]), total)
            self.assertEqual(len(row["gains"]), 10 - count)
            self.assertTrue(all(x[1] == 2 for x in row["gains"]))
        readings = [("Rebel Skill01", 1, 2037), ("Eclipse Skill01 -> T", 2, 1443),
                    ("Hoolay Skill02", 2, 965), ("Hoolay Skill03", 2, 329)]
        for name, wave, hp in readings:
            self.assertEqual(floor(self.rows_for(name, wave)[-1]["hp"][T]), hp)
        self.assertEqual(list(map(floor, self.rows[-1]["hp"])), [891, 1634, 2115, 329])

    def test_phase_is_not_a_fresh_wave(self):
        bar = self.rows_for("Hoolay phase", 2)[0]
        self.assertEqual(bar["dec"], 9)
        self.assertEqual(bar["enemies"][0][2], 240.)
        self.assertAlmostEqual(bar["av"], 81.7577, places=3)
        act = self.rows_for("Hoolay Skill01", 2)[1]
        self.assertAlmostEqual(act["av"] - bar["av"], 400 / (264 * .95))
        self.assertTrue(self.full.sim.enemies[0].inherited_break)
        self.assertEqual(self.full.sim.enemies[0].mid, HOOLAY)
        normal = replay(1, units=self.units, condition="example")
        self.assertFalse(normal.sim.enemies[0].inherited_break)
        self.assertTrue(normal.clear)
        self.assertEqual([floor(100*x["enemies"][0][1]/bar["enemies"][0][1]) for x in self.rows
                          if x["phase"] == 2 and x["dmg"] > 1e5][:5], [89, 83, 78, 58, 52])

    def test_insert_order_and_input_count(self):
        names = [row["label"] for row in self.rows if row["wave"] == 2]
        i = names.index("nova_manual via W")
        self.assertEqual(names[i:i+4], ["nova_manual via W", "nova_decimation", "W extra", "W basic"])
        j = len(names) - 1 - names[::-1].index("R ult")
        self.assertEqual(names[j-1:j+4], ["H assist", "R ult", "nova_manual via H",
                                         "Mem ready", "Mem support H"])
        self.assertEqual(len(list(visible(self.rows, inputs=True))), self.full.completed)
        self.assertEqual(self.full.completed, 50)

    def test_unforced_win_and_loss(self):
        result = replay(52, units=self.units)
        self.assertTrue(result.clear)
        self.assertFalse(result.sim.pins or result.sim.instant_pins or result.sim.wolf_pins)
        self.assertAlmostEqual(result.sim.av, 149.84658564)
        self.assertLess(result.sim.av, CYCLE_AV)
        self.assertEqual(sum(x in (R, MEM) for x in result.sim.instants[0]), 1)
        self.assertIn("Sableclaw Skill01 -> R Mem T", [x["label"] for x in result.sim.trace])
        self.assertFalse(replay(1, units=self.units).clear)
        self.assertTrue(replay(52, units=self.units, record=False).clear)

    def test_shortcuts_preserve_each_packet_and_rng(self):
        for seed, opts in [(52, {}), (1, {}), (1, dict(pins=ENEMY_PINS, wolves=WOLF_PINS,
                              instant_pins=INSTANT_PINS, carry_break=True, limbo_stance=True))]:
            with self.subTest(seed=seed, pinned=bool(opts)):
                a = play(MocSim(self.units, seed=seed, **opts))
                b = play(FullDispatch(self.units, seed=seed, **opts))
                self.assertEqual((a.completed, a.reason), (b.completed, b.reason))
                self.assertEqual(a.sim.trace, b.sim.trace)
                self.assertEqual(a.sim.rng.getstate(), b.sim.rng.getstate())
                self.assertEqual(a.sim.display_rng.getstate(), b.sim.display_rng.getstate())

    def test_cloning_and_invalid_inputs(self):
        s = MocSim(self.units)
        q = s.clone()
        q.step(("ult", T, H))
        self.assertEqual(q.energy[H], 135.)
        self.assertEqual(s.energy[H], 75.)
        self.assertEqual(s.kits[W].p(3, 1), .1125)
        self.assertEqual(MocSim(self.units, card_traces=False).kits[W].p(3, 1), .12)
        with self.assertRaises(ValueError):
            s.step(("ult", R, R))
        q.step(WAIT)
        q.step(WAIT)
        self.assertNotIn(WAIT, q.legal_actions())

    def test_search_branches_are_independent(self):
        parent = MocSim(self.units, seed=52, record=False)
        before = play(parent, OPEN.split(), finish=False)
        self.assertFalse(before.reason)
        left, right = parent.clone(), parent.clone()
        left.kits[W].attacked[R].add(-100)
        next(iter(left.summons.values())).gauge = 7.
        left.enemies[0].gauge = 8.
        left.energy[W] = 9.
        left.rng.random()
        self.assertNotIn(-100, parent.kits[W].attacked[R])
        self.assertNotEqual(next(iter(parent.summons.values())).gauge, 7.)
        self.assertNotEqual(parent.enemies[0].gauge, 8.)
        self.assertNotEqual(parent.energy[W], 9.)
        rest = ROUTE[len(OPEN.split()):]
        self.assertTrue(play(right, rest).clear)
        self.assertTrue(play(parent, rest).clear)
        self.assertEqual(right.hit_seq, parent.hit_seq)
        self.assertEqual(right.instants, parent.instants)
        self.assertEqual(right.dealt, parent.dealt)
        self.assertEqual(right.ally_hp, parent.ally_hp)
        self.assertEqual(right.rng.getstate(), parent.rng.getstate())

    def test_ult_triggered_auto_precedes_reserved_normal_action(self):
        s = MocSim(self.units, seed=52)
        while s.active < 0 and WAIT in s.legal_actions():
            s.step(WAIT)
        self.assertEqual(s.active, R)
        s.kits[H].protocol = "verdict"
        s.kits[H].verdict = 1
        s.step(("ult", T, H))
        self.assertEqual(s.inserts.actions[0][0], "kit_auto:nova_verdict")
        self.assertIn(WAIT, s.legal_actions())
        self.assertNotIn(("skill", R, -1), s.legal_actions())
        s.step(WAIT)
        self.assertEqual(s.trace[-1]["label"], "nova_verdict")
        self.assertIn(("skill", R, -1), s.legal_actions())
        self.assertEqual(s.active, R)

    def test_local_view(self):
        page = render("")
        self.assertIn("Simulated clear", page)
        self.assertIn("149.847", page)
        self.assertEqual(page.count('class="command"'), 50)
        self.assertIn("151.664/160", render("seed=1"))
        self.assertIn("during Tingyun", render("gear=card"))
        for bad in ("seed=-1", "seed=1&seed=2", "gear=<script>", "condition=unknown"):
            with self.assertRaises(ValueError):
                render(bad)
