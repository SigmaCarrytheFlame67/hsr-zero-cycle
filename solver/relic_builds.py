"""Construct, validate and score equippable +15 five-star relics for Auto SPD.

A speed sample is always converted to six pieces before entering combat.  All
figures used in combat come from those pieces, including incidental substats.
The allocation heuristic optimizes useful lines, not the probability of drops.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
import json
import math
from pathlib import Path

import roster

DATA = json.loads((Path(__file__).parent / "data/relic_params.json").read_text(encoding="utf-8"))
SLOTS = ("Head", "Hands", "Body", "Feet", "Sphere", "Rope")
MAINS = tuple({p: round(base + 15 * add, 12) for p, (base, add) in row.items()}
              for row in DATA["mains"])
SUBS = {p: tuple(v) for p, v in DATA["subs"].items()}
SPD, HP, ATK, DEF = "SpeedDelta", "HPAddedRatio", "AttackAddedRatio", "DefenceAddedRatio"
CR, CD = "CriticalChanceBase", "CriticalDamageBase"
ERR, HEAL, BE = "SPRatioBase", "HealRatioBase", "BreakDamageAddedRatioBase"
EHR, RES = "StatusProbabilityBase", "StatusResistanceBase"
FHP, FATK, FDEF = "HPDelta", "AttackDelta", "DefenceDelta"
NAMES = {SPD: "SPD", HP: "HP%", ATK: "ATK%", DEF: "DEF%", CR: "CRIT Rate", CD: "CRIT DMG",
         ERR: "Energy Regen", HEAL: "Healing", BE: "Break Effect", EHR: "Effect Hit Rate",
         RES: "Effect RES", FHP: "Flat HP", FATK: "Flat ATK", FDEF: "Flat DEF"}
for key in MAINS[4]:
    if key not in NAMES:
        NAMES[key] = key.removesuffix("AddedRatio").replace("Thunder", "Lightning") + " DMG"
LOOKUP = {x.lower(): k for k, name in NAMES.items() for x in (k, name)}
LOOKUP.update({"speed": SPD, "cr": CR, "cd": CD, "atk": ATK, "def": DEF, "hp": HP,
               "err": ERR, "ehr": EHR, "be": BE, "res": RES, "heal": HEAL})
CATEGORIES = {HP: "HP", DEF: "Defence", ATK: "Attack", CR: "CriticalChance", CD: "CriticalDamage",
              RES: "StatusResistance", EHR: "StatusProbability", BE: "BreakDamage", SPD: "Speed"}
FLAT = {ATK: FATK, HP: FHP, DEF: FDEF}


def _value(stat, number):
    if stat in (FHP, FATK, FDEF, SPD):
        return f"{number:.3f}".rstrip("0").rstrip(".")
    return f"{number * 100:.4f}".rstrip("0").rstrip(".") + "%"


def sub_value(stat, tiers):
    base, step, _ = SUBS[stat]
    return base * len(tiers) + step * sum(tiers)


@dataclass(frozen=True, slots=True)
class Line:
    stat: str
    tiers: tuple[int, ...]  # 0/1/2 per actual roll, initial line first

    @property
    def value(self):
        return sub_value(self.stat, self.tiers)


@dataclass(frozen=True, slots=True)
class Piece:
    slot: int
    main: str
    lines: tuple[Line, ...]
    initial: int = 4

    @property
    def rolls(self):
        return sum(len(line.tiers) for line in self.lines)

    def validate(self):
        if self.slot not in range(6) or self.main not in MAINS[self.slot]:
            raise ValueError(f"Illegal main stat {self.main!r} for piece {self.slot}")
        if self.initial not in (3, 4) or len(self.lines) != 4:
            raise ValueError("A +15 relic must have four lines and start with three or four")
        if len({line.stat for line in self.lines}) != 4:
            raise ValueError("Duplicate substat on one piece")
        for line in self.lines:
            if line.stat == self.main:
                raise ValueError(f"{SLOTS[self.slot]} cannot roll its own main stat")
            if line.stat not in SUBS:
                raise ValueError(f"No substat for {line.stat}")
            if not 1 <= len(line.tiers) <= self.initial + 2:
                raise ValueError(f"Too many or too few rolls of {line.stat}")
            if any(type(t) is not int or not 0 <= t <= SUBS[line.stat][2] for t in line.tiers):
                raise ValueError(f"Illegal roll tier for {line.stat}")
        if self.rolls != self.initial + 5:
            raise ValueError("A +15 relic has exactly five enhancement events")

    def report(self, counted):
        return dict(slot=SLOTS[self.slot], initial=self.initial, rolls=self.rolls,
                    main=NAMES[self.main], main_key=self.main, main_value=MAINS[self.slot][self.main],
                    main_text=_value(self.main, MAINS[self.slot][self.main]),
                    lines=[dict(key=x.stat, name=NAMES[x.stat], value=x.value,
                                text=_value(x.stat, x.value), count=len(x.tiers), counted=x.stat in counted,
                                tiers=list(x.tiers),
                                values=[_value(x.stat, sub_value(x.stat, (t,))) for t in x.tiers])
                           for x in self.lines])


@dataclass(frozen=True, slots=True)
class Gear:
    pieces: tuple[Piece, ...]
    counted: tuple[str, ...]
    budget: int

    def counts(self):
        counts = Counter()
        for piece in self.pieces:
            for line in piece.lines:
                counts[line.stat] += len(line.tiers)
        return counts

    @property
    def useful(self):
        counts = self.counts()
        return sum(counts[k] for k in self.counted)

    def validate(self):
        if tuple(p.slot for p in self.pieces) != tuple(range(6)):
            raise ValueError("Expected head, hands, body, feet, sphere and rope")
        if SPD not in self.counted or not set(self.counted) <= SUBS.keys():
            raise ValueError("SPD must be budgeted along with valid substats")
        for p in self.pieces:
            p.validate()
        if self.useful > self.budget:
            raise ValueError("Useful rolls exceed the shared budget")
        if self.counts()[SPD] > sum(p.initial + 2 for p in self.pieces if p.main != SPD):
            raise ValueError("SPD exceeds the equippable ceiling")
        return self

    def totals(self):
        values = Counter()
        for p in self.pieces:
            values[p.main] += MAINS[p.slot][p.main]
            for line in p.lines:
                values[line.stat] += line.value
        return values


@dataclass(frozen=True, slots=True)
class Plan:
    initial: int
    budget: int
    boot_options: tuple[str, ...]
    mains: tuple[str, ...]
    priorities: tuple[tuple[str, float], ...]
    goals: tuple[tuple[str, float], ...]
    static: tuple[tuple[str, float], ...]
    element: str
    base_speed: float
    tier: int
    speed_tier: int  # -1 permits all individual tiers

    @property
    def counted(self):
        return (SPD, *(k for k, _ in self.priorities))


def _static_props(unit):
    """Only unconditional panel stats. Conditional combat effects live in the engine."""
    c = roster.character_by_id(unit.char_id)
    lc = roster.light_cone_by_id(unit.cone_id)
    props = Counter(c["trace_stats"])
    props[CR] += c["base_stats"]["crit_rate"]
    props[CD] += c["base_stats"]["crit_dmg"]
    for sid in (unit.cavern_id, unit.planar_id):
        if sid == "mixed":
            continue
        for tier in roster._table("relic_sets")[sid]["properties"]:
            for row in tier:
                props[row["type"]] += row["value"]
    if lc["path"] == unit.path:
        rank = roster._table("light_cone_ranks").get(unit.cone_id, {})
        passive = rank.get("properties") or []
        if passive:
            for row in passive[unit.superimposition - 1]:
                props[row["type"]] += row["value"]
        if unit.cone_id == "23058":
            # Until the Flowers Bloom Again, including its Max Energy passive.
            _, _, _, err, base, step, limit = rank["params"][unit.superimposition - 1]
            props[ERR] += err + step * int(min(limit, max(0., unit.max_energy - base)) // 10)
    return props


def _speed(unit, props):
    # Preserve flat trace SPD outside percentage multipliers.
    return round(unit.base_spd * (1 + props["SpeedAddedRatio"]) + props[SPD], 9)


def _main_option(value, slot, element):
    if value in (None, "", "auto"):
        return None
    stat = element if value in ("element", "dmg") else LOOKUP.get(str(value).lower())
    if stat not in MAINS[slot]:
        raise ValueError(f"Invalid main stat {value!r} for {SLOTS[slot]}")
    return stat


def make_plan(u, raw, max_subs):
    static = _static_props(u)
    element = ("Thunder" if u.element == "Lightning" else u.element) + "AddedRatio"
    weights = DATA["weights"].get(u.char_id, {})
    primary = max((HP, DEF, ATK), key=lambda k: weights.get(CATEGORIES[k], 0.))
    if u.hp_scaling or u.char_id in ("1403", "1512"):
        primary = HP
    elif u.char_id == "1503":
        primary = DEF
    elif weights.get(CATEGORIES[primary], 0.) <= .1:
        primary = ATK
    raw_mains = raw.get("relic_mains") or {}
    if not isinstance(raw_mains, dict):
        raise ValueError("Relic main stats must be a mapping of piece to main")
    mains = [FHP, FATK, None, primary, None, None]
    # Treat the entered panel as a preference. Do not copy any of these stats
    # into a result without constructing the corresponding pieces.
    if u.path == "Abundance" or u.char_id == "1409":
        body = HEAL
    elif weights.get("StatusProbability", 0.) >= .8 and u.ehr >= .4:
        body = EHR
    elif max(weights.get("CriticalDamage", 0.), weights.get("CriticalChance", 0.)) < .5:
        body = primary
    else:
        body = CD if u.cd - static[CD] > max(.6, 2 * (u.cr - static[CR])) else CR
    mains[2] = body
    mains[4] = element if u.dmg_bonus > static[element] + .19 and element in MAINS[4] else primary
    if u.err > 1. + static[ERR] + .09 and u.max_energy > 0 and u.char_id not in ("1308", "1511", "1506"):
        mains[5] = ERR
    else:
        mains[5] = BE if weights.get("BreakDamage", 0.) >= .8 else primary
    boots = (primary, SPD)
    aliases = {"boots": "feet", "orb": "sphere"}
    for key, value in raw_mains.items():
        k = aliases.get(key.lower(), key.lower())
        if k not in tuple(s.lower() for s in SLOTS):
            raise ValueError(f"Unknown relic piece {key!r}")
        slot = next(i for i, name in enumerate(SLOTS) if name.lower() == k)
        main = _main_option(value, slot, element)
        if main:
            mains[slot] = main
            if slot == 3:
                boots = (main,)
    priority = {k: weights.get(cat, 0.) for k, cat in CATEGORIES.items()
                if k != SPD and weights.get(cat, 0.) >= .35}
    priority[primary] = max(.4, priority.get(primary, 0.))
    priority[FLAT[primary]] = .4 * priority[primary]
    if u.planar_id == "310":
        priority[RES] = max(.6, priority.get(RES, 0.))
    goals = {CR: min(1., u.cr), CD: u.cd, EHR: u.ehr, RES: max(u.res, .3 if u.planar_id == "310" else 0.),
             BE: u.be, HP: (u.hp - MAINS[0][FHP]) / u.base_hp - 1., DEF: u.defense / u.base_def - 1.,
             ATK: (u.atk - MAINS[1][FATK]) / u.base_atk - 1.}
    initial = int(raw.get("initial_substats", 4))
    if initial not in (3, 4):
        raise ValueError("Initial lines must be 3 or 4")
    tier = int(raw.get("substat_tier", 1))
    speed_tier = int(raw.get("speed_tier", -1))
    if tier not in (0, 1, 2) or speed_tier not in (-1, 0, 1, 2):
        raise ValueError("Invalid relic roll tier")
    if not math.isfinite(max_subs) or not 0 <= max_subs <= 54:
        raise ValueError("Useful roll budget must be in 0..54")
    return Plan(initial, int(max_subs), boots, tuple(mains), tuple(priority.items()),
                tuple(goals.items()), tuple(static.items()), element, _speed(u, static), tier, speed_tier)


@lru_cache(maxsize=256)
def _speeds(boots, base, initial, budget, tier):
    base_roll, step, maximum = SUBS[SPD]
    options = []
    for boot in boots:
        n_pieces = 5 if boot == SPD else 6
        start = base + (MAINS[3][SPD] if boot == SPD else 0.)
        for count in range(1 + min(n_pieces * (initial + 2), budget)):
            levels = range(maximum * count + 1) if tier < 0 else (tier * count,)
            for steps in levels:
                value = round(start + base_roll * count + step * steps, 9)
                options.append((value, boot, count, steps))
    # Distinct roll counts can sum to the same SPD. Keep the least expensive
    # way of reaching each point, then binary search this grid at each step.
    cheapest = {}
    for row in options:
        value, boot, count, steps = row
        old = cheapest.get(value)
        if old is None or (count, abs(count - steps)) < (old[2], abs(old[2] - old[3])):
            cheapest[value] = row
    return tuple(sorted(cheapest.values()))


def speeds(plan):
    return _speeds(plan.boot_options, plan.base_speed, plan.initial, plan.budget, plan.speed_tier)


@lru_cache(maxsize=1024)
def _assign_counts(mains, counted, initial, budget, spd_count):
    """Enumerate legal line and upgrade counts for each piece, then share the budget.

    A three-line start spends +3 revealing the fourth line. The remaining
    upgrades, including repeated hits, must all fit on the four existing lines.
    """
    eligible = [i for i, main in enumerate(mains) if main != SPD]
    speed = [0] * 6
    for i in range(spd_count):
        speed[eligible[i % len(eligible)]] += 1
    if max(speed) > initial + 2:
        raise ValueError("Requested SPD cannot fit on these pieces")
    allowed = set(counted) - {SPD}
    filler = set(SUBS) - set(counted)
    choices = []
    for slot, main in enumerate(mains):
        n = speed[slot]
        lines_left = 4 - int(n > 0)
        room = initial + 5 - n
        upgrades = room - lines_left
        opts = {}
        for useful_starts in range(lines_left + 1):
            other_starts = lines_left - useful_starts
            if useful_starts > len(allowed - {main}) or other_starts > len(filler - {main}):
                continue
            for extra in range(upgrades + 1):
                if (not useful_starts and extra) or (not other_starts and extra < upgrades):
                    continue
                # Prefer several useful lines over concentrating upgrades
                # onto a single line. Every permitted count is discrete.
                opts[useful_starts + extra] = useful_starts
        choices.append(opts)
    # Exact, bounded knapsack for count allocations, breaking ties by spread.
    remaining = budget - spd_count
    current = {0: (0, ())}
    for n, opts in zip(speed, choices):
        nxt = {}
        for previous, (cost, route) in current.items():
            for count, starts in opts.items():
                total = previous + count
                if total > remaining:
                    continue
                new_cost = cost + (count + n) ** 2
                if total not in nxt or nxt[total][0] > new_cost:
                    nxt[total] = new_cost, route + ((n, count, starts),)
        current = nxt
    if not current:
        raise ValueError("Main stats and budget cannot produce six legal pieces")
    return current[max(current)][1]


def _pick_stat(available, priority, goals, values, counts):
    def score(key):
        weight = priority[key]
        gap = goals.get(key, 0.) - values[key]
        if key == CR and values[CR] >= 1. - 1e-9:
            return 0., 0
        if key == RES and values[RES] < goals[RES]:
            return 5., 0
        adj = 1. + min(2., max(0., gap / sub_value(key, (1,))) * .25)
        if key in (EHR, RES) and gap <= 0:
            adj = .12
        return weight * adj / (1. + counts[key] * .07), -counts[key]
    return max(available, key=score)


@lru_cache(maxsize=2048)
def construct(plan, boot, spd_count, steps):
    if boot not in plan.boot_options or not 0 <= steps <= 2 * spd_count:
        raise ValueError("Illegal boots or SPD roll values")
    if plan.speed_tier >= 0 and steps != spd_count * plan.speed_tier:
        raise ValueError("Roll quality is locked")
    mains = tuple(boot if i == 3 else v for i, v in enumerate(plan.mains))
    allocations = _assign_counts(mains, plan.counted, plan.initial, plan.budget, spd_count)
    pieces = []
    goals, priority = dict(plan.goals), dict(plan.priorities)
    counts = Counter()
    values = Counter(dict(plan.static))
    for i, stat in enumerate(mains):
        values[stat] += MAINS[i][stat]
    # Use mid-tier rolls whenever possible. An integer sum of step indices
    # in 0..2n always corresponds to actual individual low/mid/high rolls.
    q, rem = divmod(steps, max(1, spd_count))
    raw_spd = iter([q + 1] * rem + [q] * (spd_count - rem))
    for i, (n, useful, starts) in enumerate(allocations):
        main = mains[i]
        lines = {}
        if n:
            lines[SPD] = tuple(next(raw_spd) for _ in range(n))
        useful_lines = []
        for j in range(useful):
            available = [k for k in priority if k != main and k not in lines] if j < starts else useful_lines
            key = _pick_stat(available, priority, goals, values, counts)
            if j < starts:
                useful_lines.append(key)
            lines[key] = lines.get(key, ()) + (plan.tier,)
            counts[key] += 1
            values[key] += sub_value(key, (plan.tier,))
        # Fillers are real low-tier rolls, never free extra copies of a
        # budgeted stat. They still contribute to the actual battle panel.
        filler_keys = []
        filler_order = (EHR, RES, BE, FDEF, FHP, FATK, DEF, HP, ATK, CD, CR)
        for j in range(plan.initial + 5 - n - useful):
            if len(lines) < 4:
                key = next(k for k in filler_order if k != main and k not in lines and k not in priority)
                filler_keys.append(key)
            else:
                key = min(filler_keys, key=lambda k: len(lines[k]))
            lines[key] = lines.get(key, ()) + (0,)
        pieces.append(Piece(i, main, tuple(Line(k, v) for k, v in lines.items()), plan.initial))
    gear = Gear(tuple(pieces), plan.counted, plan.budget).validate()
    if gear.counts()[SPD] != spd_count:
        raise ValueError("Internal SPD allocation mismatch")
    return gear


def panel(unit, plan, gear):
    """Rebuild every editable stat. Do not trust cached totals or a rounded SPD."""
    props = Counter(dict(plan.static))
    props.update(gear.totals())
    return dict(panel_spd=_speed(unit, props), cr=props[CR], cd=props[CD],
                atk=unit.base_atk * (1 + props[ATK]) + props[FATK],
                hp=unit.base_hp * (1 + props[HP]) + props[FHP],
                defense=unit.base_def * (1 + props[DEF]) + props[FDEF],
                dmg_bonus=props[plan.element] + props["AllDamageTypeAddedRatio"],
                err=1 + props[ERR], healing=props[HEAL], ehr=props[EHR], res=props[RES], be=props[BE])


def verify(unit):
    plan, gear = unit.relic_plan, unit.gear
    if not unit.auto_spd:
        if gear or plan:
            raise ValueError("Fixed stats should not carry an Auto SPD allocation")
        return
    if not gear or not plan:
        raise ValueError(f"{unit.name} has no equippable Auto SPD allocation")
    gear.validate()
    if gear.counted != plan.counted or gear.budget != plan.budget:
        raise ValueError("The build and its roll budget disagree")
    if plan.static != tuple(_static_props(unit).items()):
        raise ValueError("Relic stats must be recalculated when equipment changes")
    for i, p in enumerate(gear.pieces):
        if p.initial != plan.initial or (p.main not in plan.boot_options if i == 3 else p.main != plan.mains[i]):
            raise ValueError("Relic allocation violates a main-stat or starting-line lock")
        for x in p.lines:
            tier = plan.speed_tier if x.stat == SPD else (plan.tier if x.stat in gear.counted else 0)
            if tier >= 0 and any(t != tier for t in x.tiers):
                raise ValueError("Relic tier differs from the chosen quality")
    for name, value in panel(unit, plan, gear).items():
        if not math.isclose(getattr(unit, name), value, abs_tol=1e-9, rel_tol=1e-12):
            raise ValueError(f"{unit.name} {name} does not match the equipped pieces")


def at_speed(unit, goal):
    plan = unit.relic_plan
    if plan is None or not unit.auto_spd:
        raise ValueError("This unit has fixed panel stats")
    if not math.isfinite(goal):
        raise ValueError("A finite panel speed is required")
    options = speeds(plan)
    # A decimal target may be impossible, especially near base speed. Prefer
    # the closest attainable value and then fewer rolls at the same speed.
    key = lambda o: (round(abs(o[0] - goal), 9), o[2], abs(o[3] - o[2]), -o[0])
    index = bisect_left(options, (goal,))
    value, boot, count, steps = min(options[max(0, index - 1):index + 1], key=key)
    gear = construct(plan, boot, count, steps)
    generated = replace(unit, gear=gear, **panel(unit, plan, gear))
    if abs(value - generated.panel_spd) > 1e-8:
        raise ValueError("Speed sample differs from the actual six-piece panel")
    return generated


def configure(unit, raw, max_subs):
    plan = make_plan(unit, raw, max_subs)
    grid = speeds(plan)
    goal = raw.get("spd_target") or raw.get("spd")
    if goal in (None, "", "auto"):
        goal = roster.character_by_id(unit.char_id)["default_panel"]["spd"]
    result = at_speed(replace(unit, relic_plan=plan, auto_spd=True, spd_min=grid[0][0],
                              spd_max=grid[-1][0]), float(goal))
    verify(result)
    return result


def report(unit):
    verify(unit)
    if not unit.auto_spd:
        return None
    gear, plan = unit.gear, unit.relic_plan
    counts = gear.counts()
    return dict(name=unit.name, cavern=unit.cavern_name, planar=unit.planar_name,
                spd=unit.panel_spd, speed_base=plan.base_speed, speed_bounds=[unit.spd_min, unit.spd_max],
                speed_rolls=counts[SPD], useful=gear.useful, budget=gear.budget,
                total=sum(counts.values()), counted=[NAMES[k] for k in gear.counted],
                counts=dict(counts), panel=panel(unit, plan, gear),
                pieces=[p.report(gear.counted) for p in gear.pieces])
