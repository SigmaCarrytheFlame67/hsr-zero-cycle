"""Compare Hoolay Wasm or native JSONL responses with the Python reference.

Build the standalone release example or supply the combined site's Wasm via
--wasm. Requires Python 3.12 and Node for Wasm. Gold data is test-only.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CRATE = ROOT / "solver/engine/hoolay"
sys.path.insert(0, str(ROOT / "solver"))

from moc import MocSim
from moc_builds import IDS, LOADOUTS, UnitSpec, equip, pieces, team
from moc_replay import replay
from moc_search import execute, try_path
from moc_data import ENEMIES, HOOLAY


def run(command, requests):
    # Each job is independent. One process avoids reinitializing Wasm for
    # every trial and checks that the host can reuse the module.
    lines = "".join(json.dumps(req) + "\n" for req in requests)
    output = subprocess.run(command, input=lines.encode(), cwd=ROOT,
                            stdout=subprocess.PIPE, check=True).stdout
    results = list(map(json.loads, output.splitlines()))
    assert len(results) == len(requests), "Dropped response in JSONL stream"
    for req, result in zip(requests, results, strict=True):
        assert "error" not in result, (req, result["error"])
    return results


def compare_trace(reference, actual):
    # Normalize tuples to arrays only. No tolerances on AV, HP or damage.
    expected = json.loads(json.dumps(reference.trace))
    observed = actual["trace"]
    assert len(expected) == len(observed), (len(expected), len(observed), actual["reason"])
    for n, (a, b) in enumerate(zip(expected, observed, strict=True)):
        hp = sum(t[1] for t in a["enemies"]) if a["wave"] == 1 else a["enemies"][0][1]
        bars = 2 if a["wave"] == 1 else 2 - a["phase"]
        a.update(barrier=0, enemy_hp=hp, remaining=hp + bars * ENEMIES[HOOLAY].raw_hp)
        if a != b:
            key = next(k for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k))
            raise AssertionError(f"Row {n} {a['label']}, {key}: {a.get(key)} != {b.get(key)}")
    assert actual["hits"] == reference.hit_seq
    assert actual["wolves"] == reference.wolves
    assert actual["instants"] == list(map(list, reference.instants))
    assert (actual["status"] == "clear") == reference.victory
    return len(expected)


def reference_plans(command):
    cases = [json.loads((ROOT / f"docs/moc/card-{seed}.json").read_text(encoding="utf-8"))
             for seed in (186, 1, 16, 28, 181)]
    # The search gets no plan, wave timing or target lists.
    requests = [dict(op="search", stage="hoolay", seed=c["seed"], gear="card", trace=True,
                     width=c["width"], finish_assists=c["finish_assists"], avoid_rage=c["avoid_rage"])
                for c in cases]
    results = run(command, requests)
    verify = []
    rows = 0
    for case, result in zip(cases, results, strict=True):
        assert result["path"] == case["actions"], case["seed"]
        assert result["waves"] == case["clocks"], case["seed"]
        assert result["expanded"] == case["expanded"], case["seed"]
        ref = execute(team(), case["seed"], tuple(map(tuple, result["path"])))
        rows += compare_trace(ref, result)
        v = case["verification"]
        verify.append(dict(op="verify", stage="hoolay", first=v["first"], verify=v["count"],
                           path=result["path"]))
    for case, result in zip(cases, run(command, verify), strict=True):
        expected = case["verification"]["wins"]
        assert result["verification"]["wins"] == expected, case["seed"]
        assert result["verification"]["clears"] == len(expected), case["seed"]
    print(f"5 independent searches, {rows} exact trace rows and 50,000 fixed-path trials passed")
    return cases[0]["actions"]


def demonstrations(command):
    scenarios = [(52, "hands", "none", False, 15), (52, "card", "none", False, 15),
                 (1, "hands", "enemies", False, 15), (1, "hands", "example", True, 15),
                 (1, "hands", "example", False, 15), (1, "card", "none", False, 10)]
    requests = [dict(op="showcase", stage="hoolay", seed=s, gear=g, condition=c,
                     carry=h, elite_energy=e, trace=True) for s, g, c, h, e in scenarios]
    for (s, g, c, h, e), x in zip(scenarios, run(command, requests), strict=True):
        ref = replay(seed=s, alternate=g == "hands", condition=c, carry_break=h,
                     limbo_stance=h, elite_energy=e)
        assert x["commands"] == ref.completed
        compare_trace(ref.sim, x)
        if not ref.clear:
            assert x["reason"] == ref.reason
    print("6 showcase, Energy, glove and carry scenarios passed")


def changed_units(req):
    result = []
    for i, (cid, (lc, cav, pl, _, _), unit) in enumerate(zip(IDS, LOADOUTS, req["units"], strict=True)):
        u = UnitSpec.from_ui(i, dict(char_id=cid, cone_id=lc,
                                    superimposition=unit["superimposition"], eidolon=unit["eidolon"],
                                    cavern_id=cav, planar_id=pl, spd=100.))
        u = equip(u, pieces(i, alternate=req["gear"] == "hands"))
        result.append(replace(u, panel_spd=unit["spd"]))
    ref = MocSim(result, seed=req["seed"], elite_energy=req["elite_energy"],
                 card_traces=not req["max_traces"])
    # The original card has E4 Welt with Ultimate level 9. E5 adds two.
    if not req["max_traces"] and req["units"][1]["eidolon"] >= 5:
        ref.kits[1].trace_levels = {3: 11}
    return ref


def variation_requests(total):
    g = random.Random(617)
    default = json.loads((CRATE / "defaults.json").read_text(encoding="utf-8"))
    for i in range(total):
        gear = "hands" if i % 2 else "card"
        settings = []
        for j, u in enumerate(default[gear]):
            e = i if i < 7 else g.randrange(7)
            lc = 1 + (i + j) % 5
            speed = u["spd"] if i < 7 else round(u["spd"] + g.uniform(-4, 5), 3)
            settings.append(dict(u, eidolon=e, superimposition=lc, spd=speed))
        yield dict(op="search", team="nova-moc", stage="hoolay", seed=186+i, width=4, wide=i % 3 == 1,
                   max_traces=i % 4 < 2, gear=gear, elite_energy=10 if i % 4 == 0 else 15, units=settings,
                   finish_assists=i % 2 == 0, avoid_rage=False, trace=True)


def variations(command, total):
    requests = list(variation_requests(total))
    rows = 0
    for req, result in zip(requests, run(command, requests), strict=True):
        ref = changed_units(req)
        for action in result["path"]:
            ref.step(tuple(action))
        rows += compare_trace(ref, result)
    print(f"{total} E/S, trace and speed variants, {rows} exact trace rows passed")


def mismatches(command, path):
    requests = [dict(stage="hoolay", op="replay", seed=i, path=path, trace=True,
                     gear="hands" if i % 2 else "card", elite_energy=10 if i % 3 else 15)
                for i in range(1, 13)]
    for req, result in zip(requests, run(command, requests), strict=True):
        ref, commands, _ = try_path(team(alternate=req["gear"] == "hands"), req["seed"],
                                    tuple(map(tuple, path)), record=True, elite_energy=req["elite_energy"])
        assert commands == result["commands"]
        compare_trace(ref, result)
    print("12 independent fixed-input replays with changed targeting or equipment passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--native", type=Path, help="Path to the native JSONL cli example")
    mode.add_argument("--wasm", type=Path, default=CRATE.parent / "target/wasm32-unknown-unknown/release/examples/wasm.wasm")
    parser.add_argument("--variations", type=int, default=23)
    args = parser.parse_args()
    cmd = [args.native.resolve()] if args.native else ["node", "tools/engine_run.cjs", args.wasm.resolve()]
    path = reference_plans(cmd)
    demonstrations(cmd)
    variations(cmd, args.variations)
    mismatches(cmd, path)


if __name__ == "__main__":
    main()
