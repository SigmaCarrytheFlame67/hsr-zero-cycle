"""Search or verify a printed-gear Hoolay route with no target overrides."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solver"))
from moc import WAIT
from moc_builds import team
from moc_data import REV, STAGE_ID
from moc_report import inputs, replay_status
from moc_search import FORMAT, checked_search, load, remaining, try_path, verify


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", type=int, help="Roll seed (default 1 or saved seed)")
    p.add_argument("--gear", choices=("card", "hands"), help="Default to the end card")
    p.add_argument("--elite-energy", type=int, choices=(10, 15),
                   help="Base Energy on each wave-one kill, default 15 or the saved setting")
    p.add_argument("--compare", action="store_true",
                   help="Replay the exact same inputs with the other elite Energy assumption")
    p.add_argument("--width", type=int, default=10, help="States kept per decision")
    p.add_argument("--depth", type=int, default=75, help="Decision layers per wave")
    p.add_argument("--wide", action="store_true", help="Allow more ally targets and Himeko Basics")
    p.add_argument("--finish-assists", action="store_true",
                   help="Only interrupt the free entry Skill, never a pending Assist or restart")
    p.add_argument("--avoid-rage", action="store_true",
                   help="Discard branches that enter Moon Rage while planning")
    p.add_argument("--load", type=Path, help="Skip planning and replay an exported action file")
    p.add_argument("--verify", type=int, default=0, help="Count of additional trials")
    p.add_argument("--first", type=int, default=1001, help="First verification seed")
    p.add_argument("--workers", type=int, default=1, help="Workers for verification only")
    p.add_argument("--out", type=Path, help="Save decisions and verification summary")
    p.add_argument("--inputs-out", type=Path, help="Save the player-only log")
    p.add_argument("--trace-out", type=Path, help="Save all automatic events and packets")
    args = p.parse_args()
    if min(args.width, args.depth, args.workers) < 1 or min(args.first, args.verify) < 0:
        p.error("Use positive search limits and nonnegative verification settings")
    saved, path = load(args.load) if args.load else ({}, ())
    gear = args.gear or saved.get("gear", "card")
    energy = args.elite_energy or saved.get("elite_energy", 15)
    other = 10 if energy == 15 else 15
    seed = args.seed if args.seed is not None else saved.get("seed", 1)
    if seed < 0:
        p.error("Use a nonnegative seed")
    if args.verify and any(args.first <= n < args.first + args.verify
                           for n in (seed, saved.get("seed", seed))):
        p.error("Choose a verification range that excludes the example and planning seeds")
    units = team(alternate=gear == "hands")
    print(f"Hoolay · {gear} · seed {seed} · random targets · normal phase reset · {energy} Energy/elite")
    t0 = perf_counter()
    if args.load:
        if args.out:
            p.error("Use --out when searching. To save a replay use --trace-out or --inputs-out.")
        s, n, rejected = try_path(units, seed, path, record=True, elite_energy=energy)
        if rejected is not None:
            print(f"First unavailable command after {n} inputs  {rejected}")
    else:
        result = checked_search(units, seed, width=args.width, depth=args.depth, wide=args.wide,
                                finish_assists=args.finish_assists, avoid_rage=args.avoid_rage,
                                elite_energy=energy)
        s, path = result.node.state, result.node.path
        print(f"{result.expanded:,} options, {result.starts} wave-two starts, "
              f"{perf_counter()-t0:.2f} s including replay")
    clocks = [max(x["av"] for x in s.trace if x["wave"] == num) for num in range(1, s.wave + 1)]
    if s.victory:
        status = "Simulated clear"
    elif args.load:
        status = "Replay stopped"
    else:
        status = "No clear found within search limits"
    print(status, "·", " / ".join(f"{av:.3f}" for av in clocks), "AV")
    if not s.victory:
        print(s.stop or "Partial path", "·", f"{remaining(s):,.0f} enemy HP remaining")
    lines = list(inputs(s))
    print("\n".join(lines))
    if args.inputs_out:
        title = f"4.7 Hoolay · {status} · {gear} · seed {seed} · AV used"
        args.inputs_out.write_text("\n".join([title, *lines]) + "\n", encoding="utf-8", newline="\n")
    if args.trace_out:
        args.trace_out.write_text(json.dumps(s.trace, indent=2, ensure_ascii=False) + "\n",
                                  encoding="utf-8", newline="\n")
    sample = alternate = None
    if args.compare:
        alt, done, rejected = try_path(units, seed, path, elite_energy=other)
        outcome = replay_status(alt, rejected)
        print(f"Same path at {other} Energy/elite · {outcome} after {done} inputs")
    if args.verify:
        start = perf_counter()
        sample = verify(units, path, args.first, args.verify, workers=args.workers, elite_energy=energy)
        print(f"{len(sample['wins'])}/{args.verify} on seeds {args.first}–"
              f"{args.first+args.verify-1} in {perf_counter()-start:.2f} s")
        print("Winning seeds", sample["wins"][:25])
        for failure in sample["stops"][:6]:
            print(f"{failure['count']:5} after {failure['after']:2} inputs  {failure['reason']}")
        if args.compare:
            alternate = verify(units, path, args.first, args.verify,
                               workers=args.workers, elite_energy=other)
            alternate["elite_energy"] = other
            both = sorted(set(sample["wins"]).intersection(alternate["wins"]))
            print(f"{len(alternate['wins'])}/{args.verify} at {other} Energy/elite")
            print(f"{len(both)}/{args.verify} with both settings. First seeds", both[:25])
    if args.out:
        data = dict(format=FORMAT, stage=STAGE_ID, revision=REV, seed=seed, gear=gear,
                    elite_energy=energy, finish_assists=args.finish_assists, avoid_rage=args.avoid_rage,
                    width=args.width, depth=args.depth, wide=args.wide, expanded=result.expanded,
                    commands=sum(x != WAIT for x in path), clear=s.victory, clocks=clocks,
                    hits=s.hit_seq, wolves=s.wolves, instants=s.instants,
                    actions=path, verification=sample)
        if alternate is not None:
            data["alternative"] = alternate
        args.out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                            encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
