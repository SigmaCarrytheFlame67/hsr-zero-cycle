"""Single-target, single-packet formulas for the fixed 4.7 E0 Elation team.

The caller chooses targets, updates status durations and resolves kills. Inputs
and defaults represent displayed equipment stats plus the stage's flat bonuses.
See HITS.md for assumptions, data provenance and examples.
"""

from __future__ import annotations

from math import ceil, floor, isfinite

from damage import hit_damage

SW, YG, PEARL, AHA = range(4)
ELEMENTS = ("Imaginary", "Physical", "Ice", "Quantum")
ATK = (1591.0, 1866.0, 1801.0, 2055.0)
DEFENSE = (1507.0, 1545.0, 4029.0, 1443.0)
CR = (0.793, 0.768, 0.173, 0.834)
CD = (2.735, 1.422, 0.974, 2.216)
SPEED = (185.0, 211.0, 172.0, 172.0)
ZERO = (0.0, 0.0, 0.0, 0.0)

# Default stat source, damage basis, per-hit coefficient BEFORE splitting.
# A None stat source means the attack delegates scaling to another unit.
PACKETS = {
    "sw_basic": (SW, "atk", 1.0),
    "sw_skill": (SW, "atk", 1.6),
    "sw_extra": (SW, "elation", 0.40),
    "sw_bounce": (SW, "elation", 2.4 / 100),
    "sw_box": (SW, "elation", 0.90),
    "sw_tech": (SW, "elation", 0.90),
    "sw_sword": (SW, "true", 0.20),
    "sw_finisher": (SW, "elation", 1.0),
    "sw_instant": (SW, "elation", 0.90),
    "yg_basic": (YG, "atk", 0.90),
    "yg_adjacent": (YG, "atk", 0.30),
    "yg_instant": (YG, "elation", 1.0),
    "yg_bounce": (YG, "elation", 0.20),
    "yg_boon": (None, "elation", 0.20),
    "pearl_basic": (PEARL, "defense", 0.90),
    "pearl_eba": (PEARL, "defense", 1.0),
    "pearl_extra": (PEARL, "elation", 0.15),
    "pearl_copy": (None, "elation", 0.60),
    "pearl_instant": (PEARL, "elation", 0.0),
    "pearl_proc": (None, "elation", 0.40),
    "aha_basic": (AHA, "elation", 0.50),
    "aha_skill": (AHA, "elation", 0.50),
    "aha_extra": (None, "elation", 0.20),
    "aha_ult": (AHA, "elation", 2.0),
    "aha_bounce": (AHA, "elation", 0.60),
    "aha_instant": (AHA, "elation", 0.60),
    "aha_true": (AHA, "true", 0.20),
}
SPLIT = {"sw_box", "sw_tech", "sw_finisher", "aha_true"}
INSTANT = {"sw_instant", "yg_instant", "yg_bounce", "aha_instant"}


def _source(s, skill, actor):
    if skill not in PACKETS:
        raise ValueError(f"Unknown packet {skill!r}")
    unit = PACKETS[skill][0]
    if unit is not None:
        return unit
    if actor is None and skill in ("pearl_copy", "aha_extra"):
        actor = getattr(s, "archetype" if skill == "pearl_copy" else "owner", None)
    if type(actor) is not int or not 0 <= actor < 4:
        raise ValueError(f"{skill} requires an actor in 0..3")
    return actor


def element(s, skill, actor=None):
    """Element to use for RES. True packets ignore it during damage resolution."""
    unit = _source(s, skill, actor)
    return "Ice" if skill == "pearl_copy" else ELEMENTS[unit]


def _on(s, key):
    return bool(getattr(s, key, False))


def _active(s, key, unit):
    """Accept either per-recipient timers or one status shared by the party."""
    timers = getattr(s, key, 0)
    return bool(timers[unit] if isinstance(timers, (tuple, list)) else timers)


def _dreamlit(s, unit, *, crit=False):
    """Dreamlit Actor refreshes separately for each caster (Equip46, set 133)."""
    aha = _active(s, "dreamcd" if crit else "dreamlit", unit)
    pearl = (
        not _on(s, "pearl_eagle")
        and getattr(s, "pearl_dreamlit", True)
        and _active(s, "pearl_cd" if crit else "pearl_lit", unit)
    )
    return (0.12 if crit else 0.16) * (aha + pearl)


def _direct(s, unit):
    """Elation before Yao Guang's nonrecursive sharing."""
    speed = getattr(s, "speed", SPEED)[unit]
    if unit == SW:
        value = 0.10 + 0.08 + getattr(s, "sw_luck", 0.20) * min(2, getattr(s, "luck", 0))
        if speed >= 160:
            value += 0.5 + 0.02 * min(100, floor(speed - 160))
    elif unit == YG:
        value = 0.10
        if speed >= 120:
            value += 0.30 + 0.01 * min(200, floor(speed - 120))
    elif unit == PEARL:
        defense = getattr(s, "defense", DEFENSE)[unit]
        value = 0.10
        if defense >= 2400:
            value += 0.32 + 0.03 * min(36, floor((defense - 2400) / 100))
    else:
        value = 1.5 if speed >= 150 else 1.2 if speed >= 125 else 0.0
    value += 0.20 * getattr(s, "mushy_wear", ZERO)[unit]
    value += 0.10 * _on(s, "diviner")
    value += 0.20 * (getattr(s, "owner", -1) == unit)
    value += _dreamlit(s, unit)
    return value


def elation(s, unit):
    """Current Elation as a fraction, with the zone applied once."""
    return _direct(s, unit) + (0.20 * _direct(s, YG) if _on(s, "zone") else 0.0)


