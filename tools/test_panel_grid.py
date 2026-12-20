"""Run python -m unittest discover -s tools -p test_panel_grid.py."""
from collections import Counter
from decimal import Decimal as D
import unittest

if __package__:
    from . import panel_grid as grid
else:
    import panel_grid as grid


class PanelGridTests(unittest.TestCase):
    def test_cr_and_cd(self):
        for cid, expected in {
            "1505": (.70356, 2.77184), "1502": (.84288, .92768),
            "1511": (.78884, 1.81260), "1503": (.05, .77216),
        }.items():
            self.assertEqual(grid.crit_stats(cid), expected)
            self.assertEqual(tuple(int(D(str(x)) * 1000) for x in expected), grid.CRIT_DISPLAY[cid])
        # Both kinds of crit body can explain Eva's crit displays in isolation.
        self.assertEqual([n for _, n, _ in grid.crit_rolls("1505", "cr")], [15, 16, 17, 18])
        self.assertEqual([n for _, n, _ in grid.crit_rolls("1505", "cr", body=True)], [5])
        self.assertFalse(grid.crit_rolls("1502", "cd", body=True))

    def test_base_and_alternatives(self):
        for cid, base, num, groups, lo, hi in (
            ("1505", "1372.392", 24, 15, 3206.04320326, 3206.93870718),
            ("1502", "941.976", 10, 8, 1868.10029309, 1868.942942),
        ):
            with self.subTest(cid=cid):
                self.assertEqual(grid.base_stat(cid), D(base))
                atk = grid.attack_candidates(cid)
                self.assertEqual(atk, tuple(sorted(set(atk))))
                self.assertEqual(len(atk), num)
                self.assertEqual(len({r.units for r in grid.attack_grid(cid)}), groups)
                self.assertAlmostEqual(atk[0], lo, places=8)
                self.assertAlmostEqual(atk[-1], hi, places=8)
                self.assertEqual({int(a) for a in atk}, {grid.BUILDS[cid].atk})

    def check_pieces(self, pieces, mains, totals):
        actual = Counter()
        self.assertEqual(len(pieces), len(mains))
        for piece, main in zip(pieces, mains):
            self.assertNotIn(main, piece)
            self.assertEqual(len(piece), 4)
            self.assertIn(sum(piece.values()), (8, 9))
            self.assertTrue(all(1 <= n <= 6 for n in piece.values()))
            actual.update(piece)
        for key, n in totals.items():
            self.assertEqual(actual[key], n, key)

    def test_every_variant_has_six_legal_pieces(self):
        # Minimal examples for HP, DEF, SPD and crit at the displayed stats.
        other = {
            "1505": {"hp": 1, "hp%": 1, "def": 1, "def%": 2, "spd": 1, "cr": 15, "cd": 16},
            "1502": {"hp": 2, "hp%": 4, "def": 3, "def%": 0, "spd": 14, "cr": 9, "cd": 7},
        }
        for cid, build in grid.BUILDS.items():
            for row in grid.attack_grid(cid):
                with self.subTest(cid=cid, row=row):
                    self.assertTrue(0 <= row.flat_steps <= 2 * row.flat_rolls)
                    self.assertTrue(0 <= row.pct_steps <= 2 * row.pct_rolls)
                    counts = {**other[cid], "atk": row.flat_rolls, "atk%": row.pct_rolls}
                    self.check_pieces(grid.example_relics(cid, row), build.mains, counts)

    def test_mixed_rarity_counterexamples(self):
        # A +12 four-star head with three starting lines has seven rolls.
        # Use 3 HP% (+2 steps), 2 flat ATK, and one each of Break and EHR.
        # None of the remaining pieces has flat ATK in these examples.
        head = D("90.3168") + 12 * D("31.61088")
        hp4 = 3 * D(".027648") + 2 * D(".0034560005")
        for cid, extra4, nh, kh, np, kp, na, ka in (
            ("1505", 1, 1, 0, 2, 0, 5, 5),
            ("1502", 3, 1, 1, 5, 8, 4, 1),
        ):
            b = grid.BUILDS[cid]
            flat4 = 2 * D("13.548016") + extra4 * D("1.693502")
            pct = na * grid.PCT[0] + ka * grid.PCT[1]
            atk = grid.base_stat(cid) * (1 + b.mains.count("atk%") * D(".432") + pct)
            atk += D("352.8") + flat4
            hp = grid.base_stat(cid, "hp") * (1 + hp4 + np * grid.PCT[0] + kp * grid.PCT[1])
            hp += head + nh * grid.HP[0] + kh * grid.HP[1]
            self.assertEqual((int(hp), int(atk)), (b.hp, b.atk))
            self.assertGreater(min(abs(float(atk) - x) for x in grid.attack_candidates(cid)), .001)
            rolls = {**grid._other_rolls(cid), "hp": nh, "hp%": np, "atk%": na}
            self.check_pieces(grid._allocate(rolls, b.mains[1:]), b.mains[1:], rolls)

    def test_six_four_star_pieces_fall_short(self):
        # Twice CR and CD have the same roll budget. Round both four-star
        # affix ceilings up, allowing the most favorable possible rolls.
        eva_cr, eva_cd = grid.CRIT_DISPLAY["1505"]
        minimum = (2 * eva_cr + eva_cd) / 1000
        max_crit = 2 * (.05 + .187) + .50 + .60 + .431305 + (6 * 7 - 1) * .051841
        self.assertLess(max_crit, minimum)
        # Four-star +12 Speed boots preclude a Speed substat there.
        max_speed = 101 * 1.06 + 9 + 3.2256 + 12 * 1.1 + 5 * 4 * 2
        self.assertLess(max_speed, grid.BUILDS["1502"].speed)


if __name__ == "__main__":
    unittest.main()
