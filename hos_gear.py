"""Rank Silver Wolf's full relic builds against the HoS conditional opening."""

import argparse
from collections import Counter
from dataclasses import replace
from pathlib import Path

import catalog
from hos import Build, search
from relics import assignments, inventory
from zero import read


def rank(pool, build=Build(), limit=100):
    pieces, slots = inventory({"SW": dict(hp=1, atk=1, defense=1, speed=110)}, pool)
    cache = {}
    rows = []
    groups = catalog.families(slots, pieces, {"SW": "sw999"})
    for j, plan in enumerate(assignments(slots, groups=groups)):
        if j >= limit:
            raise ValueError("Build budget reached. Narrow the inventory or raise --limit")
        keys = plan["SW"]
        bonus = Counter()
        for key in keys:
            piece, stats = pieces[key]
            bonus.update(stats)
        speed = round(110 + 9 + 12 + bonus["speed"], 6)
        b = replace(build, speed=(speed, *build.speed[1:]))
        try:
            b.check()
        except ValueError:
            rows.append((None, speed, bonus, keys))
            continue
        if speed not in cache:
            cache[speed] = search(b)[0]
        rows.append((cache[speed], speed, bonus, keys))
    return sorted(rows, key=lambda row: -row[0].hits if row[0] else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--relics", type=Path, default=Path(__file__).with_name("sw_relics.json"))
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--pearl-e", type=int, choices=(0, 1, 2), default=0)
    ap.add_argument("--aha-e", type=int, choices=(0, 1), default=0)
    args = ap.parse_args()
    try:
        rows = rank(read(args.relics), Build(pearl_e=args.pearl_e, aha_e=args.aha_e), args.limit)
    except (OSError, ValueError, KeyError) as e:
        ap.error(str(e))
    print("First enhanced basic only | conditional on enemy coverage and restricted policy set")
    print("Combat SPD | successful openings | CRIT DMG from pieces | equipment")
    for score, speed, bonus, keys in rows:
        label = f"{score.hits}/{score.total}" if score else "UNSUPPORTED"
        print(f"{speed:10.3f} | {label:>19} | {bonus['crit_dmg']:>20.3%} | {' '.join(keys)}")
    if rows and rows[0][0] and rows[0][0].example:
        best = rows[0][0]
        print("Top opening", best.plan)
        print(*best.example[1].state.log, sep="\n")
    else:
        print("No winning opening observed in eligible builds. See HOS.md.")


if __name__ == "__main__":
    main()
