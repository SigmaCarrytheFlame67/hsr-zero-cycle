import json
import math
import subprocess
import sys
import unittest
from collections import Counter
from itertools import product
from pathlib import Path

if __package__:
    from . import craft, rolls
else:
    import craft
    import rolls


class CraftTests(unittest.TestCase):
    def test_default(self):
        pool = craft.generate()
        self.assertEqual(pool, craft.generate(dict(craft.DEFAULT)))
        pieces = pool["pieces"]
        self.assertEqual(math.prod(Counter(r["slot"] for r in pieces).values()), 8)
        self.assertEqual(len({r["id"] for r in pieces}), len(pieces))
        self.assertEqual(len({r["set"] for r in pieces}), 6)
        self.assertEqual(rolls.stats(pieces[0])["speed"], 2.3)

    def test_presets(self):
        for style, lines, tier in product(craft.STYLES, (3, 4), range(3)):
            for speed in range(lines + 3):
                options = dict(style=style, lines=lines, tier=tier, speed_rolls=speed)
                for r in craft.generate(options)["pieces"]:
                    rolls.stats(r)
                    self.assertEqual(set(r), {"id", "slot", "main", "set", "subs"})
                    self.assertEqual(sum(map(len, r["subs"].values())), lines + 5)
                    self.assertEqual(
                        len(r["subs"].get("speed", [])), 0 if r["main"] == "speed" else speed
                    )
                    self.assertEqual({t for seq in r["subs"].values() for t in seq}, {tier})

    def test_custom(self):
        pool = craft.generate(
            {
                "mains": {"sphere": ["dmg_bonus", "atk_pct"]},
                "priority": ["effect_res", "ehr", "atk_pct", "hp", "defense"],
            }
        )
        self.assertEqual(len(pool["pieces"]), 10)
        for r in pool["pieces"]:
            self.assertEqual(len(r["subs"]["effect_res"]), 3)

    def test_bad_template(self):
        for config in [
            {"lines": 2},
            {"lines": 3, "speed_rolls": 6},
            {"tier": True},
            {"style": "unknown"},
            {"priority": ["speed"]},
            {"priority": []},
            {"mains": {"head": ["atk"]}},
            {"mains": {"feet": ["speed", "speed"]}},
            {"main": "hp"},
            {"mains": {"invalid": ["hp"]}},
        ]:
            with self.subTest(config=config), self.assertRaises(ValueError):
                craft.generate(config)

    def test_cli(self):
        data = subprocess.check_output(
            [
                sys.executable,
                "-B",
                str(Path(__file__).with_name("craft.py")),
                "--style",
                "defense",
                "--lines",
                "4",
                "--speed-rolls",
                "2",
            ]
        )
        self.assertEqual(
            json.loads(data), craft.generate(dict(style="defense", lines=4, speed_rolls=2))
        )


if __name__ == "__main__":
    unittest.main()
