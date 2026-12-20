"""Equivalence checks for shared-prefix replays and rare planning examples."""
from __future__ import annotations

import json
from pathlib import Path
import unittest
from unittest.mock import patch

import roster
import universal_sim as U
import verify_batch as batch
from input_windows import compile_moves, play


class BatchReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        case = json.loads((Path(__file__).resolve().parents[1] / "docs/replay/blind.json").read_text(encoding="utf8"))
        cls.team = U.units_from_payload(dict(units=case["team"], speed_mode="fixed", **case.get("account", {})))
        cls.path = [tuple(act) for act in case["decisions"]]
        cls.options = {**case["settings"], "max_av": 220.}
        cls.winner = case["seed"]

    def setUp(self):
        self.workers = patch.object(U, "WORKERS", 1)
        self.workers.start()
        self.addCleanup(self.workers.stop)
        self.cache = patch.dict(U.CACHE, {"verify": {}, "beam": {}})
        self.cache.start()
        self.addCleanup(self.cache.stop)

    def compare(self, paths, seed, forced=None, units=None, opts=None):
        units = units or self.team
        args = dict(opts or self.options, forced_hits=forced)
        sim = U.UniversalSim(units, seed=seed, **args)
        results = batch.evaluate(sim, batch.tree(paths), args["max_av"], U.seed_record)
        expected = []
        for p in paths:
            same = U.UniversalSim(units, seed=seed, **args)
            U.replay_steps(same, p, args["max_av"])
            expected.append(U.seed_record(same))
        self.assertEqual(results, expected)
        return results

    def test_missing_bad_duplicate_and_extra_inputs(self):
        p = self.path
        bad = [("ult", 3, 999)]
        paths = [p, [], p[:1], p[:9], p[:-1], p + bad, p, p[:7] + bad, p[:12] + p[-3:]]
        rows = self.compare(paths, self.winner)
        self.assertEqual([0, 5, 6], [i for i, row in enumerate(rows) if row[0] == 2000.])
        self.compare(paths[::-1], self.winner, [0])
        self.compare(paths, self.winner, [None, 1, None, 3])

    def test_clones_are_independent_at_each_branch(self):
        for n in (0, 1):
            units = U.units_from_payload(dict(roster.presets()[n], speed_mode="fixed"))
            s = U.UniversalSim(units, **self.options, seed=3)
            s.settle(220.)
            paths, line = [], []
            for i in range(12):
                if s.cleared or s.wiped or s.av >= 220.:
                    break
                options = s.legal_actions()
                for action in options:
                    paths.append(line + [action])
                if not options:
                    break
                line.append(options[i % len(options)])
                s.step(line[-1])
                s.settle(220.)
            self.assertGreater(len(paths), 4)
            self.compare(paths, 3, units=units)

    def test_cache_extends_without_manufacturing_samples(self):
        p = self.path
        items = [(self.team, tape, self.options["as_buff"], -1)
                 for tape in (p, p[:3], p[:-1], p)]
        items.append((self.team, p, "magic", -1))
        def verify(tasks, n, forced=None, stop=lambda: False):
            return U._cached_or_dispatch_verify(tasks, 0, [True] * 4, 220., n, forced, stop, keep_hits=True)
        verify(items[:1], 3)
        verify(items[1:2], 5)
        for forced in (None, [1]):
            rows = verify(items, 7, forced)
            for item, stats in zip(items, rows):
                u, path, buff, d = item
                expected = [U._run_seed(u, path, buff, 0, [True] * 4, d, seed, 220., forced) for seed in range(1, 8)]
                self.assertEqual(stats, U._mc_from_records(expected, forced))
            with patch.object(batch, "run_chunk", side_effect=AssertionError("cache miss")):
                self.assertEqual(rows, verify(items, 7, forced))
        self.assertIsNone(verify(items, 12, stop=lambda: True))
        self.assertTrue(all(len(x) == 7 for x in U.CACHE["verify"].values()))

    def test_outside_sample_witness_needs_an_actual_replay(self):
        mc = U._mc_from_records([(-1., False, (), 0)] * 10)
        args = (self.team, self.path, self.options["as_buff"], -1, 0, [True] * 4, 220.)
        U._preserve_example(mc, *args, [0], self.winner)
        self.assertFalse(U._zero_win(mc))
        U._preserve_example(mc, *args, None, self.winner)
        self.assertTrue(mc["example_zero"])
        self.assertEqual((mc["clears"], mc["zero_clears"], mc["sample_seed"]), (0, 0, self.winner))
        safe = U._mc_from_records([(1965.2, False, (), 0)] * 10)
        self.assertGreater(U.route_score(mc), U.route_score(safe))

    def test_one_in_ten_thousand_is_visible(self):
        rows = [(-1., False, (), 0)] * 9999 + [(2000., False, (1,), 1)]
        mc = U._mc_from_records(rows, first_seed=33)
        self.assertEqual((mc["zero_clears"], mc["clear_rate"], mc["sample_seed"]), (1, .01, 10032))
        self.assertEqual(mc["zero_seeds"], [10032])
        self.assertEqual(mc["opening"], {1: dict(trials=1, clears=1, zero=1)})
        self.assertGreater(U.route_score(mc), U.route_score(U._mc_from_records([(1999.999, False, (), 0)])))

    def test_repeated_pommy_prompt_is_not_interchangeable(self):
        def fresh():
            return U.UniversalSim(self.team, seed=self.winner, **self.options)
        moves = compile_moves(fresh(), self.path)
        self.assertEqual(moves[15].skip, 1)
        self.assertEqual(moves[15].timing, ("buffer", "pommy"))
        sim = fresh()
        self.assertEqual(play(sim, moves), self.path)
        self.assertTrue(sim.cleared)
        self.assertEqual(sim.av, 0.)
        steps = U.replay_timeline(self.team, self.path, seed=self.winner, **self.options)
        self.assertTrue(any("pommy request · prompt 2" in x for x in steps))

    def test_strict_passes_can_move_the_cue_across_both_attacks(self):
        steps = U.replay_timeline(self.team, self.path, seed=48, **self.options)
        presses = [r for r in steps if "[INPUT " in r and "Hold Ultimates" not in r]
        self.assertEqual(len(presses), 18)
        self.assertIn("after 2 Pommy attacks", presses[15])
        self.assertIn("immediately again", presses[16])
        self.assertIn("[VICTORY]", steps[-1])

    def test_holdout_is_ordered_and_stops_without_changing_denominator(self):
        import zero_search as Z
        config = dict(pool=[(self.team, self.path, "banana", -1)], tech_starter=0,
                      use_tech=[True] * 4, holdout_start=33, verify_seeds=133)
        sample = Z.check_sample(config, None, lambda: False)
        self.assertEqual(sample, [Z.test_seed(config, i, None) for i in range(33, 166)])
        self.assertEqual(Z.check_sample(config, None, lambda: True), sample[:1])
        self.assertIsNone(Z.check_sample(config, [1], lambda: True, filtering=True))

    def test_shears_aggro_and_yao_threshold(self):
        for hit in range(4):
            s = U.UniversalSim(self.team, seed=self.winner, forced_hits=[hit], **self.options)
            s.settle(220.)
            self.assertEqual(s.first_odds, tuple((i, .25) for i in range(4)))
            self.assertEqual(s.hit_seq, [hit])
            for action in self.path[:3]:
                for _ in range(3):
                    if action in s.legal_actions():
                        break
                    self.assertIn(("wait", -1, -1), s.legal_actions())
                    s.step(("wait", -1, -1))
                    s.settle(220.)
                self.assertIn(action, s.legal_actions())
                s.step(action)
                s.settle(220.)
            self.assertAlmostEqual(s.energy[1], 180. if hit == 1 else 170.885610975)
            self.assertEqual(self.path[3] in s.legal_actions(), hit == 1)
