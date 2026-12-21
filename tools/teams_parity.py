"""Differential checks for Rust King Pom-Pom teams. See docs/TEAMS_BETA.md.

Each action is chosen from the Python state's legal moves by a separate
noncombat RNG. Compare the state including the *next* combat RNG draw after
every player decision and subsequent automatic queue resolution.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import math
import os
from pathlib import Path
from random import Random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CRATE = ROOT / "solver" / "engine" / "teams"
TARGET = Path(os.environ.get("CARGO_TARGET_DIR", CRATE.parent / "target"))
sys.path.insert(0, str(ROOT / "solver"))

import roster
from universal_sim import UniversalSim, units_from_payload


def simulate(req):
    preset = deepcopy(roster.presets()[{"silver-wolf": 0, "nova": 2, "waveflair": 3}[req["team"]]])
    for panel, change in zip(preset["units"], req.get("units", ())):
        panel.update(change)
    for k in ("global_aha", "global_aha_base_spd", "global_castorice", "global_sw"):
        if k in req:
            preset[k] = req[k]
    tech = req.get("use_tech", [True] * 4)
    dimension = -1
    if req["team"] == "waveflair" and tech[2] and tech[3]:
        dimension = 2 if req.get("active_dim_slot") == 2 else 3
    units = units_from_payload(dict(preset, speed_mode="fixed"))
    # The web relic builder hands off a complete panel in percentage points.
    # Mark generated panels only after construction, so Python checks Keel's
    # Effect RES gate without rerolling the equipment in UnitSpec.from_ui.
    for u, raw in zip(units, preset["units"]):
        if raw.get("generated"):
            u.auto_spd = True
            for key in ("cr", "cd", "dmg_bonus", "err"):
                if key in raw:
                    setattr(u, key, raw[key] / 100)
    sim = UniversalSim(
        units,
        as_buff=req.get("buff", "banana"),
        seed=req["seed"], max_av=math.nextafter(req["max_av"], math.inf), forced_hits=req.get("forced"),
        active_dim_slot=dimension,
        use_tech=req.get("use_tech"), tech_starter=req.get("tech_starter", 0),
    )
    sim.all_targets = req.get("all_targets", False)
    return sim


def optional(slot):
    return slot if slot >= 0 else None


def snapshot(s):
    rng = Random()
    rng.setstate(s.rng.getstate())
    row = dict(
        av=min(s.av, math.nextafter(s.max_av, 0.)), phase=s.phase,
        first_hit=s.hit_seq[0] if s.hit_seq else None,
        boss=[s.boss_hp, s.boss_tough, s.stacks, s.broken, s.inherited_break, s.boss_gauge],
        adds=[[a.hp, a.max_hp, a.tally, a.ff, a.dead, a.second_bar, a.suppressed, a.gauge] for a in s.adds],
        hp=s.ally_hp, max_hp=s.ally_max_hp, gauge=s.gauge, spd=s.spd, energy=s.energy,
        sp=s.sp, pl=s.points, pl_total=s.punchline_total, pommy=s.pommy, bliss=s.work_bliss,
        draw=rng.getrandbits(32), cleared=s.cleared, wiped=s.wiped,
        legal=[] if s.wiped or s.cleared or s.av >= s.max_av else s.legal_actions(),
    )
    if s.sw_slot >= 0:
        sw = s.kits[0]
        row.update(
            sw=[s.mmr, s.god, s.e2_bank, sw.in_godmode, sw.e2_pending, sw.chain, s.thrill],
            pearl=[s.pearl_cb, s.learn, optional(s.archetype), optional(s.firewall)],
            cb=[s.cb(i) for i in range(4)], elation=[s.elation_stat(i) for i in range(4)],
            instant=[s.aha_spd, s.aha_gauge, s.zone, s.fortune, s.woe],
        )
    elif s.aha_slot >= 0:
        av, rob, d, _ = s.kits
        bird = s.summons.get((1, rob.key))
        timer = s.summons.get((1, rob.countdown))
        row.update(
            wave=[av.fervor, av.casts, av.a6_count, av.upgraded, av.aha_bonus],
            robin=[rob.vibes, rob.members, rob.tally, rob.fever, rob.present, rob.fraction,
                   [bird.gauge, bird.spd, timer.gauge] if rob.fever else None],
            dahlia=[d.zone, d.fua_ready, d.dancers[1] if len(d.dancers) > 1 else None,
                    d.followups, [s.debuffs.get((-10-t, "Wilt"), 0) for t in range(5)],
                    [s.debuffs.get((-10-t, "Dahlia E4"), 0) for t in range(5)]],
            aha=[s.aha_wish, s.ascend, s.aha_threshold, s.aha_cd_turns, optional(s.emanator),
                 s.aha_cone_def_ign, s.elation_debt, s.aha_spd, s.aha_gauge],
            cb=[s.cb(i) for i in range(4)], elation=[s.elation_stat(i) for i in range(4)],
        )
    else:
        nova, march, tribbie, ting = s.kits
        row.update(
            nova=[nova.decimation, nova.uses, nova.semaphore, nova.source, nova.remaining,
                  bool(nova.protocol), nova.co_drive],
            march=[march.charge, optional(march.shifu), march.enhanced_ult],
            tribbie=[tribbie.numinosity, tribbie.zone], ting=[optional(ting.bene), ting.ult_turns],
        )
    return deepcopy(row)


def trace(req, path=None):
    s = simulate(req)
    choices = Random(req["seed"] * 333 + 7)
    actions, states = [], []
    for n in range(200 if path is None else len(path) + 1):
        s.settle(s.max_av)
        states.append(snapshot(s))
        opts = states[-1]["legal"]
        if path is not None:
            if n >= len(path):
                break
            action = tuple(path[n])
            assert action in opts, (n, action, opts)
        elif opts:
            action = choices.choice(opts)
        else:
            break
        actions.append(action)
        s.step(action)
    return dict(req, op="probe", path=actions), states


def compare(want, got, key=""):
    if isinstance(want, dict):
        if not isinstance(got, dict) or got.keys() != want.keys():
            raise AssertionError(f"{key} keys {list(want)} != {got}")
        for k, v in want.items():
            compare(v, got[k], f"{key}.{k}")
    elif isinstance(want, (list, tuple)):
        if not isinstance(got, list) or len(want) != len(got):
            raise AssertionError(f"{key} Python {want} != Rust {got}")
        for j, (v, value) in enumerate(zip(want, got)):
            compare(v, value, f"{key}[{j}]")
    elif isinstance(want, float):
        if not math.isclose(want, got, rel_tol=1e-11, abs_tol=1e-8):
            raise AssertionError(f"{key} Python {want} != Rust {got}")
    elif want != got:
        raise AssertionError(f"{key} Python {want} != Rust {got}")


def batch(cmd, reqs):
    payload = "".join(json.dumps(r) + "\n" for r in reqs)
    proc = subprocess.run(cmd, cwd=ROOT, text=True, encoding="utf-8", input=payload,
                          stdout=subprocess.PIPE, check=True)
    results = [json.loads(line) for line in proc.stdout.splitlines()]
    if len(results) != len(reqs):
        raise RuntimeError(f"Expected {len(reqs)} outputs, received {len(results)}")
    return results


def check(cmd, trials):
    completed = 0
    for chunk in range(0, len(trials), 24):
        group = trials[chunk:chunk + 24]
        results = batch(cmd, [req for req, _ in group])
        for result, (req, expected) in zip(results, group):
            if isinstance(result, dict):
                raise ValueError(result)
            for i, (want, got) in enumerate(zip(expected, result)):
                try:
                    compare(want, got)
                except AssertionError:
                    print(json.dumps(dict(req, path=req["path"][:i])))
                    print("Decision", i)
                    for k in want:
                        try:
                            compare(want[k], got[k], k)
                        except AssertionError as error:
                            print(error)
                    raise
                completed += 1
            assert len(expected) == len(result), (len(expected), len(result))
    print(f"{len(trials)} paths, {completed} decision boundaries passed on {cmd[0]}.")


def test_inputs(teams, start, count, varied, generated=False):
    for team in teams:
        for i in range(start, start + count):
            req = dict(team=team, seed=i, stage="pompom", max_av=300)
            if varied:
                other = Random(i + 123)
                if team == "waveflair":
                    req["active_dim_slot"] = [-1, 2, 3][i % 3]
                req.update(
                    buff=other.choice(["banana", "empire", "magic"]),
                    use_tech=[other.random() >= .2 for _ in range(4)],
                    tech_starter=i % 4, forced=[None, i % 4, (i + 1) % 4],
                    units=[dict(eidolon=other.randint(0, 6), superimposition=other.randint(1, 5),
                                spd=other.uniform(95, 220), cavern_id=other.choice(["110", "129", "130", "133"]),
                                planar_id=other.choice(["308", "310", "317", "325", "326", "329"]))
                           for _ in range(4)],
                    global_castorice=bool(i % 2), global_aha=bool((i // 2) % 2),
                    global_aha_base_spd=106, all_targets=(i % 3 == 1),
                )
            if generated:
                other = Random(i + 34567)
                for j, panel in enumerate(req.setdefault("units", [{} for _ in range(4)])):
                    panel.update(generated=True, auto_spd=False, res=other.choice([12, 29.99, 30, 40]),
                                 be=other.uniform(0, 200), healing=other.choice([0, 34.56]),
                                 cr=other.uniform(5, 100), cd=other.uniform(50, 240),
                                 dmg_bonus=other.choice([0, 38.88]), err=other.choice([100., 124.44]))
                    if j == i % 4:
                        panel["planar_id"] = "310"
                    if team == "waveflair" and j == 1 and other.random() < .5:
                        panel["cavern_id"] = "127"
            yield req


def silver_wolf_cones():
    """Cone swaps implemented independently in both featured-team simulators."""
    switches = (
        {0: "21064"}, {1: "21064"}, {2: "23053"}, {3: "23055"},
        {2: "23053", 3: "23055"},
        {0: "21064", 1: "21064", 2: "23053", 3: "23055"},
    )
    for choices in switches:
        for rank in range(1, 6):
            units = [{} for _ in range(4)]
            for slot, cone in choices.items():
                units[slot] = dict(cone_id=cone, superimposition=rank)
            for seed in range(1, 5):
                yield dict(team="silver-wolf", stage="pompom", seed=seed, max_av=300, units=units)


def verify(req, path):
    """Stop each fresh trial as soon as the exact requested action is unavailable."""
    first, count = req["first"], req["verify"]
    wins, openings, by_opening = [], [0] * 4, [0] * 4
    for seed in range(first, first + count):
        sim = simulate(dict(req, seed=seed))
        sim.settle(sim.max_av)
        for raw in path:
            if sim.cleared or sim.wiped or sim.av >= sim.max_av:
                break
            action = tuple(raw)
            if action not in sim.legal_actions():
                break
            sim.step(action)
            sim.settle(sim.max_av)
        if sim.cleared:
            wins.append(seed)
        if sim.hit_seq:
            slot = sim.hit_seq[0]
            openings[slot] += 1
            by_opening[slot] += int(sim.cleared)
    return dict(first=first, count=count, wins=wins, clears=len(wins),
                openings=openings, by_opening=by_opening)


def optimized(cmd, teams, count, tune=False):
    """Ask Rust for candidate paths. Drive every action in Python independently."""
    demos = {"silver-wolf": 118, "nova": 32, "waveflair": 24}
    requests = [dict(team=team, stage="pompom", op="search", seed=demos[team],
                     max_av=300, width=48, first=1001, verify=count) for team in teams]
    if tune:
        index = {"silver-wolf": 0, "nova": 2, "waveflair": 3}
        gear = TARGET / "wasm32-unknown-unknown" / "release" / "examples" / "relics_wasm.wasm"
        panels = [dict(op="tune", compact=True, units=roster.presets()[index[t]]["units"])
                  for t in teams]
        outputs = batch(["node", "tools/engine_run.cjs", str(gear)], panels)
        for req, result in zip(requests, outputs):
            req["units"] = result["units"]
    results = batch(cmd, requests)
    paths = []
    for req, result in zip(requests, results):
        assert result["status"] == "clear", result
        assert result["expanded"] > 0
        assert result["executed"] == len(result["path"])
        probe, states = trace(req, result["path"])
        assert states[-1]["cleared"]
        compare(states[-1]["av"], result["av"])
        paths.append((probe, states))
        expected = verify(req, result["path"])
        compare(expected, result["verification"], req["team"])
        print(f"{req['team']} seed {req['seed']} at {result['av']:.6f} AV, "
              f"{expected['clears']}/{count} fresh replays, wins by opening {expected['by_opening']}")
    check(cmd, paths)


def runners(which):
    if which in ("native", "both"):
        name = "teams_native.exe" if os.name == "nt" else "teams_native"
        yield [str(TARGET / "debug" / "examples" / name)]
    if which in ("wasm", "both"):
        wasm = TARGET / "wasm32-unknown-unknown" / "release" / "examples" / "teams_wasm.wasm"
        yield ["node", "tools/engine_run.cjs", str(wasm)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runner", choices=["native", "wasm", "both"], default="both")
    p.add_argument("--team", choices=["silver-wolf", "nova", "waveflair"], action="append")
    p.add_argument("--count", type=int, default=12)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--varied", action="store_true")
    p.add_argument("--generated", action="store_true")
    p.add_argument("--cones", action="store_true",
                   help="add 120 Silver Wolf cone-swap paths across all five ranks")
    p.add_argument("--search", type=int, metavar="REPLAYS",
                   help="also search default panels, then verify each path on REPLAYS fresh seeds")
    p.add_argument("--tune", action="store_true",
                   help="run a second search with legal panels from relics_wasm")
    args = p.parse_args()
    if args.tune and not args.search:
        p.error("--tune needs --search REPLAYS")
    if args.count < 0 or (args.search is not None and not 1 <= args.search <= 10000):
        p.error("count must be nonnegative and REPLAYS must be in 1..10000")
    teams = args.team or ["silver-wolf", "nova", "waveflair"]
    tests = test_inputs(teams, args.start, args.count, args.varied, args.generated)
    trials = [trace(req) for req in tests]
    if args.cones:
        if "silver-wolf" not in teams:
            p.error("--cones requires the Silver Wolf team")
        trials.extend(trace(req) for req in silver_wolf_cones())
    for cmd in runners(args.runner):
        if trials:
            check(cmd, trials)
        if args.search:
            optimized(cmd, teams, args.search)
            if args.tune:
                print("Relic planner panels")
                optimized(cmd, teams, args.search, tune=True)


if __name__ == "__main__":
    main()
