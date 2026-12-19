"""Exhaustive rotation search: proves the best clear for one build, AS buff and RNG seed.

The web optimizer's normal mode is a beam search: it keeps the best `width` states at each step by a heuristic
and drops the rest, so nothing it finds is proven best. This module tries every legal action, every "wait"
(hold all Ults) included, depth first, and skips only branches that provably cannot beat the best clear:

  * Bound. AV only goes up, so a state already at or past the best clear's AV cannot improve on it.
    A clear with 2000.0 remaining AV (0 AV used) can't be beaten at all, so finding one ends the search.
  * Repeats. A state reached again by a different order of actions (same fingerprint over every sim field,
    the RNG state included) has the same future, so its subtree is explored once.

Results are per seed: the seed fixes the RNG stream the actions draw from, so PROVEN means "best on this
seed", the probability of an exact route; it is not an adaptive strategy's win rate over all seeds.

  PROVEN      every branch was explored or provably cut; the best clear is optimal for this seed
  NONE        everything was explored and nothing clears within max_av
  INCOMPLETE  the time/state budget ran out or Stop was pressed: best found so far, plus an upper limit on
              what an unexplored branch could still reach
"""
from __future__ import annotations

import hashlib
import pickle
import time
from typing import Callable

import universal_sim as U

_SKIP = {"units", "lc_effs", "timeline", "record", "rng", "p2_first", "zero_tick", "zero_at"}
MAX_SEEN = 3_000_000                                         # fingerprints kept (~100 B each)
MAX_STEPS = 260                                              # same cap as verify / replay
EPS = 1e-6     # AV tolerance: 2000 - (2000 - av) isn't exactly av in floating point, so cut at best_av - EPS


def fingerprint(sim: U.UniversalSim) -> bytes:
    rest = {k: v for k, v in vars(sim).items() if k not in _SKIP}
    rest["_zero_order"] = tuple(sorted((i for i in range(4) if sim.gauge[i] <= 1e-9), key=lambda i: -sim.zero_at[i]))
    h = hashlib.blake2b(pickle.dumps(rest, protocol=pickle.HIGHEST_PROTOCOL), digest_size=16)
    h.update(pickle.dumps(sim.rng.getstate(), protocol=pickle.HIGHEST_PROTOCOL))
    return h.digest()


def exhaustive_search(
    units: list[U.UnitSpec],
    *,
    as_buff: str,
    seed: int,
    tech_starter: int = 0,
    use_tech: list[bool] | None = None,
    active_dim_slot: int = -1,
    max_av: float = 220.0,
    time_limit: float = 120.0,
    node_limit: int = 5_000_000,
    incumbent: tuple[float, list[tuple]] | None = None,
    forced_hits: list[int | None] | None = None,
    should_stop: Callable[[], bool] | None = None,
    on_progress: Callable[[dict], None] | None = None,
) -> dict:
    """incumbent: a known clear (remaining AV, path) for this seed, e.g. from the beam, to start the bound."""
    stop = should_stop or (lambda: False)
    report = on_progress or (lambda _p: None)
    t0 = time.time()
    root = U.UniversalSim(units, as_buff=as_buff, tech_starter=tech_starter, use_tech=use_tech,
                          active_dim_slot=active_dim_slot, seed=seed, max_av=max_av, forced_hits=forced_hits)
    root.settle(max_av)
    best_rem, best_path = (incumbent if incumbent else (-1.0, None))
    best_av = (2000.0 - best_rem) if best_path is not None else max_av   # states at/after this AV are cut
    seen: set[bytes] = set()
    stack = [(root, [])]
    nodes = repeats = cut = 0
    status = None
    last_rep = 0.0
    while stack:
        if nodes % 256 == 0:
            if stop():
                status = "INCOMPLETE"; why = "stopped"
                break
            now = time.time()
            if now - t0 > time_limit or nodes >= node_limit:
                status = "INCOMPLETE"; why = "time limit" if now - t0 > time_limit else "state limit"
                break
            if now - last_rep > 0.5:
                last_rep = now
                report({"seed": seed, "nodes": nodes, "repeats": repeats, "cut": cut, "open": len(stack),
                        "best_rem": best_rem if best_path is not None else None, "elapsed": now - t0})
        st, path = stack.pop()
        nodes += 1
        if st.av >= best_av - EPS:
            cut += 1
            continue
        if len(path) >= MAX_STEPS:
            continue
        kids = []
        for act in st.legal_actions():
            ch = st.clone()
            ch.step(act)
            ch.settle(max_av)
            if ch.wiped:
                continue
            npath = path + [act]
            if ch.cleared:
                rem = 2000.0 - ch.av
                if best_path is None or rem > best_rem + 1e-9:
                    best_rem, best_path, best_av = rem, npath, ch.av
                continue
            if ch.av >= best_av - EPS or ch.av >= max_av:
                cut += 1
                continue
            fp = fingerprint(ch)
            if fp in seen:
                repeats += 1
                continue
            if len(seen) < MAX_SEEN:
                seen.add(fp)
            kids.append((U._heuristic(ch), ch, npath))
        if best_path is not None and best_rem >= 2000.0 - 1e-9:
            status = "PROVEN"; why = "a 0-AV clear can't be beaten"
            stack.clear()
            break
        kids.sort(key=lambda x: x[0])           # best heuristic popped first
        stack.extend((ch, p) for _, ch, p in kids)
    if status is None:
        status = "PROVEN" if best_path is not None else "NONE"
        why = "every branch explored or provably cut"
    open_av = [s.av for s, _ in stack if s.av < best_av - EPS]
    # Upper limit on remaining AV any unexplored branch could still reach (its AV can only go up).
    limit = (2000.0 - min(open_av)) if (status == "INCOMPLETE" and open_av) else None
    return {
        "status": status, "why": why, "seed": seed, "as_buff": as_buff,
        "best_rem": round(best_rem, 1) if best_path is not None else None,
        "path": best_path, "nodes": nodes, "repeats": repeats, "cut": cut,
        "upper_limit": round(limit, 1) if limit is not None else None,
        "elapsed": round(time.time() - t0, 1),
    }


