"""4.7 striker tests, including rank changes that alter a legal rotation."""
import unittest
from unittest.mock import patch

from kits.strikers import Acheron, KITS
from kits.testing import make_sim
from pommy import BOSS_HP
from skill_data import attack_info, skill_level


def battle(cid, e=0, *partners, tech=False):
    team = (*partners, "1001", "1002", "1003")[:3]
    return make_sim(cid, eidolon=e, allies=team, tech=tech)


def start(s, actor=0, *, extra=False, kind=""):
    s.emit("turn_start", actor=actor, extra=extra, kind=kind)


def end(s, actor=0, *, extra=False, kind=""):
    s.emit("turn_end", actor=actor, extra=extra, kind=kind)


def use(s, actor, kind, arg=-10):
    """Dispatch a single ability with hooks, holding the queue for inspection."""
    kit = s.kits[actor]
    s.emit("before_action", actor=actor, kind=kind, arg=arg)
    if kind == "ult":
        s.emit("before_ultimate", actor=actor, arg=arg)
        kit.ult(s, arg)
    else:
        kit.act(s, kind, arg)
    s.emit("after_action", actor=actor, kind=kind, arg=arg)


def hits(spy, target="boss"):
    return [c for c in spy.call_args_list if c.args[1] == target]


def total(spy, target="boss"):
    return sum(c.args[2] for c in hits(spy, target))


def resolve(s, owner, key):
    name = next(x for x in s.inserts.abilities if x.startswith(f"kit:{owner}:") and x.endswith(":" + key))
    s.inserts.abilities.remove(name)
    _, slot, arg, name = name.split(":", 3)
    s.kits[int(slot)].resolve(s, name, int(arg))


class RankTests(unittest.TestCase):
    def test_versions_and_rank_breakpoints(self):
        # Basic, Skill, Ultimate, Talent levels after E3. All are capped
        # at 7/12/12/12 after E5, including multi-ability skill trees.
        e3 = {"1308": (7, 10, 12, 10), "1015": (7, 12, 10, 10),
              "1504": (7, 10, 12, 10), "1213": (7, 12, 10, 10),
              "1509": (7, 12, 10, 10), "1508": (7, 12, 10, 10),
              "1014": (7, 10, 12, 10), "1102": (6, 12, 10, 12)}
        self.assertEqual(set(KITS), set(e3))
        for cid in KITS:
            for e in range(7):
                with self.subTest(cid=cid, e=e):
                    want = (6, 10, 10, 10) if e < 3 else e3[cid] if e < 5 else (7, 12, 12, 12)
                    self.assertEqual(tuple(skill_level(cid, e, i) for i in (1, 2, 3, 4)), want)
                    s = battle(cid, e)
                    k = s.kits[0]
                    self.assertEqual(k.e, e)
                    self.assertTrue(k.actions(s))
                    self.assertTrue(k.ult_targets(s))
                    self.assertTrue(all(k.trace(i) > 0 for i in (101, 102, 103)))
                    # Exercise all variants, without counting an Ult twice.
                    for kind, _, arg in k.actions(s):
                        if arg not in (-10, -1):
                            continue
                        branch = s.clone()
                        use(branch, 0, kind, arg)
                        self.assertGreaterEqual(branch.sp, 0)
                    s.energy[0] = s.units[0].max_energy
                    use(s, 0, "ult")
                    self.assertGreaterEqual(s.energy[0], 0)

    def test_collaboration_tables(self):
        for cid, want, e6 in (("1014", (5, 60, 120, 0), (.2, 3, 300, 200)),
                              ("1015", (5, 90, 0, 0), (1, .2)),
                              ("1508", (5, 90, 60, 0), (.2, 24)),
                              ("1509", (5, 6, 120, 0), (.8, .2, 3, 1))):
            with self.subTest(cid=cid):
                self.assertEqual(attack_info(cid, 0, 3), want)
                k = KITS[cid](0, cid, 6)
                self.assertEqual(tuple(k.rank(6, i) for i in range(len(e6))), e6)


