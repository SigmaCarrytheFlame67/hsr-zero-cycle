"""Test a fixed 0 AV input tape and vary the opening hit, one seed at a time.

The forced runs still draw the original target roll before overriding it.
Later rolls can differ if a branch changes (e.g. a kill removes a target).
The planning seed, fixed-tape sample and forced experiments are separate.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solver"))
import universal_sim as U
from zero_search import HORIZON
from input_windows import compile_moves, play, WAIT


def classify(s, path, moves=None):
    """Show exactly where a strict replay first becomes impossible."""
    if moves is None:
        used = U.replay_steps(s, path, HORIZON)
    else:
        actual = play(s, moves)
        used = sum(a != WAIT for a in actual)
        path = [m.action for m in moves]
    if s.cleared and not s.wiped and s.av == 0:
        return "0 AV"
    if s.wiped:
        return "wipe"
    if s.av > 0:
        return f"after {used} · time needed"
    if used >= len(path):
        return "out of inputs"
    kind, who, arg = path[used]
    unit = s.units[who].name if who >= 0 else ""
    if kind == "ult" and not s._ult_ready(who):
        why = f"{unit} Ult not ready"
    elif kind == "wait":
        why = "no pass available"
    else:
        why = f"{unit} {kind} unavailable"
    return f"input {used + 1} · {why}"


def run_part(job):
    opts, team, path, first, end, forced, moves = job
    counts = Counter()
    by_target = Counter()
    wins = []
    for seed in range(first, end):
        sim = U.UniversalSim(team, seed=seed, forced_hits=forced, max_av=HORIZON, **opts)
        outcome = classify(sim, path, moves)
        opener = sim.hit_seq[0] if sim.hit_seq else -1
        if forced is not None and opener != forced[0]:
            raise ValueError("The requested hit did not occur on a selectable character")
        counts[outcome] += 1
        by_target[opener, outcome == "0 AV"] += 1
        if outcome == "0 AV":
            wins.append(seed)
    return counts, by_target, wins


def audit(report, first, n, window=False):
    if n < 1 or first <= max(row["seed"] for row in report["trials"]):
        raise ValueError("Choose fresh seeds after planning")
    team = U.units_from_payload(dict(units=report["team"], speed_mode="fixed", **report.get("account", {})))
    opts = report["settings"]
    path = [tuple(a) for a in report["decisions"]]
    def build(seed, forced=None):
        return U.UniversalSim(team, seed=seed, forced_hits=forced, max_av=HORIZON, **opts)
    plan = build(report["seed"])
    if classify(plan, path) != "0 AV":
        raise ValueError("The saved example no longer clears. Recheck the early actions.")
    if not plan.hit_seq:
        raise ValueError("This model has no opening single-target hit to vary.")
    moves = compile_moves(build(report["seed"]), path) if window else None
    def name(i):
        return (team[i].name if i in range(4) else
                team[i - 10].name + " · memosprite" if 10 <= i <= 13 else "none")
    for hit in [None, *range(4)]:
        forced = None if hit is None else [hit]
        jobs = [(opts, team, path, j, min(j + 32, first + n), forced, moves) for j in range(first, first + n, 32)]
        records = U._pmap(run_part, jobs, lambda: False)
        counts, by_target, examples = Counter(), Counter(), []
        for c, t, seeds in records:
            counts.update(c)
            by_target.update(t)
            examples.extend(seeds)
        yield dict(opening="unforced" if hit is None else name(hit),
                   planning_attempt=classify(build(report["seed"], forced), path, moves),
                   count=n, successes=counts["0 AV"], first_success=examples[0] if examples else None,
                   counts=dict(counts.most_common()), targets={
                       name(i): dict(trials=by_target[i, False] + by_target[i, True], wins=by_target[i, True])
                       for i in sorted({i for i, _ in by_target})})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report", type=Path)
    ap.add_argument("--first", type=int)
    ap.add_argument("--trials", type=int, default=500)
    ap.add_argument("--window", action="store_true", help="Match Ultimate windows and adapt holds")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    report = json.loads(args.report.read_text(encoding="utf8"))
    start = args.first if args.first is not None else report["holdout"]["first"]
    rows = []
    for row in audit(report, start, args.trials, args.window):
        rows.append(row)
        print(row["opening"], row["successes"], "/", row["count"], row["counts"], flush=True)
    if args.out:
        data = dict(policy="match windows" if args.window else "fixed inputs including passes",
                    planning=report["seed"], first=start,
                    last=start + args.trials - 1, results=rows)
        args.out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