# ---- Parallel version ------------------------------------------------------------------------------------
# The tree is split into subtrees (the open states a short breadth-first expansion reaches); worker processes
# search them depth first. The best clear's AV is shared, so a clear found in one subtree tightens the cut in
# all of them. Repeat-state skipping is per worker (still correct, just less sharing).

_W: dict = {}


def _winit(best_av, stop_ev, pause_ev, done_ev):
    _W.update(best_av=best_av, stop=stop_ev, pause=pause_ev, done=done_ev)


def _wsearch(args):
    sim, path, max_av, time_end, node_limit = args
    best_av, stop_ev, pause_ev, done_ev = _W["best_av"], _W["stop"], _W["pause"], _W["done"]
    seen: set[bytes] = set()
    stack = [(sim, path)]
    best_rem, best_path = -1.0, None
    nodes = repeats = cut = 0
    interrupted = None
    while stack:
        if nodes % 128 == 0:
            while pause_ev.is_set() and not stop_ev.is_set():
                time.sleep(0.05)
                time_end += 0.05                     # paused time doesn't count against the budget
            if stop_ev.is_set() or done_ev.is_set():
                interrupted = "stopped" if stop_ev.is_set() else "done"
                break
            if time.time() > time_end or nodes >= node_limit:
                interrupted = "time limit" if time.time() > time_end else "state limit"
                break
        cap = best_av.value
        st, pth = stack.pop()
        nodes += 1
        if st.av >= cap - EPS:
            cut += 1
            continue
        if len(pth) >= MAX_STEPS:
            continue
        kids = []
        for act in st.legal_actions():
            ch = st.clone()
            ch.step(act)
            ch.settle(max_av)
            if ch.wiped:
                continue
            npath = pth + [act]
            if ch.cleared:
                rem = 2000.0 - ch.av
                if rem > best_rem + 1e-9:
                    best_rem, best_path = rem, npath
                with best_av.get_lock():
                    if ch.av < best_av.value:
                        best_av.value = ch.av
                cap = best_av.value
                if rem >= 2000.0 - 1e-9:
                    done_ev.set()                    # a 0-AV clear can't be beaten: everyone can stop
                continue
            if ch.av >= cap - EPS or ch.av >= max_av:
                cut += 1
                continue
            fp = fingerprint(ch)
            if fp in seen:
                repeats += 1
                continue
            if len(seen) < MAX_SEEN:
                seen.add(fp)
            kids.append((U._heuristic(ch), ch, npath))
        kids.sort(key=lambda x: x[0])
        stack.extend((c, p) for _, c, p in kids)
    open_min = min((s.av for s, _ in stack), default=None) if interrupted else None
    return {"best_rem": best_rem, "path": best_path, "nodes": nodes, "repeats": repeats, "cut": cut,
            "interrupted": interrupted, "open_min": open_min}


