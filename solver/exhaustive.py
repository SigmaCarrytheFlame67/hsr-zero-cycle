"""Best rotation for one exact build, stage and seed under the current model.

PROVEN means the reported replay is optimal in that scope. NONE requires
exhausting all modeled choices within the AV horizon. An input, time or
state limit leaves the proof INCOMPLETE while a better branch is open.
"""
from __future__ import annotations

import concurrent.futures
from dataclasses import dataclass, field
import hashlib
import math
import pickle
import time

import universal_sim as U


MAX_SEEN = 400_000  # discard further fingerprints, never discard states
MAX_STEPS = 260
_SKIP = {"units", "lc_effs", "timeline", "record", "rng"}


def fingerprint(sim: U.UniversalSim) -> bytes:
    """Retain exact gauges, tie history and RNG. Specs are fixed per proof."""
    rest = {k: v for k, v in vars(sim).items() if k not in _SKIP}
    payload = pickle.dumps((rest, sim.rng.getstate()), protocol=pickle.HIGHEST_PROTOCOL)
    return hashlib.blake2b(payload, digest_size=24).digest()


@dataclass
class Result:
    best_av: float
    path: list | None = None
    nodes: int = 0
    repeats: int = 0
    cut: int = 0
    open: dict[str, float] = field(default_factory=dict)

    def unresolved(self, reason, av):
        self.open[reason] = min(av, self.open.get(reason, math.inf))

    def win(self, av, path):
        if av < self.best_av or (av == self.best_av and self.path is None):
            self.best_av, self.path = av, path

    def absorb(self, other):
        self.nodes += other.nodes
        self.cut += other.cut
        self.repeats += other.repeats
        if other.path is not None:
            self.win(other.best_av, other.path)
        for reason, av in other.open.items():
            self.unresolved(reason, av)

    def report(self, seed, as_buff, elapsed, subtrees=0):
        # A later, faster win can make a previously unresolved branch irrelevant.
        unresolved = {why: av for why, av in self.open.items() if av < self.best_av}
        rem = 2000. - self.best_av if self.path is not None else None
        limit = None
        if unresolved:
            status, why = "INCOMPLETE", ", ".join(sorted(unresolved))
            # Round upwards so an upper bound cannot imply a false exclusion.
            limit = math.ceil((2000. - min(unresolved.values())) * 10) / 10
        elif self.path is not None:
            status = "PROVEN"
            why = "0 AV replay" if self.best_av == 0 else "every better branch ruled out"
        else:
            status, why = "NONE", "every branch explored or provably cut"
        return dict(status=status, why=why, seed=seed, as_buff=as_buff,
                    best_rem=round(rem, 1) if rem is not None else None,
                    best_av=self.best_av if self.path is not None else None, path=self.path,
                    nodes=self.nodes, repeats=self.repeats, cut=self.cut, upper_limit=limit,
                    elapsed=round(elapsed, 2), subtrees=subtrees)


def _start(units, options, incumbent):
    """The actual replay supplies the bound. A caller's score never supplies it."""
    horizon = options["max_av"]
    if not math.isfinite(horizon) or horizon <= 0:
        raise ValueError("A proof requires a positive, finite AV horizon")
    root = U.UniversalSim(units, **options)
    result = Result(horizon)
    if incumbent is not None and incumbent[1] is not None:
        path = [tuple(a) for a in incumbent[1]]
        test = root.clone()
        used = U.replay_steps(test, path, horizon)
        if test.cleared and not test.wiped:
            result.win(test.av, path[:used])
    root.settle(horizon)
    if root.cleared and not root.wiped:
        result.win(root.av, [])
    return root, result


