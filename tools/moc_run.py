"""Strict replay of the documented Hoolay inputs. No rotation search."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solver"))
from moc_replay import replay, team
from moc_report import format_line, reason, visible


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", type=int, default=52)
    p.add_argument("--trials", type=int, default=1)
    p.add_argument("--gear", choices=("card", "hands"), default="hands")
    p.add_argument("--elite-energy", type=int, choices=(10, 15), default=15,
                   help="Base reward per wave-one kill")
    p.add_argument("--condition", choices=("none", "enemies", "example"), default="none")
    p.add_argument("--carry", action="store_true", help="Test late stance hits and phase carry")
    p.add_argument("--inputs", action="store_true", help="Only show player commands")
    p.add_argument("--out", type=Path, help="Save the first clear, or first failure, as JSON")
    args = p.parse_args()
    if args.trials < 1:
        p.error("trials must be positive")
    settings = dict(elite_energy=args.elite_energy, condition=args.condition, carry_break=args.carry, limbo_stance=args.carry,
                    units=team(alternate=args.gear == "hands"))
    print(f"4.7 Hoolay | gear {args.gear} | target overrides {args.condition} | "
          f"late break and carry {args.carry} | seed {args.seed} | {args.elite_energy} Energy/elite")
    start = perf_counter()
    failures = Counter()
    wins = []
    for seed in range(args.seed, args.seed + args.trials):
        result = replay(seed, record=args.trials == 1, **settings)
        if result.clear:
            wins.append(seed)
        else:
            failures[result.completed, reason(result).split(" (")[0]] += 1
    print(f"{len(wins)}/{args.trials} model clears in {perf_counter()-start:.2f}s")
    if args.trials > 1:
        print("Winning seeds", wins[:25], "..." if len(wins) > 25 else "")
        for (commands, why), count in failures.most_common():
            print(f"{count:6} after {commands:2} inputs  {why}")
        if not args.out:
            return
    selected = wins[0] if wins else args.seed
    if args.trials > 1:
        result = replay(selected, **settings)
    sim = result.sim
    print("Energy order  Himeko / Welt / Trailblazer / Tingyun")
    for row in visible(sim.trace, inputs=args.inputs):
        print(format_line(row))
    print(reason(result), f"after {result.completed} commands at {sim.av:.3f} AV on wave {sim.wave}")
    if args.out:
        report = dict(seed=selected, elite_energy=args.elite_energy, condition=args.condition, gear=args.gear, carry=args.carry,
                      first_seed=args.seed, trials=args.trials, winning_seeds=wins,
                      completed=result.completed, clear=result.clear, reason=reason(result),
                      enemy_hits=sim.hit_seq, wolves=sim.wolves, instants=sim.instants,
                      events=sim.trace)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
