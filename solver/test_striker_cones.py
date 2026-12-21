"""Regression checks for the two conditional 4.7 Light Cone effects."""
import unittest

from universal_sim import UnitSpec, UniversalSim


def battle():
    slots = [("1308", "23024"), ("1504", "23056"), ("1004", "23024"), ("1217", "23017")]
    units = [
        UnitSpec.from_ui(i, dict(char_id=cid, eidolon=0, cone_id=lc, superimposition=1,
                                 cavern_id="102", planar_id="301", spd=100., err=100.))
        for i, (cid, lc) in enumerate(slots)
    ]
    s = UniversalSim(units, seed=1, use_tech=[False] * 4, tech_starter=0)
    s.init_battle()
    s.p1_opening_pending = False
    return s


class StrikerCones(unittest.TestCase):
    def test_mirage_locks_each_target_and_keeps_independent_wearers(self):
        s = battle()
        self.assertEqual(s.energy[0], 5.)
        for t in ["boss", s.adds[0], s.adds[0], "boss"]:
            s._deal_hit(0, t, 0., kind="normal", tag="skill")
        self.assertEqual(s.energy[0], 6.)
        self.assertEqual(s._mirage_seen[0], 3)
        child = s.clone()
        child._post_attack_procs(0, ["boss", child.adds[0]], elation_atk=False, tag="skill")
        self.assertEqual(child._mirage_seen[0], 0)
        self.assertEqual(s._mirage_seen[0], 3)
        child._deal_hit(2, "boss", 0., kind="normal", tag="basic")
        self.assertEqual(child.energy[0], 7.)
        self.assertIn((-10, "Mirage Fizzle:0"), child.debuffs)
        self.assertIn((-10, "Mirage Fizzle:2"), child.debuffs)
        child.enemy_end("boss")
        self.assertNotIn((-10, "Mirage Fizzle:0"), child.debuffs)
        self.assertIn((-11, "Mirage Fizzle:0"), child.debuffs)

    def test_umbra_expires_and_returns_on_fourth_follow_up(self):
        s = battle()
        self.assertEqual(s.lc_team_vuln, 0.)
        self.assertIn((-12, "Umbra Devourer"), s.debuffs)
        atk = s.modifiers(1, "boss", "fua").get("atk", 0.)
        amp = s.modifiers(2, "boss", "basic").get("vuln", 0.)
        for _ in range(3):
            s._end_turn(1)
        self.assertNotIn((-12, "Umbra Devourer"), s.debuffs)
        self.assertAlmostEqual(atk - s.modifiers(1, "boss", "fua").get("atk", 0.), .4)
        self.assertAlmostEqual(amp - s.modifiers(2, "boss", "basic").get("vuln", 0.), .2)
        for n in range(1, 5):
            for _ in range(10):
                s._deal_hit(1, "boss", 0., kind="normal", tag="fua")
                self.assertEqual((-10, "Umbra Devourer") in s.debuffs, n == 4)
            s._post_attack_procs(1, ["boss"], elation_atk=False, tag="fua")
        self.assertEqual(s._gear["umbra", 1], 3)
        self.assertEqual(s._gear["umbra_count", 1], 0)
        self.assertEqual(s.modifiers(1, "boss", "fua").get("atk", 0.), atk)
