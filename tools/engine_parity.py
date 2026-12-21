"""Compare the shipped WebAssembly engine with the Python reference.

Run from the project root after building the Rust engine for wasm32. Seeds
determine legal paths, never expected damage. No generated fixtures are saved.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "solver"))
import roster
import universal_sim as U
import zero_search as Z


def snapshot(s):
    return dict(
        phase=s.phase, av=s.av, hp=s.boss_hp, tough=s.boss_tough, debt=s.elation_debt,
        stacks=s.stacks, sp=s.sp, pl=s.points, energy=s.energy[:], wish=s.aha_wish,
        cb=[s.cb(i) for i in range(4)], party=s.eva_party, boost=s.eva_boost,
        fox=s.eva_fox_acc, bank=s.eva_overflow, ascend=s.ascend, gauge=s.gauge[:],
        instant=s.aha_gauge, pommy=s.pommy, health=s.ally_hp[:],
        adds=[[a.hp, a.tally, a.dead, a.ff, a.debt, a.suppressed] for a in s.adds],
        damage=s.damage_total,
        legal=[] if s.cleared or s.wiped or s.av >= s.max_av else s.legal_actions(),
    )


def compare(a, b, at):
    if isinstance(a, dict):
        for k, v in a.items():
            compare(v, b[k], f"{at}.{k}")
    elif isinstance(a, (list, tuple)):
        for i, (v, w) in enumerate(zip(a, b)):
            compare(v, w, f"{at}[{i}]")
        if len(a) != len(b):
            raise AssertionError(f"{at} lengths {len(a)} vs {len(b)}")
    elif a != b and not (isinstance(a, (int, float)) and isinstance(b, (int, float))
                         and math.isclose(a, b, abs_tol=2e-9, rel_tol=3e-14)):
        raise AssertionError(f"{at} reference {a!r}, wasm {b!r}")


def python_run(req, rng=None):
    units = U.units_from_payload(dict(req, speed_mode="fixed"))
    horizon = req["max_av"] or Z.HORIZON
    s = U.UniversalSim(
        units, seed=req["seed"], max_av=horizon, as_buff=req["buff"],
        tech_starter=req.get("tech_starter", 0), use_tech=req.get("use_tech"),
        forced_hits=req.get("forced"),
    )
    s.record = True
    path = req.setdefault("path", [])
    states = []
    s.settle(horizon)
    while True:
        states.append(snapshot(s))
        if s.cleared or s.wiped or s.av >= horizon:
            # The strict horizon uses the next representable float after 0.
            # Rust records the last resolved action, not the horizon sentinel.
            if s.av == horizon and not s.cleared:
                states[-1].pop("av")
            break
        if rng is not None:
            if len(path) >= 80:
                break
            action = rng.choice(s.legal_actions())
            path.append(action)
        else:
            if len(states) > len(path):
                break
            action = tuple(path[len(states)-1])
        if action not in s.legal_actions():
            raise AssertionError(f"Illegal decision {len(states)}: {action!r}")
        s.step(action)
        s.settle(horizon)
    return dict(states=states, packets=s.hit_log, targets=s.hit_seq, damage=s.damage_total, used=len(path))


def varied(i):
    rng = random.Random(i * 177 + 9)
    units = [dict(u) for u in roster.presets()[1]["units"]]
    j = i % 5
    if j:
        for u in units:
            u.update(eidolon=rng.randrange(7), superimposition=rng.randrange(1, 6),
                     spd=rng.uniform(101, 205), cr=rng.uniform(4, 100), cd=rng.uniform(55, 300),
                     err=rng.uniform(100, 144), defense=rng.uniform(974, 2989))
            if j >= 2:
                u.update(cavern_id=rng.choice(["110", "129", "130", "133"]),
                         planar_id=rng.choice(["325", "329", "326", "310", "317", "308"]))
            if j >= 3:
                u.update(cone_id=rng.choice(["23054", "23055", "23057", "23058", "23065", "21064", "21066", "22009"]))
    req = dict(op="replay", stage="pompom", team="evanescia", seed=i+1, trace=True, units=units,
               buff=rng.choice(["magic", "banana", "empire"]), max_av=230, global_castorice=bool(j%2))
    if j == 4:
        req.update(tech_starter=rng.randrange(4), use_tech=[bool(rng.randrange(2)) for _ in range(4)],
                   forced=[rng.choice([0, 1, 2, 3, None]) for _ in range(4)])
    return req, python_run(req, rng)


def check(wasm, trials):
    command = ["node", str(ROOT / "tools/engine_run.cjs")] + ([wasm] if wasm else [])
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8") as proc:
        def run(req):
            proc.stdin.write(json.dumps(req)+"\n")
            proc.stdin.flush()
            line = proc.stdout.readline()
            if not line:
                raise AssertionError("Worker exited unexpectedly")
            out = json.loads(line)
            if "error" in out:
                raise AssertionError(out["error"])
            return out

        base = dict(op="search", stage="pompom", team="evanescia", seed=21,
                    buff="banana", width=48, max_av=0, trace=True, units=roster.presets()[1]["units"])
        try:
            found = run(dict(base, first=33, verify=500))
            if found["status"] != "clear" or found["av"] != 0 or found["verification"]["clears"] != 13:
                raise AssertionError("0 AV planning regression")
            search = Z.search(U.units_from_payload(dict(base, speed_mode="fixed")), seed=21, as_buff="banana")
            compare(search["path"], found["path"], "blind plan")
            for a, b in [("steps", "expanded"), ("waits", "waits"), ("discarded", "discarded")]:
                compare(search[a], found[b], b)
            compare(python_run(dict(base, path=found["path"])), found, "seed 21")
            print(f"Blind search and replay agree for {len(found['packets'])} packets")
            n = p = 0
            for i in range(trials):
                req, expected = varied(i)
                out = run(req)
                try:
                    compare(expected, out, f"case {i}")
                except AssertionError:
                    print(f"Failing test can be reconstructed by varied({i})")
                    raise
                n += len(expected["states"])
                p += len(expected["packets"])
            print(f"Checked {trials} varied fights, {n} decision boundaries, {p} packets")
        finally:
            proc.stdin.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wasm", help="Path to hsr_engine.wasm (default follows CARGO_TARGET_DIR)")
    parser.add_argument("--trials", default=20, type=int)
    args = parser.parse_args()
    check(args.wasm, args.trials)
