import math
import random
import unittest
from collections import defaultdict

if __package__:
    from . import damage as d
else:
    import damage as d


class DamageTests(unittest.TestCase):
    def test_ordinary(self):
        value = d.hit_damage(
            100,
            dmg_bonus=0.5,
            attacker_level=50,
            enemy_level=50,
            resistance=0.2,
            vulnerability=0.1,
            reduction=0.25,
            crit=True,
            crit_dmg=1.0,
            weaken=0.25,
        )
        self.assertAlmostEqual(value, 100 * 1.5 * 0.5 * 0.8 * 1.1 * 0.75 * 0.9 * 2 * 0.75)

    def test_clamps_and_true(self):
        params = dict(def_shred=0.6, def_ignore=0.7, broken=True)
        self.assertAlmostEqual(d.hit_damage(20, **params, resistance=2), 2)
        self.assertAlmostEqual(d.hit_damage(20, **params, res_pen=2), 40)
        self.assertEqual(
            d.hit_damage(25, kind="true", resistance=0.4, reduction=0.2, crit=True, crit_dmg=4), 25
        )

    def test_elation_published_example(self):
        result = d.hit_damage(
            0.2,
            kind="elation",
            enemy_level=76,
            elation=1.2,
            punchline=2,
            crit=True,
            crit_dmg=1.274,
            vulnerability=0.26,
            resistance=0.2,
            dmg_bonus=9,
        )
        self.assertAlmostEqual(result, 3633.8308, places=3)

    def test_elation_level(self):
        with self.assertRaises(ValueError):
            d.hit_damage(0.5, kind="elation", attacker_level=70)
        value = d.hit_damage(
            0.5,
            kind="elation",
            attacker_level=70,
            elation_base=800,
            broken=True,
            def_ignore=1.0,
            merrymake=0.1,
        )
        self.assertAlmostEqual(value, 440)

    def test_calibration(self):
        result = d.hos_final_check()
        self.assertLess(abs(result["before_finisher"] - result["observed_before"]), 20)
        self.assertLess(abs(result["error"]), 20)
        self.assertAlmostEqual(result["total"] - d.hos_final_check(1)["total"], 227580)
        self.assertTrue(d.hos_final_check(0)["clears"])
        self.assertFalse(d.hos_final_check(0, refill_remaining=0.08)["clears"])

    def test_boxes(self):
        pmf = d.box_procs(3)
        self.assertEqual(set(pmf), {1, 2, 3})
        for k, p in ((1, 0.64), (2, 0.352), (3, 0.008)):
            self.assertAlmostEqual(pmf[k], p)
        self.assertAlmostEqual(d.box_procs(1, previous_successes=2)[1], 0.04)


class ProbabilityTests(unittest.TestCase):
    def test_crit_kill(self):
        pmf = d.bounce_distribution((20.0,), 2, 7.0, 0.5, 1.0)
        self.assertEqual({x.hp: p for x, p in pmf.items()}, {(6.0,): 0.25, (0.0,): 0.75})

    def test_fast_binomial(self):
        pmf = d.bounce_distribution((100000.0,), 100, 10.0, 0.8, 0.5)
        self.assertEqual(len(pmf), 101)
        self.assertAlmostEqual(math.fsum(pmf.values()), 1)
        self.assertAlmostEqual(math.fsum((100000 - x.hp[0]) * p for x, p in pmf.items()), 1400)

    def test_weights_energy(self):
        pmf = d.bounce_distribution(
            (10, 20, 0),
            2,
            10,
            0,
            0,
            weights=(1, 3, 9),
            kill_energy=(10, 5, 100),
            source="SW",
            err=1.2,
        )
        self.assertEqual(
            pmf,
            {
                d.Outcome((0, 10, 0), (0,), 12, "SW"): 0.4375,
                d.Outcome((10, 0, 0), (1,), 6, "SW"): 0.5625,
            },
        )

    def test_unused_and_sampling(self):
        args = ((20.0,), 100, 10.0, 0.4, 1.0)
        pmf = d.bounce_distribution(*args, keep_unused=True)
        self.assertEqual({x.unused_hits: p for x, p in pmf.items()}, {99: 0.4, 98: 0.6})
        rng = random.Random(2)
        self.assertEqual(
            {d.sample_bounces(*args, rng=rng, keep_unused=True) for _ in range(50)}, set(pmf)
        )

    def test_dynamic_program_against_separate_tree(self):
        hp = (20, 25, 15)
        weights = (1, 2, 3)
        damage = (5, 10, 15)
        expected = defaultdict(float)

        def visit(state, n, p):
            if not n or not any(state):
                expected[state, n] += p
                return
            choices = [i for i, health in enumerate(state) if health]
            denom = sum(weights[i] for i in choices)
            for i in choices:
                for mult, prob in ((1, 0.75), (2, 0.25)):
                    new = list(state)
                    new[i] = max(0, state[i] - mult * damage[i])
                    visit(tuple(new), n - 1, p * prob * weights[i] / denom)

        visit(hp, 6, 1.0)
        pmf = d.bounce_distribution(hp, 6, damage, 0.25, 1, weights=weights, keep_unused=True)
        actual = {(x.hp, x.unused_hits): p for x, p in pmf.items()}
        self.assertEqual(set(actual), set(expected))
        for key, prob in expected.items():
            self.assertAlmostEqual(actual[key], prob)

    def test_budget(self):
        for hp in ((1000.0,), (1000.0, 1000.0)):
            with self.assertRaises(d.StateLimitExceeded):
                d.bounce_distribution(hp, 5, 10, 0.5, 1.0, max_states=2)

    def test_input_validation(self):
        with self.assertRaises(ValueError):
            d.bounce_distribution((10,), 2, 5, 0.5, 1.0, weights=(0,))
        with self.assertRaises(ValueError):
            d.bounce_distribution((10,), 2, 5, 1.1, 1.0)
        with self.assertRaises(ValueError):
            d.hit_damage(float("nan"))


if __name__ == "__main__":
    unittest.main()
