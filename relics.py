"""Enumerate legal disjoint inventories. No globally safe SPD dominance rule exists."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from fractions import Fraction
from itertools import product
from math import isfinite
from time import monotonic

import catalog
import rolls
from engine import run
from planner import Unsupported, odds, prob
from profiles import allowed, checknum, need, prepare

SLOTS = ("head", "hands", "body", "feet", "sphere", "rope")
KEYS = "hp hp_pct atk atk_pct defense defense_pct speed speed_pct err crit_rate crit_dmg dmg_bonus elation def_ignore res_pen"


def inventory(bases, pool):
    allowed(pool, "name notes source pieces allowed sets", "inventory")
    need(len(bases) > 0, "Supply at least one optimized character's base stats")
    for b in bases.values():
        allowed(b, "hp atk defense speed", "base stats")
        checknum(b, "hp atk defense speed", 0)
        need(
            all(k in b for k in ("hp", "atk", "defense", "speed")),
            "Base stats require hp, atk, defense, speed",
        )
    need(not set(pool.get("allowed", {})) - set(bases), "allowed contains a unit outside bases")
    pieces = {}
    zones = {}
    for a in pool["pieces"]:
        allowed(a, "slot main subs id set rarity level", "relic")
        key = a["id"]
        need(isinstance(key, str) and key and key not in pieces, "Use unique text relic IDs")
        slot = a["slot"]
        need(slot in SLOTS, f"Invalid slot {slot}")
        group = slot in SLOTS[:4]
        need(zones.setdefault(a["set"], group) == group, "Set used on both planar and cavern slots")
        pieces[key] = (a, rolls.stats(a))
    for name, tiers in pool.get("sets", {}).items():
        allowed(tiers, "2 4", name)
        for patch in tiers.values():
            allowed(patch, KEYS, name)
            checknum(patch, KEYS, -1)
    orders = {}
    for name in bases:
        ids = pool.get("allowed", {}).get(name, list(pieces))
        need(len(ids) == len(set(ids)) and set(ids) <= set(pieces), f"Bad relic IDs for {name}")
        orders[name] = [[key for key in ids if pieces[key][0]["slot"] == slot] for slot in SLOTS]
        need(all(orders[name]), f"Missing candidate slots for {name}")
    return pieces, orders


def build(unit, base, combo, pieces, pool):
    bonus = Counter()
    counts = Counter()
    for key in combo:
        r, stats = pieces[key]
        bonus.update(stats)
        counts[r["set"]] += 1
    for name, n in counts.items():
        for tier in (2, 4):
            if n >= tier:
                rules = pool.get("sets", {}).get(name, {})
                need(str(tier) in rules, f"Missing {tier}pc set rule for {name}")
                bonus.update(rules[str(tier)])
    for k in ("hp", "atk", "defense", "speed"):
        unit[k] = unit.get(k, base[k]) + bonus[k] + base[k] * bonus[k + "_pct"]
    for k in ("crit_rate", "crit_dmg", "err"):
        unit[k] = unit.get(k, 1 if k == "err" else 0) + bonus[k]
    unit["crit_rate"] = min(1, unit["crit_rate"])
    for a in unit["actions"].values():
        d = a.get("damage")
        if not isinstance(d, dict) or d.get("kind") == "true":
            continue
        for k in ("dmg_bonus", "elation", "def_ignore", "res_pen"):
            if bonus[k]:
                d[k] = d.get(k, 0) + bonus[k]
    return {
        "pieces": dict(zip(SLOTS, combo)),
        "sets": dict(counts),
        "combat": {
            k: round(unit[k], 7)
            for k in ("hp", "atk", "defense", "speed", "crit_rate", "crit_dmg", "err")
        },
        "relic_stats": dict(bonus),
    }


def assignments(orders, stop=lambda: False, *, groups=None):
    groups = groups or {name: [slots] for name, slots in orders.items()}

    def choose(names, used, so_far):
        if not names:
            yield so_far
            return
        name = names[0]
        for family in groups[name]:
            slots = [[k for k in group if k not in used] for group in family]
            for picks in product(*slots):
                if stop():
                    return
                yield from choose(names[1:], used.union(picks), {**so_far, name: picks})

    yield from choose(list(orders), set(), {})


def optimize(
    team,
    stage,
    bases,
    pool,
    *,
    max_builds=5000,
    seconds=30,
    nodes=100000,
    min_rate=0,
    policy=False,
    first=False,
):
    """Return the best lower bound, plus an upper bound across all legal builds."""
    start = monotonic()
    need(
        0 <= min_rate <= 1 and max_builds > 0 and seconds > 0 and isfinite(seconds), "Check limits"
    )
    profiles = prepare(team)
    min_rate = prob(min_rate)
    by_name = {u["name"]: i for i, u in enumerate(profiles)}
    need(set(bases) <= set(by_name), "Base name missing from team")
    for u in profiles:
        if u["name"] in bases:
            need(
                any(
                    isinstance(a.get("damage"), dict)
                    and a["damage"].get("stat")
                    or isinstance(a.get("damage"), dict)
                    and a["damage"].get("kind") == "elation"
                    or a.get("advance")
                    or a.get("buff")
                    or a.get("gift")
                    or a.get("extra")
                    for a in u["actions"].values()
                ),
                "Use a stat-based damage formula or a support action",
            )
    pieces, orders = inventory(bases, pool)
    filters = {u["name"]: u["gear_profile"] for u in profiles if "gear_profile" in u}
    families = catalog.families(orders, pieces, filters) if filters else None
    best, low, upper, checked, totalstates = None, 0, 0, 0, 0
    rejected = set()
    limits = set()
    rows = []

    def expired():
        if monotonic() - start >= seconds:
            limits.add("time")
            return True
        return False

    for plan in assignments(orders, expired, groups=families):
        if checked >= max_builds:
            limits.add("builds")
            break
        checked += 1
        ready = deepcopy(profiles)
        items = {}
        for u in ready:
            u.pop("eidolon")  # already applied once
        try:
            for name, keys in plan.items():
                items[name] = build(ready[by_name[name]], bases[name], keys, pieces, pool)
        except Unsupported as exc:
            rejected.add(str(exc))
            upper = 1
            continue
        left = seconds - (monotonic() - start)
        if left <= 0:
            limits.add("time")
            break
        mode = "any" if first and not min_rate else "best"
        result = run(
            dict(team, units=ready), stage, mode=mode, nodes=nodes, seconds=left, policy=policy
        )
        if result["status"] == "UNSUPPORTED":
            rejected.add(result["reason"])
            upper = 1
            if stage.get("unsupported"):
                break
            continue
        totalstates += result["states"]
        p, q = (Fraction(str(x)) for x in result["bounds"])
        upper = max(upper, q)
        if not result["optimal"]:
            limits.update(result["limits"])
        rows.append(dict(loadout=plan, bounds=result["bounds"], status=result["status"]))
        if p > low:
            low = p
            best = dict(equipment=items, battle=result)
        if low == 1 or (first and low > 0 and low >= min_rate):
            if low < 1:
                limits.add("first feasible build")
            break
    if limits & {"builds", "time", "first feasible build"}:
        upper = 1
    if not checked and not limits:
        raise Unsupported("No disjoint six-slot allocation for all optimized characters")
    if best and low >= min_rate:
        status = "FOUND"
    elif rejected:
        status = "UNSUPPORTED"
    elif upper == 0 or upper < min_rate:
        status = "NONE"
    else:
        status = "INCOMPLETE"
    return dict(
        status=status,
        checked=checked,
        states=totalstates,
        objective="maximize adaptive clear probability",
        minimum=odds(min_rate),
        bounds=[odds(low), odds(upper)],
        optimal=(low == upper),
        limits=sorted(limits),
        unsupported=sorted(rejected),
        elapsed_s=round(monotonic() - start, 4),
        best=best,
        comparisons=sorted(rows, key=lambda r: -Fraction(str(r["bounds"][0]))),
    )
