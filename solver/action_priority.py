"""Insertion rules used at combat action boundaries.

The two namespaces in PriorityConfig.json are independent. In particular, a
default inserted *action* with key 0 does not beat a priority 85 *ability*.
Only ordinary inserted actions are modeled here. Instant start/restart and
its internal Elation Skills are an atomic segment inside UniversalSim.
See docs/ACTION_PRIORITY.md for evidence, assumptions and a reproduction.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ExcelOutput/ElationSkill.json, key = avatar ID. The absent value for
# 151120 is zero. BWIKI independently lists 0 and an explicit last-cast rule.
PARTICIPANT_ID = {"1503": 104, "1502": 116, "8009": 120, "8010": 120,
                  "1501": 144, "1505": 146, "1513": 156, "1506": 999, "1511": 0}


def cast_order(avatar: str) -> tuple[bool, int]:
    return avatar == "1511", PARTICIPANT_ID.get(avatar, 500)


def shares_cb(avatar: str) -> bool:
    return PARTICIPANT_ID.get(avatar, 500) < PARTICIPANT_ID["1505"]


# Names and values from Config/GlobalConfig/PriorityConfig.json (4.7).
# Keys used by each actual request are checked by tools/inspect_priority.py.
ABILITY_PRIORITY = {"MonsterChangeState": 62, "AvatarBuffSelf": 85, "AvatarInsertAttackSelf": 95}
# Monster 501402404 summon's order, independent of screen position.
SUMMON_ORDER = ("Fire", "Physical", "Quantum", "Imaginary")
ABILITY_KEYS = {
    **{f"field_{element}": "MonsterChangeState" for element in SUMMON_ORDER},
    "aha_crit": "AvatarBuffSelf",
    "fox": "AvatarInsertAttackSelf",
    "emanator": "AvatarInsertAttackSelf",
}

# (kind, actor slot, target or fixed Punchline). Entries are immutable.
Action = tuple[str, int, int]


def priority_of(name: str) -> int:
    if name.startswith("kit:") and name.endswith(":sw_exit"):
        return ABILITY_PRIORITY["AvatarBuffSelf"]
    key = "AvatarInsertAttackSelf" if name.startswith("kit:") else ABILITY_KEYS[name]
    return ABILITY_PRIORITY[key]


@dataclass(slots=True)
class InsertQueue:
    """Pending work, including the one input interval still open to a player.

    'actions' contains only committed requests. 'after' holds triggers at the
    *end* of the current animation. Inputs during it join the back of actions
    before 'after' is committed. Existing requests can never be jumped.
    """
    abilities: list[str] = field(default_factory=list)
    actions: list[Action] = field(default_factory=list)
    after: list[Action] = field(default_factory=list)
    eligible: int = 0

    def clone(self) -> InsertQueue:
        return InsertQueue(self.abilities.copy(), self.actions.copy(), self.after.copy(), self.eligible)

    def request(self, name: str) -> None:
        """Stable by request order within each numeric priority."""
        priority = priority_of(name)
        for idx, other in enumerate(self.abilities):
            if priority < priority_of(other):
                self.abilities.insert(idx, name)
                return
        self.abilities.append(name)

    def enqueue(self, action: Action) -> None:
        # A later reaction cannot land ahead of an earlier end callback.
        (self.after if self.after else self.actions).append(action)

    def follow_on(self, action: Action, ready: int) -> None:
        """Mark an end callback. Eligibility is frozen at this input interval."""
        if not self.after:
            self.eligible = ready
        self.after.append(action)

    def can_buffer(self, slot: int) -> bool:
        return bool(self.eligible & (1 << slot)) and not any(
            kind == "ult" and actor == slot for kind, actor, _ in self.actions
        )

    def buffer(self, ult: Action) -> None:
        if ult[0] != "ult" or not self.can_buffer(ult[1]):
            raise ValueError(f"No legal Ult input slot for {ult}")
        self.actions.append(ult)
        self.eligible &= ~(1 << ult[1])

    def close_input(self) -> None:
        if self.after:
            self.actions.extend(self.after)
            self.after.clear()
        self.eligible = 0

    def count(self, kind: str) -> int:
        return sum(a[0] == kind for a in self.actions) + sum(a[0] == kind for a in self.after)
