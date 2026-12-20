import json
import unittest
from itertools import product
from pathlib import Path

if __package__:
    from . import rolls
else:
    import rolls


def piece(**overrides):
    data = {
        "id": "speed-boots",
        "set": "Musketeer of Wild Wheat",
        "slot": "feet",
        "main": "speed",
        "subs": {"atk_pct": [1, 1], "crit_rate": [0, 2], "crit_dmg": [2, 2, 0], "hp": [0]},
    }
    return {**data, **overrides}


class RollTests(unittest.TestCase):
    def test_main_subs_and_units(self):
        self.assertEqual(
            rolls.stats(piece()),
            {
                "speed": 25.032,
                "atk_pct": 0.07776,
                "crit_rate": 0.05832,
                "crit_dmg": 0.18144,
                "hp": 33.87,
            },
        )
        self.assertEqual(rolls.stats(piece(slot="rope", main="err"))["err"], 0.194394)
        self.assertEqual(rolls.stats(piece(slot="sphere", main="dmg_bonus"))["dmg_bonus"], 0.388803)
        self.assertEqual(rolls.stats(piece(slot="hands", main="atk"))["atk"], 352.8)

    def test_six_roll_max(self):
        data = piece(
            slot="head",
            main="hp",
            subs={"speed": [2] * 6, "atk": [0], "defense": [1], "hp_pct": [2]},
        )
        self.assertEqual(
            rolls.stats(data),
            {"hp": 705.6, "speed": 15.6, "atk": 16.935, "defense": 19.05188, "hp_pct": 0.0432},
        )

    def test_tier_equivalence(self):
        data = piece()
        base = rolls.stats(data)
        data["subs"]["crit_rate"] = [1, 1]
        self.assertEqual(base, rolls.stats(data))

    def test_legality(self):
        for change in [
            {"slot": "feet", "main": "crit_rate"},
            {"slot": "head"},
            {"main": "atk_pct"},
            {"id": ""},
            {"slot": "shoe"},
            {"set": 42},
            {"rarity": 4},
            {"level": 12},
            {"subs": None},
            {"subs": {"hp": [2, 1, 0], "atk": [1, 0], "crit_dmg": [2] * 3}},
            {"subs": {"hp": [2, 1], "atk": [1, 0], "crit_dmg": [2] * 3, "err": [0]}},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                rolls.stats(piece(**change))

    def test_invalid_tier_or_count(self):
        for tiers in ([], [True], [1.0], [3], [-1], [1] * 4, "1", 0, [None]):
            data = piece()
            data["subs"]["hp"] = tiers
            with self.subTest(tiers=tiers), self.assertRaises(ValueError):
                rolls.stats(data)
        data = piece()
        data["subs"]["atk_pct"] = [0]
        with self.assertRaises(ValueError):
            rolls.stats(data)

    def test_demo_inventory(self):
        pieces = json.loads(
            Path(__file__).with_name("demo_relics.json").read_text(encoding="utf-8")
        )["pieces"]
        self.assertEqual(len({p["id"] for p in pieces}), len(pieces))
        slots = [[p for p in pieces if p["slot"] == key] for key in rolls.SLOTS]
        self.assertEqual([len(group) for group in slots], [1, 1, 2, 2, 1, 2])
        for gear in product(*slots):
            self.assertEqual(len({p["set"] for p in gear}), 6)
            speed = 100 + sum(rolls.stats(p).get("speed", 0) for p in gear)
            self.assertEqual(speed > 20000 / 150, gear[3]["main"] == "speed")


if __name__ == "__main__":
    unittest.main()
