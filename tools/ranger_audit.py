"""Audit the Ranger HP bars and bounce allocations in BV1ThsT6aE5P.

Run python tools/ranger_audit.py from the project root. The input is the
action order, builds and observed enemies at each action. Damage tables
are constructed before filtering on the counters. Max HP is never inferred
from damage, the green number or the length of the health bar.

Pinned sources at https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25
ExcelOutput names and Config line references are given below. The tools
imported here cite the sources for stats, Instant splits and resource flow.
This is an independent, encounter-specific cross-check of the simulator.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import combinations_with_replacement, product
from math import floor
from typing import Iterator, NamedTuple

if __package__:
    from . import aha_audit as aha, fox_audit as fox, instant_audit as ia, panel_grid, yao_audit
else:
    import aha_audit as aha, fox_audit as fox, instant_audit as ia, panel_grid, yao_audit


K, P, I, Q, F = ia.K, ia.P, ia.I, ia.Q, ia.F
RANGERS = P, I, Q, F
# MonsterTemplateConfig 5013072/62/42/52, HardLevelGroup 1 Lv90,
# EliteGroup 92. Ranger Skill05 strips 30% Max HP after the field falls.
HP = {t: (6045 if t in (P, F) else 5115) * 236.53471 * 2.2 for t in RANGERS}
FIELD_LOSS = .30
# StageInvasionConfig 379–402. Stage 420564 gives Fire [1,0], Physical
# [0,1] and Quantum [] (only summoned once). StageMonsterInvasionParam
# 43–61, ID 3 single-phase form. The 1.44 multi-phase case is unused.
CORRUPTED = {1: (F,), 2: (P, Q)}
GATE, REFILL, NORMAL_DRAIN, ELATION_DRAIN = .60, .80, 1., 3.
# Avatar_Nihilux_10_Ability 4532–4661, 5202–5272 and 151131. Assume
# each actual HP lost to a TeamLight attack is eligible, including True
# damage, excluding BattleEvent attacks and the Ranger's own field loss.
AHA_DEBT = .25
FIRST_DEBT = (1 - FIELD_LOSS) * AHA_DEBT


def purple(target: str, debt: float = FIRST_DEBT) -> float:
    """Effective HP following the first lock, once the whole attack ends.

    Config/ConfigGlobalModifier/GlobalModifier_Common_Gluttony.json
    12776–12802, 13940–14308, 16180–16426. The displayed heal is REFILL
    times the old Max HP. No overkill from the previous attack carries.
    """
    return HP[target] * REFILL * (1 - debt)


class Hit(NamedTuple):
    regular: float
    elation: float

    @property
    def damage(self) -> float:
        return self.regular + self.elation

    @property
    def drain(self) -> float:
        # GlobalModifier_Common_Gluttony 12919–13156. Only after refill.
        return self.regular * (1 + NORMAL_DRAIN) + self.elation * (1 + ELATION_DRAIN)


@lru_cache(maxsize=1)
def attack() -> float:
    """Use the fewest-roll solution to the panel, before looking at damage."""
    variants = panel_grid.attack_grid("1505")
    fewest = min(x.flat_rolls + x.pct_rolls for x in variants)
    choice, = [x for x in variants if x.flat_rolls + x.pct_rolls == fewest]
    return float(choice.value) + yao_audit.BIG_HELP_ATK


@lru_cache(maxsize=1)
def flow() -> dict[str, float]:
    # Conditional on the reference ledger, including its kill credits.
    # This tests joint consistency. It is not an independent Energy proof.
    return {r.time: float(r.cb_flow) for r in fox.Ledger().run()}


# Four Eva Ultimates on exposed Rangers, numbered across both phases.
TARGETS = {2: (K, F), 5: (K, P, I, Q, F), 6: (K, P, Q), 7: (K, P)}
PRE_ULT = {2: "1:10", 5: "2:26", 6: "2:43", 7: "2:52"}


def ult_cb(n: int) -> int:
    # 150503 SPBase, before the 10 Energy per kill and Aha E2 refund.
    return max(480, floor(flow()[PRE_ULT[n]] + float(5 * fox.ERR)))


def unit(profile: ia.Profile, cb: int, yao_cb: int, pen: float,
         scale: float, taken: float, *, skill: bool = False, early: bool = False,
         boost: float = 1.5, boon_mult: float = .28) -> tuple[Hit, float]:
    """Per 100% regular/Elation coefficient and per Great Boon attempt.

    'taken' is the common target vulnerability. Ruinous Embers adds .25
    only to Skill damage. Elation gets .15 and, after the Instant, three
    Mushy S5 effects. The 50% stage boost applies only to Skill and Ult.
    """
    defense = 1 / (1 + 1.1 * (1 - (profile.def_ignore - .20)))  # no Yao E1 on regular
    reg = attack() * (1 + profile.crit_dmg) * boost * scale * pen * defense
    reg *= taken + (.25 if skill else 0)
    factor = scale * pen * (taken + .15 + (0 if early else .30))
    el = ia.elation_hit(profile, factor, 1., cb)
    yao = ia.profile(ia.cast_inputs()[1], ia.YAO)
    boon = ia.elation_hit(profile, factor, boon_mult, yao_cb, elation_floor=yao.elation)
    return Hit(reg, el), boon


@lru_cache(maxsize=None)
def exposed(n: int, t: str, *, followup: bool = False) -> tuple[Hit, float]:
    # Steam Wash ended before #2 and #6. In phase two only King inherits
    # the missing .90 reduction from ending phase one during a break.
    first = n == 2
    stat = ia.profile(ia.cast_inputs()[1 if first else 2], ia.EVA)
    if first:
        stat = replace(stat, def_ignore=stat.def_ignore + .24)
    mult = .50 * (1 - .22 * (2 if n == 5 else 0)) if t == K else 1.
    tough = .90 if first or t != K else 1.
    taken = 1 + .16 + .12 + .15 + (0 if t == K else .30)
    return unit(stat, ult_cb(n), 50 if first else 70, 1.2 if t == P else 1.4,
                mult * tough, taken, boost=1. if followup else 1.5)


@lru_cache(maxsize=None)
def packet(n: int, t: str, kind: str) -> Hit:
    # AvatarSkillConfig 150503, 150504, 150204 Lv10 and 150229 Lv2.
    base, boon = exposed(n, t, followup=kind == "fox")
    if kind == "boon":
        return Hit(0., boon)
    reg, el = {"aoe": (1.60, .24), "bounce": (1.20, .28), "fox": (1., .25)}[kind]
    return Hit(base.regular * reg, base.elation * el)


@dataclass(frozen=True)
class Roll:
    n: int
    bounces: tuple[str, ...]
    boon: str

    def on(self, t: str) -> float:
        return (packet(self.n, t, "aoe").damage
                + self.bounces.count(t) * packet(self.n, t, "bounce").damage
                + (packet(self.n, t, "boon").damage if self.boon == t else 0))

    @property
    def total(self) -> float:
        return sum(self.on(t) for t in TARGETS[self.n])


def allocations(n: int) -> Iterator[Roll]:
    """Enumerate target counts without assuming the observed total or kills."""
    targets = TARGETS[n]
    count = 5 + ({1: 4, 2: 2}.get(len(targets), 1))  # Eva 1505101
    for b in combinations_with_replacement(targets, count):
        for t in targets:
            yield Roll(n, b, t)


ULT_HUD = {2: 1_529_816, 5: 3_490_771, 6: 2_358_210, 7: 1_767_749}


@lru_cache(maxsize=None)
def matches(n: int) -> tuple[Roll, ...]:
    return tuple(r for r in allocations(n) if floor(r.total) == ULT_HUD[n])


def depletion(n: int, target: str, bounces: int) -> float:
    return packet(n, target, "aoe").drain + bounces * packet(n, target, "bounce").drain


def debt_window() -> tuple[float, float]:
    """Common debt for which each observed purple bar survives up to its
    final bounce. Endpoints assume dead targets cannot be redrawn and
    the suppression gate opens by lethal damage.
    """
    lo, hi = 0., 1.
    for n, t in ((2, F), (6, Q), (7, P)):
        r, = matches(n)
        b = r.bounces.count(t)
        # A kill at exact equality is allowed, survival at equality is not.
        lo = max(lo, 1 - depletion(n, t, b) / purple(t, 0))
        hi = min(hi, 1 - depletion(n, t, b - 1) / purple(t, 0))
    return lo, hi


def suppression(n: int, target: str, bounces: int, debt: float = FIRST_DEBT) -> float:
    """Suppression when lethal is reached. Crossing 60% disables the HP
    lock, it does not itself kill. See Gluttony 11041–11139, 12919–13156
    and GlobalTaskListTemplate_Gluttony 77–107 for Aha's projected debt.
    """
    left, maximum = purple(target, debt), purple(target, 0.)
    for kind in ["aoe"] + ["bounce"] * bounces:
        hit = packet(n, target, kind)
        for amount, extra in zip(hit, (NORMAL_DRAIN, ELATION_DRAIN)):
            actual = min(amount, left / (1 + extra))
            debt += actual * (extra + AHA_DEBT) / maximum
            left -= actual * (1 + extra)
            if left <= 1e-7:
                return debt
    return debt


Vector = tuple[float, ...]  # P, I, Q, F, with absent or immune targets zeroed


def vector(d: dict[str, float]) -> Vector:
    return tuple(d.get(t, 0.) for t in RANGERS)


def instant_split(c: ia.Cast, roll: ia.Instant, t: str) -> float:
    """Undo only the grouping by actor in instant_audit. Keep immunity,
    independent CRITs, True split and the already computed Boon amount.
    """
    if t not in c.targets:
        return 0.
    total = roll.true_damage / len(c.targets)
    for actor, hit, coeff in [(ia.YAO, roll.yao, 1.), (ia.EVA, roll.eva, 1.1),
                              (ia.AHA, roll.aha, .6)]:
        factor = ia.target_factor(c, actor, t)
        stat = ia.profile(c, actor)
        held = floor(c.eva_cb) if actor == ia.EVA else c.ally_cb
        total += ia.elation_hit(stat, factor, coeff, c.fixed_pl, t in hit.main_crits)
        total += hit.bounces.count(t) * ia.elation_hit(stat, factor, .20, c.fixed_pl)
        total += ia.elation_hit(stat, factor, .40, held, t in hit.pearl_crits)
        if hit.boon_target == t:
            total += hit.boon
    return total


@lru_cache(maxsize=None)
def instant_rows(n: int) -> set[Vector]:
    c = ia.cast_inputs()[n - 1]
    return {tuple(instant_split(c, roll, t) for t in RANGERS)
            for roll in ia.matching(c, ia.OBSERVED[n])}


def standalone(n: int) -> set[Vector]:
    # #1/#2 affect Fire alone. #4/#5 hit I, Q and F equally before Boon.
    if n not in (1, 2, 4, 5):
        raise ValueError("Use this split only with a Physical field up")
    return {vector({t: hit.primary / len(hit.main_crits)
                    + (hit.boon if t == hit.boon_target else 0) for t in hit.main_crits})
            for hit in ia.standalone(n) if floor(hit.damage) == ia.STANDALONE_READINGS[n - 1]}


def early_fire() -> tuple[float, float]:
    """The first two Foxes, U1 and Basic hit only Fire. Use the range
    across Yao's possible substats. No damage from the initial technique
    because the Rangers haven't spawned. Both standalone E1s are included.
    The caller adds the two Instants separately.
    """
    opening, second, _ = ia.cast_inputs()
    first = ia.profile(opening, ia.EVA)
    # Fox #1 predates Diviner and Yao's Zone. Fox Energy arrives after its hit.
    entry = replace(first, elation=.18 + .08 + .20 * first.crit_dmg)
    f1, _ = unit(entry, floor(flow()["0:10"]), 20, 1.2, .225, 1.12, early=True, boost=1)
    f2, b2 = unit(ia.profile(second, ia.EVA), floor(flow()["0:43"]), 30,
                  1.2, .225, 1.43, boost=1, boon_mult=.20)
    u, _ = unit(first, max(480, floor(flow()["0:30"])), 30, 1.2, .225, 1.43,
                boon_mult=.20)
    # Yao's Great Boon before Dreamlit uses her earlier Elation.
    bu = ia.elation_hit(first, .225 * 1.2 * 1.88, .20, 30,
                        elation_floor=ia.profile(opening, ia.YAO).elation)
    fox1 = f1.regular + f1.elation * .25
    fox2, = [f2.regular + f2.elation * .25 + b for b in (0., b2)
             if floor(f2.regular + f2.elation * .25 + b) == 33_889]
    ult, = [x for i in range(7) for b in (0., bu)
            if floor(x := u.regular * (1.6 + 1.2 * i) + u.elation * (.24 + .28 * i) + b) == 67_490]
    e1, = standalone(1)
    e2, = standalone(2)
    fixed = fox1 + fox2 + ult + e1[-1] + e2[-1]
    return tuple(fixed + float(x) for x in yao_audit.predict(F).total_range)


def aha_survival() -> tuple[dict[str, tuple[float, float]], set[int]]:
    """Return pre-Aha-U1 HP ranges and admissible Physical bounce counts.

    Assumes every bounce draws a living enemy. Fire, locked by the primary,
    remains targetable until attack end. Physical has no lock in phase one.
    """
    action, = [r for r in aha.ultimates(1) if r.display == 2_400_288]
    if action.noncrits or action.boon_targets != (K,):
        raise ValueError("Ranger packets need a new split for this outcome")
    state = aha.inputs()
    hit = 2 * aha.per_unit(state.aha, state.aha_cb, .20) * 2.18 * .90 * (1 + state.aha.crit_dmg)
    bounce = hit * .60 / 2
    before = {P: [], F: []}
    for a, b, y in product(instant_rows(1), instant_rows(2), early_fire()):
        before[P].append(HP[P] * (1 - FIELD_LOSS) - a[0] - b[0])
        before[F].append(HP[F] * (1 - FIELD_LOSS) - a[-1] - b[-1] - y)
    bounds = {t: (min(v), max(v)) for t, v in before.items()}
    if bounds[F][1] > hit:
        raise ValueError("Fire's lock is no longer guaranteed on the primary")
    counts = {n for n in range(1, 6 - action.king_bounces) for hp in before[P]
              if hit + (n - 1) * bounce < hp <= hit + n * bounce}
    return bounds, counts


def skill21() -> set[Vector]:
    # Aha's Quantum primary hits P/I/F. The Emanator's Physical hits
    # I/Q/F. One or two Boon attempts, including possible immunity.
    return {vector({t: (r.primary / 3 if t != Q else 0) + (r.emanator / 3 if t != P else 0)
                    + (r.boon if t != Q and t in r.boon_targets else 0) for t in RANGERS})
            for r in aha.followups() if r.display == 186_727}


def protected(n: int) -> Iterator[Vector]:
    """Ranger damage for Skill on Imaginary, Fox #5 or Skill on Quantum.

    Selected Blast adjacency and Physical immunity exclude P and King.
    Eva 150502/150504. The first Skill receives 30 base Energy on-hit.
    The extra one is capped but still carries Pearl's temporary 30 CB.
    """
    first = n == 1
    targets = {1: (P, I, K), 2: (P, I, K, Q, F), 3: (K, Q, F)}[n]
    stat = aha.inputs().eva if first else ia.profile(ia.cast_inputs()[2], ia.EVA)
    cb = floor(flow()["2:01"] if first else flow()["2:21"] + (30 if n == 3 else 0))
    base, boon = unit(stat, cb, 50 if first else 70, 1.4, .225,
                      1.15 if first else 1.43, skill=n != 2, early=first,
                      boost=1. if n == 2 else 1.5)
    # One Yao draw, plus a second if an SP was spent. Every nonimmune
    # hit crits. Include attempts on immune Physical and King.
    for rolls in combinations_with_replacement(targets, 1 if n == 2 else 2):
        d = {}
        for t in targets:
            if t in (K, P):
                continue
            regular = 1. if n == 2 else 3. if t in (I, Q) else 1.5
            d[t] = base.regular * regular + base.elation * (.25 if n == 2 else .16)
            d[t] += boon * rolls.count(t)
        yield vector(d)


@lru_cache(maxsize=1)
def phase_two_hp() -> set[Vector]:
    """Joint pre-U5 HP possibilities. Collapse exact duplicate vectors
    (immune hits and other observationally indistinguishable choices).
    """
    left, follow, right = [{v for v in protected(n) if floor(sum(v)) == counter}
                           for n, counter in enumerate((59_745, 217_274, 137_137), 1)]
    options = standalone(4), skill21(), left, instant_rows(3), follow, right, standalone(5)
    return {tuple(HP[t] * (1 - FIELD_LOSS) - sum(values)
                  for t, values in zip(RANGERS, zip(*hits))) for hits in product(*options)}


def bounds(vectors: set[Vector]) -> dict[str, tuple[float, float]]:
    return {t: (min(values), max(values)) for t, values in zip(RANGERS, zip(*vectors))}


def fox6() -> Iterator[tuple[tuple[str, ...], str, float]]:
    """P, King and Q are visible afterward. Test both survival choices for
    I and F independently and every Great Boon target, including any that
    could later be excluded by death during the direct hit.
    """
    for alive in ((), (I,), (F,), (I, F)):
        targets = (K, P, Q) + alive
        direct = sum(packet(5, t, "fox").damage for t in targets)
        for t in targets:
            yield targets, t, direct + packet(5, t, "boon").damage


@dataclass(frozen=True)
class Witness:
    u5: Roll
    fox_boon: str
    vectors: int
    physical_before_u6: tuple[float, float]
    quantum_before_e1: tuple[float, float]


@lru_cache(maxsize=1)
def joint() -> tuple[Witness, ...]:
    """Combine the U5/Fox HUD, target survival and observed badge changes.

    All five targets are present during Fox #6. I and F disappear, P and
    Q still show their red III icons after Fox. Q changes to purple after
    E1 #6 and P after U6. Uncorrupted targets must survive until any
    allocated OnAfterAttack Boon. Bounds only prune impossible rows. A
    *single* prior HP vector must satisfy all four tests simultaneously.
    """
    prior = phase_two_hp()
    extremes = bounds(prior)
    direct = {t: packet(5, t, "fox").damage for t in TARGETS[5]}
    fox_boons = {t: packet(5, t, "boon").damage for t in TARGETS[5]}
    compatible = [(targets, t) for targets, t, dmg in fox6() if floor(dmg) == 1_344_818]
    if any(len(targets) != 5 for targets, _ in compatible):
        raise ValueError("Cannot assume that all four Rangers survived U5")
    candidates = [t for _, t in compatible]
    e1, = (x for x in ia.standalone(6) if floor(x.damage) == ia.STANDALONE_READINGS[5])
    stat = ia.profile(ia.cast_inputs()[2], ia.EVA)

    def e1_damage(t: str) -> float:
        factor = (1.2 if t == P else 1.4) * 2.18 * .90
        dmg = ia.elation_hit(stat, factor, 1.10, ia.live_punchline()[5])
        return dmg + (e1.boon if t == e1.boon_target else 0.)

    u6, = matches(6)
    results = []
    for r, target in product(matches(5), candidates):
        after_u5 = {t: r.on(t) for t in RANGERS}  # cumulative incoming damage
        after_fox = {t: damage + direct[t] + (fox_boons[t] if t == target else 0)
                     for t, damage in after_u5.items()}
        p_before = after_fox[P] + e1_damage(P)
        intervals = {P: (p_before, p_before + u6.on(P)),
                     Q: (after_fox[Q], after_fox[Q] + e1_damage(Q))}
        for t in (I, F):
            intervals[t] = (after_u5[t] + (direct[t] if t == target else 0), after_fox[t])
        if any(high < extremes[t][0] or low >= extremes[t][1]
               for t, (low, high) in intervals.items()):
            continue
        limits = tuple(intervals[t] for t in RANGERS)
        valid = {row for row in prior if all(a < hp <= b for hp, (a, b) in zip(row, limits))}
        if valid:
            ranges = bounds(valid)
            results.append(Witness(r, target, len(valid),
                                   tuple(x - p_before for x in ranges[P]),
                                   tuple(x - after_fox[Q] for x in ranges[Q])))
    return tuple(results)


def main() -> None:
    print(f"Eva ATK {attack():.8f} including Big Help. U numbers span both phases.")
    print("Grouped allocations compare truncated damage. Counts are not probabilities.")
    for n in TARGETS:
        choices = matches(n)
        print(f"U{n}   CB {ult_cb(n):4}   {len(choices):2}/{sum(1 for _ in allocations(n))} "
              f"match the HUD {ULT_HUD[n]:,}")
        if len(choices) == 1:
            r, = choices
            print("  Bounces", r.bounces, "Boon", r.boon, f"total {r.total:.4f}")
    hp, counts = aha_survival()
    print("P1 before Aha U1", hp, "Physical bounce counts", sorted(counts))
    print("P2 before U5, HP ranges", bounds(phase_two_hp()))
    for w in joint():
        print("  U5", w.u5.bounces, "Boon", w.u5.boon, "Fox Boon", w.fox_boon)
        print(f"  {w.vectors} prior HP vectors, Q before E1 #6 {w.quantum_before_e1}, "
              f"P before U6 {w.physical_before_u6}")
    lo, hi = debt_window()
    print(f"Common first debt range [{lo:.5%}, {hi:.5%}), predicted {FIRST_DEBT:.2%}")
    for n, t in ((2, F), (6, Q), (7, P)):
        r, = matches(n)
        b = r.bounces.count(t)
        print(f"U{n} {t:9} nominal heal {purple(t, 0):.2f}, effective {purple(t):.2f}, "
              f"before final bounce {purple(t) - depletion(n, t, b-1):.2f}, "
              f"lethal margin {depletion(n, t, b) - purple(t):.2f}, "
              f"suppression {suppression(n, t, b):.2%}")
    print("Conditional on the reference CB ledger, the fewest-roll panel example, "
          "live retargets, lock until attack end, and no debt on field loss.")


if __name__ == "__main__":
    main()
