"""Find a first 0-AV win for a fixed team without reading a recorded path.

A layer is one *positive* input. Every legal chain of passes is expanded
within its layer. Beam ranking can lose a solution, so any pruned negative
result is INCOMPLETE. A win must independently replay before being returned.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import time

import roster
import universal_sim as U
from input_windows import compile_moves, play

WAIT = ("wait", -1, -1)
# settle() uses an exclusive horizon. This is the smallest positive float,
# so an action even 1e-12 AV in the future cannot qualify as zero.
HORIZON = float.fromhex("0x0.0000000000001p-1022")


def _future_turns(s):
    """A normal action awaiting input still occupies its zero gauge."""
    already_active = {slot for slot, extra, _, _ in s.suspended if not extra}
    if s.active_unit >= 0 and not s.active_extra:
        already_active.add(s.active_unit)
    return tuple(g == 0 and i not in already_active for i, g in enumerate(s.gauge))


def _score(s):
    """Favor phase progress and the resources that can still be used now."""
    add_progress = sum(1 - a.hp / a.max_hp if not a.dead else 1 for a in s.adds)
    i = s.eva_slot
    reserve = (s.energy[i] + s.eva_overflow + .32 * s.eva_fox_acc
               + .30 * s.eva_party + 480 * int(s.eva_boost)) if i >= 0 else 0
    free = (sum(_future_turns(s)) + int(s.active_unit >= 0)
            + s.inserts.count("pearl") + s.inserts.count("instant"))
    return (s.phase * 25 + U._heuristic(s) + s.boss_hp * 7.5e-7 + add_progress * .45
            + reserve * .012 + free * 2.2 + 1.3 * int(s.ascend > 0)
            + 1.4 * int(s.emanator >= 0) + s.points * .009)


def _bucket(s):
    # Used only for diversity, never to assert that two states are equivalent.
    return (s.phase, s.active_unit, s.active_extra, bool(s.inserts.after), s.emanator,
            _future_turns(s), s.eva_boost, int(s.eva_fox_acc // 100),
            int(s.eva_overflow // 80), s.broken, tuple(s._ult_ready(i) for i in range(4)),
            s.stacks, tuple(a[:2] for a in s.inserts.actions if a[0] == "ult"))


def search(units, *, seed, as_buff, width=48, tech_starter=0, use_tech=None,
           active_dim_slot=-1, forced_hits=None, max_inputs=48, should_stop=None, progress=None):
    if width < 1 or max_inputs < 1:
        raise ValueError("width and max_inputs must be positive")
    t0 = time.perf_counter()
    options = dict(as_buff=as_buff, seed=seed, max_av=HORIZON, tech_starter=tech_starter,
                   use_tech=use_tech, active_dim_slot=active_dim_slot, forced_hits=forced_hits)
    stats = dict(steps=0, waits=0, discarded=0, layers=0)
    stop = should_stop or (lambda: False)

    def finish(path=None, reason=None):
        if path is not None:
            replay = U.UniversalSim(units, **options)
            used = U.replay_steps(replay, path, HORIZON)
            if used != len(path) or not replay.cleared or replay.wiped or replay.av != 0:
                raise RuntimeError(f"Invalid candidate on seed {seed}, replay used {used}/{len(path)}")
            status, reason = "FOUND", "replayed"
        elif reason or stats["discarded"]:
            status, reason = "INCOMPLETE", reason or "width limit"
        else:
            status, reason = "NONE", "exhausted modeled choices on this seed"
        return dict(seed=seed, status=status, reason=reason, path=path,
                    elapsed=round(time.perf_counter() - t0, 4), **stats)

    initial = U.UniversalSim(units, **options)
    initial.settle(HORIZON)
    frontier = [(initial, ())]
    for depth in range(max_inputs):
        candidates = []
        stats["layers"] += 1
        for s, path in frontier:
            while not s.wiped and s.av == 0:
                if stop():
                    return finish(reason="stopped")
                if s.cleared:
                    return finish(path)
                choices = s.legal_actions()
                if not choices:
                    return finish(reason="unresolved input")
                for action in choices:
                    if action == WAIT:
                        continue
                    st = s.clone()
                    st.step(action)
                    st.settle(HORIZON)
                    stats["steps"] += 1
                    if st.wiped or st.av != 0:
                        continue
                    inputs = path + (action,)
                    if st.cleared:
                        return finish(inputs)
                    candidates.append((_score(st), _bucket(st), st, inputs))
                if WAIT not in choices:
                    break
                s = s.clone()
                s.step(WAIT)
                s.settle(HORIZON)
                path += (WAIT,)
                stats["waits"] += 1
                if len(path) > 512:
                    return finish(reason="input limit")
        if not candidates:
            return finish()
        candidates.sort(key=lambda item: -item[0])
        counts = Counter()
        ranked = []
        for score, key, state, path in candidates:
            ranked.append((score - counts[key] * 3, state, path))
            counts[key] += 1
        ranked.sort(key=lambda item: -item[0])
        frontier = [(state, path) for _, state, path in ranked[:width]]
        stats["discarded"] += len(ranked) - len(frontier)
        if progress:
            progress(dict(seed=seed, depth=depth + 1, frontier=len(frontier), **stats))
    return finish(reason="depth limit")


def _plan_one(job, **kwargs):
    units, seed, width, opts = job
    return search(units, seed=seed, width=width, **opts, **kwargs)


def first_plan(units, seeds, width, options, *, stop=lambda: False, report=None, progress=None):
    """Return the first replayable plan in seed / buff / dimension order.

    Each worker plans against its own RNG stream. Consume in submission
    order so a faster later win cannot change the selected example.
    """
    jobs = [(units, seed, width, opts) for seed in seeds for opts in options]
    trials = []

    def accept(i, result):
        trials.append(result)
        if report:
            report(i + 1, result, jobs[i][3])

    def single(job):
        on_layer = (lambda d: progress(d, job[3])) if progress else None
        return _plan_one(job, should_stop=stop, progress=on_layer)

    completed = U._pmap(_plan_one, jobs, stop, accept=accept, serial_fn=single,
                        until=lambda r: r["path"] is not None)
    if trials and trials[-1]["path"] is not None:
        return "FOUND", trials, jobs[len(trials) - 1][3]
    if completed is None or not trials or any(r["status"] != "NONE" for r in trials):
        return "INCOMPLETE", trials, None
    return "NONE", trials, None


def web_search(units, *, payload, buffs, dim_worlds, width, verify_seeds, tech_starter,
               use_tech, forced_hits, emit, should_stop, elapsed, store):
    """Website mode. Stop on a first replayable win. Hold out all verification seeds."""
    synchronized = payload.get("timing") == "window"
    start = max(0, int(payload.get("seed_start", 1)))
    end = start + max(1, min(10000, int(payload.get("plan_seeds", 32))))
    emit({"type": "status", "msg": f"Looking for a first 0 AV clear on seeds {start}–{end - 1}. "
          f"Fixed SPD, width {width}. Testing new seeds {end}–{end + verify_seeds - 1} separately."})
    options = [dict(as_buff=buff, tech_starter=tech_starter, use_tech=use_tech,
                    active_dim_slot=dim, forced_hits=forced_hits)
               for buff in buffs for dim in dim_worlds]
    last_tick = -1.0

    def on_layer(d, opt):
        nonlocal last_tick
        if elapsed() - last_tick >= .35:
            last_tick = elapsed()
            emit(dict(type="tick", elapsed=round(elapsed(), 1),
                      msg=f"Seed {d['seed']} · {opt['as_buff']} · input {d['depth']} · "
                          f"{d['steps']} actions and {d['waits']} passes"))

    def report(n, result, opt):
        emit(dict(type="tick", elapsed=round(elapsed(), 1),
                  msg=f"Checked {n}/{(end - start) * len(options)} · seed {result['seed']} "
                      f"· {opt['as_buff']} · {result['steps']} actions"))

    status, trials, opts = first_plan(units, range(start, end), width, options,
                                      stop=should_stop, report=report, progress=on_layer)
    attempts = len(trials)
    incomplete = status == "INCOMPLETE"
    if opts is not None:
        seed, path = trials[-1]["seed"], trials[-1]["path"]
        buff, dim = opts["as_buff"], opts["active_dim_slot"]
        emit(dict(type="status", msg=f"0 AV on seed {seed} after {attempts} searches. "
                  f"Replayed all {len(path)} decisions. Checking {verify_seeds} fresh seeds."))
        store.update(pool=[(units, path, buff, dim)], tech_starter=tech_starter,
                     use_tech=use_tech, max_av=HORIZON, width=width, base_n=1,
                     verify_seeds=verify_seeds, holdout_start=end, plan_seed=seed)
        rot = U.rotation_info(store, 0, seed, forced_hits)
        opening = U.UniversalSim(units, seed=seed, max_av=HORIZON, **opts)
        opening.settle(HORIZON)
        rot["first_odds"] = dict(opening.first_odds)
        if synchronized:
            sim = U.UniversalSim(units, seed=seed, max_av=HORIZON, **opts)
            store["moves"] = compile_moves(sim, path)
            # A flexible policy must reproduce the strict plan on its own seed.
            check = U.UniversalSim(units, seed=seed, max_av=HORIZON, **opts)
            if list(play(check, store["moves"])) != list(path):
                raise RuntimeError("Window mapping changed the planning replay")
            emit(dict(type="status", msg="Testing the same moves with flexible passes. "
                      "The example above is the literal planning run."))
        records = check_sample(store, forced_hits, should_stop, emit=emit)
        store["verify_seeds"] = len(records)
        mc = U._mc_from_records(records, forced_hits, first_seed=end)
        names = rot["unit_names"]
        rot.update(rank=1, mc=mc, plan_seed=seed, decisions=path, synchronized=synchronized,
                   hit_targets=U._extract_hit_targets(rot["steps"], names))
        res = dict(cleared=True, status="FOUND", encounter="as_pompom_iv", as_buff=buff,
                   speeds=rot["speeds"], unit_names=names, full_kit_flags=[u.full_kit for u in units],
                   mc=mc, steps=rot["steps"], rotations=[rot], top_k=1, display_k=1, proofs=[],
                   verify_seeds=len(records), elapsed=round(elapsed(), 1), plan_seed=seed,
                   av_used=0, attempts=attempts)
        emit({"type": "done", "result": res})
        return res
    if should_stop():
        return dict(cleared=False, status="INCOMPLETE", elapsed=round(elapsed(), 1),
                    message="Search stopped. No 0 AV clear found so far.")
    msg = (f"No 0 AV clear found in {attempts} trials. Some branches were pruned. "
           "Try a wider beam or different seeds." if incomplete else
           f"No 0 AV route among the modeled inputs for these {attempts} trials.")
    return dict(cleared=False, status="INCOMPLETE" if incomplete else "NONE",
                elapsed=round(elapsed(), 1), message=msg)


def play_seed(store, seed, forced_hits):
    units, path, buff, dim = store["pool"][0]
    sim = U.UniversalSim(units, as_buff=buff, tech_starter=store["tech_starter"],
                         use_tech=store["use_tech"], active_dim_slot=dim, seed=seed,
                         max_av=HORIZON, forced_hits=forced_hits)
    if "moves" in store:
        path = play(sim, store["moves"])
    else:
        U.replay_steps(sim, path, HORIZON)
    return sim, path


def test_seed(store, seed, forced_hits):
    sim, _ = play_seed(store, seed, forced_hits)
    rem = 2000. if sim.cleared and sim.av == 0 and not sim.wiped else -1.
    return rem, sim.wiped, tuple(sim.hit_seq[:U.HIT_FILTER_DEPTH]), len(sim.hit_seq)


def _sample_chunk(job):
    store, forced, first, last = job
    return [test_seed(store, seed, forced) for seed in range(first, last)]


def check_sample(store, forced, stop, *, emit=None, filtering=False):
    """Check fresh seeds on isolated states. Keep only the completed contiguous prefix."""
    first = store["holdout_start"]
    count = store["verify_seeds"]
    # Keep one real observation if Stop lands just after the planning win.
    records = [test_seed(store, first, forced)]
    config = {k: store[k] for k in ("pool", "tech_starter", "use_tech", "moves") if k in store}
    batch_size = 32
    jobs = [(config, forced, i, min(i + batch_size, first + count))
            for i in range(first + 1, first + count, batch_size)]
    updated = time.perf_counter()

    def accept(i, rows):
        nonlocal updated
        records.extend(rows)
        now = time.perf_counter()
        if emit and now - updated >= .5 and len(records) < count:
            updated = now
            emit(dict(type="status", msg=f"Verified {len(records):,}/{count:,} fresh seeds"))

    if count <= 128:
        for i, job in enumerate(jobs):
            if stop():
                return None if filtering else records
            accept(i, _sample_chunk(job))
    elif U._pmap(_sample_chunk, jobs, stop, accept=accept) is None and filtering:
        return None
    if emit:
        emit(dict(type="status", msg=f"Verified {len(records):,}/{count:,} fresh seeds"))
    return records


def rescore(store, forced_hits, stop):
    """Pin opening hits on the same held-out seeds. Do not switch to a different route."""
    start = store["holdout_start"]
    records = check_sample(store, forced_hits, stop, filtering=True)
    if records is None:
        return dict(stats=None, stopped=True, exhausted=False, new=[])
    mc = U._mc_from_records(records, forced_hits, first_seed=start)
    # Changing the hit order must not erase a still-valid example just
    # because its strict route is rare. It is never added to the holdout.
    if not mc["zero_clears"] and "plan_seed" in store:
        units, path, buff, dim = store["pool"][0]
        seed = store["plan_seed"]
        record = U._run_seed(units, path, buff, store["tech_starter"], store["use_tech"],
                             dim, seed, HORIZON, forced_hits)
        if record[0] == 2000.:
            mc.update(example_zero=True, sample_seed=seed)
    return dict(stats=[mc],
                stopped=False, exhausted=False, new=[])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--preset", type=int, default=1, help="zero-based index in the web catalog")
    ap.add_argument("--team", type=Path, help="JSON with a units array and optional starter/buff")
    ap.add_argument("--as-buff", choices=["banana", "magic", "empire"])
    ap.add_argument("--seed-start", type=int, default=1)
    ap.add_argument("--seeds", type=int, default=32)
    ap.add_argument("--width", type=int, default=48)
    ap.add_argument("--verify", type=int, default=0, help="fresh seeds after the entire planning range")
    ap.add_argument("--timing", choices=["fixed", "window"], default="fixed",
                    help="In verification, keep passes fixed or sync Ultimates to matching prompts")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    if args.seeds < 1 or args.verify < 0:
        ap.error("Use positive planning seeds and nonnegative verification count")
    raw = json.loads(args.team.read_text(encoding="utf-8")) if args.team else roster.presets()[args.preset]
    units = U.units_from_payload(dict(raw, speed_mode="fixed"))
    if len(units) != 4:
        ap.error("A team has four units")
    buff = args.as_buff or raw.get("as_buff")
    if buff not in ("banana", "magic", "empire"):
        ap.error("Choose one stage buff with --as-buff")
    opts = dict(as_buff=buff, tech_starter=int(raw.get("tech_starter", 0)),
                use_tech=[bool(u.get("use_tech", True)) for u in raw["units"]],
                active_dim_slot=int(raw.get("active_dim_slot", -1)))
    runs = []
    report = dict(team=raw["units"], settings=opts, width=args.width, trials=runs)
    report["account"] = {k: raw[k] for k in U.GLOBAL_KEYS if k in raw}
    start = time.perf_counter()
    end = args.seed_start + args.seeds
    def log_trial(n, result, options):
        print(result["seed"], result["status"], result["reason"], result["steps"],
              result["elapsed"], flush=True)

    status, trials, _ = first_plan(units, range(args.seed_start, end), args.width,
                                   [opts], report=log_trial)
    report["status"] = status
    for result in trials:
        path = result.pop("path")
        runs.append(result)
        if path is not None:
            seed = result["seed"]
            report.update(seed=seed, av_used=0, decisions=path,
                          timeline=U.replay_timeline(units, path, seed=seed, max_av=HORIZON, **opts))
            print(report["timeline"][-1])
    report["search_seconds"] = round(time.perf_counter() - start, 4)
    if args.verify and report["status"] == "FOUND":
        winners = []
        moves = None
        if args.timing == "window":
            sim = U.UniversalSim(units, seed=report["seed"], max_av=HORIZON, **opts)
            moves = compile_moves(sim, path)
        opening = Counter()
        by_hit = Counter()
        for seed in range(end, end + args.verify):
            sim = U.UniversalSim(units, seed=seed, max_av=HORIZON, **opts)
            if moves is not None:
                play(sim, moves)
            else:
                U.replay_steps(sim, path, HORIZON)
            hit = units[sim.hit_seq[0]].name if sim.hit_seq else "none"
            opening[hit] += 1
            if sim.cleared and not sim.wiped and sim.av == 0:
                winners.append(seed)
                by_hit[hit] += 1
        report["holdout"] = dict(timing=args.timing, first=end, count=args.verify, wins=len(winners), seeds=winners,
                                 openings=opening, wins_by_opening=by_hit)
        print(f"Holdout: {len(winners)}/{args.verify} on seeds {end}..{end + args.verify - 1}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(report["status"], report["search_seconds"], "seconds for planning")


if __name__ == "__main__":
    main()
