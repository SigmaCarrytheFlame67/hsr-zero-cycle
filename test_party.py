import unittest
from pathlib import Path

import catalog
import party
import settings
from engine import run
from planner import Unsupported
from test_engine import event, stage, unit
from zero import read

HERE = Path(__file__).resolve().parent


class Party(unittest.TestCase):
    def test_aha(self):
        t = {"units": [unit(amount=0)], "instant": {"participants": ["D"], "damage": 10}}
        self.assertEqual(run(t, stage(av=95))["status"], "NONE")
        t["passives"] = {"aha": True}
        result = run(t, stage(av=95))
        self.assertEqual(result["status"], "FOUND")
        self.assertAlmostEqual(result["rotation"][0]["after"]["av"], 10000 / 114, places=6)

    def test_presets(self):
        db = catalog.load()
        self.assertEqual(catalog.pairs(db, "sw999"), (("magical_girl", "punklorde"),))
        self.assertEqual(len(catalog.pairs(db, "pearl")), 10)
        team = read(HERE / "hos_team.json")
        pool = read(HERE / "hos_pool.json")
        st = read(HERE / "asat.json")
        with self.assertRaises(Unsupported):
            list(party.cases(team, st, pool))
        st["selected_buff"] = "3033095"
        rows = list(party.cases(team, st, pool))
        self.assertEqual(len(rows), 10)
        self.assertEqual(len(set(b for _, _, b in rows)), 6)
        for choices, sets, b in rows:
            self.assertEqual(len(set(sum(choices.values(), ()))), 24)
            b.check()
            if sets["pearl"][0] == "eagle":
                self.assertTrue(b.pearl_eagle)
                self.assertAlmostEqual(b.speed[2], 166.932)
        self.assertEqual(rows[0][2].speed, (179.432, 211.772, 172.872, 172.62))
        team["passives"]["aha"] = False
        self.assertTrue(settings.effective(team)["aha"])
        self.assertFalse(settings.effective(team)["castorice"])

    def test_castorice(self):
        st = stage(events=[event(damage=110)])
        team = {"units": [unit()]}
        self.assertEqual(run(team, st)["status"], "NONE")
        team["passives"] = {"castorice": True}
        self.assertEqual(run(team, st)["status"], "FOUND")
        st = stage(20, av=250, events=[event(damage=110)])
        self.assertEqual(run(team, st)["status"], "NONE")
        team["units"][0]["actions"]["hit"]["shield"] = 20
        self.assertEqual(run(team, st)["status"], "FOUND")

    def test_mooncocoon_once(self):
        team = {"units": [unit(), unit("B")], "passives": {"castorice": True}}
        st = stage(20, av=150, events=[event(damage=101, target="aoe")])
        self.assertEqual(run(team, st)["status"], "FOUND")
        st["phases"][0]["events"].append(
            dict(event(at=50, damage=101, target="aoe"), name="second")
        )
        self.assertEqual(run(team, st)["status"], "NONE")

    def test_firewall(self):
        team = {"units": [unit()]}
        st = stage(events=[dict(event(delay=[0.1]), cc=True)])
        self.assertEqual(run(team, st)["status"], "NONE")
        team["passives"] = {"sw": True}
        res = run(team, st)
        self.assertEqual(res["rotation"][-1]["after"]["av"], 110)
        team["passives"] = {"sw": False}
        team["units"][0]["character_id"] = 1506
        self.assertEqual(run(team, st)["status"], "FOUND")
        st["phases"].append({"hp": 10, "events": [dict(event(), cc=True)]})
        st["deadline"] = 250
        self.assertEqual(run(team, st)["status"], "NONE")
        st["phases"][1]["new_wave"] = True
        self.assertEqual(run(team, st)["status"], "FOUND")


if __name__ == "__main__":
    unittest.main()
