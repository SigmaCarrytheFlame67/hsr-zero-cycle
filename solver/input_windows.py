"""Compare a literal input tape with a rule for releasing the same moves.

This module has no route lookup and never inspects future rolls. Only the
number of passes may change. An unavailable normal turn ends the attempt.
"""
from __future__ import annotations

from dataclasses import dataclass

WAIT = ("wait", -1, -1)


def window(sim):
    if sim.inserts.after:
        return "buffer", sim.inserts.after[0][0]
    if sim.active_unit >= 0:
        return "active", sim.active_unit
    return "free", None


def describe(sim, action):
    kind, actor, arg = action
    name = sim.units[actor].name if actor >= 0 else ""
    if kind == "wait":
        return "Hold Ultimates"
    if kind == "farm":
        code, clicks = sim.kits[actor].unpack(arg)
        move = f"{clicks} Engagement Farming clicks + Bloom" if clicks else "Basic"
        return f"{name} · {move}{sim._target_label(code, actor)}"
    return f"{name} {kind.title()}{sim._target_label(arg, actor)}"


@dataclass(frozen=True)
class Move:
    action: tuple
    phase: int
    timing: tuple


def compile_moves(sim, path):
    """Learn only from a complete, strictly legal winning replay."""
    sim.settle(sim.max_av)
    moves = []
    for raw in path:
        action = tuple(raw)
        if sim.cleared or sim.wiped or sim.av >= sim.max_av or action not in sim.legal_actions():
            raise ValueError(f"Cannot learn from a divergent replay at {action}")
        if action != WAIT:
            moves.append(Move(action, sim.phase, window(sim)))
        sim.step(action)
        sim.settle(sim.max_av)
    if not sim.cleared or sim.wiped:
        raise ValueError("Cannot learn from an unfinished replay")
    return tuple(moves)


def play(sim, moves):
    """Apply the first legal matching opportunity. Return all inputs, including passes.

    Keep phase, ordering, actor, exact target, and Ult context. A normal action
    has to be legal on the requested character. A newly offered Ultimate prompt
    can be declined. A missing normal action, changed target or phase cannot be
    repaired by picking something else.
    """
    path = []
    sim.settle(sim.max_av)
    i = 0
    while not sim.cleared and not sim.wiped and sim.av < sim.max_av and i < len(moves):
        move = moves[i]
        available = sim.legal_actions()
        if (move.phase == sim.phase and move.action in available and
                (move.action[0] != "ult" or window(sim) == move.timing)):
            action = move.action
            i += 1
        elif WAIT in available and move.phase >= sim.phase:
            action = WAIT
        else:
            break
        path.append(action)
        sim.step(action)
        sim.settle(sim.max_av)
    return path
