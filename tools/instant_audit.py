"""Enumerate three Aha Instants and six standalone E1s in Bilibili BV1ThsT6aE5P.

Run python tools/instant_audit.py or add --fractional-cb to check an alternative.
The model uses the build, action order and the independent fox_audit ledger.
Only the final comparison uses the displayed damage. Bounces are grouped by
target count. CRIT rolls on immune targets are unobservable and omitted.
Branch counts therefore give neither RNG probabilities nor unique hit orders.

Release sources at https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25
Line references use Config/ConfigAbility/Avatar/Avatar_*_Ability.json and
Monster/Monster_W5_Ranger_00_Ability_IF.json. Skill IDs refer to ExcelOutput.
See yao_audit for the opening Basic, source IDs and field transitions.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import combinations, combinations_with_replacement, product
from math import floor
from typing import Iterator

if __package__:
    from . import fox_audit, yao_audit
else:
    import fox_audit
    import yao_audit


P, K, F = yao_audit.BLAST
I, Q = yao_audit.IMAGINARY, yao_audit.QUANTUM
YAO, EVA, AHA = "Yao", "Eva", "Aha"


@dataclass(frozen=True)
class Cast:
    number: int
    targets: tuple[str, ...]
    fixed_pl: int
    ally_cb: int      # Yao and playable Aha before settlement
    eva_cb: float     # when Pearl's additional packet fires


@lru_cache(maxsize=1)
def cast_inputs() -> tuple[Cast, ...]:
    # Assume no ordinary CB expires before the third Pearl rider lands.
    # Test that assumption against damage, since the badge clips at 999+.
    # The Skill's 5 base Energy lands on hit. Its +5 and E1's +10 CB
    # (Eva 2922–3028) are after DamagePerformFinish, as is Instant payout.
    rows = {r.time: r for r in fox_audit.Ledger().run()}

    def on_hit(t: str) -> float:
        return float(rows[t].cb_flow + 5 * fox_audit.ERR)

    # Stage 1844 grants 20. Eva's A2 shares half of subsequent 20/40
    # payouts with her. Yao's temporary CB has been removed by Instant 2.
    opening = 20
    after_first = opening + 20 // 2
    after_second = after_first + 40 // 2
    return (Cast(1, (P, K, F), 20, opening, on_hit("0:14")),
            Cast(2, (P, K, F), 40, after_first, on_hit("0:53")),
            Cast(3, (P, I, K, Q, F), 40, after_second, on_hit("2:08")))


def target_factor(cast: Cast, actor: str, target: str) -> float:
    """Enemy RES, vulnerability, mitigation and unbroken Toughness."""
    fields_up = cast.number != 2
    element = Q if actor == AHA else P
    if fields_up and (target == element or (target == K and element in cast.targets)):
        return 0.0
    # Ranger Skill05 penalizes the matching RES by 60% and adds 30% taken.
    # King has one Antibac and Steadfast Safeguard during Instant 2, and
    # is immune to every contributing element during Instant 3.
    resist = .80 - .60 if target == element else 0.0
    pen = (.20 if actor == EVA else 0.0) + (.20 if cast.number >= 2 else 0.0)
    if target == K:
        mitigation = .50 * (1 - (.44 if cast.number == 2 else 0.0))
    else:
        mitigation = .25 if fields_up else 1.0
    # Yao 1414 puts Woe on all before the first damaging hit. A previous
    # Eva Skill and all three Mushy debuffs are still up for Instant 2.
    # In P2 the carried Skill has put the cone on the new wave, but no Fox.
    taken = 1 + .16 + .15  # Woe and Ruinous Embers
    taken += .12 if cast.number != 3 else 0.0
    taken += .15 if actor != YAO or cast.number != 1 else 0.0
    taken += .30 if actor == AHA or cast.number == 2 else .20
    if target != K and not fields_up:
        taken += .30
    return .90 * mitigation * taken * (1 - resist + pen)


@dataclass(frozen=True)
class Profile:
    crit_dmg: float
    elation: float
    def_ignore: float


def panel_cd(tenths: int, base: float) -> float:
    """Invert a truncated panel percent on the 5-star CD roll grid."""
    # All inputs are exact multiples of .00001. Work in those units here.
    base_units = round(base * 100_000)
    steps = range(6 * 6 * 10 + 100 + 1)  # six pieces, up to one CD body
    candidates = [base_units + n * 648 for n in steps
                  if (base_units + n * 648) // 100 == tenths]
    if len(candidates) != 1:
        raise ValueError(f"Cannot determine CD from {tenths / 10}%")
    return candidates[0] / 100_000


@lru_cache(maxsize=None)
def profile(cast: Cast, actor: str) -> Profile:
    """Panel CD inferred on the five-star roll grid, same convention as Yao."""
    # RelicSubAffixConfig 5/9. A CD body contributes 100 steps of .00648.
    # Only 258 and 145 steps truncate to 277.1% and 181.2% respectively.
    # Eva S1 adds 60% CD. Aha's five CD trace nodes sum to 37.3%.
    base_cd = {YAO: float(yao_audit.panel_cd()), EVA: panel_cd(2771, .50 + .60),
               AHA: panel_cd(1812, .50 + .373)}
    cd = base_cd[actor] + .30 + .10  # Big Help and Broken Keel
    if cast.number >= 2:
        cd += .12 + .40  # Dreamlit and Aha's previously resolved passive
    # Dreamlit remains on Yao when Eva receives her own copy in phase 2.
    yao = .10 + .99 + .20 + .10 + (.16 if cast.number >= 2 else 0.0)
    ignore = .20  # Yao E1
    if actor == YAO:
        cd += .60
        elation = yao * 1.20
    elif actor == EVA:
        cd += .32  # Punklorde
        elation = .18 + .08 + .20 * cd + .10 + .20 * yao
        if cast.number == 3:
            elation += .16 + .20  # Dreamlit and Emanator from Aha's Skill
            ignore += .24         # AvatarSkillConfig 150529 lv2
    else:
        elation = 1.50 + .20 + .10 + .20 * yao  # 150+ SPD
        if cast.number == 3:
            ignore += .60  # 151129 lv2
    return Profile(cd, elation, ignore)


@dataclass(frozen=True)
class Attack:
    primary: float
    pearl: float
    boon: float
    boon_target: str
    bounces: tuple[str, ...] = ()
    main_crits: tuple[str, ...] = ()
    pearl_crits: tuple[str, ...] = ()
    boon_crit: bool | None = None

    @property
    def damage(self) -> float:
        return self.primary + self.pearl + self.boon


def elation_hit(stats: Profile, factor: float, coeff: float, points: float,
                crit: bool = True, *, elation_floor: float = 0.0) -> float:
    """Lv80 Elation against lv90, with Aha E1 and optional Yao Elation floor."""
    base = 7535.107 * 1.15 * 1000 / (1000 + 1100 * (1 - stats.def_ignore))
    return (base * factor * coeff * (1 + max(stats.elation, elation_floor))
            * (1 + 5 * points / (points + 240)) * (1 + stats.crit_dmg * crit))


def attacks(cast: Cast, actor: str, *, fractional_cb: bool = False) -> Iterator[Attack]:
    """Generate the skill's primary and both OnAfterAttack packets.

    Each target survives these attacks. Only Aha's CRIT chance is below
    100% (including the post-ascension increase). This enumerates legal
    observable outcomes under independent CRIT rolls and unrestricted
    bounce selection. No target weights or seed are inferred.
    """
    stats = profile(cast, actor)
    boon_elation = max(stats.elation, profile(cast, YAO).elation)
    factors = {t: target_factor(cast, actor, t) for t in cast.targets}
    active = tuple(t for t in cast.targets if factors[t] > 0)

    def hit(t: str, coeff: float, points: float, crit: bool, boon: bool = False) -> float:
        return elation_hit(stats, factors[t], coeff, points, crit,
                           elation_floor=boon_elation if boon else 0.0)

    # Skills 150220, 150520 and 151120. Yao 1590–1701 adds five bounces.
    # Pearl 3080–3154 and 9590–9634 add .40 using the attacker's held CB.
    coeff = {YAO: 1.0, EVA: 1.10, AHA: .60}[actor]
    held = cast.eva_cb if actor == EVA else cast.ally_cb
    if not fractional_cb:
        held = floor(held)
    # Yao 2781–3049 reads Yao's CB and the higher Elation. 150229 lv2
    # increases the .20 coefficient by 40% after the first Aha Ult.
    boon_coeff = .20 * (1.40 if cast.number == 3 else 1)
    boons = []
    for t in cast.targets:
        options = (False, True) if actor == AHA else (True,)
        if t not in active:
            boons.append((t, None, 0.0))
        else:
            for crit in options:
                boons.append((t, crit, hit(t, boon_coeff, cast.ally_cb, crit, True)))
    crits = [active]
    if actor == AHA:
        crits = [c for n in range(len(active) + 1) for c in combinations(active, n)]
    bounce_sets = combinations_with_replacement(cast.targets, 5) if actor == YAO else [()]
    for bounces in bounce_sets:
        bounce_damage = sum(hit(t, .20, cast.fixed_pl, True) for t in bounces)
        for main, rider in product(crits, repeat=2):
            primary = sum(hit(t, coeff, cast.fixed_pl, t in main) for t in active)
            pearl = sum(hit(t, .40, held, t in rider) for t in active)
            for target, crit, amount in boons:
                yield Attack(primary + bounce_damage, pearl, amount, target,
                             bounces, main, rider, crit)


@dataclass(frozen=True)
class Instant:
    yao: Attack
    eva: Attack
    aha: Attack

    @property
    def true_damage(self) -> float:
        # Nihilux_10 12102–12164 accumulates non-True damage. The 151120
        # packet at 3414–3565 splits 20% among survivors before Aha's own
        # OnAfterAttack riders. No deaths, so splitting preserves the total.
        return .20 * (self.yao.damage + self.eva.damage + self.aha.primary)

    @property
    def amounts(self) -> tuple[float, float, float]:
        return self.yao.damage, self.eva.damage, self.aha.damage + self.true_damage

    @property
    def counters(self) -> tuple[int, int, int, int]:
        yao, eva, aha = self.amounts
        return floor(yao), floor(eva), floor(aha), floor(yao + eva + aha)


# Observations are held out of cast_inputs, target_factor, profile and attacks.
# In order, the three right-hand counters followed by the center total.
OBSERVED = {
    1: (32_908, 70_950, 132_465, 236_324),
    2: (673_691, 1_240_195, 831_586, 2_745_473),
    3: (171_229, 493_632, 350_627, 1_015_489),
}


def matching(cast: Cast, counters: tuple[int, int, int, int], *,
             fractional_cb: bool = False) -> Iterator[Instant]:
    """Filter independent predictions, pruning only on completed counters."""
    yao = [x for x in attacks(cast, YAO) if floor(x.damage) == counters[0]]
    eva = [x for x in attacks(cast, EVA, fractional_cb=fractional_cb)
           if floor(x.damage) == counters[1]]
    if not yao or not eva:
        return
    for y, e, a in product(yao, eva, attacks(cast, AHA)):
        result = Instant(y, e, a)
        if result.counters == counters:
            yield result


def live_punchline() -> tuple[int, ...]:
    """PL at the six delayed skills. No parent Fox assignment is required.

    Assumes the two P2 AoEs add 2 and 3 as seen in the action log.
    Fixed Instants leave live PL intact and pay 4. Each Ult adds 10 from
    the selected stage buff. Pearl's first temporary +60 is fully removed.
    """
    first = 4 + 3 + 4  # entry, Yao Technique Skill, opening Instant
    second = first + 3 * 10 + 3 + 5  # three Ults, Yao Basic and Ult
    third = second + 4 + 3 * 10  # Instant 2, Aha and two Eva Ults
    fourth = third + 2 * 10
    # AoEs, Eva Skill, Yao and Pearl Ults, Yao 150203 and 150229 lv2,
    # Instant 3, extra Skill, 20% retention of Pearl's 60 (150329 lv2).
    fifth = fourth + (2 + 3) + 10 + 2 * 10 + (5 + 10) + 4 + 10 + 12
    return first, second, third, fourth, fifth, fifth + 10


def standalone(number: int, *, inherited_break: bool = True) -> Iterator[Attack]:
    """Generate each living Great Boon target, including immune branches.

    Eva 2922–2970 applies 110% to all enemies with the live PL at execution.
    Pearl's rider was consumed during her preceding Instant. These six attacks
    have one Yao draw each. They do not spend SP or grant an Instant payout.
    """
    if number not in range(1, 7):
        raise ValueError("Standalone E1 number must be 1 through 6")
    first, second, third = cast_inputs()
    buffs = first if number == 1 else second if number <= 4 else third
    stats = profile(buffs, EVA)
    if number in (3, 4):
        # Path ascended, before Aha's Skill and Pearl's second Ult.
        stats = replace(stats, def_ignore=stats.def_ignore + .24)
    # Instant 1's payout precedes the first standalone cast. Subsequent
    # fixed Instants each grant Yao another 20 after the A2 split.
    preceding = (first, second, third)[(number - 1) // 2]
    yao_cb = preceding.ally_cb + preceding.fixed_pl // 2
    # Each factor combines RES, vulnerability, field or boss mitigation
    # and Toughness. Zero means blocked by an active Physical field.
    full = 1 + .15 + .16 + .12 + .15 + .30  # stage, Woe, Fox, Eva S1, Mushy
    if number == 1:
        factors = {P: 0, K: 0, F: 1.20 * full * .25 * .90}
    elif number == 2:
        factors = {P: 0, K: 0, F: 1.40 * (full + .30) * .90}
    elif number == 3:
        factors = {K: 1.40 * (full + 1)}  # broken, no Safeguard
    elif number in (4, 5):
        # The new wave lost Woe, Fox and Mushy. Eva S1 reapplies before
        # E1 #4 strikes. By #5 the third Instant and Fox restored all three.
        taken = 1 + .15 + .15 if number == 4 else full
        add = 1.40 * taken * .25 * .90
        factors = {P: 0, I: add, K: 0, Q: add, F: add}
    else:
        # Fire and Imaginary are gone. One Antibac remains, and the
        # inherited Toughness multiplier applies even during Steam Wash.
        king = 1.40 * full * .50 * (1 - .22) * (1.0 if inherited_break else .90)
        factors = {P: 1.20 * (full + .30) * .90, K: king, Q: 1.40 * (full + .30) * .90}
    live = live_punchline()[number - 1]
    primary = sum(elation_hit(stats, f, 1.10, live) for f in factors.values())
    for target, factor in factors.items():
        boon = elation_hit(stats, factor, .20 if number <= 2 else .28,
                           yao_cb, elation_floor=profile(buffs, YAO).elation)
        yield Attack(primary, 0.0, boon, target,
                     main_crits=tuple(t for t, f in factors.items() if f),
                     boon_crit=True if factor else None)


STANDALONE_READINGS = (32_927, 318_862, 834_901, 241_014, 466_505, 1_769_134)


def describe(cast: Cast, matches: list[Instant]) -> None:
    """Print only constraints common to the surviving aggregate patterns."""
    bounces = {row.yao.bounces for row in matches}
    if len(bounces) == 1:
        sequence = next(iter(bounces))
        print("  Yao bounce counts  " + ", ".join(
            f"{t} {sequence.count(t)}" for t in cast.targets))
    else:
        counts = sorted({sum(target_factor(cast, YAO, t) > 0 for t in seq) for seq in bounces})
        print("  Yao bounces dealing damage  " + " or ".join(map(str, counts)) + " of 5")
    for label, field in (("primary", "main_crits"), ("Pearl", "pearl_crits")):
        masks = {getattr(row.aha, field) for row in matches}
        groups = sorted(" + ".join(mask) or "none" for mask in masks)
        print(f"  Aha {label} CRIT targets  " + " or ".join(groups))
    if all(row.aha.boon_crit for row in matches):
        print("  Aha's Great Boon always crits in these branches.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fractional-cb", action="store_true",
                        help="Use untruncated CB for Pearl's packet on Eva")
    args = parser.parse_args()
    print("Five Yao bounces grouped by target. Immune CRIT rolls omitted.")
    for cast in cast_inputs():
        matches = list(matching(cast, OBSERVED[cast.number], fractional_cb=args.fractional_cb))
        amount = cast.eva_cb if args.fractional_cb else floor(cast.eva_cb)
        print(f"Instant {cast.number}, fixed {cast.fixed_pl} PL, Eva CB {cast.eva_cb:.4f} "
              f"using {amount:g}, {len(matches)} matching branches")
        if not matches:
            eva = attacks(cast, EVA, fractional_cb=args.fractional_cb)
            print("  Possible Eva counters", sorted({floor(x.damage) for x in eva}))
            continue
        for name, attr in ((YAO, "yao"), (EVA, "eva"), (AHA, "aha")):
            hits = {getattr(r, attr) for r in matches}
            targets = sorted({a.boon_target for a in hits})
            print(f"  {name:<4}  {len(hits):2} patterns, Great Boon on {', '.join(targets)}")
        describe(cast, matches)
        one = matches[0]
        print("  Example before truncation  " + " + ".join(f"{x:.4f}" for x in one.amounts)
              + f" = {sum(one.amounts):.4f}")
        print(f"  Aha True DMG {one.true_damage:.4f}, displayed counters {one.counters}")
    print("Standalone E1, live PL, raw damage and compatible Great Boon targets")
    for n, (pl, read) in enumerate(zip(live_punchline(), STANDALONE_READINGS), 1):
        candidates = [x for x in standalone(n) if floor(x.damage) == read]
        if candidates:
            targets = ", ".join(x.boon_target for x in candidates)
            print(f"  E1 #{n}   {pl:3} PL   {candidates[0].damage:12.4f}   {targets}")
        else:
            print(f"  E1 #{n}   no match")


if __name__ == "__main__":
    main()
