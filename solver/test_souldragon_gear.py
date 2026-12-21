"""Shield, summon, Light Cone and deadline checks for Dan Heng PT."""
import math
import unittest

from universal_sim import UnitSpec, UniversalSim


def battle(cone="23051", cavern="128", eidolon=1):
    slots = [("1414", cone), ("1015", "23020"), ("1508", "23061"), ("1306", "21018")]
    units = [
        UnitSpec.from_ui(i, dict(char_id=cid, eidolon=eidolon if i == 0 else 0,
                                 cone_id=lc, superimposition=1, cavern_id=cavern if i == 0 else "102",
                                 planar_id="301", spd=120., err=100.))
        for i, (cid, lc) in enumerate(slots)
    ]
    s = UniversalSim(units, seed=1, use_tech=[False] * 4, tech_starter=1)
    s.init_battle()
    s.p1_opening_pending = False
    return s, s.kits[0]


class SouldragonGear(unittest.TestCase):
    def test_redoubt_uses_atk_and_samples_the_bondmate_before_ultimate(self):
        s, k = battle()
        k.act(s, "skill", 1)
        self.assertEqual(s.lc_effs[0].dmg_bonus, 0)
        s.ally_hp[:] = [1000., 500., 1500., 1000.]
        heal = s.live_stat(0, "atk") * .10
        s.emit("before_ultimate", actor=0, arg=0)
        self.assertAlmostEqual(s.ally_hp[0], 1000 + heal)
        self.assertAlmostEqual(s.ally_hp[1], 500 + 2 * heal)
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["dmg"], .36)
        k.act(s, "skill", 2)
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["dmg"], .36)
        self.assertAlmostEqual(k.stats(s, 2, None, "panel")["dmg"], .24)
        for _ in range(3):
            s.emit("turn_end", actor=1, extra=False)
        self.assertEqual(k.redoubt, [.24, 0., .24, .24])

    def test_concert_counts_active_shields_and_recluse_checks_owner(self):
        s, k = battle("21043")
        self.assertEqual(s.lc_effs[0].dmg_bonus, 0)
        k.act(s, "skill", 1)
        power = .2 * s.live_stat(0, "atk") + 400
        self.assertAlmostEqual(s.ally_shield[1], power * 1.22)
        self.assertAlmostEqual(k.stats(s, 0, None, "panel")["dmg"], .04 * 4)
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["cd"], .15)
        # A lost shield must drop both buffs immediately.
        s._enemy_hit(1, 1.5 * s.ally_shield[1] * (1 + s.live_stat(1, "def") / 1100))
        self.assertEqual(s.ally_shield[1], 0)
        self.assertAlmostEqual(k.stats(s, 0, None, "panel")["dmg"], .04 * 3)
        self.assertNotIn("cd", k.stats(s, 1, None, "panel"))

    def test_knight_changes_the_cap_without_a_recluse_buff(self):
        s, k = battle(cavern="103")
        power = .2 * s.live_stat(0, "atk") + 400
        s.sp = 5
        for _ in range(4):
            k.act(s, "skill", 1)
        self.assertAlmostEqual(s.ally_shield[1], 3 * 1.20 * power)
        self.assertNotIn("cd", k.stats(s, 1, None, "panel"))

    def test_exclusive_deadline_does_not_start_an_actor(self):
        s, _ = battle()
        s.energy[:] = [0.] * 4
        s.gauge[:] = [10000.] * 4
        s.gauge[1] = 10. * s.spd[1]
        inclusive = s.clone()
        s.settle(10.)
        self.assertEqual(s.av, 10.)
        self.assertEqual(s.active_unit, -1)
        self.assertGreater(s.gauge[1], 0.)
        inclusive.settle(math.nextafter(10., math.inf))
        self.assertEqual(inclusive.av, 10.)
        self.assertEqual(inclusive.active_unit, 1)
