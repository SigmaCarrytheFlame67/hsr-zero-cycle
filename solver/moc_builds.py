"""4.7 Hoolay showcase cards. Reconstruction is opt-in and separately tested."""
from __future__ import annotations

from functools import lru_cache

from card_relics import recover, equip
from relic_builds import (CR, CD, SPD, DEF, ATK, HP, EHR, RES, BE, ERR, FHP, FDEF, FATK)
from universal_sim import UnitSpec

H, W, R, T = range(4)
IDS = ("1510", "1004", "8008", "1202")
LOADOUTS = (
    ("21034", "131", "327", 0, (CR, ATK, ATK, ATK)),
    ("21061", "110", "mixed", 4, (CR, SPD, ATK, ERR)),
    ("22006", "127", "323", 6, (CD, SPD, HP, ERR)),
    ("21018", "121", "317", 6, (ATK, SPD, ATK, ERR)),
)

# Shown totals. Percentages are 0–100. The card truncates stats and does
# not identify the order of upgrades. See docs/moc for source timestamps.
CARDS = (
    (
        {CR: 6.1, FATK: 35, CD: 15.5, FDEF: 19},
        {CR: 5.8, SPD: 4.60, CD: 17.4, DEF: 5.4},
        {CD: 12.9, DEF: 10.2, ATK: 12.5, FATK: 19},
        {CR: 5.8, FATK: 16, CD: 21.3, FDEF: 40},
        {CR: 8.4, BE: 10.3, CD: 12.3, FDEF: 21},
        {CR: 6.1, SPD: 2.30, CD: 23.9, FHP: 33},
    ),
    (
        {CD: 12.3, ATK: 4.3, SPD: 11.2, HP: 3.4},
        {CD: 11.6, DEF: 5.4, SPD: 8.6, HP: 7.3},
        {CD: 5.8, HP: 12.0, SPD: 6.9, FHP: 80},
        {BE: 5.1, HP: 3.4, EHR: 12.5, FATK: 59},
        {SPD: 7.2, DEF: 5.4, EHR: 12.0, FATK: 16},
        {CR: 3.2, SPD: 15.6, CD: 6.4, HP: 4.3},
    ),
    (
        {CD: 18.1, EHR: 7.7, SPD: 6.9, FATK: 19},
        {CD: 5.8, HP: 8.2, SPD: 6.9, FDEF: 35},
        {SPD: 4., DEF: 8.6, EHR: 15.1, HP: 3.4},
        {CR: 8.7, EHR: 3.4, CD: 12.3, DEF: 10.8},
        {CD: 11.6, EHR: 7.7, SPD: 7.2, RES: 4.3},
        {CD: 10.3, RES: 4.3, SPD: 6.9, DEF: 8.6},
    ),
    (
        {BE: 11., ATK: 3.8, SPD: 9.5, DEF: 4.8},
        {CR: 5.1, ATK: 7.7, SPD: 6.3, HP: 7.7},
        {SPD: 9.2, FDEF: 16, RES: 7.7, FHP: 80},
        {CR: 3.2, EHR: 8.2, CD: 23.3, HP: 8.2},
        {CD: 18.7, HP: 4.3, SPD: 9.5, RES: 4.3},
        {SPD: 4.6, RES: 3.4, CD: 11., FHP: 118},
    ),
)

# A single legal example retaining the printed CR and ATK rolls. These two
# lines are not determined by the battle's HP and AV. See tools/moc_gear.py.
HANDS_EXAMPLE = {CR: 5.1, ATK: 7.7, SPD: 4.3, DEF: 10.2}


@lru_cache(maxsize=8)
def pieces(slot, *, alternate=False):
    rows = list(CARDS[slot])
    if alternate and slot == T:
        rows[1] = HANDS_EXAMPLE
    return recover((FHP, FATK) + LOADOUTS[slot][-1], rows)


def character(slot, *, alternate=False):
    cone, cavern, planar, eidolon, _ = LOADOUTS[slot]
    u = UnitSpec.from_ui(slot, dict(char_id=IDS[slot], cone_id=cone,
                         superimposition=5, eidolon=eidolon, cavern_id=cavern,
                         planar_id=planar, spd=100.))
    return equip(u, pieces(slot, alternate=alternate))


def team(*, alternate=False):
    return [character(i, alternate=alternate) for i in range(4)]
