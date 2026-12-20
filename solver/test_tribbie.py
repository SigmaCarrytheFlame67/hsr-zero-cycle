"""Offline release and combat regressions for Tribbie on the shared engine."""
import unittest
from unittest.mock import patch

from kits.testing import make_sim
from kits.tribbie import Tribbie


def _battle(eidolon=0, tech=False, allies=("1415", "1409", "1413")):
    s = make_sim("1403", eidolon=eidolon, tech=tech, allies=allies)
    s.record = True
    s.hit_log.clear()
    return s, s.kits[0]


def _cast(s):
    s.energy[0] = s.units[0].max_energy
    s.step(("ult", 0, 0))


class TribbieTests(unittest.TestCase):
    def test_release_levels_and_opening(self):
        for e in range(7):
            with self.subTest(e=e):
                s, k = _battle(e, tech=True)
                self.assertIsInstance(k, Tribbie)
                self.assertEqual(s.energy[0], 90.)
                self.assertEqual(k.numinosity, 3)
                self.assertEqual(k.p(1), .33 if e >= 3 else .30)
                self.assertEqual(k.p(1, 1), .165 if e >= 3 else .15)
                self.assertEqual(k.p(2), .264 if e >= 5 else .24)
                self.assertEqual(k.p(3, 1), .33 if e >= 3 else .30)
                self.assertEqual(k.p(3, 2), .132 if e >= 3 else .12)
                self.assertEqual(k.p(4), .198 if e >= 5 else .18)
                buffs = k.stats(s, 2, "boss", "basic")
                self.assertEqual(buffs["pen"], k.p(2))
                self.assertEqual(buffs.get("ignore", 0.), .18 if e >= 4 else 0.)

    def test_sp_energy_and_blast_geometry(self):
        s, k = _battle()
        self.assertEqual(k.numinosity, 0)
        self.assertIn(("skill", 0, -1), k.actions(s))
        s.sp = 0
        self.assertNotIn(("skill", 0, -1), k.actions(s))
        s.energy[0] = 0.
        with patch.object(k, "hit", wraps=k.hit) as attack:
            k.act(s, "basic", -10)
        self.assertEqual([x.args[2] for x in attack.call_args_list], [.30, .15, .15])
        self.assertEqual([x.kwargs["tough"] for x in attack.call_args_list], [10, 5, 5])
        self.assertEqual(s.energy[0], 20.)
        self.assertEqual(s.sp, 1)
        k.act(s, "skill", -1)
        self.assertEqual(s.energy[0], 50.)
        self.assertEqual(s.sp, 0)
        self.assertEqual(k.numinosity, 3)

    def test_zone_activates_on_ultimate_and_timers_tick_once(self):
        s, k = _battle(4, tech=True)
        _cast(s)
        self.assertEqual(k.zone, 2)
        self.assertEqual(s.energy[0], 5.)
        self.assertEqual(k.stats(s, 1, "boss", "skill")["vuln"], .33)
        self.assertEqual(sum(abs(hit[3] - .132 * 1.20) < 1e-8 for hit in s.hit_log), 4)
        for actor, extra in ((1, False), (0, True)):
            k.event(s, "turn_start", actor=actor, extra=extra)
        self.assertEqual((k.numinosity, k.zone), (3, 2))
        for _ in range(2):
            k.event(s, "turn_start", actor=0, extra=False)
        self.assertEqual((k.numinosity, k.zone), (1, 0))
        k.event(s, "turn_start", actor=0, extra=False)
        s.refresh_stats()
        self.assertEqual(k.stats(s, 2, "boss", "basic"), {})

    def test_hp_conversion_is_dynamic_without_feedback(self):
        s, k = _battle()
        original = tuple(s.ally_max_hp)
        _cast(s)
        for _ in range(5):
            s.refresh_stats()
        # Evey's HP is excluded. Tribbie's conversion does not contribute to itself.
        self.assertAlmostEqual(s.ally_max_hp[0], original[0] + .09 * sum(original))
        hy = s.kits[2]
        hy.rain = 3
        s.refresh_stats()
        boosted = [base + .30 * u.base_hp + 600 for base, u in zip(original, s.units)]
        self.assertAlmostEqual(s.ally_max_hp[0], boosted[0] + .09 * sum(boosted))
        k.zone = 0
        s.refresh_stats()
        self.assertAlmostEqual(s.ally_max_hp[0], boosted[0])

    def test_target_is_highest_current_hp_among_hit_targets(self):
        s, k = _battle()
        s.energy[0] = 0.
        k.zone = 2
        left, right = s.adds
        left.hp = 65000.
        right.hp = 110000.
        with patch.object(k, "hit", wraps=k.hit) as attack:
            k.event(s, "attack", actor=1, tag="skill", targets=[left, left, right])
        self.assertEqual(attack.call_count, 2)
        for call in attack.call_args_list:
            self.assertIs(call.args[1], right)
            self.assertEqual(call.args[2:], (.12, "additional"))
            self.assertEqual(call.kwargs["stat"], "hp")
        self.assertEqual(s.energy[0], 3.)
        self.assertTrue(all(hit[0] == 0 for hit in s.hit_log))
        right.dead = True
        self.assertIs(k._highest(s, [left, right]), left)
        right.dead = False
        left.hp = right.hp = 65000.
        with patch.object(s, "_random_target", return_value=left) as choose:
            self.assertIs(k._highest(s, [left, right]), left)
            choose.assert_called_once()

    def test_e1_exact_attack_total_and_e2_hit_count(self):
        for e in (0, 1, 2):
            with self.subTest(e=e):
                s, k = _battle(e)
                _cast(s)
                n = len(s.live_targets())
                packets = [x for x in s.hit_log if x[3] != 0]
                bonus = packets[n:]
                self.assertEqual(len(bonus), n + int(e >= 2))
                for x in bonus:
                    self.assertAlmostEqual(x[3], .12 * (1.2 if e >= 2 else 1.))
                    self.assertEqual(x[1], "King")
                if e:
                    extra = s.hit_log[-1]
                    self.assertEqual(extra[3], 0)
                    self.assertFalse(extra[4])
                    self.assertAlmostEqual(extra[5], .24 * sum(x[5] for x in packets))
                    self.assertFalse(k.damage)
                else:
                    self.assertEqual(len(s.hit_log), len(packets))

    def test_e1_multihit_and_joint_packets_do_not_leak(self):
        s, k = _battle(1)
        k.zone = 2
        for value, memo in ((400., False), (75., True), (200., False)):
            k.event(s, "hit", actor=3, damage=value, tag="basic", is_summon=memo)
        with patch.object(k, "_zone_hits") as pay:
            k.event(s, "attack", actor=3, targets=["boss"], tag="basic")
            k.event(s, "attack", actor=3, targets=["boss"], tag="basic", is_summon=True)
        self.assertEqual([x.args[3] for x in pay.call_args_list], [600., 75.])
        self.assertFalse(k.damage)

    def test_allied_ultimate_limits_and_reset(self):
        s, k = _battle()
        for j in (1, 1, 2, 2, 1):
            s.emit("after_action", actor=j, kind="ult", arg=j)
        self.assertEqual(k.used, {1, 2})
        queue = [v for v in s.inserts.abilities if v.endswith(":busy")]
        self.assertEqual(len(queue), 2)
        fork = s.clone()
        fork.kits[0].used.clear()
        self.assertEqual(k.used, {1, 2})
        k.ult(s, 0)
        self.assertFalse(k.used)
        s.emit("after_action", actor=1, kind="ult", arg=1)
        self.assertEqual(k.used, {1})

    def test_e6_followup_only_and_trace_refresh(self):
        s, k = _battle(6)
        _cast(s)
        self.assertEqual(len(s.inserts.abilities), 1)
        self.assertAlmostEqual(k.stats(s, 0, "boss", "fua")["dmg"], 7.29)
        self.assertEqual(k.stats(s, 0, "boss", "additional")["dmg"], 0.)
        self.assertEqual(k.stats(s, 0, "boss", "ult")["dmg"], 0.)
        with patch.object(k, "hit", wraps=k.hit) as attacks:
            s._fire_ability(s.inserts.abilities.pop(0))
        fua = [c for c in attacks.call_args_list if c.args[3] == "fua"]
        self.assertEqual(len(fua), len(s.live_targets()))
        self.assertTrue(all(c.kwargs["tough"] == 5 for c in fua))
        self.assertEqual(k.stacks, 1)
        self.assertEqual(s.energy[0], 10.)
        for _ in range(3):
            k.resolve(s, "busy", 1)
        self.assertEqual(k.stacks, 3)
        self.assertAlmostEqual(k.stats(s, 0, "boss", "additional")["dmg"], 2.16)
        for _ in range(3):
            k.event(s, "turn_end", actor=0, extra=False)
        self.assertEqual(k.stacks, 0)

    def test_ode_to_passage_belongs_to_tribbie_followup(self):
        s, k = _battle(2)
        _cast(s)
        cy = s.kits[1]
        cy.activate_ultimate(s)
        s.step(("ult", 1, 0))
        self.assertEqual(cy.passage, 1)
        self.assertAlmostEqual(s.modifiers(0, "boss", "fua")["ignore"], .12)
        self.assertNotIn("ignore", s.modifiers(1, "boss", "basic"))
        n = len(s.live_targets())
        with patch.object(k, "hit", wraps=k.hit) as attacks:
            s._fire_ability(s.inserts.abilities.pop(0))
        additional = [c for c in attacks.call_args_list if c.args[3] == "additional"]
        self.assertEqual(len(additional), n + 2)
        with patch.object(k, "hit", wraps=k.hit) as attacks:
            k.event(s, "attack", actor=2, targets=s.live_targets(), tag="fua")
        additional = [c for c in attacks.call_args_list if c.args[3] == "additional"]
        self.assertEqual(len(additional), n + 1)

    def test_all_ranks_through_dispatch(self):
        for e in range(7):
            with self.subTest(e=e):
                s, k = _battle(e, tech=True)
                spent = 0
                turns = 0
                while turns < 80 and not s.wiped and not s.cleared and s.av < 210:
                    s.settle(210)
                    if s.cleared or s.wiped or s.av >= 210:
                        break
                    acts = s.legal_actions()
                    self.assertTrue(acts)
                    action = next((a for a in acts if a[0] in ("ult", "skill")), acts[0])
                    if action[:2] == ("ult", 0):
                        spent += 1
                    s.step(action)
                    turns += 1
                self.assertLess(turns, 80)
                self.assertGreaterEqual(spent, 1)
                self.assertTrue(any(h[0] == 0 and abs(h[3] - k.p(4)) < 1e-8 for h in s.hit_log))


if __name__ == "__main__":
    unittest.main()
