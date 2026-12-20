"""The four single-phase Rangers in Apocalyptic Shadow stage 420564.

Release references and remaining assumptions are in docs/ACTION_PRIORITY.md.
Voracity is an HP lock and a later refill, with separate counters for HP
damage and suppression. Neither the refill nor the extra drain is damage
for the top right counter.
"""
from dataclasses import dataclass

from action_priority import SUMMON_ORDER


# StageInvasionConfig, StageID 420564. The two masks are per summon of
# that MonsterID. Quantum is summoned just once, in phase two.
RANGER_IDS = {"Fire": 5013052, "Physical": 5013072, "Quantum": 5013042, "Imaginary": 5013062}
INVASION_MASKS = {5013052: (1, 0), 5013042: (), 5013072: (0, 1)}
# StageMonsterInvasionParam 3, single-phase form
GATE, REFILL, ORDINARY, ELATION = .60, .80, 1., 3.

# Lv 90 HardLevelGroup 1, EliteGroup 92. Keep the fractional HP.
RANGER_HP = {element: (6045 if element in ("Physical", "Fire") else 5115) * 236.53471 * 2.2
             for element in SUMMON_ORDER}
ADD_SPECS = {
    1: [(e, RANGER_HP[e]) for e in ("Physical", "Fire")],
    2: [(e, RANGER_HP[e]) for e in ("Physical", "Imaginary", "Quantum", "Fire")],
}


@dataclass(slots=True)
class Add:
    elem: str
    max_hp: float
    hp: float
    ff: bool = True
    tally: int = 0
    disheartened: bool = False
    dead: bool = False
    gauge: float = 10000.0
    spd: float = 158.0
    corrupted: bool = False
    second_bar: bool = False
    pending_refill: bool = False
    debt: float = 0.0
    suppressed: float = 0.0

    def clone(self):
        return Add(self.elem, self.max_hp, self.hp, self.ff, self.tally, self.disheartened,
                   self.dead, self.gauge, self.spd, self.corrupted, self.second_bar,
                   self.pending_refill, self.debt, self.suppressed)

    def hit(self, damage: float, *, elation: bool, debt_ratio: float) -> bool:
        """Return True exactly once on a final defeat. Keep the old target
        for a multi-packet attack during the HP lock, without transferring
        overkill to a bar that has not appeared yet.
        """
        if self.dead or self.pending_refill or damage <= 0:
            return False
        factor = (ELATION if elation else ORDINARY) if self.second_bar else 0.
        actual = min(damage, self.hp / (1. + factor))
        self.debt += actual * debt_ratio / self.max_hp
        self.suppressed += actual * factor / self.max_hp
        self.hp -= actual * (1. + factor)
        if self.hp > 1e-7:
            return False
        self.hp = 0.
        if self.corrupted and (not self.second_bar or self.debt + self.suppressed < GATE):
            self.pending_refill = True
            return False
        self.dead = True
        self.ff = False
        return True

    def refill(self) -> float:
        """Return nominal healing before the occupied part of the new bar."""
        if not self.pending_refill:
            return 0.
        self.pending_refill = False
        if not self.second_bar:
            self.max_hp *= REFILL
            self.second_bar = True
        self.hp = self.max_hp * max(0., 1. - self.debt - self.suppressed)
        return self.max_hp


def spawn(phase: int) -> list[Add]:
    result = []
    for element, hp in ADD_SPECS[phase]:
        mask = INVASION_MASKS.get(RANGER_IDS[element])
        corrupted = mask is not None and (not mask or bool(mask[phase - 1]))
        result.append(Add(element, hp, hp, corrupted=corrupted))
    return result
