"""Deterministic selection under different planning completion orders."""
import concurrent.futures
import threading
import unittest
from unittest.mock import patch

import universal_sim as U
import zero_search as Z


class OrderedSearchTests(unittest.TestCase):
    def test_later_fast_win_cannot_displace_an_earlier_one(self):
        ready = threading.Event()
        received = []
        options = [{"as_buff": label} for label in ("first", "second")]

        def search(units, seed, width, as_buff, **_):
            if seed == 4 and as_buff == "first":
                # Seed 3 on the second buff is slower, and must still win.
                ready.set()
            if seed == 3 and as_buff == "second":
                self.assertTrue(ready.wait(4))
            win = seed != 3 or as_buff != "first"
            return dict(seed=seed, status="FOUND" if win else "INCOMPLETE",
                        path=((as_buff, seed),) if win else None)

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool, \
                patch.object(U, "WORKERS", 3), patch.object(U, "_proc_pool", return_value=pool), \
                patch.object(Z, "search", search), patch("__main__.__file__", __file__, create=True):
            status, trials, opts = Z.first_plan([], range(3, 50), 48, options,
                report=lambda n, r, o: received.append((r["seed"], o["as_buff"])))
        self.assertEqual(received, [(3, "first"), (3, "second")])
        self.assertEqual((status, len(trials), opts), ("FOUND", 2, options[1]))

    def test_pruning_and_cancellation_do_not_prove_no_solution(self):
        options = [{"as_buff": "banana"}]
        def result(status):
            return dict(seed=1, path=None, status=status)

        with patch.object(U, "WORKERS", 1), patch.object(Z, "search") as search:
            self.assertEqual(Z.first_plan([], [1], 1, options, stop=lambda: True),
                             ("INCOMPLETE", [], None))
            search.assert_not_called()
            search.side_effect = [result("INCOMPLETE"), result("NONE"), result("NONE")]
            self.assertEqual(Z.first_plan([], [1, 2], 1, options)[0], "INCOMPLETE")
            self.assertEqual(Z.first_plan([], [1], 1, options)[0], "NONE")
            self.assertEqual(Z.first_plan([], [], 1, options)[0], "INCOMPLETE")

    def test_rare_witness_survives_a_blank_fresh_sample(self):
        import json
        from pathlib import Path
        case = json.loads((Path(__file__).resolve().parents[1] / "docs/replay/blind.json")
                          .read_text(encoding="utf8"))
        team = U.units_from_payload(dict(units=case["team"], speed_mode="fixed",
                                         **case.get("account", {})))
        path = list(map(tuple, case["decisions"]))
        events = []
        with patch.object(U, "WORKERS", 1), patch.object(Z, "search", return_value=dict(
                seed=21, path=path, steps=1, status="FOUND")):
            result = Z.web_search(team, payload={"seed_start": 21, "plan_seeds": 12},
                buffs=["banana"], dim_worlds=[-1], width=48, verify_seeds=1,
                tech_starter=0, use_tech=[True]*4, forced_hits=None, emit=events.append,
                should_stop=lambda: False, elapsed=lambda: 1.0, store={})
        self.assertEqual(result["status"], "FOUND")
        self.assertEqual(result["mc"]["zero_clears"], 0)
        self.assertEqual(result["mc"]["first_seed"], 33)
        self.assertIn("[VICTORY]", result["steps"][-1])
        self.assertTrue(any("Verified 1/1" in x.get("msg", "") for x in events))
