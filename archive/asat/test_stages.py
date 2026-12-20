import copy
import math
import unittest
from pathlib import Path

import stages

MOVE = dict(name="Strike", target="single", damage=10, hit_energy=5, delay=[0.05, 0.1])
ASAT = Path(__file__).with_name("asat.json")


class TestStageClocks(unittest.TestCase):
    def test_fixed_relative_and_repeating(self):
        phase = dict(
            hp=10,
            speed_scale=1.25,
            events=[
                dict(MOVE, speed=100, scale=2, gauge=0.5, repeat_gauge=2),
                dict(MOVE, name="Twin", after="Strike", at=0),
                dict(MOVE, name="Next", speed=80, after="Twin"),
                dict(MOVE, name="Opening", at=0, repeat=32, lock=2, delay=[]),
            ],
        )
        original = copy.deepcopy(phase)
        rows = stages.events(phase)
        self.assertEqual(
            [(a, b, m["name"]) for a, b, m in rows],
            [(0, 32, "Opening"), (20, 80, "Strike"), (20, 0, "Twin"), (120, 0, "Next")],
        )
        self.assertEqual(rows[0][2]["delay"], [0])
        self.assertEqual(phase, original)
        self.assertIsInstance(rows, tuple)
        self.assertEqual(stages.events({"hp": 5}), ())

    def test_rejects_bad_clocks_and_effects(self):
        for patch in [
            dict(at=-1),
            dict(at=True),
            dict(at=float("inf")),
            dict(at=1, speed=100),
            dict(at=1, scale=1),
            dict(speed=0),
            dict(speed=50, repeat=-1),
            dict(speed=5, repeat=1, repeat_gauge=2),
            dict(at=0, after="Strike"),
            dict(at=0, target="none"),
            dict(at=0, lock=4),
            dict(at=1, delay=[-0.1]),
            dict(at=0, dammage=120),
            dict(at=1, hit_energy=float("nan")),
        ]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                stages.events({"events": [dict(MOVE, **patch)]})

    def test_stage_fields(self):
        stage = dict(name="Trial", deadline=150, phases=[dict(hp=100, adds=[5], objective="all")])
        self.assertIs(stages.validate(stage), stage)
        for patch in [
            dict(deadline=0),
            dict(phases=[]),
            dict(phases=[dict(hp=-1)]),
            dict(phases=[dict(hp=1, adds=[0])]),
            dict(phases=[dict(hp=2, broken=1)]),
            dict(phases=[dict(hp=5, objective="ally")]),
            dict(unsupported="unknown"),
        ]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                stages.validate(dict(stage, **patch))

    def test_film_is_diagnostic(self):
        phase = dict(
            hp=20, film_start=20, events=[dict(MOVE, at=10, film=dict(time="0:10", remaining=70))]
        )
        stage = dict(name="Trial", deadline=100, phases=[phase])
        self.assertTrue(stages.checks(stage)[0]["match"])
        phase["film_start"] = 21
        self.assertFalse(stages.checks(stage)[0]["match"])
        self.assertEqual(stages.events(phase)[0][0], 10)

    def test_asat(self):
        stage = stages.load(ASAT)
        self.assertTrue(stage["unsupported"])
        self.assertEqual(
            stages.compile_stage(stages.compile_stage(stage)), stages.compile_stage(stage)
        )
        rows = stages.checks(stage)
        self.assertEqual(sum(r["match"] is True for r in rows), 13)
        self.assertEqual(sum(r["match"] is None for r in rows), 4)
        self.assertFalse(any(r["match"] is False for r in rows))
        self.assertAlmostEqual(rows[-1]["elapsed"], 294.78731313)
        data = stage["metadata"]
        base = data["base_hp"] * math.prod(data["hp_factors"])
        self.assertEqual(
            [p["hp"] for p in stage["phases"]], [round(base * m) for m in data["phase_multipliers"]]
        )


if __name__ == "__main__":
    unittest.main()
