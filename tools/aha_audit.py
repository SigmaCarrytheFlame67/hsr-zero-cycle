"""Check Aeon ★ Aha's Ultimates and Emanator follow-up in BV1ThsT6aE5P.

Run python tools/aha_audit.py [--fractional-cb] from the project root.
The counters and boss bars are checks only. Predictions use the independent
resource ledger, panel stats and the observed sequence of combat states.
The three Elation Skills are covered separately by instant_audit.py.

Source revision https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25
Aha and Yao lines refer to Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json
and Avatar_YaoGuang_00_Ability.json. Numeric skill IDs refer to ExcelOutput.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from math import floor
from typing import Iterator

if __package__:
    from . import fox_audit, instant_audit as instant
else:
    import fox_audit
    import instant_audit as instant


KING, RANGER = instant.K, "Ranger"
AHA, EVA = instant.AHA, instant.EVA
BOON = .20 * 1.40  # 150204 Lv10 and 150229 Lv2


@dataclass(frozen=True)
class Inputs:
    aha: instant.Profile
    eva: instant.Profile
    aha_cb: int
    yao_cb: int
    eva_cb: float


@lru_cache(maxsize=1)
def inputs() -> Inputs:
    """Use only the build and resource calculations from the other audits."""
    _, before, ascended = instant.cast_inputs()
    # Both Ultimates and the follow-up have the same offensive stats for
    # Aha as Instant 3. The first Ult applies Faces before the first hit
    # (Aha 2655–2696). Aha E2 upgrades SkillAha (4–41), granting Aha
    # 60% personal DEF ignore and 20% CRIT Rate (151129 Lv2). Yao E1
    # supplies another 20% DEF ignore. Aha E1 is a team halo (11301–11368).
    aha = instant.profile(ascended, AHA)
    # At 1:58 Dreamlit is still on Yao, before Pearl targets Eva. Emanator
    # is active (+20% Elation, Aha 510–535). Eva's own innate trace ignores
    # 24% DEF (150529 Lv2). Her first ordinary turn has yet to expire CB.
    old = instant.profile(before, EVA)
    eva = instant.Profile(old.crit_dmg, old.elation + .20, old.def_ignore + .24)
    cb = next(r.cb_flow for r in fox_audit.Ledger().run() if r.time == "1:56")
    # 20 on entry plus half of each prior Instant (20 and 40).
    return Inputs(aha, eva, ascended.ally_cb, ascended.ally_cb, float(cb))


def per_unit(stats: instant.Profile, cb: float, res_pen: float) -> float:
    """Noncritical damage per 100% coefficient, before enemy multipliers.

    Targets taking these hits have zero base RES to the relevant element.
    None of the packets are True DMG. The selected stage bonus for BPSkill
    and Ultra does not apply to ElationDamage (StrongChallengeEX_Talent_
    Ability.json 20500–20547). These abilities have no Pearl rider left.
    """
    points = 1 + 5 * cb / (cb + 240)
    defense = 1000 / (1000 + 1100 * (1 - stats.def_ignore))
    return 7535.107 * (1 + stats.elation) * points * 1.15 * defense * (1 + res_pen)


@dataclass(frozen=True)
class Outcome:
    primary: float
    bounces: float = 0.0
    emanator: float = 0.0
    boon: float = 0.0
    king_bounces: int = 0
    boon_targets: tuple[str, ...] = ()
    noncrits: int = 0  # Only packets on susceptible targets

    @property
    def total(self) -> float:
        return self.primary + self.bounces + self.emanator + self.boon

    @property
    def display(self) -> int:
        return floor(self.total)


def ultimates(number: int) -> Iterator[Outcome]:
    """Enumerate grouped crit counts and all allocations of five bounces.

    Assume U1 hits King and both exposed Rangers. They take identical
    Quantum damage, so no conclusion about which received a particular
    bounce follows. U2 is lethal against a lone broken King. No target
    remains for the OnAfterAttack packet. HP and survival are not simulated.
    """
    if number not in (1, 2):
        raise ValueError("Choose Ultimate 1 or 2")
    state = inputs()
    # Ruinous Embers +.15, Woe +.16, Master Fox +.12, Eva S1 +.15 and
    # three Mushy S5 +.10 each. Stage and cone effects also reach Rangers.
    taken = 1 + .15 + .16 + .12 + .15 + 3 * .10
    king = taken * .50 * (1 - .44) * .90 if number == 1 else taken + 1
    ranger = (taken + .30) * .90  # Disheartened after force field collapse
    base = per_unit(state.aha, state.aha_cb, .20)
    # Yao 2810–2891 and 3040–3046 use Yao's CB and the attacker's
    # other stats, overriding only Elation if Yao has more. Aha has more.
    boon_unit = per_unit(state.aha, state.yao_cb, .20) * BOON
    cd = state.aha.crit_dmg
    boons = [((), 0.0, 0)]
    if number == 1:
        boons = [((target,), boon_unit * factor * (1 + crit * cd), 1 - crit)
                 for target, factor in ((KING, king), (RANGER, ranger)) for crit in (0, 1)]

    # 151103 Lv10, Aha 2696–2802. Count critical hits by target group.
    adds = 2 if number == 1 else 0
    for k in (range(6) if adds else (5,)):
        for crit_k, crit_r in product(range(2), range(adds + 1)):
            primary = 2 * base * (king * (1 + crit_k * cd) + ranger * (adds + crit_r * cd))
            for ck, cr in product(range(k + 1), range(6 - k)):
                bounces = .60 * base * (king * (k + ck * cd) + ranger * (5 - k + cr * cd))
                misses = 1 + adds + 5 - crit_k - crit_r - ck - cr
                for targets, bonus, missed in boons:
                    yield Outcome(primary, bounces, boon=bonus, king_bounces=k,
                                  boon_targets=targets, noncrits=misses + missed)


def followups(*, fractional_cb: bool = False) -> Iterator[Outcome]:
    """Try one or two Great Boon attempts after Skill21.

    Yao 2900–2950 records an SP spend. 3072–3163 checks for a second
    attempt. 3189–3220 clears the flag after an attack or action. Either
    the preceding Skill or its separate insert may own the action boundary.
    """
    state = inputs()
    # Newly summoned Rangers have no Fox, Woe or Mushy yet. Eva applied
    # her cone with E1 at 1:47. Three of four Rangers take each element.
    # The Quantum field blocks Quantum on King and the Quantum Ranger.
    # The Physical field blocks Physical on King and the Physical Ranger.
    factor = (1 + .15 + .15) * .25 * .90
    quantum = per_unit(state.aha, state.aha_cb, .20) * factor * .50
    # PointB1 (1511101) overrides both attacker and damage property
    # source to the Emanator (Aha 1106–1143). Eva has 100% effective
    # CRIT, her own E1 RES PEN and Yao's RES PEN. Skill21 has no bounces.
    cb = state.eva_cb if fractional_cb else floor(state.eva_cb)
    physical = 3 * per_unit(state.eva, cb, .20 + .20) * factor * .20 * (1 + state.eva.crit_dmg)
    bonus = per_unit(state.aha, state.yao_cb, .20) * BOON * factor
    options = [(KING, 0.0, 0), (instant.Q, 0.0, 0)]
    for target in (instant.P, instant.I, instant.F):
        options.extend([(target, bonus, 1), (target, bonus * (1 + state.aha.crit_dmg), 0)])
    for crits in range(4):
        primary = quantum * (3 + crits * state.aha.crit_dmg)
        for attempts in (1, 2):
            for boons in product(options, repeat=attempts):
                yield Outcome(primary, emanator=physical, boon=sum(b[1] for b in boons),
                              boon_targets=tuple(b[0] for b in boons),
                              noncrits=3 - crits + sum(b[2] for b in boons))


def king_bounces(before: float, after: float) -> int:
    """Separate check from the P1 white bar. Only Aha's primary hits reduce it."""
    n = (before - after - 20) / 5
    if not n.is_integer() or not 0 <= n <= 5:
        raise ValueError("Toughness drop incompatible with the first Ultimate")
    return int(n)