class AcheronTests(unittest.TestCase):
    def test_ordinary_energy_rejected_and_knots_once_per_ability(self):
        s = battle("1308", 2, "1006")
        k = s.kits[0]
        self.assertEqual((s.energy[0], k.knots, k.abyss), (5, {-10: 5}, 1.6))
        s.gain_energy(0, 50, fixed=30)
        self.assertEqual(s.energy[0], 5)
        start(s)
        self.assertEqual(s.energy[0], 6)
        s.emit("before_action", actor=1, kind="skill", arg=-11)
        for t in [s.adds[0], "boss", s.adds[1]]:
            s.apply_debuff(1, t, "Test", 2, float("inf"))
        self.assertEqual((s.energy[0], k.knots), (7, {-10: 7}))
        use(s, 0, "skill", -11)
        self.assertEqual((s.energy[0], k.knots[-11]), (8, 1))
        s.adds[0].dead = True
        s.emit("kill", actor=1, target=s.adds[0])
        self.assertEqual(k.knots, {-10: 8})
        k.activate_ultimate(s)
        self.assertTrue(k.ult_ready(s))
        self.assertEqual(k.knots, {-10: 9})

    def test_rainblade_toughness_bonus_and_overflow(self):
        s = battle("1308", 0, tech=True)
        s.adds = []
        k = s.kits[0]
        self.assertEqual((s.energy[0], k.reserve), (5, 1))
        k.activate_ultimate(s)
        for _ in range(3):
            use(s, 0, "skill")
        self.assertEqual((s.energy[0], k.reserve), (9, 3))
        before = s.boss_tough
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "ult")
        self.assertEqual(len(hits(spy)), 17)
        self.assertAlmostEqual(total(spy), 3 * (.24 + .60) + 1.20 + 6 * .25)
        self.assertAlmostEqual(before - s.boss_tough, 35)
        self.assertEqual((s.energy[0], k.knots, k.reserve, k.thunder), (3, {-10: 3}, 0, 3))

    def test_target_branching_and_e6(self):
        s = battle("1308", 6)
        k = s.kits[0]
        self.assertEqual(k.abyss, 1.)
        s.all_targets = True
        self.assertEqual(len(k.ult_targets(s)), 27)
        chosen = Acheron.pack_rainblades(-11, -12, -10)
        self.assertEqual(k._aims(chosen), (-11, -12, -10))
        self.assertIn(chosen, k.ult_targets(s))
        self.assertIn("King", k.label(s, "ult", chosen))
        self.assertAlmostEqual(k.stats(s, 1, "boss", "ult")["vuln"], .08)
        self.assertEqual(k.stats(s, 0, "boss", "skill")["crit"], .18)
        self.assertEqual(k.stats(s, 0, "boss", "skill")["pen"], .2)
        s.adds = []
        before = s.boss_tough
        use(s, 0, "basic")
        self.assertAlmostEqual(before - s.boss_tough, 10)


class LunaeTests(unittest.TestCase):
    def test_four_legal_spends_and_damage_splits(self):
        for level, energy, center, splash, hits_expected in (
                (0, 20, 1., 0., 2), (1, 30, 2.6, 0., 3),
                (2, 35, 3.8, .60, 5), (3, 40, 5., 1.8, 7)):
            with self.subTest(level=level):
                s = battle("1213")
                k = s.kits[0]
                self.assertAlmostEqual(s.energy[0], 85)
                self.assertEqual(k.stats(s, 0, "boss", "basic")["cc_res"], .35)
                s.energy[0] = 0.
                with patch.object(k, "hit", wraps=k.hit) as spy:
                    k.act(s, k._BASICS[level], -10)
                self.assertEqual(len(hits(spy)), hits_expected)
                self.assertAlmostEqual(total(spy), center)
                self.assertAlmostEqual(total(spy, s.adds[0]), splash)
                self.assertAlmostEqual(s.energy[0], energy)
                self.assertEqual(s.sp, 4 if level == 0 else 3 - level)
                self.assertEqual(k.heart, min(6, hits_expected))

    def test_heart_outroar_squama_advance_and_pen(self):
        s = battle("1213", 6, "1508")
        k, rin = s.kits[:2]
        s.gauge[0] = 10000
        use(s, 0, "ult")
        self.assertEqual((s.gauge[0], k.squama), (0, 3))
        s.sp = 0
        self.assertIn(("basic3", 0, -10), k.actions(s))
        for _ in range(4):
            s.emit("after_action", actor=1, kind="ult", arg=-10)
        self.assertEqual(k.pen, 3)
        start(s)
        before = rin.gems
        with patch.object(k, "hit", wraps=k.hit) as spy:
            k.act(s, "basic3", -10)
        self.assertAlmostEqual(total(spy), 5.5)
        self.assertAlmostEqual(hits(spy)[0].kwargs["mods"]["pen"], .6)
        self.assertEqual((s.sp, k.squama, rin.gems - before, k.pen), (0, 0, 3, 0))
        self.assertEqual((k.heart, k.outroar), (10, 4))
        self.assertAlmostEqual(k.stats(s, 0, "boss", "basic")["cd"], .24 + .132 * 4)
        end(s)
        self.assertEqual((k.heart, k.outroar), (0, 4))
        start(s)
        end(s)
        self.assertEqual(k.outroar, 0)


