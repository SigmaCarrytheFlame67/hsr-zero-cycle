"""Reproducible wall-clock samples, including deliberately budget-limited searches."""

import argparse
import json
import platform
from copy import deepcopy
from math import prod
from pathlib import Path
from time import perf_counter

from engine import run
from hos import Build, search
from hos_gear import rank
from relics import optimize
from zero import read


def example(label, fn):
    start = perf_counter()
    r = fn()
    if isinstance(r, list):
        s = r[0] if hasattr(r[0], "hits") else r[0][0]
        r = {"status": "opener", "cases": s.total, "hits": s.hits, "compared": len(r)}
    row = {
        k: v
        for k, v in r.items()
        if k
        in (
            "status",
            "cases",
            "hits",
            "compared",
            "checked",
            "bounds",
            "limits",
            "states",
            "cache_hits",
        )
    }
    row["case"] = label
    row["seconds"] = round(perf_counter() - start, 4)
    print(json.dumps(row), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--nodes", type=int, default=20000)
    ap.add_argument("--seconds", type=float, default=6)
    args = ap.parse_args()

    def data(key):
        return read(Path(__file__).with_name(key + ".json"))

    t, stage, bases, pool = map(data, ("team", "stage", "bases", "demo_relics"))
    print(platform.python_implementation(), platform.python_version(), platform.machine())
    example(
        "Serval 8 builds",
        lambda: optimize(data("duel"), data("duel_stage"), data("duel_bases"), pool),
    )
    example("HoS 56 prefixes", lambda: search(Build()))
    example("HoS 8 builds, equal SPD cached", lambda: rank(data("sw_relics")))
    example("Training 8 builds", lambda: optimize(t, stage, bases, pool, seconds=60))
    # Duplicate the two synthetic roles to give four different turn gauges.
    # Hold all other stats fixed and branch on repeated boss hits.
    t["units"] += deepcopy(t["units"])
    for u in t["units"][2:]:
        u["name"] += " 2"
        u["speed"] += 4
    stage["phases"][0]["events"][0]["repeat"] = 50
    stage["phases"][0]["hp"] = 32000
    for av in (150, 300):
        stage["deadline"] = av
        for mode in ("any", "best"):
            example(
                f"Training 4 actors {av} AV {mode}",
                lambda: run(t, stage, nodes=args.nodes, seconds=args.seconds, mode=mode),
            )
    for n in (3, 5, 10):
        print(f"{n} usable candidates per slot per unit, disjoint pools: {n**24:,} builds")
        if n >= 4:
            print(f"{n} shared per slot, no repeats: {prod(range(n - 3, n + 1)) ** 6:,} builds")


if __name__ == "__main__":
    main()
