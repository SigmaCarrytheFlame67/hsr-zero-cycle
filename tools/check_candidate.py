"""Validate and format a saved result without asking the search to plan again."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "solver"))
import universal_sim as U
from zero_search import HORIZON
from input_windows import compile_moves, play


def check(report, *, first=None, trials=0):
    if report["status"] != "FOUND":
        raise ValueError("The report must contain a winning route.")
    team = U.units_from_payload(dict(units=report["team"], speed_mode="fixed", **report.get("account", {})))
    path = [tuple(act) for act in report["decisions"]]
    opts = report["settings"]
    seed = report["seed"]

    def battle(n):
        return U.UniversalSim(team, seed=n, max_av=HORIZON, **opts)

    sim = battle(seed)
    used = U.replay_steps(sim, path, HORIZON)
    if not sim.cleared or sim.av != 0 or sim.wiped or used != len(path):
        raise ValueError(f"Seed {seed} failed at decision {used + 1} after {sim.av:g} AV")
    steps = U.replay_timeline(team, path, seed=seed, max_av=HORIZON, **opts)
    moves = compile_moves(battle(seed), path)
    yield f"Search candidate · seed {seed} · 0 AV · {len(moves)} inputs · {len(path)} decisions including passes"
    yield "Simulation only. Verify the input windows and targets in game."
    yield "Opening hit → " + (team[sim.hit_seq[0]].name if sim.hit_seq else "none")
    if trials:
        if first is None:
            first = report["holdout"]["first"]
        if first <= max(row["seed"] for row in report["trials"]):
            raise ValueError("Use seeds after the search range for independent validation.")
        window = report.get("holdout", {}).get("timing") == "window"
        wins = 0
        for n in range(first, first + trials):
            sim = battle(n)
            if window:
                play(sim, moves)
            else:
                U.replay_steps(sim, path, HORIZON)
            wins += int(sim.cleared and not sim.wiped and sim.av == 0)
        policy = "matching windows" if window else "exact inputs"
        yield f"Repeated on {wins}/{trials} seeds from {first} through {first + trials - 1} · {policy}"
    for row in steps:
        if "=== PHASE" in row or "[VICTORY]" in row:
            yield ""
            yield row
            continue
        m = re.fullmatch(r"(\[AV [^\]]+\] )\[INPUT \d+\] P\d+ · (.*)", row)
        if not m or m[2].startswith("Hold Ultimates"):
            continue
        kind = "[ULT] " if " Ult " in m[2] else "[TURN] "
        move = m[2].replace(" Ult ", " ").replace(" Skill ", " SKILL ").replace(" Basic ", " BASIC ")
        move = re.sub(r"\(start of [^()]*'s pearl extra turn\)", "(Pearl extra turn)", move)
        if kind == "[ULT] ":
            move = re.sub(r"start of (.*?)'s turn \(before action\)", r"before \1 acts", move)
        else:
            move = re.sub(r"start of (.*?)'s turn \(before action\)", "regular turn", move)
        move = re.sub(r"input before (\w+) request", r"queue before \1", move)
        yield m[1] + kind + move.replace(" e1)", " Evanescia E1)").replace(
            " instant)", " Aha Instant)").replace(" pommy)", " Pommy)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--verify", type=int, default=0)
    parser.add_argument("--first", type=int)
    args = parser.parse_args()
    if args.verify < 0:
        parser.error("Verification count must be nonnegative")
    report = json.loads(args.file.read_text(encoding="utf-8"))
    text = "\n".join(check(report, first=args.first, trials=args.verify)) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")


if __name__ == "__main__":
    main()