def exhaustive_parallel(
    units: list[U.UnitSpec],
    *,
    as_buff: str,
    seed: int,
    tech_starter: int = 0,
    use_tech: list[bool] | None = None,
    active_dim_slot: int = -1,
    max_av: float = 220.0,
    forced_hits: list[int | None] | None = None,
    time_limit: float = 120.0,
    node_limit: int = 5_000_000,
    incumbent: tuple[float, list[tuple]] | None = None,
    workers: int | None = None,
    should_stop: Callable[[], bool] | None = None,
    is_paused: Callable[[], bool] | None = None,
    on_progress: Callable[[dict], None] | None = None,
) -> dict:
    """Same result as exhaustive_search, using worker processes."""
    import concurrent.futures
    import multiprocessing as mp
    import os

    stop = should_stop or (lambda: False)
    paused = is_paused or (lambda: False)
    report = on_progress or (lambda _p: None)
    nw = workers or max(1, min(16, (os.cpu_count() or 2) - 2))
    t0 = time.time()
    root = U.UniversalSim(units, as_buff=as_buff, tech_starter=tech_starter, use_tech=use_tech,
                          active_dim_slot=active_dim_slot, seed=seed, max_av=max_av,
                          forced_hits=forced_hits)
    root.settle(max_av)
    best_rem, best_path = incumbent if incumbent else (-1.0, None)
    best_av0 = (2000.0 - best_rem) if best_path is not None else max_av

    # Breadth-first split into subtrees.
    frontier, seen, nodes = [(root, [])], set(), 0
    while frontier and len(frontier) < 6 * nw:
        nxt = []
        for st, pth in frontier:
            nodes += 1
            for act in st.legal_actions():
                ch = st.clone(); ch.step(act); ch.settle(max_av)
                if ch.wiped:
                    continue
                npath = pth + [act]
                if ch.cleared:
                    if 2000.0 - ch.av > best_rem + 1e-9:
                        best_rem, best_path, best_av0 = 2000.0 - ch.av, npath, ch.av
                    continue
                if ch.av >= best_av0 - EPS or ch.av >= max_av:
                    continue
                fp = fingerprint(ch)
                if fp not in seen:
                    seen.add(fp); nxt.append((ch, npath))
        if not nxt:
            frontier = []
            break
        frontier = nxt
    if best_path is not None and best_rem >= 2000.0 - 1e-9:
        frontier = []
    frontier.sort(key=lambda x: -U._heuristic(x[0]))

    ctx = mp.get_context("spawn")
    best_av = ctx.Value("d", best_av0)
    stop_ev, pause_ev, done_ev = ctx.Event(), ctx.Event(), ctx.Event()
    totals = {"nodes": nodes, "repeats": 0, "cut": 0}
    open_mins: list[float] = []
    reasons = set()
    if frontier:
        with concurrent.futures.ProcessPoolExecutor(nw, mp_context=ctx, initializer=_winit,
                                                    initargs=(best_av, stop_ev, pause_ev, done_ev)) as ex:
            t_end = t0 + time_limit
            futs = {ex.submit(_wsearch, (s, p, max_av, t_end, node_limit)): (s, p) for s, p in frontier}
            pending = set(futs)
            last = 0.0
            while pending:
                done, pending = concurrent.futures.wait(pending, timeout=0.25)
                for f in done:
                    r = f.result()
                    for k in totals:
                        totals[k] += r[k]
                    if r["path"] is not None and r["best_rem"] > best_rem + 1e-9:
                        best_rem, best_path = r["best_rem"], r["path"]
                    if r["interrupted"] and r["interrupted"] != "done":
                        reasons.add(r["interrupted"])
                        if r["open_min"] is not None:
                            open_mins.append(r["open_min"])
                if paused():
                    pause_ev.set()
                    t_end += 0.25
                else:
                    pause_ev.clear()
                if stop():
                    stop_ev.set()
                if (stop() or time.time() > t_end) and pending:
                    # Subtrees never started count as fully open.
                    for f in list(pending):
                        if f.cancel():
                            pending.discard(f)
                            open_mins.append(futs[f][0].av)
                            reasons.add("stopped" if stop() else "time limit")
                now = time.time()
                if now - last > 0.5:
                    last = now
                    report({"seed": seed, "as_buff": as_buff, "subtrees_left": len(pending), "subtrees": len(futs),
                            "best_rem": round(best_rem, 1) if best_path is not None else None,
                            "elapsed": round(now - t0, 1)})
    if best_path is not None and best_rem >= 2000.0 - 1e-9:
        status, why = "PROVEN", "a 0-AV clear can't be beaten"
    elif reasons:
        status, why = "INCOMPLETE", ", ".join(sorted(reasons))
    else:
        status = "PROVEN" if best_path is not None else "NONE"
        why = "every branch explored or provably cut"
    lim = [m for m in open_mins if best_path is None or m < 2000.0 - best_rem - EPS]
    upper = round(2000.0 - min(lim), 1) if (status == "INCOMPLETE" and lim) else None
    if status == "INCOMPLETE" and not lim and best_path is not None:
        upper = round(best_rem, 1)                   # every open branch was already past the best clear's AV
    return {"status": status, "why": why, "seed": seed, "as_buff": as_buff,
            "best_rem": round(best_rem, 1) if best_path is not None else None, "path": best_path,
            "upper_limit": upper, "subtrees": len(frontier), "elapsed": round(time.time() - t0, 1), **totals}
