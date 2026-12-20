"""Evanescia's eight Ultimates in BV1ThsT6aE5P, binary64 vs binary32.

Run python tools/ult_precision.py. This is a conditional forward check of
the supplied CB and target counts. It neither predicts the route nor
infers equipment from the counter. Only the report reads the HUD values.

Take the minimum-subroll ATK example from panel_grid and round the panel
inputs once on entry. Follow universal_sim's stat, damage and hit order
for every cast. Round operands and each primitive operation, including
each running total update, at the selected precision. No fused operations.
The exact runtime order, intermediate types and display conversion are
unknown. In particular a different permutation of the same bounces can
change the last bits of a running sum.

Release references under Config/ConfigAbility/Avatar in TurnBasedGameData
fe44559408d9f53700a5c236edfb64c3122d9449 include Avatar_Evanescia_00_Ability
(Skill03_Phase02, OnBeforeHitAll) and Avatar_YaoGuang_00_Ability
(DamageTag_HongBao). AvatarSkillConfig rows 150503, 150504 and 150529
give the ATK, Elation and Party Trick coefficients at the shown levels.
"""
from __future__ import annotations

import csv
from ctypes import c_float
from dataclasses import dataclass
from functools import lru_cache
from math import floor, fsum
from pathlib import Path

if __package__:
    from . import panel_grid
else:
    import panel_grid


LOG = Path(__file__).resolve().parents[1] / "docs" / "BV1ThsT6aE5P.tsv"
K, P, N, X = "King", "Physical", "Non-Physical", "Immune"


@dataclass(frozen=True)
class Cast:
    phase: int
    number: int
    held: int  # whole CB on hit, including the 5 base Energy
    targets: tuple[str, ...]
    bounces: tuple[str, ...]
    boon: str | None
    broken: bool = False
    party_trick: bool = False
    stacks: int = 0

    @property
    def points(self) -> int:
        return max(480, self.held)

    @property
    def first(self) -> bool:
        return self.phase == self.number == 1


# King first, then Rangers in formation order. Use that same order for
# bounce groups as the exact RNG sequence is unspecified. X combines
# immune targets and N combines Rangers with identical damage factors.
CASTS = (
    Cast(1, 1, 406, (X, X, N), (X,) * 5 + (N,), X),
    Cast(1, 2, 603, (K, N), (K,) * 5 + (N,) * 2, K),
    Cast(1, 3, 639, (K,), (K,) * 9, K),
    Cast(1, 4, 1103, (K,), (K,) * 9, K, broken=True, party_trick=True),
    Cast(2, 1, 1370, (K, P, N, N, N), (N,) * 6, N, stacks=2),
    Cast(2, 2, 1392, (K, P, N), (K,) * 2 + (P,) * 3 + (N,), K),
    Cast(2, 3, 1413, (K, P), (K,) * 6 + (P,), K),
    Cast(2, 4, 1798, (K,), (K,) * 9, None, broken=True, party_trick=True),
)


@lru_cache(maxsize=1)
def panel_attack() -> float:
    grid = panel_grid.attack_grid("1505")
    fewest = min(r.flat_rolls + r.pct_rolls for r in grid)
    (example,) = (r for r in grid if r.flat_rolls + r.pct_rolls == fewest)
    return float(example.value)


def binary32(value: float) -> float:
    return c_float(value).value


class Arithmetic:
    """Explicit left-to-right evaluation, including constants and divisors."""

    def __init__(self, bits: int):
        if bits not in (32, 64):
            raise ValueError("Use 32 or 64 bits")
        self.cast = binary32 if bits == 32 else float

    def add(self, *terms: float) -> float:
        total = 0.0
        for term in terms:
            total = self.cast(total + self.cast(term))
        return total

    def mul(self, *factors: float) -> float:
        value = 1.0
        for factor in factors:
            value = self.cast(value * self.cast(factor))
        return value

    def div(self, x: float, y: float) -> float:
        return self.cast(self.cast(x) / self.cast(y))


@dataclass(frozen=True)
class Result:
    total: float
    packets: tuple[float, ...]

    @property
    def accumulation_error(self) -> float:
        """Isolate running-sum rounding from the per-hit calculation."""
        return self.total - fsum(self.packets)


