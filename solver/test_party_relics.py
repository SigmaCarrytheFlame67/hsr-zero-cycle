"""In-battle conditional gear effects and 4.7 planner interaction."""
import unittest

from relic_builds import _static_props, CR, verify
from universal_sim import UniversalSim, UnitSpec


def actor(i, cid, cone, *, cav="mixed", pl="mixed", spd=135, cr=60, auto=False):
    return UnitSpec.from_ui(i, dict(char_id=cid, cone_id=cone, cavern_id=cav, planar_id=pl,
                                    auto_spd=auto, spd=spd, cr=cr, eidolon=0))


def squad(cav="mixed", pl="mixed", *, cr=60, spd=135, support="mixed"):
    return UniversalSim([
        actor(0, "1015", "23020", cav=cav, pl=pl, cr=cr, spd=spd),
        actor(1, "1508", "23061"), actor(2, "1202", "21018", cav=support),
        actor(3, "1306", "21018", cav=support),
    ], use_tech=[False] * 4)


class GearTests(unittest.TestCase):
    def test_city_follow_up_first_packet_refresh_and_extra_turn(self):
        s = squad(pl="326")
        s.init_battle()
        copy = s.clone()
        baseline = s.live_stat(0, "atk")
        peer = s.live_stat(1, "atk")
        bonus = .24 * s.units[0].base_atk
        control = copy._deal_hit(0, "boss", .01, kind="ordinary", tag="basic", can_crit=False)
        hit = s._deal_hit(0, "boss", .01, kind="ordinary", tag="fua", can_crit=False)
        self.assertGreater(control, 0.)
        self.assertAlmostEqual(hit / control, (baseline + bonus) / baseline)
        self.assertAlmostEqual(s.live_stat(1, "atk"), peer)
        self.assertAlmostEqual(copy.live_stat(0, "atk"), baseline)
        copy._deal_hit(0, "boss", .01, kind="elation", tag="fua", attack_owner=1)
        self.assertNotIn(("city", 0), copy._gear)
        s.emit("turn_end", actor=0, extra=True, kind="extra")
        self.assertEqual(s._gear["city", 0], 2)
        s.emit("turn_end", actor=0, extra=False, kind="")
        self.assertEqual(s._gear["city", 0], 1)
        s._deal_hit(0, "boss", .01, kind="ordinary", tag="fua", can_crit=False)
        self.assertEqual(s._gear["city", 0], 2)
        self.assertAlmostEqual(s.live_stat(0, "atk"), baseline + bonus)
        for _ in range(2):
            s.emit("turn_end", actor=0, extra=False, kind="")
        self.assertAlmostEqual(s.live_stat(0, "atk"), baseline)

    def test_manual_keel_res(self):
        for res, expected in ((None, 1), (0, 0), (29.99, 0), (30, 1)):
            raw = dict(char_id="1306", cone_id="21018", cavern_id="mixed", planar_id="310",
                       eidolon=0, spd=135, percent_points=True)
            if res is not None:
                raw["res"] = res
            sims = squad()
            units = list(sims.units)
            units[3] = UnitSpec.from_ui(3, raw)
            self.assertEqual(UniversalSim(units).keel_count, expected)

    def test_legal_planner_includes_unconditional_stats_once(self):
        reference = actor(0, "1508", "23061", auto=True)
        wearer = actor(0, "1508", "23061", cav="108", pl="309", auto=True, cr=95)
        verify(wearer)
        self.assertLessEqual(wearer.gear.useful, 40)
        before, after = _static_props(reference), _static_props(wearer)
        self.assertAlmostEqual(after[CR] - before[CR], .08)
        self.assertAlmostEqual(after["QuantumAddedRatio"] - before["QuantumAddedRatio"], .10)
        s = squad("108", "309", cr=65)
        self.assertAlmostEqual(s.live_stat(0, "crit"), .65)
        self.assertEqual(s.modifiers(0, "boss", "skill").get("dmg", 0.), 0.)

    def test_genius_observes_quantum_weakness_for_each_defender(self):
        s = squad("108")
        s.init_battle()
        add = s.adds[0]
        self.assertAlmostEqual(s.modifiers(0, "boss", "basic")["ignore"], .20)
        self.assertAlmostEqual(s.modifiers(0, add, "basic")["ignore"], .10)
        s.apply_debuff(0, add, "Archer: Quantum Weakness", chance=4.)
        self.assertAlmostEqual(s.modifiers(0, add, "skill")["ignore"], .20)

    def test_live_crit_threshold_does_not_count_target_only_crit(self):
        s = squad("112", "309", cr=69.99)
        s.apply_debuff(0, "boss", "test", chance=4.)
        self.assertAlmostEqual(s.modifiers(0, "boss", "skill")["crit"], .10)
        self.assertEqual(s.modifiers(0, "boss", "skill").get("dmg", 0.), 0.)
        s.units[0].cr = .70
        for tag in ("basic", "skill", "ult", "fua", "additional"):
            bonus = s.modifiers(0, "boss", tag).get("dmg", 0.)
            self.assertAlmostEqual(bonus, .20 if tag in ("basic", "skill") else 0.)
        poet = squad("124", "309", spd=94, cr=40)
        self.assertAlmostEqual(poet.live_stat(0, "crit"), .72)
        self.assertAlmostEqual(poet.modifiers(0, "boss", "skill")["dmg"], .20)

    def test_independent_clocks_and_scholar_consumption(self):
        s = squad("122", "306", cr=50, support="121")
        s.emit("after_action", actor=0, kind="ult", actual_kind="ult", arg=-10)
        copy = s.clone()
        for _ in range(3):
            copy.emit("before_action", actor=3, kind="skill", actual_kind="skill", arg=0)
        copy.emit("before_action", actor=2, kind="ult", actual_kind="ult", arg=0)
        self.assertAlmostEqual(copy.modifiers(0, None, "panel")["cd"], .54)
        self.assertEqual(s.modifiers(0, None, "panel").get("cd", 0.), 0.)
        copy.emit("after_action", actor=0, kind="skill", actual_kind="skill", arg=-10)
        self.assertAlmostEqual(copy.modifiers(0, "boss", "skill")["dmg"], .20)
        self.assertAlmostEqual(s.modifiers(0, "boss", "skill")["dmg"], .45)
        self.assertAlmostEqual(s.modifiers(0, "boss", "ult")["dmg"], .35)
        self.assertAlmostEqual(s.modifiers(0, "boss", "fua")["dmg"], .15)

    def test_messenger_refresh_changes_live_speed_and_glamoth(self):
        s = squad(pl="311", spd=140, support="114")
        s.normal_owner = -1
        before = s.spd[0]
        self.assertAlmostEqual(s.modifiers(0, "boss", "skill")["dmg"], .12)
        for i in (2, 3):
            s.emit("before_action", actor=i, kind="ult", actual_kind="ult", arg=0)
            s.refresh_stats()
        self.assertAlmostEqual(s.spd[0], before + s.units[0].base_spd * .12)
        self.assertAlmostEqual(s.modifiers(0, "boss", "skill")["dmg"], .18)
        s.emit("turn_end", actor=0, extra=True, kind="extra")
        s.refresh_stats()
        self.assertGreater(s.spd[0], before)
        s.emit("turn_end", actor=0, extra=False, kind="")
        s.refresh_stats()
        self.assertAlmostEqual(s.spd[0], before)


if __name__ == "__main__":
    unittest.main()