class FateTests(unittest.TestCase):
    def test_saber_mana_threshold_consumption_and_overflow(self):
        s = battle("1014", tech=True)
        k = s.kits[0]
        self.assertEqual((k.cores, s.energy[0]), (3, 216))
        s.gain_energy(0, fixed=89)
        self.assertTrue(k.mana_burst)
        s.gain_energy(0, fixed=1)
        self.assertEqual((k.mana_burst, s.gauge[0], s.sp), (False, 0, 4))
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "skill")
        self.assertAlmostEqual(total(spy), 1.50 + 3 * .14)
        self.assertAlmostEqual(total(spy, s.adds[0]), .75 + 3 * .14)
        self.assertEqual((s.energy[0], k.cores), (360, 0))
        s.gain_energy(0, fixed=130)
        self.assertEqual(k.overflow, 120)
        s.adds = []
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "ult")
        self.assertAlmostEqual(total(spy), 2.80 + 10 * 1.10)
        self.assertAlmostEqual(sum(c.kwargs["tough"] for c in hits(spy)), 60)
        self.assertEqual((k.overflow, s.energy[0], k.cores), (0, 125, 3))
        self.assertEqual(k.actions(s), [("basic", 0, -1)])
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "basic", -1)
        self.assertAlmostEqual(total(spy), 1.50 + 2.20)
        self.assertEqual((s.energy[0], k.cores, k.enhanced, k.mana_burst), (155, 5, False, True))

    def test_saber_e6_refund_on_first_and_fourth_and_unboosted_skill(self):
        s = battle("1014", 6)
        k = s.kits[0]
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "skill")
        self.assertAlmostEqual(total(spy), 1.65)
        self.assertEqual(k.cores, 5)  # 1 at entry, 3 before the hit, 1 from E1
        for n, energy in enumerate((305, 5, 5, 305)):
            s.energy[0] = 360
            use(s, 0, "ult")
            self.assertEqual(s.energy[0], energy)
            self.assertAlmostEqual(k.stats(s, 0, "boss", "ult")["pen"], .28 + .04 * min(3, n + 1))
        self.assertAlmostEqual(k.stats(s, 0, "boss", "ult")["ignore"], .15)
        s.gain_energy(0, fixed=400)
        self.assertEqual(k.overflow, 200)

    def test_gilgamesh_interest_and_energy_cost_differ_from_action_count(self):
        s = battle("1509", 6, "1014", "1308")
        k = s.kits[0]
        self.assertEqual(k.interest, 5)
        self.assertEqual(k.actions(s), [("basic", 0, -10)])
        self.assertAlmostEqual(s.live_stat(0, "energy_regen"), 1.2)
        self.assertAlmostEqual(k.stats(s, 1, None, "panel")["atk"], 1.2)
        s.energy[0] = 0
        use(s, 1, "ult")
        self.assertEqual((k.interest, k.golden, s.energy[0]), (8, 1, 108))
        use(s, 2, "ult")
        self.assertEqual((k.interest, k.golden, s.energy[0]), (11, 2, 108))
        self.assertTrue(k.piqued)
        s.sp = 0
        self.assertIn(("skill", 0, -10), k.actions(s))
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "skill")
        self.assertAlmostEqual(total(spy), 4.08)
        self.assertAlmostEqual(total(spy, s.adds[0]), 2.04)
        self.assertEqual((s.sp, k.interest, s.energy[0]), (0, 0, 184))
        self.assertTrue(k.piqued)
        self.assertAlmostEqual(k.stats(s, 1, "boss", "ult")["ignore"], .33)
        s.adds = []
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "ult")
        self.assertAlmostEqual(total(spy), 4.4 + 10 * (1.1 + .8))
        self.assertEqual((k.interest, k.golden, s.energy[0]), (7, 0, 6))

    def test_eighth_attack_fires_dual_kings_in_timestamp_order(self):
        s = battle("1509", 5, "1014")
        s.adds = []
        gil, saber = s.kits[:2]
        s.energy[1] = 0
        for j in range(7):
            s.emit("attack", actor=j % 2, targets=["boss"], tag="basic", spent_sp=False, elation=False)
        self.assertFalse(gil.joint_pending)
        s.emit("attack", actor=1, targets=["boss"], tag="skill", spent_sp=True, elation=False)
        self.assertTrue(gil.joint_pending)
        with patch.object(gil, "hit", wraps=gil.hit) as spy:
            resolve(s, 0, "permission")
        packets = hits(spy)
        self.assertEqual([c.kwargs.get("actor", 0) for c in packets], [1, 0, 0, 0, 0])
        self.assertAlmostEqual(packets[0].args[2], 6.6)
        self.assertAlmostEqual(total(spy), 6.6 + 4.4)
        self.assertEqual((gil.tally, gil.joint_pending, s.energy[1]), (0, False, 120))
        self.assertAlmostEqual(saber.next_ult, 2.16)
        use(s, 1, "ult")
        self.assertEqual(saber.next_ult, 1.)

    def test_archer_circuit_e1_e6_cost_refund_and_stop(self):
        s = battle("1015", 6)
        k = s.kits[0]
        self.assertEqual(s.sp_cap, 7)
        s.sp = 6
        start(s)
        self.assertEqual(s.sp, 7)
        for i, remaining in enumerate((5, 3, 3, 1)):
            use(s, 0, "skill")
            self.assertEqual(s.sp, remaining)
            if i < 3:
                self.assertIn(("end", 0, -1), k.actions(s))
                self.assertNotIn(("basic", 0, -10), k.actions(s))
                self.assertAlmostEqual(k.stats(s, 0, "boss", "skill")["dmg"], i * 1.08)
        self.assertEqual(k.casts, 0)
        self.assertNotIn(("skill", 0, -10), k.actions(s))
        s.spend_sp(1, 8)
        self.assertAlmostEqual(k.stats(s, 0, "boss", "skill")["cd"], 1.20)
        use(s, 0, "skill")
        use(s, 0, "end", -1)
        self.assertEqual(k.casts, 0)

    def test_archer_quantum_implant_and_charge_cap(self):
        s = battle("1015", 6, tech=True)
        k = s.kits[0]
        self.assertEqual(k.charges, 2)
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "ult", -11)
        target = s.adds[0]
        self.assertAlmostEqual(total(spy, target), 10.80)
        self.assertEqual(k.charges, 4)
        self.assertTrue(s.has_weakness(target, "Quantum"))
        self.assertAlmostEqual(k.stats(s, 0, target, "ult")["pen"], .20)
        self.assertAlmostEqual(k.stats(s, 0, target, "ult")["dmg"], 1.50)
        s.enemy_end(target)
        s.enemy_end(target)
        self.assertFalse(s.has_weakness(target, "Quantum"))

    def test_archer_rin_joint_reopens_circuit_and_rin_turn_resets(self):
        s = battle("1015", 0, "1508")
        s.adds = []
        archer, rin = s.kits[:2]
        self.assertEqual(s.sp_cap, 9)
        self.assertEqual(rin.gems, 20)
        start(s)
        use(s, 0, "skill")
        self.assertEqual((rin.joint_pending, s.sp, s.next_segment), (True, 1, "circuit"))
        with patch.object(rin, "hit", wraps=rin.hit) as spy:
            resolve(s, 1, "freeform")
        self.assertEqual([c.kwargs.get("actor", 1) for c in hits(spy)], [0] * 4 + [1] * 5)
        self.assertAlmostEqual(total(spy), 6.)
        self.assertEqual((s.sp, rin.gems, rin.joint_used), (5, 26, True))
        self.assertEqual(archer.charges, 1)
        resolve(s, 0, "mind_eye")
        self.assertEqual((s.sp, rin.gems, archer.charges), (6, 27, 0))
        self.assertIn(("skill", 0, -10), archer.actions(s))
        end(s, 0)
        self.assertTrue(rin.joint_used)
        start(s, 1)
        end(s, 1)
        self.assertFalse(rin.joint_used)

    def test_rin_shadow_bypasses_conversion_and_stack_clamp(self):
        s = battle("1508", 6)
        k = s.kits[0]
        self.assertEqual((s.sp_cap, k.gems), (7, 20))
        s.adds = []
        s.sp = 7
        s.spend_sp(1, 2)  # attempted even when SP is full
        self.assertEqual(k.gems, 22)
        use(s, 0, "skill", -1)
        self.assertEqual((s.sp, k.gems, k.shadow, k.last_bounces), (2, 1, 36, 12))
        self.assertAlmostEqual(k.stats(s, 0, None, "skill")["cd"], 1.54)
        self.assertAlmostEqual(k.stats(s, 0, None, "skill")["dmg"], .30)
        self.assertAlmostEqual(k.stats(s, 1, None, "skill")["final"], .30)
        s.sp = 6
        use(s, 0, "skill", -1)
        self.assertEqual((s.sp, k.gems, k.shadow, k.last_bounces), (6, 1, 0, 12))
        use(s, 0, "ult")
        self.assertEqual((s.sp, k.gems), (7, 38))
        self.assertEqual(s.inserts.count("kit_extra:rin"), 1)
        self.assertAlmostEqual(k.stats(s, 1, "boss", "skill")["vuln"], .22)
        k.gems = 150
        s.sp = 0
        use(s, 0, "skill", -1)
        self.assertEqual((k.last_bounces, k.gems, k.shadow), (33, 51, 99))


