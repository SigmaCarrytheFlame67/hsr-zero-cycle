"""Unit tests with a synthetic scheduler. No replay, clock or damage inputs."""

from copy import copy
from unittest import TestCase

import party_actions as pa
from party_actions import A, P, S, Y


class Host:
    hp = (1000.0,) * 4
    max_hp = (3000.0,) * 4
    defense = (1000, 1500, 3500, 1500)
    speed = (180, 200, 170, 160)
    active = -1
    bonus = False
    draws = (0.0,)
    events = ()
    packets = ()
    live = (0,)
    stop = 0

    def __init__(self):
        pa.init(self)

    def attack(self, i, kind, target=-1, **kw):
        self.packets += ((i, kind, target, kw),)
        if len(self.packets) == self.stop:
            self.live = ()
        return 1

    def targets(self):
        return self.live

    def advance(self, i, fraction):
        self.events += (("advance", i, fraction),)

    def pull_instant(self, fraction):
        self.events += (("pull", fraction),)

    def instant(self, fixed):
        self.events += (("instant", fixed),)

    def extra(self, i, kind="pearl"):
        self.events += (("extra", i) if kind == "pearl" else ("extra", i, kind),)

    def random(self):
        value = self.draws[0]
        self.draws = self.draws[1:] or (value,)
        return value

    def log(self, item):
        self.events += (("log", item),)

    def cleanse(self, i):
        self.events += (("cleanse", i),)