def predict(cast: Cast, bits: int) -> Result:
    """Use the same panel, buff schedule, routing and expression tree for both precisions."""
    arith = Arithmetic(bits)
    add, mul, div = arith.add, arith.mul, arith.div
    atk = add(panel_attack(), 300)
    _, panel_cd = panel_grid.crit_stats("1505")
    # Big Help, Keel, Dreamlit, Aha's passive and Punklorde.
    team = add(.10, 0 if cast.first else .12, 0 if cast.first else .40)
    cd = add(panel_cd, .30, team, .32)
    crit = add(1, cd)
    # Yao retains Dreamlit when Eva receives her own copy in phase two.
    yao = add(.10, .20, add(.30, mul(69, .01)), .10, 0 if cast.first else .16)
    eva = add(.18, .08, mul(.20, cd), .20 if cast.phase == 2 else 0,
              .10, .16 if cast.phase == 2 else 0, mul(.20, yao))
    boon_elation = max(eva, mul(yao, 1.20))
    pen = add(0 if cast.first else .20, .20)
    common_vuln = add(.16, .12, .15)
    boost = 2.5 if cast.party_trick else 1

    def hit(target: str, coeff: float, *, elation: bool, boon: bool = False) -> float:
        if target == X:
            return 0.0
        if target == K:
            res = 0
            antibac = mul(.44 if cast.phase == 1 else .22, cast.stacks)
            dr = add(1, -mul(1 if cast.broken else .50, add(1, -antibac)))
            vuln = add(common_vuln, 1 if cast.broken else 0)
            tough = 1 if cast.broken or cast.phase == 2 else .90  # inherited Break
        else:
            res = add(.80, -.60) if target == P else 0
            dr = .75 if cast.first else 0
            vuln = add(common_vuln, 0 if cast.first else .30)
            tough = .90
        ignore = add(.20 if elation else 0, 0 if cast.first else .24)
        defense = div(1000, add(1000, mul(1100, add(1, -ignore))))
        resistance = add(1, -add(res, -pen))
        if elation:
            points = (50 if cast.phase == 1 else 70) if boon else cast.points
            punchline = add(1, div(mul(5, points), add(points, 240)))
            vuln = add(vuln, add(.15, mul(.10, 3)))
            # Great Boon uses its own coefficient and multiplier, independent of Party Trick.
            base = mul(7535.107, coeff, 1.40 if boon else boost, crit,
                       add(1, boon_elation if boon else eva), punchline, add(1, .15))
        else:
            base = mul(atk, coeff, boost, crit, add(1, .50))
        return mul(base, defense, resistance, add(1, vuln), add(1, -dr), tough)

    packets = [hit(t, 1.60, elation=False) for t in cast.targets]
    packets.extend(hit(t, .24, elation=True) for t in cast.targets)
    for t in cast.bounces:
        packets.append(hit(t, 1.20, elation=False))
        packets.append(hit(t, .28, elation=True))
    if cast.boon is not None:
        packets.append(hit(cast.boon, .20, elation=True, boon=True))
    return Result(arith.add(*packets), tuple(packets))


def observed() -> tuple[int, ...]:
    with LOG.open(encoding="utf-8-sig", newline="") as stream:
        rows = [row for row in csv.DictReader(stream, delimiter="\t")
                if row["actor"] == "Evanescia" and row["tag"] == "ULT"]
    if [int(r["phase"]) for r in rows] != [c.phase for c in CASTS]:
        raise ValueError("Unexpected Evanescia Ultimate list in the transcript")
    return tuple(int(r["damage"]) for r in rows)


def report() -> str:
    lines = [f"Minimum-roll ATK example {panel_attack():.8f}, plus 300 in combat",
             "Cast   CB      HUD      binary64   diff      binary32   diff  f32 sum error"]
    for cast, hud in zip(CASTS, observed(), strict=True):
        a, b = predict(cast, 64), predict(cast, 32)
        lines.append(f"P{cast.phase}U{cast.number} {cast.points:4} {hud:8} {a.total:13.4f} "
                     f"{floor(a.total)-hud:+5} {b.total:13.4f} {floor(b.total)-hud:+5} "
                     f"{b.accumulation_error:+12.6f}")
    lines += ["diff = floor(predicted total) minus HUD. Sum error uses the same binary32 hits",
              "with a running binary32 counter minus their high-precision sum.",
              "The game's arithmetic and bounce order are unknown."]
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
