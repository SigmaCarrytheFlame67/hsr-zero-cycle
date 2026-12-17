"""Search an explicit team, optionally allocating relics from an offline inventory."""

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

import buffs
import settings
from engine import run
from relics import optimize
from stages import _unique

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)


def pretty(p):
    if isinstance(p, str):
        return str(Fraction(p))
    return f"{100 * float(p):.8g}%"


def render(result):
    print(result["status"])
    if result.get("reason"):
        print(result["reason"])
        return
    if "checked" in result:
        print(f"{result['checked']} builds checked")
    print(f"{result['states']} decision states | {result['elapsed_s']} s")
    lower, upper = result["bounds"]
    if result["optimal"]:
        print("Best modeled clear rate", pretty(lower))
    else:
        print("Bounds on best clear rate", pretty(lower), "to", pretty(upper))
    if result["limits"]:
        print("Search limits", ", ".join(result["limits"]))
    if result.get("unsupported"):
        print(*result["unsupported"], sep="\n")
    if result["status"] != "FOUND":
        return
    if "best" in result:
        for who, loadout in result["best"]["equipment"].items():
            print(who, " | ".join(loadout["pieces"].values()))
            stats = loadout["combat"]
            print("  ", "  ".join(f"{k} {stats[k]:.5g}" for k in stats))
        result = result["best"]["battle"]
    print("One winning branch | probability of these outcomes", pretty(result["path_probability"]))
    for step in result["rotation"]:
        after = step["after"]
        actor = step["action"]
        if actor == "Wait for next event":
            actor = ""
        h = "/".join(f"{v:.1f}" for v in after["enemy_hp"]) or "cleared"
        print(
            f"  {after['av']:8.3f} AV   {actor} {step['observation']}  | SP {after['sp']} | HP {h}"
        )


def main():
    # Windows pipes can use legacy encodings even when the interactive console
    # accepts Unicode. Preserve the report and escape any unrepresentable names.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description=__doc__)
    settings.add_arguments(ap)
    ap.add_argument("mode", choices=("gear", "fight"), nargs="?", default="gear")
    ap.add_argument("--team", type=Path, default=HERE / "team.json")
    ap.add_argument("--stage", type=Path, default=HERE / "stage.json")
    ap.add_argument("--bases", type=Path, default=HERE / "bases.json")
    ap.add_argument("--relics", type=Path, default=HERE / "demo_relics.json")
    ap.add_argument("--seconds", type=float, default=30, help="overall search budget")
    ap.add_argument("--nodes", type=int, default=100000, help="decision states per build")
    ap.add_argument("--max-builds", type=int, default=5000)
    ap.add_argument(
        "--min-rate", type=float, default=0, help="minimum gear clear chance, 0 means any success"
    )
    ap.add_argument(
        "--first", action="store_true", help="stop at first qualifying build or first fight win"
    )
    ap.add_argument(
        "--policy", action="store_true", help="include reachable adaptive choices in JSON"
    )
    ap.add_argument("--out", type=Path, help="save machine-readable report")
    args = ap.parse_args()
    if args.min_rate and args.mode == "fight":
        ap.error("--min-rate applies to gear mode")
    if args.policy and not args.out:
        ap.error("--policy requires --out")
    if args.out and args.out.resolve() in {
        x.resolve() for x in [args.team, args.stage, args.bases, args.relics]
    }:
        ap.error("Use a separate output file")
    options = dict(nodes=args.nodes, seconds=args.seconds, policy=args.policy)
    try:
        team, stage = settings.configure(read(args.team), read(args.stage), args)
        buffs.select(stage)
        if args.mode == "gear":
            bases, pool = read(args.bases), read(args.relics)
            result = optimize(
                team,
                stage,
                bases,
                pool,
                first=args.first,
                max_builds=args.max_builds,
                min_rate=args.min_rate,
                **options,
            )
            if result.get("best"):
                ids = {
                    x for eq in result["best"]["equipment"].values() for x in eq["pieces"].values()
                }
                result["pieces"] = [p for p in pool["pieces"] if p["id"] in ids]
        else:
            result = run(team, stage, mode="any" if args.first else "best", **options)
        result.update(
            team=team.get("name"), stage=stage["name"], settings=settings.summary(team, stage)
        )
        print("Settings", json.dumps(result["settings"], ensure_ascii=False))
    except (ValueError, KeyError, TypeError, OSError, AttributeError, OverflowError) as e:
        result = dict(status="UNSUPPORTED", reason=str(e))
    render(result)
    if args.out:
        args.out.write_text(
            json.dumps(result, indent=2, allow_nan=False, ensure_ascii=False) + "\n",
            encoding="utf8",
        )
    return {"FOUND": 0, "NONE": 1, "UNSUPPORTED": 2, "INCOMPLETE": 3}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
