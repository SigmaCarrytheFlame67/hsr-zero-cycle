"""Tests for the conditional 4.7 opening benchmark. No files or network needed."""

import unittest
from dataclasses import replace

import hos
from hos_tune import BEST_BASE, FILMED, edits, sweep


class Opening(unittest.TestCase):
    def test_film_speed_and_action_ledger(self):
        b = hos.Build()
        b.check()
        z = hos.opening(b, hos.FILM, FILMED)
        self.assertAlmostEqual(z.due[hos.P], 11000 / 172.84)
        self.assertAlmostEqual(z.due[hos.A], 11500 / 172.62)
        self.assertAlmostEqual(z.due[hos.S], 12500 / 185.7)
        self.assertAlmostEqual(z.ye, 20 * b.rates[0])
        self.assertAlmostEqual(z.pe, 20 * b.rates[1] + 10)
        hit = hos.solve(b, hos.FILM, FILMED)
        self.assertAlmostEqual(hit.time, 66.6203220948)
        self.assertEqual(hit.window, "Aha skill SW")
        self.assertAlmostEqual(hit.state.pe, 55 * b.rates[1] + 110)

    def test_second_eidolon_forces_earlier_turn(self):
        early = hos.Build(pearl_e=2)
        self.assertIsNone(hos.solve(early, hos.FILM, FILMED))
        self.assertIsNotNone(hos.solve(hos.Build(pearl_e=1), hos.FILM, FILMED))
        # Holding Pearl through the window avoids the pull. Aha E1 then gives
        # the starting Wishpower for Pearl to spend SP after the spawn.
        hold = hos.Plan("skill SW", "basic", None)
        r = replace(hos.FILM, add=(10, 10, 10, 5))
        self.assertIsNone(hos.solve(early, r, hold))
        self.assertIsNotNone(hos.solve(replace(early, aha_e=1), r, hold))

    def test_no_energy_and_no_threshold(self):
        b = hos.Build(yao_sig=False)
        self.assertIsNone(hos.solve(b, hos.FILM, FILMED))
        self.assertIsNone(hos.solve(hos.Build(pearl_start=1), hos.FILM, FILMED))
        b = hos.Build(count_threshold=False)
        self.assertIsNone(hos.solve(b, hos.FILM, BEST_BASE))
        self.assertIsNotNone(hos.solve(b, hos.FILM, FILMED))

    def test_search_counts_and_merge(self):
        self.assertEqual(len(list(hos.plans())), 56)
        rows = hos.search(hos.Build(), candidates=[FILMED, BEST_BASE])
        self.assertEqual([(r.hits, r.total) for r in rows], [(204, 2048), (180, 2048)])
        unmerged = hos.search(hos.Build(), hos.S, [FILMED, BEST_BASE], merge=False)
        for x, y in zip(rows, unmerged):
            self.assertEqual((x.plan, x.hits), (y.plan, y.hits))
            self.assertAlmostEqual(x.mean, y.mean)
            self.assertEqual(y.total, 512)

    def test_sweep(self):
        self.assertEqual(len(list(edits(hos.Build()))), 25)
        (row,) = sweep(rolls=())
        self.assertEqual(row[7:10], (180, 204, 2048))
        with self.assertRaises(ValueError):
            hos.search(hos.Build(speed=(185, 80, 172, 172)))


if __name__ == "__main__":
    unittest.main()
