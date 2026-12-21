"""Checks for first-cycle branches that used to ignore Hoolay's extra turn."""
from collections import Counter
from pathlib import Path
import unittest

from moc import MocSim
from moc_builds import H, R, T, team
from moc_data import WOLF_1, WOLF_2
from moc_search import load, try_path

DOCS = Path(__file__).resolve().parents[1] / "docs" / "moc"


class MoonRageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.units = team()
        cls.case, cls.path = load(DOCS / "rejected-9.json")

    def setUp(self):
        self.s = MocSim(self.units)
        self.s._start_wave(2)
        self.b = self.s.enemies[0]

    def test_bloodlust_counts_actions_and_resets_across_bars(self):
        s, boss = self.s, self.b
        s._new_enemy(WOLF_2)
        wolf = s.enemies[-1]
        s._strike(boss, "Skill03")
        self.assertEqual(s.bloodlust, 1)
        self.assertGreater(len(s.trace[-1]["gains"]), 1)
        s._strike(wolf, "Skill01")
        self.assertEqual(s.bloodlust, 2)
        s._next_phase()
        self.assertEqual((s.bloodlust, s.irate, boss.flag), (0, 0, 1))
        s.bloodlust = 5
        s._enemy_turn(wolf)
        self.assertEqual((s.bloodlust, s.irate, boss.flag, boss.gauge), (0, 3, 5, 0.))
        self.assertAlmostEqual(s.enemy_speed(boss, 264.), 475.2)
        self.assertAlmostEqual(s.enemy_speed(wolf, 158.4), 205.92)
        self.assertLess(s.rage_gauge, s.wolf_gauge)

    def test_irate_per_attack_not_per_target_and_break_removes_mark(self):
        s, boss = self.s, self.b
        s._next_phase()
        s._new_enemy(WOLF_2)
        s._moon_start()
        for expected in (2, 1, 4):
            s._post_attack_procs(H, s.live_targets(), tag="skill")
            self.assertEqual(s.irate, expected)
        self.assertEqual((boss.toughness, boss.gauge), (180, 2500.))
        s._dark_attack(boss, "Skill04")
        self.assertEqual(s.irate, 6)
        s._dark_attack(s.enemies[1], "Skill01")
        self.assertEqual(s.irate, 7)
        s.irate = 1
        boss.toughness = 50
        s._post_attack_procs(R, [boss], tag="ult")
        self.assertTrue(boss.broken)
        self.assertFalse(boss.enraged)
        self.assertTrue(s.enemies[1].enraged)
        self.assertEqual((s.irate, boss.flag, boss.gauge), (0, 1, 7500.))
        self.assertIsNotNone(s.rage_gauge)
        spawn = s.wolf_gauge
        s._remove_rage(s.enemies[1])
        self.assertIsNone(s.rage_gauge)
        self.assertFalse(s.enemies[1].enraged)
        self.assertEqual(s.wolf_gauge, spawn)

    def test_skill04_uses_player_coefficient_and_adds_distance(self):
        s, boss = self.s, self.b
        s._next_phase()
        s._new_enemy(WOLF_1)
        s._moon_start()
        wolf = s.enemies[-1]
        old_hp = s.ally_hp[H]
        old_energy = s.energy.copy()
        s._strike(boss, "Skill04")
        self.assertEqual(s.energy, old_energy)
        self.assertEqual(s.gauge, [12000.] * 4)
        self.assertEqual(wolf.gauge, 13000.)
        self.assertLess(wolf.hp, wolf.data.raw_hp)
        self.assertEqual(boss.gauge, 0.)
        self.assertAlmostEqual(old_hp - s.ally_hp[H],
                               .5 * boss.data.atk * 1150 / (1150 + s.live_stat(H, "def")))
        self.assertEqual(s.irate, 5)

    def test_irate_cap_adds_terror_and_only_hitting_hoolay_removes_it(self):
        s, boss = self.s, self.b
        s._next_phase()
        s._new_enemy(WOLF_2)
        s.pins = (H,)
        s._moon_start()
        s.irate = 7
        s._dark_attack(boss, "Skill02")
        self.assertEqual(s.irate, 8)
        s._rage_reaction(mid_pair=False)
        self.assertEqual(s.irate, 0)
        self.assertTrue(any(row["label"].startswith("Hoolay Skill05") for row in s.trace))
        self.assertFalse(s.stop)
        self.assertEqual(s.terror[H], 2)
        s._begin(H, extra=True)
        self.assertEqual(s.terror[H], 2)
        s._begin(H)
        s._deal_hit(H, s.enemies[1], .1, tag="skill")
        self.assertEqual(s.terror[H], 1)
        blocked = s.clone()
        blocked._begin(H)
        self.assertIn("Terrified", blocked.stop)
        s._deal_hit(H, boss, .1, tag="skill")
        s._begin(H)
        self.assertFalse(s.stop)
        self.assertEqual(s.terror[H], 0)

    def test_enraged_bleed_uses_hp_and_caster_atk_for_two_regular_turns(self):
        s = self.s
        s._new_enemy(WOLF_1)
        wolf = s.enemies[1]
        s.pins = (H,)
        s._moon_start()
        s._enemy_turn(wolf)
        hp = s.ally_hp[H]
        damage = min(.30 * s.ally_max_hp[H], 5. * wolf.data.atk)
        damage *= 1150 / (1150 + s.live_stat(H, "def"))
        s._begin(H, extra=True)
        self.assertEqual(hp, s.ally_hp[H])
        for n in (1, 2, 2):
            s._begin(H)
            self.assertAlmostEqual(hp - s.ally_hp[H], n * damage)
        self.assertFalse(s.stop)

    def test_sixth_attack_changes_the_rejected_plan(self):
        s, n, blocked = try_path(self.units, 9, self.path, record=True)
        self.assertEqual((n, blocked), (42, ("basic", T, -10)))
        self.assertFalse(s.victory)
        row = next(i for i, x in enumerate(s.trace) if x["label"].startswith("Moon Rage"))
        segment = s.trace[row-1:row+5]
        self.assertAlmostEqual(segment[0]["av"], 121.231, places=3)
        self.assertEqual(segment[0]["bloodlust"], 6)
        self.assertEqual([x["irate"] for x in segment[1:5]], [3, 2, 1, 4])
        self.assertEqual(segment[1]["enemies"][0][3], 0.)
        self.assertEqual(segment[4]["enemies"][0][2], 130.)
        roar = next(x for x in s.trace if "Hoolay Skill04" in x["label"])
        self.assertAlmostEqual(roar["av"], 130.972, places=3)
        self.assertEqual(roar["irate"], 3)

    def test_none_of_the_forty_old_wins_is_accepted(self):
        results = Counter()
        for seed in self.case["former_wins"]:
            s, n, blocked = try_path(self.units, seed, self.path)
            self.assertEqual(s.moon_entries, 1)
            self.assertEqual(n, 42)
            self.assertFalse(s.victory)
            results[s.stop or blocked] += 1
        self.assertEqual(results, {"Ally defeated": 23, ("basic", T, -10): 17})