# Displayed values enter only here, after generating the branches above.
OBSERVED = (2_400_288, 2_653_009, 186_727)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fractional-cb", action="store_true",
                        help="use fractional CB for Evanescia's hit to test the alternative")
    args = parser.parse_args()
    state = inputs()
    print(f"CB before follow-up  Aha {state.aha_cb}, Yao {state.yao_cb}, Eva {state.eva_cb:.5f}")
    print(f"U1 bar check  300 to 270 implies {king_bounces(300, 270)} King bounces")
    branches = (ultimates(1), ultimates(2), followups(fractional_cb=args.fractional_cb))
    for title, cases, seen in zip(("1:04 U1", "1:35 U2", "1:58 Skill21"), branches, OBSERVED):
        outcomes = list(cases)
        hits = [o for o in outcomes if o.display == seen]
        print(f"{title}  {len(hits)} matching grouped outcomes out of {len(outcomes)}, HUD {seen:,}")
        if not hits:
            closest = min(outcomes, key=lambda o: abs(o.display - seen))
            print(f"  Closest display {closest.display:,}")
            continue
        first = hits[0]
        print(f"  Primary {first.primary:.4f} + bounces {first.bounces:.4f}"
              f" + Emanator {first.emanator:.4f} + Boon {first.boon:.4f} = {first.total:.4f}")
        if title.endswith("U1"):
            print("  King bounce counts", sorted({o.king_bounces for o in hits}))
            on_ranger = next(o for o in outcomes if o.king_bounces == first.king_bounces
                             and not o.noncrits and o.boon_targets == (RANGER,))
            print(f"  Same bounce count, all crit, Boon on a Ranger instead  {on_ranger.display:,}")
        if title.endswith("Skill21"):
            # The three distinct purple/white numbers are visible in
            # archive/legacy_solver/frames/phase2/video_1s/2-00.jpg.
            print(f"  Per hit  Aha {floor(first.primary / 3):,}, Eva {floor(first.emanator / 3):,},"
                  f" Boon {floor(first.boon):,}")
            direct = first.primary + first.emanator
            print(f"  With zero or two effective critical Boons  {floor(direct):,}"
                  f" or {floor(direct + 2 * first.boon):,}")
        print("  Noncritical hits on susceptible targets", sorted({o.noncrits for o in hits}))
        print("  Great Boon targets", sorted({o.boon_targets for o in hits}))
    print("Counts group equivalent hits. They do not measure odds or identify the game's RNG seed.")


if __name__ == "__main__":
    main()
