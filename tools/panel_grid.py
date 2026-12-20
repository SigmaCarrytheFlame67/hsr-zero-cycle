"""Recover hidden panel-stat candidates for the BV1ThsT6aE5P builds.

Run python tools/panel_grid.py to see the alternatives. Inputs are the
pre-combat panels, equipment choices, and release stat tables. No combat
results enter this calculation.

Assume max traces, Lv80 characters and cones, six five-star +15 relics,
integer panel truncation and one decimal place for displayed percentages.
An affix's first appearance counts as one roll. Each roll has 0, 1 or 2
extra steps. Roll totals do not identify the original pieces. Four-star
pieces, partially leveled pieces or other mains require a different grid.

The panels alone do permit mixed rarity. The test suite constructs a
+12 four-star head with five five-star pieces for each ATK panel. Assuming
standard four-star relics (at most three starting lines and four upgrades),
six four-star pieces fall short. Eva needs a Speed roll, which leaves at
most 41 crit rolls, too few even counting a crit body at +12. Yao cannot
reach 177 Speed even with +12 Speed boots and four maximum Speed rolls on
each of the other five pieces.

Data sources in TurnBasedGameData, release fe44559408d9f53700a5c236edfb64c3122d9449
under ExcelOutput include RelicMainAffixConfig groups 51-56 and
RelicSubAffixConfig group 5. The bundled 4.7 promotion and trace tables
provide the base stats. The bundled flat affixing table rounds to six
significant digits, so the release substat decimals are retained below.
"""
from __future__ import annotations

from decimal import Decimal as D
from functools import lru_cache
import json
from pathlib import Path
from typing import NamedTuple


DATA = Path(__file__).resolve().parents[1] / "solver" / "data" / "starrailres"
# ID -> CR and CD in tenths of a percent. Cone 23058 S1 adds 60% panel CD.
CRIT_DISPLAY = {"1505": (703, 2771), "1502": (842, 927),
                "1511": (788, 1812), "1503": (50, 772)}


class Build(NamedTuple):
    cone: str
    atk: int
    hp: int
    defense: int
    speed: int
    mains: tuple[str, ...]  # Head, hands, body, feet, sphere, rope


# The bodies give constructive examples. The ATK grids only depend on
# the number of ATK mains. An extra ATK main would exceed either panel.
BUILDS = {
    "1505": Build("23058", 3206, 2821, 1020, 111, ("hp", "atk", "cd", "atk%", "atk%", "err")),
    "1502": Build("21064", 1868, 3217, 1111, 177, ("hp", "atk", "cr", "spd", "atk%", "err")),
}

# Each tuple contains the base and additional step value of one substat.
FLAT = (D("16.935019"), D("2.116877"))
PCT = (D(".034560002"), D(".0043200003"))
HP = (D("33.87004"), D("4.233755"))
DEF_PCT = (D(".0432"), D(".0054"))
SPD = (D("2"), D(".3"))


@lru_cache(maxsize=None)
def _table(name: str) -> dict:
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf8"), parse_float=D)


def _trace(char_id: str, stat: str) -> D:
    return sum((p["value"] for key, tree in _table("character_skill_trees").items()
                if key.startswith(char_id) for p in tree["levels"][-1]["properties"]
                if p["type"] == stat), D(0))


def _lv80(table: str, key: str, stat: str) -> D:
    row = _table(table)[key]["values"][-1][stat]
    return D(row["base"]) + 79 * row["step"]


def base_stat(char_id: str, stat: str = "atk") -> D:
    return (_lv80("character_promotions", char_id, stat)
            + _lv80("light_cone_promotions", BUILDS[char_id].cone, stat))


def _rolls(affix: tuple[D, D], limit: D, slots: int = 6):
    """All nonnegative (value, roll count, extra steps) below limit."""
    base, step = affix
    for n in range(6 * slots + 1):
        if n * base >= limit:
            break
        for extra in range(2 * n + 1):
            value = n * base + extra * step
            if value >= limit:
                break
            yield value, n, extra


def crit_rolls(char_id: str, stat: str, *, body: bool = False):
    """Possible (normalized stat, rolls, extra steps) for one CR or CD main choice.

    A CR or CD body adds 100 substat steps and precludes that substat on
    the body itself. The two stat ranges separately include alternatives
    that need not coexist. Release precision is normalized to six decimal
    places for these ratios, as in the bundled data.
    """
    rate, damage = CRIT_DISPLAY[char_id]
    if stat == "cr":
        shown, step = rate, D(".00324")
        base = D(".05") + _trace(char_id, "CriticalChanceBase")
    elif stat == "cd":
        shown, step = damage, D(".00648")
        base = D(".50") + _trace(char_id, "CriticalDamageBase")
        if char_id == "1505":
            base += D(".60")
    else:
        raise ValueError("Expected cr or cd")
    if body:
        base += 100 * step
    limit = D(shown + 1) / 1000 - base
    return tuple((base + add, n, k) for add, n, k in _rolls((8 * step, step), limit, 6 - body)
                 if int(1000 * (base + add)) == shown)


def crit_stats(char_id: str) -> tuple[float, float]:
    """Return unique CR, CD as ratios. No assumption about the body is needed."""
    values = []
    for stat in ("cr", "cd"):
        options = {x for body in (False, True) for x, _, _ in crit_rolls(char_id, stat, body=body)}
        if len(options) != 1:
            raise ValueError(f"{char_id} has ambiguous {stat} values {options}")
        values.append(float(options.pop()))
    return values[0], values[1]


