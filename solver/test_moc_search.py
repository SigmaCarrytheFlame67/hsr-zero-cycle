"""Cold planning, independent playback and rare results for 4.7 Hoolay."""
from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import patch

from moc import MocSim
from moc_builds import H, W, R, T, team
from moc_data import WOLF_1, WOLF_2
from moc_report import inputs, timing
from moc_search import checked_search, follow, load, try_path, verify
from moc_web import render

DOCS = Path(__file__).resolve().parents[1] / "docs" / "moc"


class PlanningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.units = team()
        cls.first, cls.path = load(DOCS / "card-1.json")

    def test_cold_search_does_not_use_the_recorded_route(self):
        with patch("moc_replay.play", side_effect=AssertionError("read showcase")), \
             patch("moc_search.load", side_effect=AssertionError("read saved path")):
            result = checked_search(self.units, 1)
        self.assertTrue(result.clear)
        self.assertEqual(result.node.path, self.path)
        s = result.node.state
        self.assertFalse(s.pins or s.instant_pins or s.wolf_pins or s.carry_break or s.limbo_stance)
        self.assertAlmostEqual(s.av, 149.84658564)
        lines = list(inputs(s))
        self.assertTrue(any("Tingyun Basic → Shadow" in l for l in lines))
        self.assertTrue(any("Welt Ult (before Assist damage)" in l for l in lines))
        self.assertTrue(any("Trailblazer Basic → Rebel" in l for l in lines))
        self.assertTrue(any("Himeko Basic → Hoolay" in l for l in lines))
        # One SP from Himeko's Basic buys the final Skill, filling R's Ult.
        actions = [row for row in s.trace if row.get("command")]
        basic = next(i for i, row in enumerate(actions) if row["command"] == ("basic", H, -10))
        self.assertEqual([row["sp"] for row in actions[basic-1:basic+3]], [0, 1, 1, 0])
        self.assertEqual(actions[basic+2]["energy"][R], 160.)
        self.assertAlmostEqual(actions[basic]["energy"][H] - actions[basic-1]["energy"][H], 25.)

    def test_saved_routes_and_repeats_are_replayable(self):
        for seed in (1, 16, 28, 181, 186):
            settings, path = load(DOCS / f"card-{seed}.json")
            sample = settings["verification"]
            self.assertNotIn(seed, range(sample["first"], sample["first"] + sample["count"]))
            self.assertEqual(len(sample["wins"]) + sum(x["count"] for x in sample["stops"]),
                             sample["count"])
            for check in [seed, *sample["wins"]]:
                s, n, blocked = try_path(self.units, check, path, record=True)
                if (seed, check) == (181, 10427):
                    # Frozen snapshot from before the Rebel's interruption
                    # applied vulnerability. Wave 1 now ends one input early.
                    self.assertFalse(s.victory)
                    self.assertEqual((n, blocked), (18, ("skill", R, -1)))
                    self.assertEqual((s.wave, s.av), (2, 0.))
                    self.assertTrue(any(row["label"].startswith("Aha interrupts Performance Rehearsal")
                                        for row in s.trace))
                    continue
                self.assertIsNone(blocked)
                self.assertTrue(s.victory)
                self.assertEqual(n, settings["commands"])
                self.assertEqual(s.moon_entries, 0)
                if settings.get("finish_assists"):
                    self.assertFalse(any(row.get("pending") not in
                                         (None, "", "kit_auto:nova_entry") for row in s.trace))
                prompts = [(r["wave"], r["phase"], r["reserved"], timing(r))
                           for r in s.trace if "command" in r]
                if check == seed:
                    expected_prompts = prompts
                    self.assertEqual(s.hit_seq, settings["hits"])
                    self.assertEqual(list(map(list, s.instants)), settings["instants"])
                    log = (DOCS / f"card-{seed}.txt").read_text("utf-8").splitlines()[1:]
                    self.assertEqual(log, list(inputs(s)))
                else:
                    self.assertEqual(prompts, expected_prompts)

    def test_reject_unavailable_action_without_changing_inputs(self):
        s, n, blocked = try_path(self.units, 2, self.path)
        self.assertFalse(s.victory)
        self.assertIsNotNone(blocked)
        self.assertLess(n, self.first["commands"])
        self.assertEqual(verify(self.units, self.path, 1283, 3)["wins"], [1284])
        a = checked_search(self.units, 1, width=1, depth=1)
        self.assertFalse(a.clear)
        self.assertEqual(a.starts, 0)

    def test_shadow_target_changes_between_saved_plans(self):
        for seed in (1, 28):
            _, path = load(DOCS / f"card-{seed}.json")
            for victim in (H, W, R, R+10, T):
                s = MocSim(self.units, seed=seed, pins=(victim,), record=False)
                _, n, _ = follow(s, path)
                self.assertEqual(s.victory, victim in (R, R+10) if seed == 1 else victim == H)
                if s.victory:
                    continue
                if seed == 1:
                    self.assertEqual(n, 9)
                    self.assertAlmostEqual(s.energy[R], 151.6636409)
                else:
                    self.assertEqual(n, 19)
                    self.assertAlmostEqual(s.kits[R].charge, .99)

    def test_first_wolf_both_energy_sources(self):
        for wolf in (WOLF_1, WOLF_2):
            for victim in (H, W, R, R+10, T):
                s = MocSim(self.units, seed=1, pins=(None, victim), wolves=(wolf,))
                _, n, _ = follow(s, self.path)
                if wolf == WOLF_1 and victim in (H, W):
                    self.assertTrue(s.victory)
                else:
                    self.assertEqual(n, 25)
                    self.assertEqual(s.energy[H], 141 if wolf == WOLF_1 or victim == H else 131)

    def test_web_and_saved_route_replay(self):
        for mode, n in [("plan1", 50), ("plan16", 49), ("plan28", 48),
                        ("plan181", 50), ("plan186", 50)]:
            page = render("mode=" + mode)
            self.assertEqual(page.count('class="command"'), n)
            self.assertIn("Simulated clear", page)
            self.assertIn("fresh seeds", page)
        self.assertIn("Simulated clear", render("mode=plan1&seed=1284"))
        self.assertNotIn("Simulated clear", render("mode=plan1&seed=2"))
        for invalid in ("mode=plan1&reset=carry", "mode=search&condition=example", "mode=other"):
            with self.assertRaises(ValueError):
                render(invalid)

    def test_elite_reward_changes_availability_on_the_same_rolls(self):
        _, path = load(DOCS / "card-186.json")
        lower, count, blocked = try_path(self.units, 186, path, elite_energy=10)
        self.assertEqual(count, 22)
        self.assertEqual(blocked[:2], ("ult", H))
        self.assertEqual(lower.energy[H], 148.)
        self.assertFalse(lower.victory)
        self.assertEqual(verify(self.units, path, 186, 1, elite_energy=10)["wins"], [])
        self.assertEqual(verify(self.units, path, 186, 1)["wins"], [186])
        for reward in (10, 15):
            s, count, blocked = try_path(self.units, 1326, path, elite_energy=reward)
            self.assertTrue(s.victory)
            self.assertEqual(count, 50)
            self.assertIsNone(blocked)

    def test_reward_comparison_keeps_saved_stats_with_the_matching_setting(self):
        self.assertIn("Himeko Ult unavailable (148.000/150) after 22 inputs",
                      render("mode=plan186"))
        page = render("mode=plan186&elite=10")
        self.assertIn("Route 186 · 22 of 50 commands", page)
        self.assertIn("Same inputs with 15 Energy per elite · clears", page)
        self.assertNotIn("Previously cleared 16/10,000", page)
        self.assertIn("elite=10", page)
        self.assertIn("Showcase with 15 Energy per elite", render("mode=video&elite=10"))
        for invalid in ("elite=20", "elite=15&elite=10", "elite="):
            with self.assertRaises(ValueError):
                render(invalid)
        with self.assertRaises(ValueError):
            MocSim(self.units, elite_energy=11)

    def test_search_allows_entry_but_waits_for_assist_damage(self):
        result = checked_search(self.units, 186, finish_assists=True, avoid_rage=True)
        self.assertTrue(result.clear)
        _, saved = load(DOCS / "card-186.json")
        self.assertEqual(result.node.path, saved)
        labels = [row["label"] for row in result.node.state.trace if "command" in row]
        self.assertEqual(labels[6:9], ["H assist", "W ult", "H ult"])
        lines = list(inputs(result.node.state))
        self.assertTrue(any("Welt Ult (after Assist damage)" in x for x in lines))
        self.assertTrue(any("Welt Ult (after both wolves arrive)" in x for x in lines))
        self.assertNotIn("before Assist damage", "\n".join(lines))
        self.assertIn("Bloodlust", render("mode=plan186&seed=1326"))
        with self.assertRaises(ValueError):
            render("mode=plan9")
