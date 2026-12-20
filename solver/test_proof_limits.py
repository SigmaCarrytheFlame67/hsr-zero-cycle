import json
from pathlib import Path
from unittest.mock import patch
import unittest

import exhaustive as E
import roster
import universal_sim as U


class ProofTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        case = json.loads((Path(__file__).resolve().parents[1] / "docs/replay/blind.json").read_text(encoding="utf8"))
        cls.team = U.units_from_payload(dict(units=case["team"], speed_mode="fixed", **case.get("account", {})))
        cls.path = [tuple(a) for a in case["decisions"]]
        cls.kw = dict(seed=case["seed"], **case["settings"])

    def test_wrong_score_cannot_create_proof(self):
        for f in (E.exhaustive_search, E.exhaustive_parallel):
            r = f(self.team, incumbent=(2000., [("ult", 9, -10)]), node_limit=0, **self.kw)
            self.assertEqual((r["status"], r["best_rem"], r["nodes"]), ("INCOMPLETE", None, 0))
            self.assertEqual(r["upper_limit"], 2000.)

    def test_real_clear_uses_replayed_av_even_if_score_is_wrong(self):
        for f in (E.exhaustive_search, E.exhaustive_parallel):
            r = f(self.team, incumbent=(111., self.path + [("wait", -1, -1)]), time_limit=0, **self.kw)
            self.assertEqual((r["status"], r["best_av"], r["best_rem"]), ("PROVEN", 0., 2000.))
            self.assertEqual(r["path"], self.path)

    def test_input_cap_cannot_prove_no_clear(self):
        with patch.object(E, "MAX_STEPS", 1):
            for f in (E.exhaustive_search, E.exhaustive_parallel):
                r = f(self.team, **self.kw)
                self.assertEqual((r["status"], r["why"]), ("INCOMPLETE", "input limit"))

    def test_small_positive_horizon_still_explores_zero(self):
        for f in (E.exhaustive_search, E.exhaustive_parallel):
            r = f(self.team, **self.kw, max_av=1e-9, node_limit=2)
            self.assertEqual((r["status"], r["why"], r["nodes"]), ("INCOMPLETE", "state limit", 2))

    def test_global_parallel_budget(self):
        r = E.exhaustive_parallel(self.team, workers=2, node_limit=19, time_limit=20, **self.kw)
        self.assertEqual(r["nodes"], 19)
        self.assertEqual(r["status"], "INCOMPLETE")
        self.assertIn("state limit", r["why"])

    def test_replay_is_limited_to_its_seed_and_hits(self):
        r = E.exhaustive_search(self.team, incumbent=(2000., self.path), forced_hits=[0], node_limit=0, **self.kw)
        self.assertIsNone(r["path"])
        self.assertEqual(r["status"], "INCOMPLETE")

    def test_true_upper_limit_even_when_display_rounds(self):
        result = E.Result(10.)
        result.unresolved("time limit", 1.49)
        r = result.report(1, "banana", .1)
        self.assertGreaterEqual(r["upper_limit"], 1998.51)
        result.win(1.48999999999, [])
        self.assertEqual(result.report(1, "banana", .1)["status"], "PROVEN")
