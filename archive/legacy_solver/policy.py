"""Clear rates that a player could actually achieve, under realistic RNG.

Two numbers, kept separate:

* route     The fixed command list from a found clear, replayed open loop in fresh
            worlds. A command that becomes illegal or a missed deadline is a loss.
            This is "the probability of this exact rotation".
* adaptive  A replanning player that never sees the real world's future draws.
            At each replan it scores every legal action against K imagined
            futures (reseeded copies of the real present, the same K for every
            action) with a short beam after the action. It takes the action with
            the most imagined wins, then the least mean HP left, and follows that
            future's continuation until the real fight surprises it (the view a
            player sees differs from the imagined one), then votes again.
            K=1 reproduces the earlier single-future player.
            The rate is a LOWER BOUND on the best strategy's win rate in the model.

Search budgets are counted in states, not seconds, so results do not depend on
machine load. Worlds run in parallel. Real worlds use salt 0 and held-out seeds.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from math import inf, sqrt
from pathlib import Path
from random import Random
from time import perf_counter

import blind
import king
from encounter import NAMES, SW, YG, A, Battle, P, read_build, variant


def wilson(k, n, z=1.96):
    if not n:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0.0, c - h), 4), round(min(1.0, c + h), 4))


def _view(s, menu):
    """What the player can see and that changes decisions."""
    order = tuple(sorted(range(4), key=lambda i: s.g[i] / s.speed[i]))
    return (s.phase, s.active, s.bonus, tuple(menu), s.sp, s.wish, s.mmr // 60,
            s.energy[YG] >= 180, s.energy[P] >= 180, order, len(s.fixed), s.extras)


def _rollout(state, action, salt, width, limit, penalty):
    """One imagined future after `action`. Returns (won, hp_left, path, states)."""
    x = state.clone().reseed(salt)
    x.step(action)
    x.path = (action,)
    x.options = x.settle()
    if x.done() or not x.options:
        end, n = x, 1
    else:
        end, n, _ = blind.beam([x], width, inf, limit, penalty, Random(salt))
    return blind.victory(end), king.remaining(end), end.path, n


def _views(state, salt, path):
    y = state.clone().reseed(salt)
    y.settle()
    out = []
    for a in path:
        y.step(a)
        out.append(_view(y, y.settle()))
    return out


def _vote(state, menu, salts, width, limit, penalty):
    """Score each legal action on the same imagined futures. Return plan, views, states."""
    best, states = None, 0
    for a in menu:
        runs = [_rollout(state, a, k, width, limit, penalty) for k in salts]
        states += sum(r[3] for r in runs)
        wins = sum(r[0] for r in runs)
        left = sum(r[1] for r in runs) / len(runs)
        # Continue with this action's most successful imagined future.
        top = max(range(len(runs)), key=lambda j: (runs[j][0], -runs[j][1]))
        key = (wins, -left)
        if best is None or key > best[0]:
            best = (key, runs[top][2], salts[top])
    _, path, salt = best
    return path, _views(state, salt, path), states


def _first(build, world, salts, width, limit, penalty, speed):
    """Pre-battle choice of Pearl's first archetype, voted over imagined worlds."""
    best, states = None, 0
    for target in (SW, YG, A):
        wins = left = 0
        for k in salts:
            x = Battle(build, world, target=target, speed=speed, salt=k)
            x.options = x.settle()
            end, n, _ = blind.beam([x], width, inf, limit, penalty, Random(k))
            states += n
            wins += blind.victory(end)
            left += king.remaining(end)
        key = (wins, -left)
        if best is None or key > best[0]:
            best = (key, target)
    return best[1], states


