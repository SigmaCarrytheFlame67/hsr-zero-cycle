import unittest
from math import ceil, floor

from card_relics import displayed, lines, recover_piece
from moc_builds import H, T, W, CARDS, character, pieces, team
from moc_gear import CLOCKS, ENTRY_HP, HITS, candidates, countdowns, incoming
from relic_builds import CR, DEF, ERR, SPD


class Cards(unittest.TestCase):
    def test_round_trip(self):
        for i, unit in enumerate(team()):
            gear = pieces(i).validate()
            self.assertFalse(unit.auto_spd)
            for piece, card in zip(gear.pieces, CARDS[i], strict=True):
                self.assertEqual(card, {l.stat: displayed(l.stat, l.value) for l in piece.lines})
        self.assertEqual([p.initial for p in pieces(H).pieces], [3, 3, 3, 4, 3, 3])

    def test_panels(self):
        self.assertEqual([(int(u.hp), int(u.atk), int(u.defense), round(u.panel_spd, 3))
                          for u in team()], [
            (2711, 4052, 1024, 104.900), (3639, 2125, 930, 176.532),
            (3904, 1534, 1352, 159.932), (3069, 2506, 1027, 182.852)])
        self.assertEqual(character(W).planar_id, "mixed")
        self.assertAlmostEqual(character(W).err, 1.194394)
        self.assertAlmostEqual(character(W).ehr, .52624)
        self.assertAlmostEqual(character(H).cr, .898)
        self.assertEqual(max(l.value for l in lines(SPD)), 15.6)

    def test_impossible_card(self):
        self.assertFalse(list(recover_piece(5, ERR, {**CARDS[W][5], SPD: 15.7})))
        self.assertFalse(list(recover_piece(3, SPD, CARDS[W][5])))
        with self.assertRaisesRegex(ValueError, "distinct"):
            list(recover_piece(5, ERR, [(CR, 3.2)] * 4))

    def test_single_piece_constraint(self):
        early = list(candidates())
        self.assertEqual(len(early), 4)
        self.assertEqual({(c.slot, round(c.spd, 3)) for c in early}, {(1, 180.852)})
        final, = candidates(len(CLOCKS), len(HITS))
        self.assertIn(final, early)
        self.assertEqual({l.stat: round(l.value, 5) for l in final.lines},
                         {SPD: 4.3, DEF: .1026})
        self.assertAlmostEqual(final.defense, character(T, alternate=True).defense)

    def test_card_and_example_are_separate(self):
        card, example = team(), team(alternate=True)
        self.assertEqual(len([1 for a, b in zip(pieces(T).pieces, pieces(T, alternate=True).pieces)
                              if a != b]), 1)
        self.assertEqual(floor(example[T].hp), ENTRY_HP)
        self.assertEqual(floor(card[T].hp), 3069)
        self.assertEqual(list(map(ceil, countdowns(card))),
                         [55, 13, 2, 85, 46, 5, 9, 3, 39, 8, 6, 18, 25])
        self.assertEqual(list(map(ceil, countdowns(example))), [c[1] for c in CLOCKS])
        self.assertEqual(list(map(floor, incoming(example[T].hp, example[T].defense))),
                         [h[-1] for h in HITS])
