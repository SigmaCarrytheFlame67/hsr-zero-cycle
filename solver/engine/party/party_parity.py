"""Differential party tests. Each path can use any four registered characters.
Commands come from a Python-only RNG or an independent Rust beam search.
Every combat packet is compared against UniversalSim, together with the next
RNG word and state at each input boundary.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from itertools import combinations, permutations
import json
import math
import os
from pathlib import Path
from random import Random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SOLVER = HERE.parent.parent
ROOT = SOLVER.parent
TARGET = Path(os.environ.get("CARGO_TARGET_DIR", HERE.parent / "target")).resolve()
sys.path.insert(0, str(SOLVER))

from universal_sim import UniversalSim, units_from_payload

CATALOG = json.loads((HERE / "catalog.json").read_text(encoding="utf8"))
PANELS = {p["char_id"]: p for p in CATALOG["units"]}
DEBUFFS = ("Figment", "Preemptive Strike", "Exposed", "Full Analysis", "Horror-Struck", "Archer: Quantum Weakness", "An Gal Ta Ki Gal Šè", "Thanatoplum Rebloom", "Gravity imprisonment", "Synthetic Black Hole", "Edge of the Void", "Weightless", "Butterfly Flurry",
           "Shrined Fire for Mirrored Soul", "Ashveil: Bait DEF Down", "Ashveil: Beware", "Ashveil: All-Type RES Down",
           *(f"Mirage Fizzle:{i}" for i in range(4)), "Umbra Devourer", "Souldragon vulnerability")


class Packets(list):
    """Capture each original hit before the stage can change its formation."""
    def __init__(self, sim):
        self.sim = sim

    def append(self, item):
        actor, name, kind, coef, crit, dmg, tough = item
        assert kind == "ordinary"
        target = 0 if name == "King" else next(j + 1 for j, a in enumerate(self.sim.adds) if a.elem == name)
        super().append([actor, target, coef, crit, dmg, tough])


def simulate(req, record=True):
    rows = req.get("units", CATALOG["units"][:4])
    panels = [dict(PANELS[r["char_id"]], **r) for r in rows]
    units = units_from_payload(dict(units=panels, global_castorice=req.get("global_castorice", False),
                                    speed_mode="fixed"))
    for u, panel in zip(units, panels):
        # Rust receives generated panels already rolled. Flag in Python only
        # after parsing to exercise the same Broken Keel eligibility check.
        u.auto_spd = panel["generated"]
        for key in ("cr", "cd", "dmg_bonus", "err"):
            setattr(u, key, panel[key] / 100.)
    tech = req.get("use_tech", [p.get("use_tech", True) for p in panels])
    dimension = req.get("active_dim_slot", -1)
    if dimension < 0:
        dimension = next((i for i, p in enumerate(panels)
                         if tech[i] and p["char_id"] in CATALOG["dimension_ids"]), -1)
    sim = UniversalSim(units, seed=req.get("seed", 1), max_av=math.nextafter(req.get("max_av", 300), math.inf),
                       as_buff=req.get("buff", "banana"), use_tech=tech,
                       tech_starter=req.get("tech_starter", 0), active_dim_slot=dimension, forced_hits=req.get("forced"))
    sim.all_targets = req.get("all_targets", False)
    sim.record = record
    if record:
        sim.hit_log = Packets(sim)
    return sim


def resources(k, s):
    def ttl(key, actor=None):
        return k.timers.get((key, k.i if actor is None else actor), 0)

    def clock(key):
        return [ttl(key, j) for j in range(4)]

    if k.cid == "1414":
        dragon = s.summons.get((k.i, k.DRAGON))
        return dict(bond=None if k.bond < 0 else k.bond, enhanced=k.enhanced, source_atk=k.source_atk,
                    dragon=None if dragon is None else [dragon.spd, dragon.gauge],
                    shield=s.ally_shield, pool=k.pool[:4], underlying=k.underlying[:4],
                    turns=clock("shield"), penetration=clock("penetration"),
                    redoubt=clock("redoubt"), redoubt_dmg=k.redoubt)
    if k.cid == "1213":
        return dict(heart=k.heart, squama=k.squama, pen=k.pen, outroar=k.outroar, turns=k.outroar_turns)
    if k.cid == "1306":
        return dict(reserve=k.reserve, figment=k.figment, spent=k.spent,
                   free=k.free, speed=ttl("speed"), aura=ttl("figment"), dream=clock("dream"),
                   cipher=clock("cipher"), bonus=k.dream_cd[:4])
    if k.cid == "1106":
        return dict(wipe=k.wipe, charge=ttl("charge"))
    if k.cid == "1217":
        return dict(provision=k.provision, cleanses=k.cleanses, revives=k.revives,
                    woven=clock("woven"), tail=clock("tail"))
    if k.cid == "1015":
        return dict(charges=k.charges, casts=k.casts, turn_casts=k.turn_casts, guardian=k.guardian, pending=k.pending)
    if k.cid == "1508":
        return dict(gems=k.gems, shadow=k.shadow, haste=k.haste, bounces=k.last_bounces,
                    stacks=k.buff_stacks, turns=k.buff_turns, pending=k.joint_pending, used=k.joint_used)
    if k.cid == "1403":
        return dict(numinosity=k.numinosity, zone=k.zone, stacks=k.stacks, stack_time=k.stack_time,
                    used=sum(1 << x for x in k.used), damage=[k.damage.get((j, False), 0.) for j in range(4)])
    if k.cid == "1202":
        return dict(bene=None if k.bene<0 else k.bene, turns=k.bene_turns, haste=k.haste, atk=k.bonus_atk,
                    ult=k.ult_turns, e1=k.e1_turns, e2=k.e2_used)
    if k.cid == "1303":
        return dict(overtone=k.overtone, zone=k.zone, candle=k.candle,
                    extended=sum(1 << (-10-t) for t in k.extended), chatoyant=ttl("chatoyant"))
    if k.cid == "1004":
        return dict(stacks=k.retribution, turns=clock("retribution"), punishment=k.punishment,
                    delays=[k.delay_count.get(-10-j, 0) for j in range(5)],
                    attacked=[sum(1 << (-10-t) for t in group) for group in k.attacked])
    if k.cid == "1014":
        return dict(cores=k.cores, gained=k.cores_gained, ults=k.ults, surge=k.mana_burst, overflow=k.overflow,
                    enhanced=k.enhanced, tech=k.tech_turns, talent=k.talent_turns, crown=k.crown_turns, next=k.next_ult)
    if k.cid == "1509":
        return dict(interest=k.interest, gained=k.interest_gained, tally=k.tally, golden=k.golden, spent=k.spent_golden,
                    burden=k.burden_turns, ack=k.ack_turns, piqued=k.piqued, pending=k.joint_pending, joint=k.in_joint)
    if k.cid == "1412":
        return dict(merit=None if k.merit < 0 else k.merit, charge=k.charge, used=k.ult_charge_used,
                    procs=k.procs_left, copying=k.copying, source_atk=k.source_atk, vici=clock("vici"))
    if k.cid == "1102":
        return dict(amp=k.amp, haste=k.haste, haste_turns=k.haste_turns, nightshade=k.nightshade, night_turns=k.night_turns,
                    ready=k.auto_ready, pending=k.auto_pending, bonus=k.in_bonus, active=k._skill_active, ult_hit=k._ult_hit,
                    marks=[k.marks.get(-10-j) for j in range(5)])
    if k.cid == "1308":
        return dict(knots=[k.knots.get(-10-j, 0) for j in range(5)], reserve=k.reserve, thunder=k.thunder,
                    turns=k.thunder_turns, abyss=k.abyss, in_ult=k.in_ult, target=k._proc_target,
                    new=k._proc_new, done=k._proc_done)
    if k.cid == "1504":
        return dict(bait=k.bait, charges=k.charges, gluttony=k.gluttony, gained=k.gained, turns=k.atk_turns,
                    pending=k.pending, attacker=k._bait_attacker)
    raise ValueError(k.cid)


def equipment(s):
    g = s._gear
    return dict(city=[g.get(("city", j), 0) for j in range(4)],
                umbra=[g.get(("umbra", j), 0) for j in range(4)],
                insert=[g.get(("umbra_count", j), 0) for j in range(4)],
                navigator=[g.get(("navigator", j), 0) for j in range(4)],
                scholar=[g.get(("scholar", j), False) for j in range(4)],
                messenger=[g.get(("messenger", j), 0) for j in range(4)],
                sacred=[[g.get(("sacerdos", j, k), (0, 0)) for k in range(4)] for j in range(4)])


def snapshot(s):
    rng = Random()
    rng.setstate(s.rng.getstate())
    row = dict(
        av=min(s.av, math.nextafter(s.max_av, 0.)), phase=s.phase,
        first_hit=s.hit_seq[0] if s.hit_seq else None, targets=s.hit_seq,
        boss=[s.boss_hp, s.boss_tough, s.stacks, s.broken, s.inherited_break, s.boss_gauge],
        adds=[[a.hp, a.max_hp, a.tally, a.ff, a.dead, a.second_bar, a.suppressed, a.gauge] for a in s.adds],
        hp=s.ally_hp, max_hp=s.ally_max_hp, gauge=s.gauge, spd=s.spd, energy=s.energy,
        sp=s.sp, cap=s.sp_cap, pl=s.points, pommy=s.pommy, bliss=s.work_bliss,
        draw=rng.getrandbits(32), cleared=s.cleared, wiped=s.wiped,
        legal=[] if s.wiped or s.cleared or s.av >= s.max_av else s.legal_actions(),
        kits=[resources(k, s) for k in s.kits], packets=list(s.hit_log), gear=equipment(s),
        debuffs=[[min(65535,s.debuffs.get((-10-t, name), 0)) for name in DEBUFFS] for t in range(5)],
    )
    s.hit_log.clear()
    return deepcopy(row)


def trace(req, path=None):
    s = simulate(req)
    choices = Random(req["seed"] * 333 + 7)
    actions, states = [], []
    for n in range(640 if path is None else len(path) + 1):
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
    completed = packets = 0
    for chunk in range(0, len(trials), 8):
        group = trials[chunk:chunk + 8]
        results = batch(cmd, [req for req, _ in group])
        for result, (req, expected) in zip(results, group):
            if isinstance(result, dict):
                raise ValueError(result)
            for i, (want, got) in enumerate(zip(expected, result)):
                try:
                    compare(want, got)
                except AssertionError:
                    print(json.dumps(dict(req, path=req["path"][max(0, i - 5):i])))
                    print("Decision", i)
                    for k in want:
                        try:
                            compare(want[k], got[k], k)
                        except AssertionError as error:
                            print(error)
                    raise
                completed += 1
                packets += len(want["packets"])
            assert len(expected) == len(result), (len(expected), len(result))
    print(f"{len(trials)} paths, {completed} decision boundaries, {packets} packets passed on {cmd[0]}.")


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


def team_orders():
    """One independently shuffled slot order for every unique quartet."""
    rng = Random(1252)
    groups = list(combinations(PANELS, 4))
    rng.shuffle(groups)
    return [rng.sample(group, 4) for group in groups]


def requests(start=0, count=120, varied=False, max_av=300, seed=1, orders=None):
    if orders is None:
        orders = list(permutations(PANELS, 4))
    for i in range(start, start + count):
        order = orders[i % len(orders)]
        panels = [dict(char_id=cid) for cid in order]
        req = dict(stage="pompom", team="party", units=panels, max_av=max_av, seed=seed+i)
        if varied:
            rng = Random(i + 1111 + seed)
            req.update(buff=rng.choice(["banana", "magic", "empire"]),
                       use_tech=[rng.random() >= .25 for _ in order],
                       tech_starter=rng.randrange(4), forced=[None, i % 4, (i + 1) % 4],
                       global_castorice=bool(i % 2))
            dims = [j for j, p in enumerate(panels) if req["use_tech"][j] and p["char_id"] in CATALOG["dimension_ids"]]
            if len(dims) > 1 and i % 3 == 1:
                req["active_dim_slot"] = dims[-1]
            for p in panels:
                choices = [c["cone_id"] for c in CATALOG["cones"]
                           if c["path"] == PANELS[p["char_id"]]["path"]]
                p.update(eidolon=rng.randrange(7), superimposition=rng.randrange(1, 6),
                         cone_id=rng.choice(choices), cavern_id=rng.choice(["101", "102", "103", "108", "110", "112", "114", "121", "122", "124", "128", "130", "131", "mixed"]),
                         planar_id=rng.choice(["301", "302", "306", "308", "309", "310", "311", "312", "314", "317", "319", "320", "325", "326", "328", "mixed"]),
                         spd=rng.uniform(80, 210), res=rng.choice([10, 29.99, 30, 44]),
                         ehr=rng.uniform(0, 120), cr=rng.uniform(5, 100), cd=rng.uniform(50, 240),
                         dmg_bonus=rng.choice([0, 38.88]), err=rng.choice([100, 124.44]),
                         healing=rng.choice([0, 34.56]), generated=bool(rng.randrange(2)),
                         be=rng.uniform(0,250))
        yield req


def runner(mode="wasm"):
    if mode == "native":
        name = "party_native.exe" if os.name == "nt" else "party_native"
        return [str(TARGET / "debug" / "examples" / name)]
    wasm = TARGET / "wasm32-unknown-unknown" / "release" / "examples" / "party_wasm.wasm"
    return ["node", str(ROOT / "tools/engine_run.cjs"), str(wasm)]


def examples(modes, first, count):
    """Plan fresh command sequences in Rust and validate each in Python."""
    cases = json.loads((HERE / "examples/party_requests.json").read_text(encoding="utf8"))
    reqs = [dict(case["request"], first=first, verify=count) for case in cases]
    reference = None
    for mode in modes:
        cmd = runner(mode)
        results = batch(cmd, reqs)
        if reference is not None:
            compare(reference, results)
        else:
            reference = results
        traces = []
        for case, request, result in zip(cases, reqs, results):
            if "error" in result:
                raise ValueError(result["error"])
            assert "path" not in request
            if case["expect_clear"]:
                assert result["status"] == "clear", (case["name"], result["reason"])
            path = result["path"]
            assert len(path) == result["executed"]
            inputs = sum(row["input"] for row in result["events"])
            assert inputs == sum(a[0] != "wait" for a in path)
            trial = trace(request, path)
            traces.append(trial)
            final = trial[1][-1]
            assert final["cleared"] == (result["status"] == "clear")
            compare(final["av"], result["av"])
            compare(final["targets"], result["targets"])
            if count:
                compare(verify(request, path), result["verification"])
            print(f'{case["name"]} on {mode} reached {result["av"]:.3f} AV, '
                  f'{inputs} commands, {result["verification"]["clears"]}/{count} exact replays.')
        check(cmd, traces)


def strikers(modes):
    """Check explicit Rainblade targets, both conditional cones, and independent search."""
    for ids in (("1308", "1504", "1004", "1217"), ("1308", "1015", "1508", "1306"),
                ("1504", "1412", "1403", "1509")):
        orders = list(permutations(ids))
        trials = []
        for rank in range(7):
            for n, req in enumerate(requests(count=24, orders=orders, max_av=420, seed=10011 + rank * 24)):
                for slot in req["units"]:
                    slot.update(eidolon=rank)
                req["all_targets"] = n % 2 == 0
                trials.append(trace(req))
        for mode in modes:
            check(runner(mode), trials)

    cases = (HERE / "examples/strikers.jsonl").read_text(encoding="utf8").splitlines()
    reqs = [json.loads(line) for line in cases]
    assert all("path" not in q and "forced" not in q for q in reqs)
    for mode in modes:
        cmd = runner(mode)
        results = batch(cmd, reqs)
        assert all(r.get("status") == "clear" for r in results)
        replays = batch(cmd, [dict(q, op="replay", path=r["path"], verify=0)
                              for q, r in zip(reqs, results)])
        traces = []
        for q, result, replay in zip(reqs, results, replays):
            assert replay["status"] == "clear"
            compare(result["events"], replay["events"])
            if q["stage"] == "pompom":
                traces.append(trace(q, result["path"]))
            elif any(u["char_id"] == "1308" for u in q["units"]):
                assert any(event.get("rainblades") for event in replay["events"])
        check(cmd, traces)


def souldragon(modes):
    """Check independent summon gauges and per-recipient shield/equipment state."""
    for ids in (("1414", "1015", "1508", "1306"), ("1414", "1412", "1403", "1217"),
                ("1414", "1504", "1308", "1509")):
        orders = list(permutations(ids))
        for rank in range(7):
            trials = []
            for n, q in enumerate(requests(count=24, orders=orders, max_av=500, seed=11731 + rank * 24)):
                owner = orders[n].index("1414")
                for unit in q["units"]:
                    unit["eidolon"] = rank
                q["units"][owner].update(cavern_id=("128", "103", "110", "121")[n % 4],
                                         cone_id="23051" if n % 3 else "21043", superimposition=1 + n % 5)
                q["tech_starter"] = (rank + n) % 4
                q["use_tech"] = [j != owner or n % 7 != 0 for j in range(4)]
                trials.append(trace(q))
            for mode in modes:
                check(runner(mode), trials)

    cases = (HERE / "examples/souldragon.jsonl").read_text(encoding="utf8").splitlines()
    reqs = [json.loads(line) for line in cases]
    assert all("path" not in q and "forced" not in q for q in reqs)
    for mode in modes:
        cmd = runner(mode)
        results = batch(cmd, reqs)
        replays = batch(cmd, [dict(q, op="replay", path=r["path"], verify=0)
                              for q, r in zip(reqs, results)])
        traces = []
        for q, result, replay in zip(reqs, results, replays):
            assert result["status"] == replay["status"] == "clear", (q, result["status"])
            compare(result["events"], replay["events"])
            assert any(e["actor"] == "Souldragon" and not e["input"] for e in result["events"])
            if q["stage"] == "pompom":
                traces.append(trace(q, result["path"]))
        check(cmd, traces)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=120, help="Random paths, 0 to skip.")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--max-av", type=float, default=300)
    parser.add_argument("--varied", action="store_true")
    parser.add_argument("--all-teams", action="store_true", help="One slot order per quartet, overriding --count.")
    parser.add_argument("--runner", choices=["native", "wasm", "both"], default="wasm")
    parser.add_argument("--souldragon", action="store_true", help="Check all Souldragon examples, orders and ranks.")
    parser.add_argument("--strikers", action="store_true", help="Check all striker examples, orders and ranks.")
    parser.add_argument("--examples", action="store_true", help="Run searches and verify found paths.")
    parser.add_argument("--first", type=int, default=1001)
    parser.add_argument("--verify", type=int, default=8, help="Held-out trials for each example.")
    args = parser.parse_args()
    modes = ["native", "wasm"] if args.runner == "both" else [args.runner]
    if args.souldragon:
        souldragon(modes)
    if args.strikers:
        strikers(modes)
    if args.examples:
        examples(modes, args.first, args.verify)
    orders = team_orders() if args.all_teams else None
    count = len(orders) if orders is not None else args.count
    for offset in range(0, count, 120):
        trials = [trace(req) for req in requests(args.start + offset, min(count - offset, 120),
                                                args.varied, args.max_av, args.seed, orders)]
        for mode in modes:
            check(runner(mode), trials)


if __name__ == "__main__":
    main()
