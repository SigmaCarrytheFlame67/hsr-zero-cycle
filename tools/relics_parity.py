"""Differential tests for the six-piece Rust Auto SPD constructor."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CRATE = ROOT / "solver/engine/relics"
sys.path.insert(0, str(ROOT / "solver"))

import roster
import relic_builds as relics
from universal_sim import UnitSpec


def run(command, requests):
    data = "".join(json.dumps(req) + "\n" for req in requests)
    response = subprocess.run(command, input=data.encode(), cwd=ROOT,
                              stdout=subprocess.PIPE, check=True)
    answers = list(map(json.loads, response.stdout.splitlines()))
    assert len(requests) == len(answers)
    return answers


def units(total):
    rng = random.Random(176)
    chars, cones = roster.all_characters(), roster.all_light_cones()
    caverns, planars = roster.all_relic_sets()
    for j in range(total):
        cone = cones[j % len(cones)]
        if j < len(chars):
            char = chars[j]
            cone = rng.choice([x for x in cones if x["path"] == char["path"]])
        elif j < len(chars) + len(cones):
            cone = cones[j - len(chars)]
            char = rng.choice([x for x in chars if x["path"] == cone["path"]])
        else:
            char = rng.choice(chars)
        unit = dict(
            char_id=char["id"], cone_id=cone["id"], eidolon=rng.randrange(7),
            superimposition=rng.randrange(1, 6),
            cavern_id=caverns[j % len(caverns)]["id"], planar_id=planars[j % len(planars)]["id"],
            spd=round(rng.uniform(78, 303), 3), max_subs=rng.randrange(55),
            initial_substats=3 + j % 2, speed_tier=rng.randrange(-1, 3),
            substat_tier=rng.randrange(3),
        )
        if j % 3 == 0:
            unit["relic_mains"] = {
                relics.SLOTS[slot]: rng.choice(list(relics.MAINS[slot])) for slot in (2, 3, 4, 5)
            }
        yield unit


def reference(slot, raw, budget):
    return UnitSpec.from_ui(slot, dict(raw, auto_spd=True), raw.get("max_subs", budget))


def inspect(reference_unit, build, output):
    # Recreate the physical pieces from the Rust response and validate
    # them independently under Python's original roll and main-stat rules.
    pieces = []
    for i, item in enumerate(build["pieces"]):
        lines = tuple(relics.Line(x["key"], tuple(x["tiers"])) for x in item["lines"])
        pieces.append(relics.Piece(i, item["main_key"], lines, item["initial"]))
    plan = reference_unit.relic_plan
    reconstructed = relics.Gear(tuple(pieces), plan.counted, plan.budget)
    relics.verify(replace(reference_unit, gear=reconstructed))
    expected = relics.report(reference_unit)
    expected["speed_grid"] = [o[0] for o in relics.speeds(plan)]
    for key, value in expected.items():
        if value != build[key]:
            raise AssertionError(f"{reference_unit.name} {key}: expected {str(value)[:400]}, got {str(build[key])[:400]}")
    for key, value in expected["panel"].items():
        if key == "panel_spd":
            key = "spd"
        elif key not in ("hp", "atk", "defense"):
            value *= 100.
        assert output[key] == value, (reference_unit.name, key, output[key], value)
    assert output["generated"] and not output["auto_spd"]


def compare(command, total):
    individual = list(units(total))
    groups = [p["units"] for p in roster.presets()]
    groups.extend(individual[n:n+4] for n in range(0, total, 4))
    base = groups[1][0]
    for initial, feet, expected in ((3, "SPD", 25), (4, "SPD", 30), (3, "ATK%", 30), (4, "ATK%", 36)):
        groups.append([dict(base, initial_substats=initial, max_subs=54, speed_tier=2,
                            relic_mains={"boots": feet}, spd_target=300)])
        ref = reference(0, groups[-1][0], 54)
        assert ref.gear.counts()[relics.SPD] == expected
    groups.append([dict(base, relic_mains={"body": "cd", "orb": "element", "rope": "err"},
                        max_subs=0, spd_target=111)])
    groups.append([dict(base, planar_id="mixed", spd="auto", max_subs=20)])
    requests = [dict(op="build", grid=True, units=group) for group in groups]
    complete = run(command, requests)
    compact = run(command, [dict(r, op="tune", compact=True, grid=False) for r in requests])
    for raw, answer, short in zip(groups, complete, compact, strict=True):
        assert "error" not in answer, (raw, answer)
        assert answer["units"] == short["units"]
        for i, (unit, build, output) in enumerate(zip(raw, answer["builds"], answer["units"], strict=True)):
            assert "pieces" not in short["builds"][i]
            inspect(reference(i, unit, 40), build, output)
    print(f"{sum(map(len, groups))} panels and their individual rolls, stat totals, speed grids and compact responses passed")


def invalid(command):
    base = roster.presets()[1]["units"][0]
    bad = [
        ("char_id", 999999), ("cone_id", -1), ("eidolon", -1), ("superimposition", 6),
        ("cavern_id", "325"), ("planar_id", "110"), ("max_subs", 55), ("max_subs", -1),
        ("initial_substats", 2), ("speed_tier", 3), ("substat_tier", -1), ("spd_target", "NaN"),
        ("relic_mains", {"head": "speed"}), ("relic_mains", {"feet": "SPD", "boots": "atk"}),
    ]
    requests = [dict(op="build", units=[dict(base, **{key: value})]) for key, value in bad]
    requests.extend([dict(op="build", units=[]), dict(op="tune", units=[base]*5)])
    for req, answer in zip(requests, run(command, requests), strict=True):
        assert answer.get("error"), req
    print(f"{len(requests)} invalid settings rejected")


def pipeline(command):
    """Exercise the public planner with actual generated pieces and no input path."""
    preset = roster.presets()[1]["units"]
    alternatives = [preset, [dict(u, spd_target=176.9) if i == 1 else u for i, u in enumerate(preset)]]
    jobs = [dict(op="build", units=units, max_subs=40) for units in alternatives]
    builds = run(command, jobs)
    assert [result["builds"][1]["speed_rolls"] for result in builds] == [16, 14]
    plans = [dict(op="search", stage="pompom", team="evanescia", seed=21, width=48,
                  buff="banana", max_av=0, units=result["units"]) for result in builds]
    search = run(command, plans)
    assert search[1]["status"] == "clear" and search[1]["av"] == 0
    trial = dict(plans[1], op="verify", path=search[1]["path"], first=1001, verify=1000)
    verification = run(command, [trial])[0]["verification"]
    assert verification["clears"] >= 1
    print(f"Generated Evanescia team reached 0 AV, {verification['clears']}/1000 replays cleared")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--native", type=Path, help="Path to the relics_cli release example")
    mode.add_argument("--wasm", type=Path,
                      default=CRATE.parent / "target/wasm32-unknown-unknown/release/examples/relics_wasm.wasm")
    parser.add_argument("--samples", type=int, default=400)
    parser.add_argument("--pipeline", action="store_true", help="Also test 0 AV planning with the combined --wasm build")
    args = parser.parse_args()
    cmd = [args.native.resolve()] if args.native else ["node", "tools/engine_run.cjs", args.wasm.resolve()]
    compare(cmd, args.samples)
    invalid(cmd)
    if args.pipeline:
        pipeline(cmd)


if __name__ == "__main__":
    main()
