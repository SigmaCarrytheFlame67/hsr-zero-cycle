"""Legal six-piece speed tuning, including main exclusion and roll budgets."""
from dataclasses import replace
import unittest

import relic_builds as R
import roster
import universal_sim as U


def make(initial=4, boot="SPD", budget=54, tier=-1, goal=999.):
    raw = dict(roster.presets()[1]["units"][0], auto_spd=True, spd=None, spd_target=goal,
               initial_substats=initial, speed_tier=tier, relic_mains={"boots": boot, "rope": "ERR"})
    return U.UnitSpec.from_ui(0, raw, max_subs=budget)


class TestGear(unittest.TestCase):
    def test_atk_attackers_with_hp_traces(self):
        for cid in ("1014", "1112", "1213", "1214", "1405"):
            self.assertFalse(roster.character_by_id(cid)["hp_scaling"])
        for cid, cone in (("1014", "23045"), ("1213", "23015")):
            raw = dict(char_id=cid, cone_id=cone, auto_spd=True, spd=140, err=100,
                       cavern_id="122", planar_id="309", eidolon=1, superimposition=1)
            unit = U.UnitSpec.from_ui(0, raw, max_subs=40)
            R.verify(unit)
            self.assertEqual(unit.gear.pieces[5].main, R.ATK)
        self.assertTrue(roster.character_by_id("1403")["hp_scaling"])

    def test_speed_caps(self):
        for initial, boot, n in [(4, "SPD", 30), (4, "ATK%", 36), (3, "SPD", 25), (3, "ATK%", 30)]:
            with self.subTest(initial=initial, boot=boot):
                u = make(initial, boot)
                gear = u.gear
                R.verify(u)
                self.assertEqual(gear.counts()[R.SPD], n)
                self.assertEqual(sum(gear.counts().values()), 6 * (initial + 5))
                self.assertEqual(len(gear.pieces), 6)
                for piece in gear.pieces:
                    stats = {line.stat for line in piece.lines}
                    self.assertEqual(len(stats), 4)
                    self.assertNotIn(piece.main, stats)
                    self.assertTrue(all(len(line.tiers) <= initial + 2 for line in piece.lines))
                self.assertAlmostEqual(u.panel_spd, u.relic_plan.base_speed + n * 2.6 +
                                       (25.032 if boot == "SPD" else 0), places=7)
                self.assertEqual(R.report(u)["speed_rolls"], n)

    def test_budget_and_tier(self):
        for budget in (0, 1, 12, 30, 40):
            for tier in (0, 1, 2):
                with self.subTest(budget=budget, tier=tier):
                    unit = make(budget=budget, tier=tier)
                    R.verify(unit)
                    self.assertLessEqual(unit.gear.useful, budget)
                    self.assertEqual(unit.gear.counts()[R.SPD], min(30, budget))
                    for piece in unit.gear.pieces:
                        for line in piece.lines:
                            if line.stat == R.SPD:
                                self.assertEqual(set(line.tiers), {tier})
                    self.assertEqual(unit.gear.pieces[-1].main, R.ERR)
                    self.assertAlmostEqual(unit.err, 1.402394015)

    def test_changing_speed_is_a_full_rebuild(self):
        u = make(goal=179.441, budget=24)
        slower = u.with_spd(140.)
        self.assertLess(slower.panel_spd, u.panel_spd)
        self.assertLess(slower.gear.counts()[R.SPD], u.gear.counts()[R.SPD])
        for x in (u, slower):
            R.verify(x)
            for stat, value in R.panel(x, x.relic_plan, x.gear).items():
                self.assertAlmostEqual(getattr(x, stat), value)
            with self.assertRaises(ValueError):
                R.verify(replace(x, panel_spd=x.panel_spd + 0.0001))

    def test_impossible_lines_rejected(self):
        boots = make().gear.pieces[3]
        spd = R.Line(R.SPD, (0,))
        with self.assertRaisesRegex(ValueError, "own main"):
            replace(boots, lines=(spd, *boots.lines[1:])).validate()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            replace(boots, lines=(boots.lines[1], *boots.lines[1:])).validate()
        for bad in ((2,) * 7, (3,), (), (-1,), (0.8,)):
            with self.assertRaises(ValueError):
                replace(boots, lines=(replace(boots.lines[0], tiers=bad), *boots.lines[1:])).validate()

    def test_fixed_panel_has_no_invented_roll_count(self):
        u = U.UnitSpec.from_ui(0, roster.presets()[1]["units"][0])
        self.assertFalse(u.auto_spd)
        self.assertIsNone(R.report(u))
        self.assertIsNone(u.gear)
        with self.assertRaises(ValueError):
            R.verify(replace(u, gear=make().gear))
