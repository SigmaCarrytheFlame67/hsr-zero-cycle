import json
import unittest
from pathlib import Path

import engine
import relics
import stages


class TestServalDuel(unittest.TestCase):
    def test_opening(self):
        here = Path(__file__).parent
        team, bases, pool = (
            json.loads((here / f"{name}.json").read_text(encoding="utf-8"))
            for name in ("duel", "duel_bases", "demo_relics")
        )
        stage = stages.load(here / "duel_stage.json")
        self.assertEqual(engine.run(team, stage)["status"], "NONE")
        outcome = relics.optimize(team, stage, bases, pool)
        self.assertTrue(outcome["optimal"])
        self.assertEqual(outcome["checked"], 8)
        self.assertAlmostEqual(float(outcome["bounds"][0]), 0.91416**3)
        pieces = outcome["best"]["equipment"]["Serval"]["pieces"]
        self.assertEqual(
            (pieces["body"], pieces["feet"], pieces["rope"]), ("body-cr", "feet-atk", "rope-err")
        )
        self.assertEqual(float(outcome["comparisons"][-1]["bounds"][1]), 0.0)
        self.assertEqual(outcome["best"]["battle"]["rotation"][0]["after"]["av"], 0)


if __name__ == "__main__":
    unittest.main()
