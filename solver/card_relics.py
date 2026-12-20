"""Recover legal five-star +15 pieces from truncated card substat totals.

The order of enhancement rolls is unknowable. For each (roll count, sum of
tiers), keep one representative. All tier orders at that sum give the same
stat. A card with several possible totals must be disambiguated explicitly.
"""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
from itertools import product
import math

import relic_builds as R


@lru_cache(maxsize=128)
def lines(stat):
    """Unique roll sums, including one legal sequence for each."""
    maximum = R.SUBS[stat][2]
    representatives = []
    for n in range(1, 7):
        for score in range(n * maximum + 1):
            values = tuple(min(maximum, max(0, score - maximum * i)) for i in range(n))
            representatives.append(R.Line(stat, values))
    return tuple(representatives)


def displayed(stat, value):
    if stat == R.SPD:
        return math.floor(value * 100 + 1e-6) / 100
    if stat in (R.FHP, R.FATK, R.FDEF):
        return math.floor(value + 1e-6)
    return math.floor(value * 1000 + 1e-6) / 10


def recover_piece(slot, main, rows):
    """Return all legal distributions for the four printed substats."""
    rows = tuple(rows.items()) if isinstance(rows, dict) else tuple(rows)
    if len(rows) != 4 or len({s for s, _ in rows}) != 4:
        raise ValueError("Four distinct card substats required")
    candidates = [[line for line in lines(stat) if displayed(stat, line.value) == val]
                  for stat, val in rows]
    for combination in product(*candidates):
        p = R.Piece(slot, main, combination, sum(len(l.tiers) for l in combination) - 5)
        try:
            p.validate()
        except ValueError:
            continue
        yield p


def recover(mains, rows):
    """Build one unambiguous loadout. Each piece may have a different start."""
    pieces = []
    for slot, (m, subs) in enumerate(zip(mains, rows, strict=True)):
        options = list(recover_piece(slot, m, subs))
        if len(options) != 1:
            raise ValueError(f"{R.SLOTS[slot]} has {len(options)} valid allocations for {subs}")
        pieces.append(options[0])
    return R.Gear(tuple(pieces), tuple(R.SUBS), 54).validate()


def equip(unit, gear):
    """A fixed panel. Retain the verified source gear separately from Auto SPD."""
    gear.validate()
    props = R._static_props(unit)
    element = ("Thunder" if unit.element == "Lightning" else unit.element) + "AddedRatio"
    plan = R.Plan(4, 54, (), (), (), (), tuple(props.items()), element, 0., -1, -1)
    return replace(unit, auto_spd=False, relic_plan=None, gear=None, **R.panel(unit, plan, gear))