def crit_stats(s, unit):
    """Effective crit probability and additional crit damage for one attacker."""
    rate = getattr(s, "cr", CR)[unit] + 0.10 * _on(s, "fortune")
    cd = getattr(s, "cd", CD)[unit]
    cd += 0.30 * _on(s, "fortune") + 0.40 * _active(s, "certified", unit)
    cd += _dreamlit(s, unit, crit=True) + 0.12 * _on(s, "city")
    if unit == SW:
        # Only the MMR points left after reaching 100% CR convert to CD.
        mmr = getattr(s, "mmr", 0)
        used = min(mmr, max(0, ceil((1.0 - rate) / 0.004 - 1e-9)))
        rate += 0.004 * used
        cd += 0.008 * (mmr - used) + 0.40 * _on(s, "ascend")
        peak = max(elation(s, SW), getattr(s, "peak_elation", 0.0))
        cd += 0.32 if peak >= 0.80 else 0.20 if peak >= 0.40 else 0.0
    elif unit == YG:
        pre = getattr(s, "speed", SPEED)[YG] - getattr(s, "entry_speed", 12)
        rate += 0.18 if pre >= 160 else 0.10 if pre >= 120 else 0.0
        cd += 0.60
    elif unit == AHA:
        rate += 0.12 * _on(s, "ascend")
    return min(1.0, max(0.0, rate)), cd


def _crit(s, unit, mode, rng):
    rate, cd = crit_stats(s, unit)
    if mode == "expected":
        return rate * cd
    if mode == "low":
        return cd if rate >= 1 else 0.0
    if mode == "high":
        return cd if rate > 0 else 0.0
    if mode == "sample":
        if rng is None:
            rng = getattr(s, "rng", None)
        if rng is None:
            raise ValueError("Sampled packets need rng or s.rng")
        return cd if rng.random() < rate else 0.0
    raise ValueError(f"Unknown damage mode {mode!r}")


def damage(
    s,
    skill,
    *,
    actor=None,
    points=None,
    targets=1,
    total=0.0,
    resistance=None,
    broken=None,
    vulnerability=0.0,
    mode=None,
    rng=None,
    enhanced=None,
    enemy_level=100,
    reduction=0.0,
):
    """Compute one hit on one target. No mutation except explicit random draws.

    Use points to override the current Banger or Instant resource. Use total for
    the source damage of a True hit. Set enhanced=False on boxes outside EBA.
    """
    unit = _source(s, skill, actor)
    _, kind, coefficient = PACKETS[skill]
    if type(targets) is not int or targets < 1:
        raise ValueError("targets must be a positive integer")
    if skill in SPLIT:
        coefficient /= targets
    if kind == "true":
        return hit_damage(coefficient * total, kind="true")
    if skill == "pearl_instant":
        return 0.0
    if skill == "sw_instant" and not (_on(s, "god") if enhanced is None else enhanced):
        return 0.0
    if points is None:
        if skill in INSTANT:
            points = getattr(s, "points", 0.0)
        else:
            points = getattr(s, "cb", ZERO)[YG if skill == "yg_boon" else unit]
    if not isfinite(points) or points < 0:
        raise ValueError("points must be finite and nonnegative")
    if skill == "sw_tech":
        points = 99
    if skill in ("sw_extra", "pearl_extra", "yg_boon") and points == 0:
        return 0.0
    if skill in ("sw_bounce", "sw_finisher") and points == 0:
        kind = "atk"
    original = 1.0
    if skill in ("sw_bounce", "sw_finisher") or (skill == "sw_box" and enhanced is not False):
        original += 0.15 * min(2, floor(getattr(s, "mmr", 0) / 60))
    if skill == "yg_boon" and _on(s, "ascend"):
        original *= 1.20
    ignore = 0.16 * _on(s, "echo")
    if unit == AHA and _on(s, "ascend"):
        ignore += 0.30
    if unit == SW and kind == "elation":
        ignore += 0.10 + 0.01 * min(10, floor(getattr(s, "punchline_total", 0) / 5))
        ignore += 0.20 * _on(s, "sw_city")
    if resistance is None:
        resistance = 0.0 if element(s, skill, actor) == "Imaginary" else 0.20
    if broken is None:
        broken = _on(s, "broken")
    vulnerability += 0.16 * _on(s, "woe") + 0.22 * _on(s, "pearldebuff")
    if kind == "elation":
        vulnerability += 0.10 * _on(s, "mushy")
    if kind == "elation":
        value = elation(s, unit)
        if skill == "yg_boon":
            value = max(value, elation(s, YG))
        base = coefficient
    else:
        value = 0.0
        if kind == "atk":
            stat = getattr(s, "atk", ATK)[unit]
            if unit == SW:
                stat += 0.12 * 917.28  # first slot, Yao Guang's Lushaka
        else:
            stat = getattr(s, "defense", DEFENSE)[unit]
        base = coefficient * stat
    if mode is None:
        mode = getattr(s, "mode", "expected")
    return hit_damage(
        base,
        kind="elation" if kind == "elation" else "ordinary",
        enemy_level=enemy_level,
        broken=broken,
        original=original,
        crit=True,
        crit_dmg=_crit(s, unit, mode, rng),
        def_ignore=ignore,
        resistance=resistance,
        res_pen=0.20 * _active(s, "respen", unit),
        vulnerability=vulnerability,
        reduction=reduction,
        elation=value,
        punchline=points,
        dmg_bonus=getattr(s, "dmg_bonus", ZERO)[unit],
    )
