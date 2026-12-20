"""clone() must behave exactly like copy.deepcopy, only faster.

For each preset team, walks a small search tree. At every node it clones the state both ways, applies the
same next action to each copy, settles, and requires every field of the two results to be equal (the RNG state
included). Also checks that stepping a clone never changes its parent.

Run:  python test_clone.py          (equivalence check)
      python test_clone.py --bench  (also times clone() against deepcopy)
"""
import copy
import sys
import time
from random import Random

import roster
from universal_sim import UniversalSim, UnitSpec


def canon(v, depth=0):
    """A comparable snapshot of any sim value."""
    if depth > 8:
        return repr(v)
    if isinstance(v, Random):
        return ("rng", v.getstate())
    if isinstance(v, (list, tuple)):
        return (type(v).__name__, tuple(canon(x, depth + 1) for x in v))
    if isinstance(v, dict):
        return ("dict", tuple(sorted((repr(k), canon(x, depth + 1)) for k, x in v.items())))
    if isinstance(v, set):
        return ("set", tuple(sorted(repr(x) for x in v)))
    if hasattr(v, "__dict__") and not callable(v):
        return (type(v).__name__, tuple(sorted((k, canon(x, depth + 1)) for k, x in vars(v).items())))
    return v


def snapshot(sim):
    return {k: canon(x) for k, x in vars(sim).items()}


def diff(a, b):
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def teams():
    for p in roster.presets():
        units = [UnitSpec.from_ui(i, raw) for i, raw in enumerate(p["units"])]
        yield p["name"], units


def check_team(name, units, nodes=150, seed=5):
    root = UniversalSim(units, as_buff="empire", seed=seed, max_av=220.0)
    root.record = True                     # exercise the timeline copy too
    root.settle(220.0)
    frontier, checked, rng = [root], 0, Random(1)
    while frontier and checked < nodes:
        st = frontier.pop(0)
        if st.cleared or st.wiped:
            continue
        before = snapshot(st)
        for act in st.legal_actions():
            a, b = copy.deepcopy(st), st.clone()
            a.step(act); a.settle(220.0)
            b.step(act); b.settle(220.0)
            bad = diff(snapshot(a), snapshot(b))
            if bad:
                raise AssertionError(f"{name}: clone differs from deepcopy after {act}: fields {bad}")
            checked += 1
            if rng.random() < 0.35:
                frontier.append(b)
        bad = diff(before, snapshot(st))
        if bad:
            raise AssertionError(f"{name}: stepping a clone changed its parent: fields {bad}")
    return checked


def bench(units, n=3000):
    sim = UniversalSim(units, as_buff="empire", seed=5, max_av=220.0)
    sim.settle(220.0)
    for act in sim.legal_actions()[:1] * 3:      # move a few actions in, so the state is non-trivial
        if not (sim.cleared or sim.wiped):
            sim.step(act); sim.settle(220.0)
    t = time.perf_counter()
    for _ in range(n):
        copy.deepcopy(sim)
    t_deep = (time.perf_counter() - t) / n
    t = time.perf_counter()
    for _ in range(n):
        sim.clone()
    t_fast = (time.perf_counter() - t) / n
    return t_deep, t_fast


if __name__ == "__main__":
    for name, units in teams():
        print(f"{check_team(name, units):4d} transitions identical  {name}")
    if "--bench" in sys.argv:
        for name, units in teams():
            d, f = bench(units)
            print(f"deepcopy {d * 1e6:7.1f} us   clone {f * 1e6:6.1f} us   x{d / f:4.1f}  {name}")
