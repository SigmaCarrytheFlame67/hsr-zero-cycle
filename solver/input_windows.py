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
        return "active", sim.active_unit, sim.active_extra
    return "free", sim.ult_window


def count_prompt(skipped, sim, action, legal):
    """Count earlier chances to press this same Ultimate since the last input."""
    timing = window(sim)
    if action == WAIT:
        for candidate in legal:
            if candidate[0] == "ult":
                key = (sim.phase, timing, candidate)
                skipped[key] = skipped.get(key, 0) + 1
        return 0
    count = skipped.get((sim.phase, timing, action), 0)
    skipped.clear()
    return count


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


def describe_window(sim, count, previous, start):
    """Explain the observed cue on *this* replay, even if strict passes moved it.

    A request is not an attack. Count only resolved Pommy attacks between
    consecutive player inputs. Never read the future or change the policy.
    """
    label = sim.ult_window
    if label == "after pommy":
        shots = sum("[POMMY] Alloy Pommy EB" in line for line in sim.timeline[start:])
        if shots > 1:
            label = f"after {shots} Pommy attacks"
        elif not shots and previous == (sim.phase, label):
            label = "immediately again"
    return label + (f" · prompt {count + 1}" if count else "")


@dataclass(frozen=True)
class Move:
    action: tuple
    phase: int
    timing: tuple
    skip: int = 0


def compile_moves(sim, path):
    """Learn only from a complete, strictly legal winning replay."""
    sim.settle(sim.max_av)
    moves = []
    skipped = {}
    for raw in path:
        action = tuple(raw)
        legal = sim.legal_actions() if not sim.cleared and not sim.wiped and sim.av < sim.max_av else ()
        if action not in legal:
            raise ValueError(f"Cannot learn from a divergent replay at {action}")
        count = count_prompt(skipped, sim, action, legal)
        if action != WAIT:
            moves.append(Move(action, sim.phase, window(sim), count))
        sim.step(action)
        sim.settle(sim.max_av)
    if not sim.cleared or sim.wiped:
        raise ValueError("Cannot learn from an unfinished replay")
    return tuple(moves)


def play(sim, moves):
    """Apply the recorded occurrence of a legal window. Include all passes.

    Keep phase, ordering, actor, exact target, and Ult context. A normal action
    has to be legal on the requested character. A newly offered Ultimate prompt
    can be declined. A missing normal action, changed target or phase cannot be
    repaired by picking something else.
    """
    path = []
    sim.settle(sim.max_av)
    i = skipped = 0
    while not sim.cleared and not sim.wiped and sim.av < sim.max_av and i < len(moves):
        move = moves[i]
        available = sim.legal_actions()
        matches = (move.phase == sim.phase and move.action in available and
                   (move.action[0] != "ult" or window(sim) == move.timing))
        if matches and skipped == move.skip:
            action = move.action
            i += 1
            skipped = 0
        elif WAIT in available and move.phase >= sim.phase:
            action = WAIT
            skipped += int(matches)
        else:
            break
        path.append(action)
        sim.step(action)
        sim.settle(sim.max_av)
    return path