def adaptive(build, world, *, futures=4, width=12, limit=4000, penalty=0.14, speed="sheet"):
    """Play one real world (seed=world, salt 0) with a voting, replanning player."""
    begin = perf_counter()
    base = world * 7919 + 1
    target, states = _first(build, world, range(base, base + futures), width, limit * 4, penalty, speed)
    real = Battle(build, world, target=target, speed=speed)
    menu = real.settle()
    plan, views, replans = (), (), 0
    while menu and not real.done():
        if not plan or plan[0] not in menu:
            replans += 1
            salts = [base + futures * replans + j for j in range(futures)]
            plan, views, n = _vote(real, menu, salts, width, limit, penalty)
            states += n
        a, plan = plan[0], plan[1:]
        expected, views = views[0], views[1:]
        real.step(a)
        menu = real.settle()
        if _view(real, menu) != expected:
            plan = ()  # Surprise: the real draws differ from the imagined ones.
    return dict(
        world=world,
        clear=blind.victory(real),
        av=round(real.t, 4),
        phase=real.phase,
        remaining=round(king.remaining(real)),
        alive=all(real.hp),
        first=NAMES[real.first],
        replans=replans,
        states=states,
        seconds=round(perf_counter() - begin, 2),
    )


def route(report, worlds):
    """Replay a found command list open loop in fresh worlds of the same seed."""
    build = report["build"]
    cfg = report["config"]
    rows = []
    for k in worlds:
        x = Battle(build, report["seed"], target=report["first"], speed=cfg["speed"],
                   mode=cfg["mode"], technique=cfg["technique"], salt=k)
        menu = x.settle()
        status = "unfinished"
        for raw in report["decisions"]:
            a = tuple(raw)
            if a not in menu:
                status = "blocked"
                break
            x.step(a)
            menu = x.settle()
        if blind.victory(x):
            status = "clear"
        rows.append(dict(salt=k, status=status, av=round(x.t, 4), phase=x.phase))
    k = sum(r["status"] == "clear" for r in rows)
    return dict(clears=k, worlds=len(rows), rate=round(k / len(rows), 4),
                ci95=wilson(k, len(rows)), rows=rows)


BUILD_PATH = __import__("os").environ.get("HSR_BUILD")  # read by worker processes


def _job(args):
    world, opts = args
    return adaptive(variant(read_build(BUILD_PATH)), world, **opts)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--route", type=Path, help="Report JSON from blind.py to replay open loop")
    p.add_argument("--start", type=int, default=1001, help="First held-out world")
    p.add_argument("--worlds", type=int, default=20)
    p.add_argument("--futures", type=int, default=4, help="Imagined futures per vote")
    p.add_argument("--width", type=int, default=12, help="Beam width after each candidate action")
    p.add_argument("--limit", type=int, default=4000, help="States per rollout")
    p.add_argument("--jobs", type=int, default=0, help="Parallel worlds, 0 = all cores")
    p.add_argument("--out", type=Path)
    p.add_argument("--build", type=Path)
    args = p.parse_args()
    keys = list(range(args.start, args.start + args.worlds))
    if args.build:
        __import__("os").environ["HSR_BUILD"] = str(args.build.resolve())
        globals()["BUILD_PATH"] = str(args.build.resolve())
    if args.route:
        data = route(json.loads(args.route.read_text(encoding="utf-8")), keys)
        print(f"Fixed route: {data['clears']}/{data['worlds']} clear, 95% CI {data['ci95']}")
    else:
        opts = dict(futures=args.futures, width=args.width, limit=args.limit)
        t = perf_counter()
        rows = []
        with ProcessPoolExecutor(max_workers=args.jobs or None) as pool:
            for row in pool.map(_job, [(w, opts) for w in keys]):
                rows.append(row)
                print(json.dumps(row), flush=True)
        k = sum(r["clear"] for r in rows)
        data = dict(
            scope="Voting replanning player in the restricted E0 model. Lower bound on the model's best win rate; not a live-game rate.",
            options=opts, worlds=keys, clears=k, rate=round(k / len(rows), 4),
            ci95=wilson(k, len(rows)), wall_seconds=round(perf_counter() - t, 1),
            cpu_seconds=round(sum(r["seconds"] for r in rows), 1), rows=rows,
        )
        print(f"Adaptive: {k}/{len(rows)} clear, 95% CI {data['ci95']}, "
              f"{data['wall_seconds']} s wall, {data['cpu_seconds']} s summed")
    if args.out:
        args.out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
