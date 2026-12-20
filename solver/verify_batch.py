"""Strict replays sharing only identical decisions on the same starting state.

Build the input tree once per chunk. A missing action, an illegal choice or a
terminal battle ends all affected replays at that point. An early kill counts,
but the runner never changes a target or inserts a pass. The RNG is part of
the cloned state. Two different seeds never share a simulator.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field


@dataclass(slots=True)
class Node:
    children: dict = field(default_factory=dict)
    through: list[int] = field(default_factory=list)
    ends: list[int] = field(default_factory=list)


def tree(paths):
    root = Node()
    for i, path in enumerate(paths):
        node = root
        node.through.append(i)
        for raw in path:
            action = tuple(raw)
            if action not in node.children:
                node.children[action] = Node()
            node = node.children[action]
            node.through.append(i)
        node.ends.append(i)
    return root


def evaluate(sim, root, horizon, record):
    """Use a single mutable state on straight sections. Fork only when needed."""
    rows = [None] * len(root.through)
    pending = [(sim, root)]
    while pending:
        s, node = pending.pop()
        s.settle(horizon)
        if s.cleared or s.wiped or s.av >= horizon:
            result = record(s)
            for i in node.through:
                rows[i] = result
            continue
        legal = s.legal_actions()
        if node.ends:
            result = record(s)
            for i in node.ends:
                rows[i] = result
        branches = []
        for action, child in node.children.items():
            if action in legal:
                branches.append((action, child))
            else:
                result = record(s)
                for i in child.through:
                    rows[i] = result
        # Clone before mutating the parent. Reuse it for the final legal child.
        while branches:
            action, child = branches.pop()
            state = s.clone() if branches else s
            state.step(action)
            pending.append((state, child))
    return rows


def run_chunk(job):
    """Process a chunk of seed numbers for one immutable party and battle."""
    import universal_sim as U
    units, paths, options, start, end = job
    root = tree(paths)
    columns = [[] for _ in paths]
    for seed in range(start, end):
        sim = U.UniversalSim(units, seed=seed, **options)
        rows = evaluate(sim, root, options["max_av"], U.seed_record)
        for column, row in zip(columns, rows):
            column.append(row)
    return columns


def jobs_for(items, keys, have, ts, ut, mx, seeds, forced):
    """Split at cached boundaries and by build, buff and active dimension.

    The caller fixes starter, technique flags, horizon and any pinned hits.
    Small chunks allow pause and cancellation between groups of seeds.
    """
    groups = defaultdict(list)
    for i, (units, path, buff, dim) in enumerate(items):
        if len(have[i]) < seeds:
            groups[(keys[i][0], buff, dim)].append(i)
    for (_, buff, dim), group in groups.items():
        opts = dict(as_buff=buff, tech_starter=ts, use_tech=ut,
                    active_dim_slot=dim, max_av=mx, forced_hits=forced)
        bounds = sorted({len(have[i]) for i in group} | {seeds})
        for left, right in zip(bounds, bounds[1:]):
            indices = [i for i in group if len(have[i]) <= left]
            paths = [items[i][1] for i in indices]
            chunk = max(1, min(16, 320 // len(indices)))
            for start in range(left + 1, right + 1, chunk):
                yield indices, (items[indices[0]][0], paths, opts, start, min(start + chunk, right + 1))
