import json
import unittest
from copy import deepcopy
from pathlib import Path

import buffs
from planner import Unsupported
from profiles import prepare


def stage(**bonus):
    return {"buffs": [{"id": "a", "name": "Test", **bonus}], "selected_buff": "a"}


def read(name):
    return json.loads(Path(__file__).with_name(name).read_text(encoding="utf-8"))


class BuffTests(unittest.TestCase):
    def setUp(self):
        self.team = read("team.json")
        self.example = read("training_buff.json")

    def test_explicit_choice_required(self):
        self.assertIsNone(buffs.select({}))
        for bad in (
            self.example,
            {"selected_buff": "a"},
            {"buffs": []},
            dict(self.example, selected_buff="unknown"),
            stage(unknown=True),
            stage(speed=-1),
            stage(sp=1.5),
            stage(err=True),
            stage(err=float("inf")),
            stage(unsupported="Needs a dynamic trigger"),
            dict(stage(), buffs=stage()["buffs"] * 2),
        ):
            with self.subTest(bad=bad), self.assertRaises(Unsupported):
                buffs.select(bad)

    def test_no_change(self):
        for config in ({}, dict(self.example, selected_buff="plain")):
            result = buffs.apply(self.team, config)
            self.assertEqual(result, self.team)
            self.assertIsNot(result["units"][0], self.team["units"][0])

    def test_training(self):
        initial = deepcopy(self.team)
        config = dict(self.example, selected_buff="pace")
        original = deepcopy(config)
        result = buffs.apply(self.team, config)
        self.assertEqual([u["speed"] for u in prepare(result)], [111, 152])
        self.assertEqual(result["sp"], 3)
        self.assertEqual(self.team, initial)
        self.assertEqual(config, original)
        crit = buffs.apply(self.team, dict(self.example, selected_buff="force"))
        self.assertAlmostEqual(crit["units"][0]["crit_rate"], 0.33)

    def test_patch_order_caps_and_rates(self):
        unit = self.team["units"][0]
        unit["eidolon"] = 1
        unit["eidolons"]["1"]["atk"] = 1700
        unit["actions"]["Basic"]["crit_rate"] = 0.92
        result = buffs.apply(self.team, stage(atk=100, sp=6, crit_rate=0.2, err=0.05))
        checked = prepare(result)[0]
        self.assertEqual(checked["atk"], 1800)
        self.assertEqual(checked["actions"]["Basic"]["crit_rate"], 1)
        self.assertEqual(checked["actions"]["Twin strike"]["energy"], 40)
        self.assertAlmostEqual(checked["err"], 1.05)
        self.assertEqual(result["sp"], 5)

    def test_hit_kinds(self):
        config = stage(elation=0.1, dmg_bonus=0.4, def_ignore=0.2, res_pen=0.1)
        with self.assertRaises(Unsupported):
            buffs.apply(self.team, config)  # Relay's attack has only a fixed number.
        unit = self.team["units"][0]
        self.team["units"] = [unit]
        unit["actions"]["Finisher"]["damage"] = {"kind": "elation", "base": 1}
        unit["actions"]["Basic"]["damage"] = {"kind": "true", "base": 75}
        actions = prepare(buffs.apply(self.team, config))[0]["actions"]
        self.assertEqual(actions["Basic"]["damage"], {"kind": "true", "base": 75})
        self.assertAlmostEqual(actions["Twin strike"]["damage"]["dmg_bonus"], 0.64)
        self.assertNotIn("elation", actions["Twin strike"]["damage"])
        self.assertNotIn("dmg_bonus", actions["Finisher"]["damage"])
        self.assertEqual(actions["Finisher"]["damage"]["elation"], 0.1)
        self.assertEqual(actions["Finisher"]["damage"]["res_pen"], 0.1)


if __name__ == "__main__":
    unittest.main()