class PartyTests(TestCase):
    def test_legal_attacks_and_sp(self):
        h = Host()
        h.active = A
        h.live = (0, 1)
        self.assertEqual(
            set(pa.choices(h)),
            {(A, "basic", 0), (A, "basic", 1), (A, "skill", S), (A, "skill", P), (A, "skill", Y)},
        )
        h.sp = 0
        self.assertEqual(set(pa.choices(h)), {(A, "basic", 0), (A, "basic", 1)})
        with self.assertRaises(ValueError):
            pa.perform(h, (A, "skill", S))
        h.sp = 1
        pa.perform(h, (A, "skill", S))
        self.assertEqual(h.sp, 1)
        self.assertEqual(h.owner, S)
        self.assertTrue(h.echo)
        self.assertEqual(h.wish, 1)
        pa.start(h, S)
        self.assertEqual(h.wish, 2)
        self.assertEqual(h.dreamlit[S], 3)

    def test_energy_and_once_per_ult(self):
        h = Host()
        h.err = (1, 1.2, 1.3, 1)
        h.energy = (0, 180, 0, 0)
        h.ascend = 3
        pa.perform(h, (Y, "ult", -1))
        self.assertEqual(h.energy, (0, 18, 90, 0))
        self.assertEqual(h.points, 3 + 30 + 5 + 10)
        self.assertIn(("instant", 20), h.events)
        pa.hit(h, Y, 200)
        pa.perform(h, (Y, "ult", -1))
        self.assertEqual(h.energy[P], 90)
        self.assertEqual(h.points, 63)
        pa.hit(h, P, 0, 90)
        h.pearl_eagle = True
        pa.perform(h, (P, "ult", A))
        self.assertIn(("advance", P, 0.25), h.events)
        self.assertIn(("advance", A, 0.3), h.events)
        self.assertIn(("extra", A), h.events)
        h.wish = 9
        pa.perform(h, (A, "ult", -1))
        self.assertEqual(h.energy[P], 96.5)
        self.assertIn(("pull", 0.2), h.events)
        self.assertEqual(h.wish, 1)

    def test_temporary_punchline_and_cb(self):
        h = Host()
        h.bonus = True
        h.active = S
        h.ascend = 2
        pa.start(h, S, True)
        self.assertEqual((h.cb[S], h.points, h.mmr), (30, 63, 69))
        self.assertNotIn((S, "ult", -1), pa.choices(h))
        pa.end(h, S, True)
        self.assertEqual((h.cb[S], h.points, h.mmr), (3, 9, 69))
        pa.end(h, S)
        pa.end(h, S)
        self.assertEqual(h.cb[S], 0)

    def test_independent_banger_stacks(self):
        h = Host()
        pa.instant(h, 20)
        self.assertEqual(h.points, 3)
        self.assertEqual(h.cb, (20, 20, 40, 20))
        self.assertEqual(h.sp, 4)
        self.assertEqual(h.wish, 2)
        pa.end(h, S)
        pa.end(h, Y)
        pa.punch(h, 47)
        self.assertTrue(h.threshold)
        h.ascend = 3
        pa.instant(h)
        self.assertEqual(h.points, 5)
        self.assertFalse(h.threshold)
        self.assertEqual(h.cb, (70, 70, 75, 70))
        pa.end(h, S)
        pa.end(h, Y)
        self.assertEqual(h.cb, (50, 70, 75, 70))
        self.assertEqual(h.luck, 2)
        self.assertEqual(h.wish, 4)
        self.assertEqual(h.sp, 5)
        self.assertEqual(h.proc[S], 1)  # SW's unenhanced Instant never attacks

    def test_eba_carry_and_exit_once(self):
        h = Host()
        h.active = S
        h.mmr = 150
        pa.banger(h, S, 15)
        pa.perform(h, (S, "ult", -1))
        self.assertEqual(h.god, 3)
        self.assertEqual(set(pa.choices(h)), {(S, "eba", -1)})
        h.stop = 17
        pa.perform(h, (S, "eba", -1))
        self.assertTrue(h.resume_eba)
        self.assertEqual(h.god, 3)
        pa.end(h, S)
        self.assertEqual(h.cb_expiry[S], ((15, 2),))
        h.live = (0, 1)
        pa.resume(h)
        self.assertFalse(h.resume_eba)
        kinds = [p[1] for p in h.packets]
        self.assertEqual((kinds.count("sw_bounce"), kinds.count("sw_box")), (100, 3))
        self.assertEqual(kinds.count("sw_finisher"), 1)
        self.assertEqual(sum(p[3]["credit"] for p in h.packets), 2)
        self.assertEqual(h.god, 2)
        pa.perform(h, (S, "eba", -1))
        pa.perform(h, (S, "eba", -1))
        self.assertEqual((h.god, h.mmr), (0, 0))
        self.assertEqual(sum(p[3]["credit"] for p in h.packets), 4)
        self.assertEqual(h.sp, 3)

    def test_dreamlit_separate_sources_and_recipient_clocks(self):
        h = Host()
        pa.banger(h, A, 20)
        pa.perform(h, (A, "skill", S))
        h.energy = (0, 180, 180, 0)
        pa.perform(h, (P, "ult", S))
        pa.perform(h, (Y, "ult", -1))
        self.assertEqual(h.dreamlit, (3, 0, 0, 0))
        self.assertEqual(h.pearl_lit, h.dreamlit)
        pa.end(h, S, True)
        for _ in range(3):
            pa.end(h, Y)
        for timers in (h.dreamcd, h.pearl_cd, h.respen, h.certified):
            self.assertEqual(timers, (3, 0, 3, 3))
        pa.end(h, S)
        self.assertEqual(h.dreamlit, (2, 0, 0, 0))
        self.assertEqual(h.pearl_lit, h.dreamlit)

    def test_pearl_dreamlit_checks_before_ult_banger(self):
        for eagle in (False, True):
            h = Host()
            h.pearl_eagle = eagle
            h.pearl_dreamlit = True
            h.cb = pa.ZERO
            h.energy = (0, 0, 180, 0)
            pa.perform(h, (P, "ult", S))
            self.assertEqual(h.cb[P], 20)
            self.assertEqual(h.pearl_cd, pa.ZERO)
            self.assertEqual(h.pearl_lit[S], 0 if eagle else 3)

    def test_proc_rng_and_reset(self):
        h = Host()
        h.god = 3
        h.sp = 1
        self.assertEqual(pa.box_weights(h), (1, 10, 10))
        h.sp = 5
        h.mmr = 300
        self.assertEqual(pa.box_weights(h), (1, 0.001, 0.001))
        pa.banger(h, S, 20)
        h.draws = (0.0, 0.9, 0.1, 0.99)
        pa.perform(h, (Y, "skill", -1))
        self.assertEqual(h.box_rate, 0.2)
        pa.perform(h, (Y, "skill", -1))
        self.assertEqual(h.box_rate, 0.2)
        pa.perform(h, (Y, "skill", -1))
        self.assertAlmostEqual(h.box_rate, 0.04)
        pa.instant(h, 20)
        self.assertEqual(h.box_rate, 1.0)
        self.assertEqual(sum(p[1] == "sw_instant" for p in h.packets), 6)

    def test_shallow_clone_and_absorption(self):
        h = Host()
        q = copy(h)
        self.assertAlmostEqual(pa.protect(q, A, 1000), 280)
        self.assertAlmostEqual(q.cb[P], 17.9)
        self.assertEqual(h.cb[P], 20)
        self.assertAlmostEqual(pa.protect(q, A, 10000), 3420)
        pa.perform(q, (P, "eba", -1))
        self.assertEqual(q.learn, 1)
        self.assertEqual(h.learn, 2)
        self.assertGreater(q.hp[S], h.hp[S])
        self.assertEqual(sum(e[0] == "cleanse" for e in q.events), 4)
        self.assertEqual(h.events, ())

    def test_duration_clocks(self):
        h = Host()
        h.ascend = 1
        h.woe = h.pearldebuff = 2
        pa.start(h, A, True)
        pa.end(h, A, True)
        self.assertEqual(h.ascend, 1)
        pa.start(h, A)
        self.assertEqual(h.ascend, 0)
        pa.enemy_turn(h)
        self.assertEqual((h.woe, h.pearldebuff), (1, 1))