class HuntTests(unittest.TestCase):
    def test_ashveil_repeat_bait_refund_and_empty_charge_energy(self):
        s = battle("1504")
        k = s.kits[0]
        self.assertEqual((k.bait, k.charges), (-10, 2))
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "skill")
        self.assertEqual(s.sp, 3)
        self.assertAlmostEqual(total(spy), 3.)
        use(s, 0, "skill", -11)
        self.assertEqual((k.bait, s.sp, k.gluttony), (-11, 2, 2))
        self.assertEqual(k.stats(s, 1, "boss", "skill")["ignore"], .4)
        self.assertAlmostEqual(k.stats(s, 1, "boss", "fua")["cd"], 1.20)
        k.charges = 0
        s.energy[0] = 0
        s.emit("attack", actor=1, targets=[s.adds[0]], tag="skill", spent_sp=True, elation=False)
        self.assertEqual(s.energy[0], 8)
        self.assertFalse(k.pending)
        k.charges = 1
        s.emit("attack", actor=1, targets=[s.adds[0]], tag="skill", spent_sp=True, elation=False)
        resolve(s, 0, "rancor")
        self.assertEqual((s.energy[0], k.gluttony, k.charges), (21, 4, 0))

    def test_ashveil_gluttony_is_spent_before_each_ten_hit_packet(self):
        s = battle("1504", 6)
        s.adds = []
        k = s.kits[0]
        k._eat(14)
        with patch.object(k, "hit", wraps=k.hit) as spy:
            use(s, 0, "ult")
        self.assertEqual(len(hits(spy)), 20)
        self.assertEqual((k.gluttony, k.charges), (16, 3))
        self.assertAlmostEqual(k.stats(s, 0, "boss", "ult")["atk"], .40)
        seen = []
        real = k.hit

        def packet(*args, **kw):
            seen.append(k.gluttony)
            return real(*args, **kw)

        with patch.object(k, "hit", side_effect=packet) as spy:
            resolve(s, 0, "banquet")
        self.assertEqual(seen, [g for g in (16, 12, 8, 4, 0) for _ in range(10)])
        self.assertAlmostEqual(total(spy), 5 * 2.2)
        self.assertEqual((k.gluttony, k.charges, s.energy[0]), (7, 3, 10))
        self.assertAlmostEqual(k.stats(s, 2, "boss", "skill")["pen"], .20)
        self.assertAlmostEqual(k.stats(s, 2, "boss", "skill")["vuln"], .24)
        s.boss_hp = BOSS_HP[1] / 2
        self.assertAlmostEqual(k.stats(s, 2, "boss", "skill")["vuln"], .36)

    def test_ashveil_killing_blow_enables_one_more_packet(self):
        s = battle("1504", 2)
        k = s.kits[0]
        k.bait = -11
        s.adds[0].hp = 1
        k.gluttony = 3
        with patch.object(k, "hit", wraps=k.hit) as spy:
            k.resolve(s, "banquet", -1)
        self.assertTrue(s.adds[0].dead)
        self.assertEqual(k.bait, -12)
        self.assertEqual(len(hits(spy, s.adds[1])), 10)
        self.assertEqual(k.gluttony, 3)  # +1 kill, -4 additional, +2 finish, +1 refund

    def test_novaflare_seele_extra_turn_does_not_refresh_itself(self):
        s = battle("1102", 4)
        k = s.kits[0]
        self.assertEqual(k.p(2), 3.96)
        s.energy[0] = 0.
        start(s)
        s.adds[0].hp = 1
        use(s, 0, "skill", -11)
        self.assertEqual((k.amp > 0, k.nightshade, k.haste), (True, 1, 1))
        self.assertEqual(s.inserts.count("kit_extra:resurgence"), 1)
        self.assertEqual(s.energy[0], 55)  # 30 + 10 Ranger + E4 15
        self.assertAlmostEqual(k.stats(s, 0, "boss", "skill")["pen"], .25)
        end(s)
        start(s, extra=True, kind="resurgence")
        s.adds[1].corrupted = False
        s.adds[1].hp = 1
        use(s, 0, "skill", -12)
        self.assertEqual(s.inserts.count("kit_extra:resurgence"), 1)
        self.assertEqual(k.haste, 2)
        before = k.haste_turns
        end(s, extra=True, kind="resurgence")
        self.assertEqual(k.haste_turns, before)

    def test_seele_automatic_skill_is_free_and_retargets(self):
        s = battle("1102", 1)
        k = s.kits[0]
        s.adds[1].hp *= .5
        s.emit("attack", actor=1, targets=[s.adds[1]], tag="basic", spent_sp=False, elation=False)
        self.assertTrue(k.auto_pending)
        s.adds[1].dead = True
        s.adds[0].hp *= .75
        prior = s.energy[0]
        with patch.object(k, "hit", wraps=k.hit) as spy:
            self.assertEqual(s.inserts.actions[0], ("kit_auto:sheathed_blade", 0, -12))
            s._insert_action(s.inserts.actions.pop(0))
        self.assertAlmostEqual(total(spy, s.adds[0]), 3.6)
        self.assertEqual((s.energy[0], s.sp, k.auto_ready), (prior, 3, False))
        self.assertEqual(k.stats(s, 0, s.adds[0], "skill")["ignore"], .20)
        start(s)
        self.assertTrue(k.auto_ready)
        s.gauge[0] = 10000
        use(s, 0, "basic")
        self.assertAlmostEqual(s.gauge[0], 8000)

    def test_seele_e6_true_damage_is_not_rescaled_and_mark_grants_turn(self):
        s = battle("1102", 6)
        k = s.kits[0]
        before = s.boss_hp
        use(s, 0, "ult")
        actual = before - s.boss_hp
        self.assertAlmostEqual(k.marks[-10], actual * .30)
        before = s.boss_hp
        s.emit("attack", actor=1, targets=["boss"], tag="basic", spent_sp=False, elation=False)
        self.assertAlmostEqual(before - s.boss_hp, actual * .30)
        use(s, 0, "ult", -11)
        s.emit("kill", actor=1, target=s.adds[0])
        self.assertEqual(s.inserts.count("kit_extra:resurgence"), 1)
        for _ in range(3):
            s.enemy_end("boss")
        before = s.boss_hp
        s.emit("attack", actor=1, targets=["boss"], tag="basic", spent_sp=False, elation=False)
        self.assertEqual(before, s.boss_hp)

    def test_clone_keeps_actor_buffs_and_marks_local(self):
        s = battle("1508", 4, "1015", "1308", "1102")
        b = s.clone()
        b.spend_sp(0, -1)
        b.kits[2].activate_ultimate(b)
        b.kits[3].marks[-10] = 123
        b.kits[1].charges = 0
        self.assertEqual((s.kits[0].buff_stacks[0], s.kits[1].charges), (0, 1))
        self.assertEqual((s.kits[2].knots, s.kits[3].marks), ({-10: 5}, {}))


