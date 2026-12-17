"""Finite perfect-information planning. A choice comes BEFORE sampling its outcome.
The model supplies initial(), terminal(s), choices(s), branches(s,a), describe(s).
Branches are (probability, public observation, next immutable state).
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite
from time import monotonic


class Unsupported(ValueError):
    """Input cannot safely be treated as a complete model."""


class Limit(RuntimeError):
    """A transition generator could not finish within its resource budget."""


@dataclass(slots=True)
class Plan:
    low: F
    high: F
    action: str = ""
    edges: tuple = ()


WIN, LOSS, UNKNOWN = Plan(F(1), F(1)), Plan(F(0), F(0)), Plan(F(0), F(1))


def prob(x):
    if isinstance(x, F):
        return x
    if not isfinite(x):
        raise Unsupported("Non-finite probability")
    return F(str(x))


def odds(p):
    # Keep extremely small tail probabilities nonzero on export.
    return float(p) if p == 0 or 0 < float(p) < 1 or p == 1 else str(p)


def solve(model, *, mode="best", nodes=100000, seconds=15, depth=280, policy=False):
    """Full max-probability recursion or short-circuit after any successful path.
    Bounds are on the best adaptive success probability. Unknown subtrees receive
    [0,1]. A node limit, recursive loop or truncated distribution cannot prove NONE.
    """
    if mode not in ("best", "any") or nodes < 1 or seconds <= 0 or depth < 1:
        raise ValueError("Invalid search settings")
    start = monotonic()
    finish = start + seconds
    memo, active, stops = {}, set(), set()
    expanded = reused = 0

    def capped():
        if monotonic() >= finish:
            stops.add("time")
            return True
        if expanded >= nodes:
            stops.add("nodes")
            return True
        return False

    def visit(s, d):
        nonlocal expanded, reused
        end = model.terminal(s)
        if end is not None:
            return WIN if end else LOSS
        if s in memo:
            reused += 1
            return memo[s]
        if s in active or d >= depth:
            stops.add("cycle" if s in active else "depth")
            return UNKNOWN
        if capped():
            return UNKNOWN
        expanded += 1
        active.add(s)
        best, upper = LOSS, F(0)
        try:
            for a in model.choices(s):
                if monotonic() >= finish:
                    stops.add("time")
                    upper = F(1)
                    break
                # Merge identical future states, never simply discard rare rolls.
                dist = {}
                for p, label, t in model.branches(s, a):
                    p = prob(p)
                    if p <= 0:
                        raise Unsupported("A listed outcome must have positive probability")
                    if t in dist:
                        w, old = dist[t]
                        dist[t] = (w + p, old if old == label else "equivalent rolls")
                    else:
                        dist[t] = (p, label)
                mass = sum((x[0] for x in dist.values()), F(0))
                if abs(mass - 1) > F(1, 10**8):
                    raise Unsupported(f"Incomplete distribution for {a}: {float(mass):.9g}")
                lo = hi = F(0)
                edges = []
                remaining = F(1)
                # A feasibility pass may visit optimistic outcomes first, but the
                # action has already been chosen. Never score this as an average.
                if mode == "any" and hasattr(model, "witness_order"):
                    ordered = sorted(dist.items(), key=lambda e: model.witness_order(e[0]))
                else:
                    ordered = sorted(dist.items(), key=lambda e: -e[1][0])
                for t, (p, label) in ordered:
                    p /= mass
                    child = visit(t, d + 1)
                    remaining -= p
                    edges.append((p, label, t, child))
                    lo += p * child.low
                    hi += p * child.high
                    if lo and mode == "any":
                        # Only the explored success is certified.
                        return Plan(lo, F(1), str(a), tuple(edges))
                    if hi + remaining <= best.low:
                        # Even if the unexplored rolls are wins this cannot improve best.
                        hi += remaining
                        break
                upper = max(upper, hi)
                if lo > best.low:
                    best = Plan(lo, hi, str(a), tuple(edges))
                if best.low == 1:
                    break
                if upper == 1 and best.low == 0 and ("time" in stops or "nodes" in stops):
                    break
        except Limit as e:
            stops.add(str(e))
            upper = F(1)
        finally:
            active.remove(s)
        ans = Plan(best.low, upper, best.action, best.edges)
        if ans.low == ans.high:
            memo[s] = ans
        return ans

    initial = model.initial()
    try:
        root = visit(initial, 0)
    except RecursionError:
        stops.add("stack")
        root = UNKNOWN
    out = dict(
        status="FOUND" if root.low else ("NONE" if not root.high else "INCOMPLETE"),
        mode=mode,
        states=expanded,
        cache_hits=reused,
        bounds=[odds(root.low), odds(root.high)],
        optimal=root.low == root.high,
        limits=sorted(stops),
        elapsed_s=round(monotonic() - start, 4),
        start=model.describe(initial),
        rotation=[],
    )
    if not root.low:
        return out
    plan = root
    path_p = F(1)
    while plan.edges:
        p, o, t, child = max(plan.edges, key=lambda e: e[0] * e[3].low)
        path_p *= p
        step = dict(action=plan.action, observation=o, probability=odds(p), after=model.describe(t))
        if len(plan.edges) > 1:
            step["rolls"] = [
                dict(observation=l, probability=odds(q), future_bounds=[odds(c.low), odds(c.high)])
                for q, l, _, c in plan.edges
            ]
        out["rotation"].append(step)
        plan = child
    out["path_probability"] = odds(path_p)
    if policy:
        book, seen = [], {}

        def export(p, s):
            if p is WIN:
                return "win"
            if not p.high:
                return "loss"
            if not p.low:
                return "unknown"
            key = (s, id(p))
            if key in seen:
                return seen[key]
            idx = seen[key] = len(book)
            item = dict(
                id=idx, state=model.describe(s), action=p.action, bounds=[odds(p.low), odds(p.high)]
            )
            book.append(item)
            item["edges"] = [
                dict(probability=odds(w), observation=o, next=export(c, t))
                for w, o, t, c in p.edges
            ]
            return idx

        out["root"] = export(root, initial)
        out["policy"] = book
        out["partial_policy"] = mode == "any" or not out["optimal"]
    return out
