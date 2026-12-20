"""Input-only test driver for EiDehGaming's 4.7 Hoolay attempt.

Every command must be in the encounter's legal action list at the stated
prompt. The driver cannot award energy, set gauges, inflict damage, change
protocol or remove enemies. The optional target assumptions are separate.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import comb

from moc import MocSim, WAIT
from moc_builds import H, W, R, T, team
from moc_data import WOLF_2

MEM = R + 10
# Inferred from the incoming HP deltas. Includes the 4:25 wolf and the
# single-target attack before Hoolay's final AoE. Both are uncertain.
ENEMY_PINS = (MEM, T, W, W, H, MEM, MEM, MEM)
WOLF_PINS = (WOLF_2,) * 3
# One explicit scenario for testing. The split of the six hits between
# elites, order of bounces, and exact Mem vs owner split are unidentified.
INSTANT_PINS = ((H, R, MEM, R, -10, -11, -10, -11, -10, -11),
                (MEM, R, MEM, -10, -10, -10, -10, -10, -10, -10))

# U is Ult, A is the shared Assist button, B is Basic, S is Skill. RM
# selects Himeko on Mem's prompt. The primary enemy is Rebel or Hoolay.
# @ commands are prompts, not extra player inputs or HUD status checks.
OPEN = "TU RS TS WA WB RM WU HU HA @W RU WA WS RB TB HA WS TS RA RS RM HA"
BAR1 = "@wave2 WU HU @entry TU WA WB TB RS @mem HU RU HA WA WS RM HA"
BAR2 = "TB @R WU RB WA @extra HU WS TS TU HA RU RM HA RA RB HU"
ROUTE = (OPEN + " " + BAR1 + " " + BAR2).split()
NAMES = "HWRT"


def hit_chance(at_least=3, ally_hits=4, relevant=2, eligible=5):
    """Conditional on the number of ally bounces and uniform replacement."""
    p = relevant / eligible
    return sum(comb(ally_hits, k) * p**k * (1 - p)**(ally_hits - k)
               for k in range(at_least, ally_hits + 1))


@dataclass(frozen=True)
class Result:
    sim: MocSim
    completed: int
    reason: str

    @property
    def clear(self):
        return self.sim.victory and not self.reason


def _action(s, token):
    actor = NAMES.index(token[0])
    kind = {"A": "assist", "U": "ult", "B": "basic", "S": "skill", "M": "support"}[token[1]]
    if kind == "ult":
        target = H if actor == T else actor
    elif kind == "support" or (actor == T and kind == "skill"):
        target = H
    elif kind == "assist" or (actor == R and (kind == "skill" or s.kits[R].epic)):
        target = -1
    else:
        target = -10
    return kind, actor, target


def _advance_to(s, predicate):
    while not s.stop and not predicate():
        if WAIT not in s.legal_actions():
            return False
        s.step(WAIT)
    return not s.stop and predicate()


def _prompt(s, token):
    if token == "@wave2":
        return _advance_to(s, lambda: s.wave == 2 and not s.av)
    if token == "@W" or token == "@R":
        return _advance_to(s, lambda: s.active == NAMES.index(token[-1]) and not s.active_kind)
    if token == "@extra":
        return _advance_to(s, lambda: s.active == W and s.active_kind == "himeko_assist")
    if token == "@entry":
        if not s.inserts.actions or s.inserts.actions[0][0] != "kit_auto:nova_entry":
            return False
        s.step(WAIT)
        return True
    if token == "@mem":
        prior = s.mem_attacks
        return _advance_to(s, lambda: s.mem_attacks > prior)
    raise ValueError(token)


def play(s, route=ROUTE, *, finish=True):
    count = 0
    for token in route:
        if token.startswith("@"):
            if not _prompt(s, token):
                return Result(s, count, s.stop or f"Missed {token[1:]} prompt")
            continue
        if token[1] != "U":
            _advance_to(s, lambda: (s.active >= 0 and not s.inserts.actions)
                        or bool(s.summon_input))
        action = _action(s, token)
        if action not in s.legal_actions():
            if s.stop:
                reason = s.stop
            elif action[0] == "ult":
                j = action[1]
                reason = f"{token} unavailable ({s.energy[j]:.3f}/{s.units[j].max_energy:g})"
            else:
                who = NAMES[s.active] if s.active >= 0 else ("Mem" if s.summon_input else "no input")
                reason = f"{token} unavailable on {who}"
            return Result(s, count, reason)
        s.step(action)
        count += 1
    if finish:
        _advance_to(s, lambda: False)
        if not s.victory:
            return Result(s, count, s.stop or "Inputs exhausted")
    return Result(s, count, "")


def replay(seed=1, *, alternate=False, condition="none", record=True, units=None, route=ROUTE,
           carry_break=False, limbo_stance=False, elite_energy=15):
    if condition not in ("none", "enemies", "example"):
        raise ValueError(condition)
    if units is None:
        units = team(alternate=alternate)
    pinned = condition in ("enemies", "example")
    s = MocSim(units, seed=seed, record=record, elite_energy=elite_energy,
               carry_break=carry_break, limbo_stance=limbo_stance,
               pins=ENEMY_PINS if pinned else (), wolves=WOLF_PINS if pinned else (),
               instant_pins=INSTANT_PINS if condition == "example" else ())
    return play(s, route)