def _expand(st, path, horizon, out, seen):
    """Forward each legal input exactly once. A depth cut is an open branch."""
    if st.wiped or st.av >= out.best_av:
        out.cut += 1
        return []
    if len(path) >= MAX_STEPS:
        out.unresolved("input limit", st.av)
        return []
    actions = st.legal_actions()
    if not actions:
        out.unresolved("unresolved input", st.av)
        return []
    children = []
    for action in actions:
        child = st.clone()
        child.step(action)
        child.settle(horizon)
        if child.wiped:
            continue
        branch = path + [action]
        if child.cleared:
            out.win(child.av, branch)
            if out.best_av == 0:
                break
        elif child.av >= out.best_av:
            out.cut += 1
        else:
            key = fingerprint(child)
            if key in seen:
                out.repeats += 1
                continue
            if len(seen) < MAX_SEEN:
                seen.add(key)
            children.append((child, branch))
    return children


def _walk(stack, horizon, out, checkpoint, on_win=None):
    seen = set()
    while stack and out.best_av > 0:
        stop = checkpoint(out, len(stack))
        if stop:
            out.unresolved(stop, min(state.av for state, _ in stack))
            break
        st, path = stack.pop()
        out.nodes += 1
        old = out.best_av
        children = _expand(st, path, horizon, out, seen)
        if on_win and out.best_av < old:
            on_win(out.best_av)
        children.sort(key=lambda item: U._heuristic(item[0]))
        stack.extend(children)
    return out


def exhaustive_search(units, *, as_buff, seed, tech_starter=0, use_tech=None, active_dim_slot=-1,
                      max_av=220., time_limit=120., node_limit=5_000_000, incumbent=None,
                      forced_hits=None, should_stop=None, on_progress=None, is_paused=None):
    start = last = time.perf_counter()
    opts = dict(as_buff=as_buff, tech_starter=tech_starter, use_tech=use_tech,
                active_dim_slot=active_dim_slot, seed=seed, max_av=max_av, forced_hits=forced_hits)
    root, out = _start(units, opts, incumbent)

    def check(res, size):
        nonlocal start, last
        while is_paused and is_paused() and not (should_stop and should_stop()):
            before = time.perf_counter()
            time.sleep(.05)
            start += time.perf_counter() - before
        if should_stop and should_stop():
            return "stopped"
        now = time.perf_counter()
        if now - start >= time_limit:
            return "time limit"
        if res.nodes >= node_limit:
            return "state limit"
        if on_progress and now - last > .5:
            last = now
            on_progress(dict(seed=seed, nodes=res.nodes, repeats=res.repeats, cut=res.cut,
                             open=size, subtrees=1, subtrees_left=1, elapsed=now - start,
                             best_rem=None if res.path is None else 2000. - res.best_av))

    if not root.wiped and root.av < out.best_av:
        _walk([(root, [])], max_av, out, check)
    return out.report(seed, as_buff, time.perf_counter() - start)


_SHARED = {}


def _init(bound, deadline, left, stop, pause):
    _SHARED.update(bound=bound, deadline=deadline, left=left, stop=stop, pause=pause)


def _subtree(state, path, horizon, max_steps):
    global MAX_STEPS
    MAX_STEPS = max_steps
    bound, left = _SHARED["bound"], _SHARED["left"]

    def checkpoint(out, _):
        while _SHARED["pause"].is_set() and not _SHARED["stop"].is_set():
            time.sleep(.05)
        if _SHARED["stop"].is_set():
            return "stopped"
        if bound.value == 0:
            return "optimum"
        if time.perf_counter() >= _SHARED["deadline"].value:
            return "time limit"
        # Global node budget includes the initial breadth-first split.
        with left.get_lock():
            if left.value <= 0:
                return "state limit"
            left.value -= 1
        # The parent's result contains the winning path for another subtree's bound.
        if out.path is None:
            out.best_av = min(out.best_av, bound.value)

    def publish(av):
        with bound.get_lock():
            bound.value = min(bound.value, av)

    return _walk([(state, path)], horizon, Result(bound.value), checkpoint, publish)


