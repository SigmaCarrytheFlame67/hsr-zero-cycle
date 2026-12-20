"""Compare fixed speed changes and Pearl's relic set with equal search budgets."""

from __future__ import annotations

import argparse
import json
from math import isfinite
from pathlib import Path
from types import SimpleNamespace

import blind
import king
from encounter import NAMES, read_build, speeds, variant

SETS = ("dreamlit", "eagle")
DELTAS = ((0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 2.3, 0.0), (0.0, 0.0, 4.6, 0.0))


def _trial(name, delta, seed, budget, initial):
    # A separate search per seed keeps the list identical across builds, even
    # when the search engine returns immediately upon finding its first clear.
    result = blind.search(pearl=name, delta=delta, seed=seed, seeds=1, speed="sheet", **budget)
    remaining = result.get("remaining")
    score = None if remaining is None else round(100 * (1 - remaining / initial), 5)
    attempts = result.get("attempts", [])
    return {
        "seed": seed,
        "status": result["status"],
        "verified": result.get("verified", False),
        "reason": attempts[0]["reason"] if attempts else result.get("reason"),
        "states": result.get("states", 0),
        "search_seconds": result.get("search_seconds", result.get("seconds")),
        "verify_seconds": result.get("verify_seconds"),
        "score_pct": score,
        "remaining": remaining,
        "phase": result.get("phase"),
        "elapsed_av": result.get("elapsed_av"),
        "ultimates": result.get("ultimates"),
        "ebas": result.get("ebas"),
        "scheduled_instants": result.get("scheduled_instants"),
    }


def compare(*, deltas=DELTAS, sets=SETS, seed=1, seeds=1, width=6, seconds=2.0, limit=10000):
    """Run a finite, paired speed comparison. All budgets are per search."""
    sets = tuple(sets)
    deltas = tuple(tuple(d) for d in deltas)
    if not sets or any(n not in SETS for n in sets) or len(set(sets)) != len(sets):
        raise ValueError("Choose distinct sets from dreamlit and eagle")
    if not deltas or len(set(deltas)) != len(deltas):
        raise ValueError("Supply distinct four-unit speed changes")
    if type(seed) is not int or any(type(x) is not int or x < 1 for x in (seeds, width, limit)):
        raise ValueError("Use an integer seed and positive seed count, width and state budget")
    if not isfinite(seconds) or seconds <= 0:
        raise ValueError("Use a positive finite time budget")
    build = read_build()
    # Use the encounter's own definition of remaining HP, including carry and
    # suppression rules. It is a progress estimate, not a probability.
    initial_state = SimpleNamespace(t=0.0)
    king.init(initial_state)
    initial = round(king.remaining(initial_state))
    cases = [
        (name, delta, speeds(variant(build, name, delta), "sheet"))
        for delta in deltas
        for name in sets
    ]
    budget = {"width": width, "seconds": seconds, "limit": limit}
    keys = list(range(seed, seed + seeds))
    rows = []
    for name, delta, combat in cases:
        trials = [_trial(name, delta, k, budget, initial) for k in keys]
        scores = [t["score_pct"] for t in trials if t["score_pct"] is not None]
        rows.append(
            {
                "pearl": name,
                "delta": delta,
                "speeds": tuple(round(x, 6) for x in combat),
                "states": sum(t["states"] for t in trials),
                "model_clears": sum(t["status"] == "MODEL_CLEAR" and t["verified"] for t in trials),
                "mean_score_pct": round(sum(scores) / seeds, 5) if len(scores) == seeds else None,
                "trials": trials,
            }
        )
    return {
        "scope": "Finite SPD sensitivity test. No guarantee of legal relics or live-game clears.",
        "order": NAMES,
        "seeds": keys,
        "budget_per_trial": budget,
        "speed": "sheet",
        "initial_hp_proxy": initial,
        "score": "Percent of initial modeled boss HP proxy removed",
        "states": sum(row["states"] for row in rows),
        "model_clears": sum(row["model_clears"] for row in rows),
        "rows": rows,
    }


def _fmt(xs):
    return "/".join(f"{x:g}" for x in xs) if xs is not None else "-"


def render(report):
    print("SPD deltas, combat SPD and ultimates in", "/".join(report["order"]), "order")
    print(
        "Pearl | SPD delta | combat SPD | seed | states | score % | phase | AV | ults | EBA | status"
    )
    for row in report["rows"]:
        for t in row["trials"]:
            score = "-" if t["score_pct"] is None else f"{t['score_pct']:.3f}"
            av = "-" if t["elapsed_av"] is None else f"{t['elapsed_av']:.3f}"
            print(
                row["pearl"],
                _fmt(row["delta"]),
                _fmt(row["speeds"]),
                t["seed"],
                t["states"],
                score,
                t["phase"] or "-",
                av,
                _fmt(t["ultimates"]),
                t["ebas"],
                t["status"],
                sep=" | ",
            )
    print(f"{report['states']} states, {report['model_clears']} verified model clears")
    print(report["score"] + ". " + report["scope"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sets", nargs="+", choices=SETS, default=SETS)
    p.add_argument(
        "--delta",
        nargs=4,
        type=float,
        action="append",
        metavar=("SW", "YG", "PEARL", "AHA"),
        help="Repeat for each speed change",
    )
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--seeds", type=int, default=1)
    p.add_argument("--width", type=int, default=6)
    p.add_argument("--seconds", type=float, default=2.0, help="Seconds per build and seed")
    p.add_argument("--limit", type=int, default=10000, help="States per build and seed")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    try:
        if args.out and (args.out.suffix.lower() != ".json" or args.out.resolve() == blind.FILE):
            p.error("Use a separate .json path for the output")
        report = compare(
            deltas=args.delta or DELTAS,
            sets=args.sets,
            seed=args.seed,
            seeds=args.seeds,
            width=args.width,
            seconds=args.seconds,
            limit=args.limit,
        )
        render(report)
        if args.out:
            with args.out.open("w", encoding="utf-8") as output:
                json.dump(report, output, indent=2, allow_nan=False)
                output.write("\n")
    except (ValueError, OSError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
