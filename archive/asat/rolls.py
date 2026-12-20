"""Validate and total the stats on one 5-star +15 relic. See ROLLS.md."""

from __future__ import annotations

from collections.abc import Mapping

SLOTS = ("head", "hands", "body", "feet", "sphere", "rope")
_COMMON = ("hp_pct", "atk_pct", "defense_pct")
MAIN_STATS = {
    "head": ("hp",),
    "hands": ("atk",),
    "body": _COMMON + ("crit_rate", "crit_dmg", "healing_bonus", "ehr"),
    "feet": _COMMON + ("speed",),
    "sphere": _COMMON + ("dmg_bonus",),
    "rope": _COMMON + ("break_effect", "err"),
}
MAIN_VALUES = {
    "hp": 705.6,
    "atk": 352.8,
    "hp_pct": 0.432,
    "atk_pct": 0.432,
    "defense_pct": 0.54,
    "speed": 25.032,
    "crit_rate": 0.324,
    "crit_dmg": 0.648,
    "healing_bonus": 0.345606,
    "ehr": 0.432,
    "dmg_bonus": 0.388803,
    "break_effect": 0.648,
    "err": 0.194394,
}

# Five-star sub-affix coefficients (low value, step to the next tier).
# Use integer millionths until the final sum to preserve equality between
# equivalent sequences. E.g. a low and a high give exactly two medium rolls.
_SUB = {
    "hp": (33_870_000, 4_233_760),
    "atk": (16_935_000, 2_116_880),
    "defense": (16_935_000, 2_116_880),
    "speed": (2_000_000, 300_000),
    "hp_pct": (34_560, 4_320),
    "atk_pct": (34_560, 4_320),
    "defense_pct": (43_200, 5_400),
    "crit_rate": (25_920, 3_240),
    "crit_dmg": (51_840, 6_480),
    "ehr": (34_560, 4_320),
    "effect_res": (34_560, 4_320),
    "break_effect": (51_840, 6_480),
}
SUB_STATS = tuple(_SUB)


def stats(piece: Mapping) -> dict[str, float]:
    """Return sparse, unrounded contributions, including the main stat.

    Roll lists include the first appearance of each substat. Tiers 0, 1, 2
    mean low, medium, high. The sphere's dmg_bonus is for a matching element.
    Set names are labels. The caller handles set bonuses and gear assignment.
    """
    if not isinstance(piece, Mapping):
        raise ValueError("A relic must be an object")
    for field in ("id", "set", "slot", "main"):
        if not isinstance(piece.get(field), str) or not piece[field].strip():
            raise ValueError(f"Relic {field} must be a nonempty string")
    tag = piece["id"]
    if piece.get("rarity", 5) != 5 or piece.get("level", 15) != 15:
        raise ValueError(f"{tag}: only 5-star +15 relics are supported")
    slot, main = piece["slot"], piece["main"]
    if slot not in MAIN_STATS or main not in MAIN_STATS[slot]:
        raise ValueError(f"{tag}: invalid main stat {main!r} for slot {slot!r}")
    subs = piece.get("subs")
    if not isinstance(subs, Mapping) or len(subs) != 4:
        raise ValueError(f"{tag}: expected four distinct substats")
    if main in subs:
        raise ValueError(f"{tag}: substat repeats the main stat {main!r}")
    total = 0
    result = {main: MAIN_VALUES[main]}
    for name, tiers in subs.items():
        if name not in _SUB:
            raise ValueError(f"{tag}: invalid substat {name!r}")
        if (
            not isinstance(tiers, list)
            or not 1 <= len(tiers) <= 6
            or any(type(t) is not int or t not in (0, 1, 2) for t in tiers)
        ):
            raise ValueError(f"{tag}: {name} needs 1 to 6 integer tiers from 0 to 2")
        total += len(tiers)
        low, step = _SUB[name]
        result[name] = (low * len(tiers) + step * sum(tiers)) / 1_000_000
    if total not in (8, 9):
        raise ValueError(f"{tag}: expected 8 or 9 rolls including initial substats, got {total}")
    return result
