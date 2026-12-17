"""Small cases with manually computable answers and adversarial failure cases."""

import unittest

from engine import run
from planner import solve


def unit(name="D", speed=100, amount=10, **kw):
    return dict(
        name=name,
        hp=100,
        speed=speed,
        taunt=100,
        actions={"hit": {"kind": "basic", "target": "enemy", "damage": amount}},
        **kw,
    )


def stage(hp=10, av=150, events=(), **kw):
    return {"name": "test", "deadline": av, "phases": [dict(hp=hp, events=list(events), **kw)]}


def event(at=10, target="single", energy=10, damage=0, delay=()):
    return dict(
        name="pulse", at=at, target=target, hit_energy=energy, damage=damage, delay=list(delay)
    )


def fight(units, st, **opts):
    return run({"units": units}, st, **opts)


class TestEngine(unittest.TestCase):
    def test_exclusive(self):
        self.assertEqual(fight([unit()], stage(av=100))["status"], "NONE")
        self.assertEqual(fight([unit()], stage(av=100.01))["status"], "FOUND")

    def test_delay(self):
        r = fight([unit()], stage(av=108, events=[event(delay=[0.05, 0.1])]), policy=True)
        self.assertEqual(r["bounds"], [0.5, 0.5])
        self.assertEqual(r["rotation"][-1]["after"]["av"], 105)
        self.assertIn("loss", [x["next"] for x in r["policy"][0]["edges"]])

    def test_two_targets(self):
        a = unit(amount=0, max_energy=30, energy=15, err=1.5)
        a["actions"]["ult"] = {"kind": "ult", "damage": 10, "target": "boss"}
        b = unit("B", amount=0)
        b["taunt"] = 300
        r = fight([a, b], stage(av=12, events=[event()]))
        self.assertEqual(r["bounds"], [0.25, 0.25])
        self.assertEqual(r["rotation"][0]["after"]["party"]["D"]["energy"], 30)
        self.assertEqual(r["rotation"][-1]["after"]["party"]["D"]["energy"], 0)
        self.assertEqual(
            fight([a, b], stage(av=12, events=[event(target="blast")]))["bounds"], [1, 1]
        )

    def test_crit_bounce(self):
        a = unit(amount=5, crit_rate=0.5, crit_dmg=1)
        a["actions"]["hit"].update(hits=2, target="bounce")
        r = fight([a], stage(hp=10, adds=[10], objective="all"))
        self.assertEqual(r["bounds"], [0.25, 0.25])  # both crit, retarget after kill

    def test_kill_into_ult(self):
        a = unit(energy=10, max_energy=20)
        a["actions"]["ult"] = {"kind": "ult", "target": "boss", "damage": 20}
        r = fight([a], stage(hp=20, adds=[5], objective="all", kill_energy=10))
        self.assertEqual(r["status"], "FOUND")
        self.assertIn("add 1", r["rotation"][1]["action"])
        self.assertIn("ult", r["rotation"][2]["action"])

    def test_death_at_tie(self):
        self.assertEqual(fight([unit()], stage(events=[event(100, damage=100)]))["status"], "NONE")

    def test_eidolon_extra_turn(self):
        d = unit()
        s = unit("P", speed=60, amount=0, energy=50, max_energy=50)
        s["actions"]["pull"] = {"kind": "ult", "target": "other", "advance": 0.3}
        s["eidolons"] = {"1": {"actions": {"pull": {"extra": True}}}}
        self.assertEqual(fight([d, s], stage(20, av=71))["status"], "NONE")
        s["eidolon"] = 1
        r = fight([d, s], stage(20, av=71))
        self.assertEqual([x["after"]["av"] for x in r["rotation"] if "hit" in x["action"]], [0, 70])
        s["eidolon"] = 2
        self.assertEqual(fight([d, s], stage())["status"], "UNSUPPORTED")

    def test_speed_buff_mid_gauge(self):
        d = unit()
        s = unit("P", 200, 0)
        s["actions"]["haste"] = {
            "kind": "skill",
            "target": "other",
            "buff": {"turns": 1, "speed": 100},
        }
        r = fight([d, s], stage(av=76))
        self.assertEqual(r["rotation"][-1]["after"]["av"], 75)

    def test_true(self):
        d = unit(amount={"kind": "true", "base": 10}, crit_rate=1, crit_dmg=5)
        s = unit("B", 200, 0)
        s["actions"]["amp"] = {
            "kind": "skill",
            "target": "other",
            "buff": {"turns": 1, "multiplier": 4},
        }
        self.assertEqual(fight([d, s], stage(hp=11))["status"], "NONE")

    def test_phase_clock_reset(self):
        s = stage(av=201, events=[event(at=150, damage=100)])
        s["phases"].append({"hp": 10, "events": [event(at=101, damage=100)]})
        self.assertEqual(fight([unit()], s)["status"], "FOUND")
        s["phases"][1]["events"][0]["at"] = 99
        self.assertEqual(fight([unit()], s)["status"], "NONE")

    def test_ledger(self):
        a = unit()
        a["actions"]["spend"] = {"kind": "skill", "sp": -4, "target": "boss", "damage": 20}
        self.assertEqual(fight([a], stage(20))["status"], "NONE")

    def test_cutoff_and_small_roll(self):
        self.assertEqual(fight([unit()], stage(), nodes=1)["status"], "INCOMPLETE")
        a = unit(amount=1, crit_rate=0.01, crit_dmg=1)
        a["actions"]["hit"]["hits"] = 500
        r = fight([a], stage(1000))
        self.assertEqual(r["status"], "INCOMPLETE")

    def test_unknown_fields(self):
        self.assertEqual(fight([unit(unknown_effect=1)], stage())["status"], "UNSUPPORTED")

    def test_repeat(self):
        r = fight([unit()], stage(events=[dict(event(25, damage=40), repeat=30)]))
        self.assertEqual(r["status"], "NONE")

    def test_commit_before_roll(self):
        class Coin:
            def initial(self):
                return "pick"

            def choices(self, s):
                return ("heads", "tails")

            def branches(self, s, a):
                return [(0.5, "heads", a == "heads"), (0.5, "tails", a == "tails")]

            def terminal(self, s):
                return None if s == "pick" else s

            def describe(self, s):
                return s

        self.assertEqual(solve(Coin())["bounds"], [0.5, 0.5])
        self.assertEqual(solve(Coin(), mode="any")["bounds"], [0.5, 1])


if __name__ == "__main__":
    unittest.main()
