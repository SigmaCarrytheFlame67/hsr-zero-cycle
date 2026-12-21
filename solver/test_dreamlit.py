"""Dreamlit Actor (1334) on ally-targeting kits, including non-Pearl teams."""
import unittest

from kits.memory import _memo_event
from universal_sim import UnitSpec, UniversalSim


def battle(ids=("1511", "1513", "1512", "1321"), wearers=(0,)):
    team = [UnitSpec.from_ui(i, dict(
        char_id=cid, eidolon=0, cone_id="20000", superimposition=1,
        cavern_id="133" if i in wearers else "mixed", planar_id="301",
        spd=100., err=100., cr=50., cd=100., hp=5000.,
    )) for i, cid in enumerate(ids)]
    s = UniversalSim(team, use_tech=[False] * 4)
    s.init_battle()
    s.p1_opening_pending = False
    return s


def before(s, caster, kind, target):
    s.emit("before_action", actor=caster, kind=kind, actual_kind=kind, arg=target)


class DreamlitTests(unittest.TestCase):
    def test_emanator_checks_caster_not_target(self):
        for cb, partner, cd in [(9.99, 50., 0.), (10., 0., .12)]:
            with self.subTest(cb=cb):
                s = battle()
                s.cb_layers[0] = [[cb, 2]]
                s.cb_layers[1] = [[partner, 2]]
                base = s.crit_stats(3)[1]
                s._start_turn(0)
                s.active_unit = 0
                s.step(("skill", 0, 1))
                self.assertEqual(s.dream_turns, [0, 3, 0, 0])
                self.assertAlmostEqual(s.crit_stats(3)[1] - base, cd)
                self.assertEqual(s.dream_cd_turns[:4], [3 if cd else 0] * 4)

    def test_different_wearers_stack_and_clone_has_independent_expiry(self):
        s = battle(("1511", "1503", "1502", "1505"), (0, 1))
        s.cb_layers[0] = [[10., 2]]
        s.pearl_cb = 10.
        base = s.elation_stat(2)
        before(s, 0, "skill", 2)
        before(s, 0, "skill", 2)
        self.assertAlmostEqual(s.elation_stat(2) - base, .16)
        copy = s.clone()
        copy._start_turn(2)
        copy.cast_ult(1, 2)
        self.assertAlmostEqual(copy.elation_stat(2) - base, .32)
        self.assertEqual(copy._dream_count(1, 0), 2)
        copy._end_turn(2)
        self.assertEqual(copy.dream_turns[2], 2)
        for _ in range(2):
            copy._start_turn(2)
            copy._end_turn(2)
        self.assertEqual(copy._dream_count(0, 2), 1)
        self.assertEqual(copy._dream_count(1, 2), 1)
        self.assertEqual(copy._dream_count(1, 0), 2)
        self.assertEqual(s.dream_turns[2], 3)
        self.assertEqual(s._dream_count(1, 0), 1)

    def test_songbirds_get_their_own_clock_only_if_present(self):
        s = battle()
        s.cb_layers[0] = [[10., 2]]
        before(s, 0, "skill", 1)
        s.kits[2].act(s, "skill", -1)
        self.assertEqual(s.dream_cd_turns[6], 0)
        before(s, 0, "skill", 1)
        self.assertEqual(s.dream_cd_turns[6], 3)
        _memo_event(s, "action", 2)
        self.assertEqual(s.dream_cd_turns[6], 2)
        _memo_event(s, "retire", 2)
        self.assertEqual(s.dream_cd_turns[6], 0)
        self.assertEqual(s.dream_cd_turns[2], 3)

    def test_enemy_self_subtargets_and_synced_ode_are_ineligible(self):
        s = battle(("1202", "1217", "1415", "1224"), (0, 1, 2, 3))
        before(s, 0, "skill", 0)
        before(s, 1, "skill", 0)
        before(s, 2, "ult", 0)
        before(s, 3, "ult", -10)
        self.assertFalse(any(s._dream_count(0, i) for i in range(4)))
        before(s, 3, "skill", 0)
        before(s, 0, "ult", 3)
        self.assertEqual(s._dream_count(0, 0), 1)
        self.assertEqual(s._dream_count(0, 3), 1)


if __name__ == "__main__":
    unittest.main()