class LiveDispatchTests(unittest.TestCase):
    def test_all_56_normal_turn_and_ultimate_routes(self):
        # Drive the actual decision API. A 100% advance isolates the first
        # action at AV 0 without simulating any enemy attack or kill credit.
        for cid in KITS:
            for e in range(7):
                with self.subTest(cid=cid, e=e):
                    s = battle(cid, e, tech=True)
                    s._adv_gauge(0, 10000)
                    s.settle(1.)
                    choices = [a for a in s.legal_actions() if a[1] == 0]
                    self.assertTrue(choices)
                    chosen = next((a for a in choices if a[0] in ("skill", "basic3")), choices[0])
                    s.step(chosen)
                    if cid == "1308":
                        s.kits[0].activate_ultimate(s)
                    else:
                        s.energy[0] = s.units[0].max_energy
                    s.settle(1.)
                    ult = next(a for a in s.legal_actions() if a[:2] == ("ult", 0))
                    before = s.boss_hp
                    s.step(ult)
                    s.settle(1.)
                    self.assertLess(s.boss_hp, before)
                    self.assertGreaterEqual(s.sp, 0)
                    self.assertLessEqual(s.sp, s.sp_cap)
                    self.assertLessEqual(s.energy[0], s.units[0].max_energy)
                    self.assertEqual(s.kits[0].e, e)

    def test_joint_refund_arrives_before_archer_continues(self):
        s = battle("1015", 0, "1508")
        s._adv_gauge(0, 10000)
        s.settle(1.)
        s.step(("skill", 0, -10))
        self.assertEqual(s.sp, 1)
        s.settle(1.)
        self.assertEqual((s.av, s.sp, s.active_unit), (0, 6, 0))
        self.assertIn(("end", 0, -1), s.legal_actions())
        self.assertIn(("skill", 0, -10), s.legal_actions())
        self.assertNotIn(("basic", 0, -10), s.legal_actions())
        s.step(("end", 0, -1))
        self.assertEqual(s.kits[0].casts, 0)

    def test_seele_auto_is_an_action_behind_committed_ult(self):
        s = battle("1102")
        s.energy[1] = s.units[1].max_energy
        s.inserts.enqueue(("ult", 1, 1))
        s.adds[0].hp *= .45
        s.emit("attack", actor=2, targets=[s.adds[0]], tag="basic", spent_sp=False, elation=False)
        self.assertEqual(s.inserts.actions[:2], [("ult", 1, 1), ("kit_auto:sheathed_blade", 0, -11)])
        self.assertFalse(s.inserts.abilities)
        prior = s.energy[0]
        s.settle(1.)
        self.assertEqual((s.kits[0].auto_ready, s.energy[0], s.sp), (False, prior, 3))


if __name__ == "__main__":
    unittest.main()