class Variant(NamedTuple):
    value: D
    flat_rolls: int
    flat_steps: int
    pct_rolls: int
    pct_steps: int

    @property
    def units(self) -> tuple[int, int]:
        """Group rolls as low, mid, high weights 8, 9, 10."""
        return 8 * self.flat_rolls + self.flat_steps, 8 * self.pct_rolls + self.pct_steps


def _grid(base: D, fixed: D, panel: int, flat: tuple[D, D], pct: tuple[D, D],
          flat_slots: int = 6, pct_slots: int = 6):
    room = panel + 1 - fixed
    percents = tuple(_rolls(pct, room / base, pct_slots))
    for f, nf, sf in _rolls(flat, room, flat_slots):
        for p, np, sp in percents:
            value = fixed + f + p * base
            if panel <= value < panel + 1:
                yield Variant(value, nf, sf, np, sp)


@lru_cache(maxsize=None)
def attack_grid(char_id: str) -> tuple[Variant, ...]:
    """All release-precision ATK alternatives and their roll counts."""
    build = BUILDS[char_id]
    base = base_stat(char_id)
    mains = build.mains.count("atk%")
    fixed = base * (1 + mains * D(".432")) + D("352.8")
    return tuple(sorted(_grid(base, fixed, build.atk, FLAT, PCT, 5, 6 - mains)))


def attack_candidates(char_id: str) -> tuple[float, ...]:
    """Sorted possible ATKs. Several choices differ by only 0.000003 ATK."""
    return tuple(sorted({float(item.value) for item in attack_grid(char_id)}))


@lru_cache(maxsize=None)
def _other_rolls(char_id: str) -> dict[str, int]:
    """One low-roll way to satisfy each remaining display for these builds."""
    b = BUILDS[char_id]
    hp, defense = base_stat(char_id, "hp"), base_stat(char_id, "def")
    def cheapest(rows):
        return min(rows, key=lambda r: r.flat_rolls + r.pct_rolls)

    h = cheapest(_grid(hp, hp + D("705.6"), b.hp, HP, PCT, 5))
    d = cheapest(_grid(defense, defense, b.defense, FLAT, DEF_PCT))
    speed = _lv80("character_promotions", char_id, "spd")
    if char_id == "1502":
        speed = speed * D("1.06") + D("25.032")  # Diviner and +15 boots
    speed += _trace(char_id, "SpeedDelta")
    sp = min(n for gain, n, _ in _rolls(SPD, b.speed + 1 - speed) if int(speed + gain) == b.speed)
    crit = {s: min(n for _, n, _ in crit_rolls(char_id, s, body=s in b.mains)) for s in ("cr", "cd")}
    return {"hp": h.flat_rolls, "hp%": h.pct_rolls, "def": d.flat_rolls,
            "def%": d.pct_rolls, "spd": sp, **crit}


def _allocate(rolls: dict[str, int], mains: tuple[str, ...]) -> tuple[dict[str, int], ...]:
    """Place tracked roll counts on pieces, then fill unused lines.

    A +15 five-star relic has four different substats and eight or nine
    total rolls. Any extra steps from 0 to twice a substat's roll count
    can be distributed independently once those rolls have legal homes.
    """
    slots = tuple({} for _ in mains)
    names = sorted((s for s in rolls if rolls[s]), key=lambda s: -rolls[s])

    def place(i):
        if i == len(names):
            return all(slots)  # at most three untracked substats per piece
        stat = names[i]
        order = sorted(range(len(slots)), key=lambda j: (len(slots[j]), sum(slots[j].values())))
        choices = []
        for j in order:
            piece = slots[j]
            used = sum(piece.values())
            # Leave at least one roll for every unfilled line.
            hi = 6 + len(piece) - used if mains[j] != stat and len(piece) < 4 else 0
            lo = max(1, 8 - used) if len(piece) == 3 else 1
            choices.append([*range(hi, lo - 1, -1), 0])

        def spread(k, left):
            if left == 0:
                return place(i + 1)
            if left > sum(c[0] for c in choices[k:]):
                return False
            piece = slots[order[k]]
            for n in choices[k]:
                if n > left:
                    continue
                if n:
                    piece[stat] = n
                if spread(k + 1, left - n):
                    return True
                piece.pop(stat, None)
            return False
        return spread(0, rolls[stat])

    if not place(0):
        raise ValueError("This roll assignment has no legal allocation")
    for piece in slots:
        for filler in ("break", "ehr", "res")[:4 - len(piece)]:
            piece[filler] = 1
        if sum(piece.values()) < 8:
            piece["break"] += 8 - sum(piece.values())
    return slots


def example_relics(char_id: str, variant: Variant) -> tuple[dict[str, int], ...]:
    """Witness for one ATK value, without claiming to identify the real relics."""
    rolls = dict(_other_rolls(char_id), atk=variant.flat_rolls)
    rolls["atk%"] = variant.pct_rolls
    return _allocate(rolls, BUILDS[char_id].mains)


if __name__ == "__main__":
    for cid in CRIT_DISPLAY:
        cr, cd = crit_stats(cid)
        print(f"{cid}  CR {cr:.5f}  CD {cd:.5f}")
        if cid in BUILDS:
            grid = attack_grid(cid)
            print(f"  Base ATK {base_stat(cid)}   {len(set(r.units for r in grid))} weights, "
                  f"{len(grid)} release variants")
            print("  ATK             flat rolls + steps    ATK% rolls + steps")
            for row in grid:
                example_relics(cid, row)
                print(f"  {row.value:13.8f}   {row.flat_rolls:2} + {row.flat_steps:2}"
                      f"               {row.pct_rolls:2} + {row.pct_steps:2}")
