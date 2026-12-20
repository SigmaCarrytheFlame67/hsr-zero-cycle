import unittest
from copy import deepcopy
from pathlib import Path

from craft import generate
from engine import run
from hos_gear import rank
from planner import Unsupported
from relics import assignments, optimize
from zero import read

HERE = Path(__file__).resolve().parent


def example():
    return tuple(
        read(HERE / (p + ".json")) for p in ("duel", "duel_stage", "duel_bases", "demo_relics")
    )


class RelicSearch(unittest.TestCase):
    def test_hos_builds(self):
        rows = rank(read(HERE / "sw_relics.json"))
        self.assertEqual(len(rows), 8)
        self.assertEqual((rows[0][0].hits, rows[0][1]), (640, 179.432))
        self.assertEqual(next(row[0].hits for row in rows if row[1] == 185.732), 204)

    def test_first(self):
        r = optimize(*example(), first=True)
        self.assertEqual(r["checked"], 1)
        self.assertEqual(r["best"]["battle"]["mode"], "any")
        self.assertFalse(r["optimal"])

    def test_duel_probability(self):
        args = example()
        self.assertEqual(run(*args[:2])["status"], "NONE")
        result = optimize(*args, policy=True)
        self.assertEqual(result["checked"], 8)
        self.assertTrue(result["optimal"])
        self.assertAlmostEqual(result["bounds"][0], 0.91416**3)
        self.assertEqual(result["best"]["equipment"]["Serval"]["pieces"]["rope"], "rope-err")
        self.assertEqual(optimize(*args, min_rate=0.8)["status"], "NONE")
        self.assertEqual(optimize(*args, min_rate=0.8, max_builds=1)["status"], "INCOMPLETE")

    def test_generator(self):
        result = optimize(*example()[:3], generate())
        self.assertEqual(result["status"], "FOUND")
        self.assertEqual(result["checked"], 8)

    def test_multi(self):
        combos = list(assignments({"A": [["x", "y"], ["z", "w"]], "B": [["x"], ["w"]]}))
        self.assertEqual(combos, [{"A": ("y", "z"), "B": ("x", "w")}])

    def test_repeated(self):
        *args, pool = example()
        pool["pieces"].append(pool["pieces"][0])
        with self.assertRaises(Unsupported):
            optimize(*args, pool)

    def test_activated_set(self):
        *args, pool = example()
        pool["pieces"][0]["set"] = pool["pieces"][1]["set"]
        self.assertEqual(optimize(*args, pool)["status"], "UNSUPPORTED")
        pool["sets"] = {pool["pieces"][0]["set"]: {"2": {"atk_pct": 0.12}}}
        self.assertEqual(optimize(*args, pool)["status"], "FOUND")

    def test_unknown_stage(self):
        team, _, bases, pool = example()
        result = optimize(team, read(HERE / "asat.json"), bases, pool)
        self.assertEqual(result["status"], "UNSUPPORTED")

    def test_fixed_investment(self):
        team, stage, bases, pool = example()
        team["units"][0]["eidolon"] = 1
        team["units"][0]["eidolons"] = {"1": {"crit_rate": 0.5}}
        before = deepcopy(team)
        result = optimize(team, stage, bases, pool)
        self.assertEqual(result["bounds"], [1, 1])
        self.assertEqual(team, before)

    def test_training(self):
        args = [read(HERE / (p + ".json")) for p in ("team", "stage", "bases", "demo_relics")]
        result = optimize(*args, seconds=60)
        self.assertEqual(result["checked"], 8)
        self.assertAlmostEqual(result["bounds"][0], 0.49066297, places=6)
        self.assertEqual(result["best"]["equipment"]["Striker"]["pieces"]["body"], "body-cd")


if __name__ == "__main__":
    unittest.main()
