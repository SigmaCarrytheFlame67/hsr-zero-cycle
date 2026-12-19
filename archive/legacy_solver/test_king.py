"""Synthetic callbacks and arbitrary phase starts. No replay fixtures."""
import copy
import math
import random
import unittest

import king


class Stub:
    def __init__(self, t=0):
        self.t = t
        self.rng = random.Random(47)
        self.hp = self.max_hp = (5000.,)*4
        self.hits, self.instants, self.kills = [], [], []
        self.pulls = self.turns = 0
        king.init(self)

    def hit(self, targets, energy, damage, label):
        self.hits.append((targets,energy,damage,label))

    def advance_all(self):
        self.pulls += 1

    def control(self, i):
        pass

    def enemy_turn(self):
        self.turns += 1

    def kill(self, energy):
        self.kills.append(energy)

    def instant(self, amount):
        self.instants.append(amount)

    def advance(self):
        self.t = king.next_av(self)
        king.act(self)

    def force_phase(self):
        king.deal(self,1e10)
        king.after_action(self)


class TestKing(unittest.TestCase):
    def test_opening_clocks_and_incoming(self):
        s = Stub(11.)
        self.assertEqual(len(king.active(s)),5)
        self.assertAlmostEqual(king.next_av(s)-11.,10000/(167*1.32))
        s.advance()
        self.assertEqual(set(s.hits[0][0]),set(range(4)))
        self.assertEqual(s.hits[0][1],5)
        s.advance()
        self.assertEqual([len(row[0]) for row in s.hits], [4,1,4])
        self.assertEqual(s.turns,1)
        self.assertAlmostEqual(s.t-11.,10000/(140*1.32))
        with self.assertRaises(ValueError):
            king.act(s)

    def test_add_death_and_replacement(self):
        s = Stub()
        for i in range(1,5):
            self.assertAlmostEqual(king.deal(s,1e10,i),king.ADD_HP)
            self.assertEqual(king.deal(s,1e10,i),0)
        self.assertEqual(s.kills,[5]*4)
        self.assertEqual(king.protect(s,0,50),0)
        self.assertEqual(s.king_times[king.ENSEMBLE],math.inf)
        s.advance()
        s.advance()
        self.assertEqual(len(king.active(s)),5)
        self.assertAlmostEqual(s.king_times[king.ENSEMBLE]-s.t,10000/(167*1.32))

    def test_deferred_transition_and_dice(self):
        s = Stub(17.)
        king.deal(s,1e10)
        self.assertEqual(s.phase,1)
        self.assertEqual(king.deal(s,1e10),0.)
        king.after_action(s)
        self.assertAlmostEqual(s.enemy[0],.9*king.HP[1])
        self.assertTrue(s.dice)
        for token in king.choices(s):
            other = copy.deepcopy(s)
            king.choose(other,token)
            self.assertFalse(other.dice)
        king.choose(s,"dice instant")
        self.assertEqual(s.instants,[20])
        self.assertEqual(king.deal(s,1e5),0)  # opponent's barrier
        s.advance()  # ensemble
        s.advance()  # setup
        before = len(king.choices(s))
        king.choose(s,king.choices(s)[0])
        self.assertEqual(len(king.choices(s)),before-1)
        while not s.dice:
            s.advance()
        self.assertIn("dice weaken",king.choices(s))
        king.choose(s,"dice shield")
        self.assertLess(king.protect(s,0,1000),1000)
        self.assertEqual(king.weaken(s),.3)

    def test_dynamic_entry_and_himeko(self):
        for t in (7.7, 114.9):
            s = Stub(t)
            s.force_phase()
            s.force_phase()
            self.assertAlmostEqual(king.next_av(s)-t,5000/(140*1.32))
            self.assertEqual(king.active(s),(0,1,2,3,4))
            self.assertEqual(s.himeko,30.)
            s.t += 50.
            for _ in range(15):
                king.attack(s)
            self.assertEqual(s.pulls,0)
            king.after_action(s)
            self.assertEqual(s.pulls,1)
            self.assertTrue(s.knocked)
            self.assertEqual(king.vulnerability(s),.3)
            hp = s.enemy[0]
            king.deal(s,100,2)
            self.assertEqual(s.enemy[:3],(hp-100,)*3)
            s.advance()
            self.assertFalse(s.knocked)
            self.assertEqual(king.active(s),(0,))

    def test_suppression_and_end(self):
        s = Stub()
        s.force_phase()
        s.force_phase()
        s.force_phase()
        self.assertTrue(s.vor_active)
        self.assertEqual(s.phase,3)
        self.assertAlmostEqual(s.debt,.325)
        self.assertAlmostEqual(s.enemy[0], king.HP[2]*.65*.675)
        self.assertEqual(king.remaining(s),s.enemy[0])
        other=copy.deepcopy(s)
        king.deal(s,100,elation=True)
        king.deal(other,100,elation=False)
        self.assertLess(king.remaining(s),king.remaining(other))
        for _ in range(4):
            if s.phase < 4:
                s.force_phase()
        self.assertGreaterEqual(s.debt+s.suppression,.8)
        self.assertEqual(s.phase,4)
        self.assertEqual(king.remaining(s),0)
        self.assertEqual(king.next_av(s),math.inf)

    def test_repeating_clocks(self):
        for phase in (1,2,3):
            s=Stub()
            for _ in range(phase-1):
                s.force_phase()
            for _ in range(40):
                if s.dice:
                    king.choose(s,king.choices(s)[0])
                self.assertGreaterEqual(king.next_av(s),s.t)
                s.advance()
            self.assertGreater(s.t,300)
