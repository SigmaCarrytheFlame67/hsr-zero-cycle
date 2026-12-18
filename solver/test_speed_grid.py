import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import speed_grid


class SpeedGridTests(unittest.TestCase):
    def test_defaults_and_equal_seeds(self):
        with patch.object(speed_grid.blind, "search") as search:
            search.return_value = {
                "status": "MODEL_CLEAR",
                "verified": True,
                "states": 7,
                "remaining": 0,
                "phase": 4,
                "elapsed_av": 290.0,
                "ultimates": (2, 3, 4, 3),
                "ebas": 4,
            }
            report = speed_grid.compare(seed=11, seeds=2)
        self.assertEqual(len(report["rows"]), 6)
        self.assertEqual(report["states"], 84)
        self.assertEqual(report["model_clears"], 12)
        self.assertEqual([call.kwargs["seed"] for call in search.call_args_list], [11, 12] * 6)
        self.assertTrue(
            all(
                c.kwargs["seeds"] == 1 and c.kwargs["speed"] == "sheet"
                for c in search.call_args_list
            )
        )
        for i, row in enumerate(report["rows"]):
            self.assertEqual(row["delta"][2], (0.0, 2.3, 4.6)[i // 2])
            self.assertEqual(row["mean_score_pct"], 100)
            self.assertEqual(row["trials"][0]["ultimates"], (2, 3, 4, 3))
            self.assertEqual(row["model_clears"], 2)
        for dream, eagle in zip(report["rows"][::2], report["rows"][1::2]):
            self.assertAlmostEqual(dream["speeds"][2] - eagle["speeds"][2], 5.94)

    def test_partial_trials(self):
        with patch.object(speed_grid.blind, "search") as search:
            search.side_effect = [
                {"status": "INCOMPLETE", "reason": "time limit"},
                {
                    "status": "INCOMPLETE",
                    "verified": True,
                    "remaining": 123,
                    "phase": 3,
                    "elapsed_av": 299,
                    "states": 25,
                },
            ]
            row = speed_grid.compare(sets=["eagle"], deltas=[(0.0,) * 4], seeds=2)["rows"][0]
        self.assertEqual(row["model_clears"], 0)
        self.assertIsNone(row["mean_score_pct"])
        self.assertEqual(row["trials"][0]["reason"], "time limit")
        self.assertEqual(row["states"], 25)

    def test_bad_configuration(self):
        for options in (
            {"seeds": 0},
            {"seconds": float("inf")},
            {"width": 0},
            {"sets": ("unknown",)},
            {"deltas": []},
            {"deltas": [(1, 2, 3)]},
            {"deltas": [(0, 0, -200, 0)]},
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                speed_grid.compare(**options)

    def test_cli_real_search(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "results.json"
            args = [
                sys.executable,
                "-B",
                str(Path(speed_grid.__file__)),
                "--limit",
                "3",
                "--delta",
                "-2.3",
                "0",
                "0",
                "0",
                "--out",
                str(dest),
            ]
            summary = subprocess.check_output(args, text=True)
            data = json.loads(dest.read_text(encoding="utf-8"))
        self.assertIn("states", summary)
        self.assertEqual(data["states"], 6)
        self.assertEqual(data["rows"][0]["speeds"][0], 182.7)
        self.assertTrue(data["rows"][1]["trials"][0]["verified"])


if __name__ == "__main__":
    unittest.main()