def exhaustive_parallel(units, *, as_buff, seed, tech_starter=0, use_tech=None, active_dim_slot=-1,
                        max_av=220., forced_hits=None, time_limit=120., node_limit=5_000_000,
                        incumbent=None, workers=None, should_stop=None, is_paused=None, on_progress=None):
    """Split shallow branches, then share only the verified bound and budgets."""
    import __main__
    nw = workers or U.WORKERS
    opts = dict(as_buff=as_buff, tech_starter=tech_starter, use_tech=use_tech,
                active_dim_slot=active_dim_slot, seed=seed, max_av=max_av, forced_hits=forced_hits)
    filename = getattr(__main__, "__file__", "")
    if nw <= 1 or not filename or filename.startswith("<"):
        return exhaustive_search(units, **opts, time_limit=time_limit, node_limit=node_limit,
                                 incumbent=incumbent, should_stop=should_stop, is_paused=is_paused,
                                 on_progress=on_progress)
    start = time.perf_counter()
    root, out = _start(units, opts, incumbent)
    frontier = [] if root.wiped or root.av >= out.best_av else [(root, [])]
    seen = set()
    stop = should_stop or (lambda: False)
    paused = is_paused or (lambda: False)
    # Split the widest available shallow frontier. Serial work is budgeted too.
    for _ in range(8):
        if not frontier or len(frontier) >= 4 * nw or out.best_av == 0:
            break
        nxt = []
        while frontier:
            while paused() and not stop():
                before = time.perf_counter()
                time.sleep(.05)
                start += time.perf_counter() - before
            reason = ("stopped" if stop() else "time limit" if time.perf_counter() - start >= time_limit
                      else "state limit" if out.nodes >= node_limit else None)
            if reason:
                out.unresolved(reason, min(st.av for st, _ in frontier + nxt))
                return out.report(seed, as_buff, time.perf_counter() - start)
            state, path = frontier.pop()
            out.nodes += 1
            nxt.extend(_expand(state, path, max_av, out, seen))
            if out.best_av == 0:
                return out.report(seed, as_buff, time.perf_counter() - start)
        frontier = [pair for pair in nxt if pair[0].av < out.best_av]
    if not frontier:
        return out.report(seed, as_buff, time.perf_counter() - start)

    frontier.sort(key=lambda x: -U._heuristic(x[0]))
    # Only native multi-worker searches need multiprocessing.
    import multiprocessing as mp
    ctx = mp.get_context("spawn")
    bound = ctx.Value("d", out.best_av)
    deadline = ctx.Value("d", start + time_limit)
    left = ctx.Value("q", node_limit - out.nodes)
    stopped, waiting = ctx.Event(), ctx.Event()
    args = bound, deadline, left, stopped, waiting
    with concurrent.futures.ProcessPoolExecutor(nw, mp_context=ctx, initializer=_init, initargs=args) as pool:
        pending = {pool.submit(_subtree, st, path, max_av, MAX_STEPS): st.av for st, path in frontier}
        last = 0.
        while pending:
            if paused() and not stop():
                waiting.set()
                before = time.perf_counter()
                while paused() and not stop():
                    time.sleep(.05)
                start += time.perf_counter() - before
                deadline.value = start + time_limit
                waiting.clear()
            if stop():
                stopped.set()
            done, _ = concurrent.futures.wait(pending, timeout=.15, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in done:
                pending.pop(future)
                out.absorb(future.result())
            now = time.perf_counter()
            if on_progress and now - last >= .5:
                last = now
                on_progress(dict(seed=seed, as_buff=as_buff, subtrees_left=len(pending),
                                 subtrees=len(frontier), elapsed=round(now - start, 2), nodes=out.nodes,
                                 best_rem=round(2000. - out.best_av, 1) if out.path is not None else None))
            reason = ("optimum" if out.best_av == 0 else "stopped" if stopped.is_set()
                      else "time limit" if now >= deadline.value else "state limit" if left.value <= 0 else None)
            if reason:
                for future in list(pending):
                    if future.cancel():
                        out.unresolved(reason, pending.pop(future))
    return out.report(seed, as_buff, time.perf_counter() - start, len(frontier))
