"""Find a possible clear from a cold start. No guide, prior action order or replay inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from random import Random
from time import perf_counter

import king
BUILD = None  # build file path; None means showcase.json

from encounter import FILE, NAMES, SW, YG, A, Battle, P, read_build, variant


def heuristic(s, penalty):
    """Estimate future value of available resources, in millions of HP.
    This orders states only. No damage estimate enters the simulator.
    """
    hp = king.remaining(s) * 1e-6
    # Prefer damage already dealt and resources that can become new attacks.
    direct = -(hp + penalty * s.t)
    economy = (
        s.wish * 0.34
        + sum(s.energy) * 0.009
        + min(s.mmr, 300) * 0.005
        + 0.17 * s.sp
        + min(160, s.points) * 0.008
        + len(s.fixed) * 0.75
    )
    readiness = (
        2.0 * len(s.extras) + 0.65 * bool(s.respen[SW]) + 0.45 * bool(s.zone) + 0.5 * bool(s.ascend)
    )
    next_attack = (
        0.55 * sum(max(0, 1 - g / 10000) for g in s.g)
        + 1.25 * (1 - s.ig / 10000)
        + 0.50 * (s.active >= 0)
        + 0.85 * bool(s.god)
        + min(200, s.cb[SW]) * 0.005
    )
    return direct + economy + readiness + next_attack + (0.03 * s.himeko if s.phase == 3 else 0)


def variety(s):
    # Keep alternative timing and resource states alive even if not locally best.
    return (
        s.phase,
        round(s.t / 6),
        s.active,
        s.god,
        s.owner,
        s.archetype,
        s.wish // 3,
        len(s.extras),
        s.energy[YG] // 60,
        s.energy[P] // 60,
        bool(s.ascend),
        s.first_ults,
    )


def trim(front, width, penalty, gen):
    if len(front) <= width:
        return front
    ordered = sorted(front, key=lambda s: heuristic(s, penalty), reverse=True)
    selected, other, seen = [], [], set()
    cap = max(1, int(width * 0.84))
    for s in ordered:
        key = variety(s)
        if key not in seen and len(selected) < cap:
            selected.append(s)
            seen.add(key)
        else:
            other.append(s)
    n = width - len(selected)
    if n:
        # Mix in both same-family near misses and lower ranked options.
        k = n // 2
        selected.extend(other[:k])
        selected.extend(gen.sample(other[k:], n - k))
    return selected


def victory(s):
    return s.phase == 4 and s.t < s.deadline and min(s.hp) > 0


def replay(build, seed, first, path, **options):
    """Fresh state, fresh PRNG, check every choice against the live menu."""
    x = Battle(build, seed, target=first, record=True, **options)
    menu = x.settle()
    for a in path:
        if tuple(a) not in menu:
            raise RuntimeError(f"Illegal decision at {x.t}: {a}, menu {menu}")
        x.step(tuple(a))
        menu = x.settle()
    return x


def run_one(build, seed, width, stop, limit, speed, mode, technique, penalty, gaze=(), salt=0):
    args = dict(speed=speed, mode=mode, technique=technique, gaze=gaze, salt=salt)
    gen = Random(seed ^ 0xBDEAD ^ salt)
    front = []
    for first in (SW, YG, A):
        s = Battle(build, seed, target=first, **args)
        s.options = s.settle()
        front.append(s)
    return beam(front, width, stop, limit, penalty, gen)


def beam(front, width, stop, limit, penalty, gen):
    """Beam search from settled states that carry .options and .path."""
    best = None
    states = 0
    s = front[0]
    cause = "beam exhausted"
    while front:
        pending = []
        for s in front:
            if s.done():
                if victory(s):
                    return s, states, "candidate"
                continue
            for a in s.options:
                if states >= limit or perf_counter() >= stop:
                    return best or s, states, "state limit" if states >= limit else "time limit"
                x = s.clone()
                x.step(a)
                x.path = s.path + (a,)
                x.options = x.settle()
                states += 1
                if victory(x):
                    return x, states, "candidate"
                if best is None or (min(x.hp) > 0, -king.remaining(x), x.t) > (
                    min(best.hp) > 0,
                    -king.remaining(best),
                    best.t,
                ):
                    best = x
                if not x.done() and x.options:
                    pending.append(x)
        front = trim(pending, width, penalty, gen)
    return best or s, states, cause


def search(
    *,
    seed=1,
    seeds=1,
    width=12,
    seconds=30.0,
    limit=200000,
    speed="sheet",
    mode="sample",
    technique=True,
    penalty=0.14,
    pearl="original",
    delta=(0.0,) * 4,
    gaze=(),
    passives=None,
):
    if min(width, seeds, limit) < 1 or seconds <= 0:
        raise ValueError("Supply positive search budgets")
    begin = perf_counter()
    build = variant(read_build(BUILD), pearl, delta)
    if passives:
        build["passives"].update(passives)
    states = 0
    best = None
    details = []
    for k in range(seed, seed + seeds):
        start = perf_counter()
        if start >= begin + seconds or states >= limit:
            break
        s, n, cause = run_one(
            build, k, width, begin + seconds, limit - states, speed, mode, technique, penalty, gaze
        )
        states += n
        details.append(
            dict(
                seed=k,
                states=n,
                av=round(s.t, 6),
                reason=cause,
                hp_left=round(king.remaining(s)),
                seconds=round(perf_counter() - start, 5),
            )
        )
        if best is None or victory(s) or king.remaining(s) < king.remaining(best):
            best = s
            chosen = k
        if victory(s):
            break
    elapsed = perf_counter() - begin
    if best is None:
        return dict(status="INCOMPLETE", seconds=elapsed, reason="time limit")
    verify = perf_counter()
    r = replay(
        build, chosen, best.first, best.path, speed=speed, mode=mode, technique=technique, gaze=gaze
    )
    fingerprint = lambda s: (
        s.phase,
        s.t,
        s.hp,
        s.enemy,
        s.energy,
        s.sp,
        s.mmr,
        s.wish,
        s.g,
        s.ig,
        s.himeko,
        s.cb,
        s.singles,
        s.hit_count,
        s.enemy_count,
        s.rng.getstate(),
        king.remaining(s),
    )
    if fingerprint(r) != fingerprint(best):
        raise RuntimeError("Search and replay diverged")
    verification = perf_counter() - verify
    return dict(
        status=("MODEL_CLEAR" if mode == "sample" else "SCENARIO_CLEAR")
        if victory(r)
        else "INCOMPLETE",
        scope="Restricted E0 model. One sampled trajectory is not a success rate or proof in the live game.",
        sheet_sha256=hashlib.sha256(FILE.read_bytes()).hexdigest(),
        build=build,
        config=dict(
            seed=seed,
            seeds=seeds,
            limit=limit,
            width=width,
            speed=speed,
            mode=mode,
            seconds=seconds,
            technique=technique,
            penalty=penalty,
            pearl=pearl,
            delta=delta,
            gaze=gaze,
            passives=passives,
        ),
        seed=chosen,
        states=states,
        search_seconds=round(elapsed, 6),
        verify_seconds=round(verification, 6),
        attempts=details,
        verified=True,
        speeds=r.speed,
        initial_pearl=NAMES[r.first],
        first=r.first,
        phase=r.phase,
        elapsed_av=r.t,
        av_left=round(300 - r.t, 6),
        remaining=round(king.remaining(r)),
        damage_by_packet={k: round(v) for k, v in r.totals.items()},
        decisions=best.path,
        transitions=r.changes,
        ultimates=r.casts,
        ebas=r.ebas,
        gaze_targets=[NAMES[i] for i in r.singles],
        hits=r.hit_log,
        scheduled_instants=r.natural,
        history=r.history,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build", type=Path, help="Build file (default showcase.json)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--seeds", type=int, default=1)
    p.add_argument("--width", type=int, default=12)
    p.add_argument("--seconds", type=float, default=30.0)
    p.add_argument("--limit", type=int, default=200000)
    p.add_argument(
        "--speed", default="sheet", help="sheet, mid, fitted or four comma-separated combat SPDs"
    )
    p.add_argument("--pearl", choices=("original", "dreamlit", "eagle"), default="original")
    p.add_argument(
        "--delta",
        type=float,
        nargs=4,
        default=(0.0,) * 4,
        metavar=("SW", "YG", "PEARL", "AHA"),
        help="SPD deltas from substats, before changes to sets",
    )
    p.add_argument(
        "--gaze", choices=NAMES, nargs="+", help="Condition successive Mocked Gaze targets"
    )
    for name in ("castorice", "sw", "aha"):
        p.add_argument("--" + name, choices=("on", "off"))
    p.add_argument("--mode", choices=("sample", "expected", "high", "low"), default="sample")
    p.add_argument("--no-technique", action="store_true", help="Omit SW technique")
    p.add_argument("--penalty", type=float, default=0.14, help="Time cost used only in ranking")
    p.add_argument("--out", type=Path)
    p.add_argument("--trace", action="store_true")
    args = p.parse_args()
    global BUILD
    BUILD = args.build
    if args.out and (args.out.resolve() == FILE or args.out.suffix.lower() != ".json"):
        p.error("Output must be a separate JSON file")
    report = search(
        seed=args.seed,
        seeds=args.seeds,
        width=args.width,
        seconds=args.seconds,
        pearl=args.pearl,
        delta=args.delta,
        gaze=tuple(NAMES.index(x) for x in args.gaze or ()),
        passives={
            k: getattr(args, k) == "on" for k in ("castorice", "sw", "aha") if getattr(args, k)
        },
        limit=args.limit,
        speed=args.speed,
        mode=args.mode,
        technique=not args.no_technique,
        penalty=args.penalty,
    )
    print(
        json.dumps(
            {
                k: report[k]
                for k in (
                    "status",
                    "search_seconds",
                    "verify_seconds",
                    "states",
                    "seed",
                    "elapsed_av",
                    "phase",
                    "remaining",
                    "initial_pearl",
                    "ultimates",
                    "ebas",
                    "scheduled_instants",
                    "transitions",
                )
                if k in report
            }
        )
    )
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    if args.trace:
        for row in report.get("history", []):
            print(
                f"{row['av']:8.3f} P{row['phase']} {row['action']:30s} {row['remaining']:9} | Y{row['yg']:5.1f} P{row['pearl']:5.1f} W{row['wish']:2} M{row['mmr']:4} SP{row['sp']} | {row['damage']:8} {' '.join(row['notes'])}"
            )
    return 0 if report["status"].endswith("_CLEAR") else 3


if __name__ == "__main__":
    raise SystemExit(main())
