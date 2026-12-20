"""Alloy Pommy vs King Pom-Pom, Apocalyptic Shadow IV, stage 420564.

Stateless calculations for the simulator. See docs/POMMY_PACKETS.md for the
data sources, and the distinction between configured and inferred behavior.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import floor


_LV90_HP_RATIO = 236.53471
_HP = 32550 * 1.142857 * _LV90_HP_RATIO * 2.2
_TOUGHNESS = (1200 + 240) / 3
BOSS_HP = {1: _HP, 2: _HP * 1.2}
BOSS_TOUGH = {1: _TOUGHNESS, 2: _TOUGHNESS * 1.75}
ANTIBAC_STACKS = {1: 2, 2: 4}
ANTIBAC_DR = {1: 0.44, 2: 0.22}

_POMMY_HP = 90 * _LV90_HP_RATIO
_LV90_BREAK_BASE = 6020.884
_HIT_SHARES = (0.2, 0.1, 0.1, 0.1, 0.5)
_EPSILON = 1e-6

# AvatarSkillConfig.ShowStanceList in internal units. For bounce attacks the
# first entry applies once per bounce. Otherwise it is the primary target.
# The second entry applies once to all enemies, the third to adjacent targets.
_STANCE = {
    150201: (30, 0, 15), 150202: (0, 0, 0), 150203: (0, 0, 0),  # Yao Guang
    150220: (15, 60, 0),
    150301: (30, 0, 0), 150302: (0, 0, 0), 150303: (0, 0, 0),   # Pearl
    150320: (0, 0, 0),
    150501: (30, 0, 0), 150502: (60, 0, 30), 150503: (15, 60, 0),  # Evanescia
    150504: (0, 30, 0), 150507: (60, 0, 0), 150520: (0, 60, 0),
    151101: (30, 0, 0), 151102: (0, 30, 0), 151103: (15, 60, 0),  # Aeon ★ Aha
    151120: (0, 30, 0),
}


def skill_toughness(skill_id: int, *, boss_bounces: int = 0, adjacent: bool = False) -> float:
    """Total for a connected attack before protection and Break Efficiency.

    Use the actual count of hits on King, excluding AoE and damage riders.
    This is a whole-skill check. Resolve individual hits for a mid-skill break.
    """
    single, aoe, splash = _STANCE[skill_id]
    if not isinstance(boss_bounces, int) or boss_bounces < 0:
        raise ValueError("boss_bounces must be a nonnegative integer")
    if boss_bounces and not (single and aoe):
        raise ValueError(f"Skill {skill_id} has no bounces")
    if adjacent and not splash:
        raise ValueError(f"Skill {skill_id} has no adjacent hit")
    if adjacent:
        return splash / 3
    return (aoe + single * (boss_bounces if aoe else 1)) / 3


def reduce_toughness(toughness: float, amount: float, *,
                     protected: bool = False, bypass: bool = False) -> float:
    """Return remaining displayed Toughness, clamping the breaking hit to zero."""
    if protected and not bypass:
        return toughness
    remaining = toughness - amount
    return 0.0 if remaining <= _EPSILON else remaining


def toughness_multiplier(broken: bool, inherited_break: bool = False) -> float:
    """The normal 10% reduction can stay absent across a broken phase change."""
    return 1.0 if broken or inherited_break else 0.9


@dataclass(frozen=True, slots=True)
class HitGroup:
    true_damage: float
    quantum_damage: float
    break_damage: float
    toughness_damage: float   # Requested. The amount left may be less.
    toughness_after: float

    @property
    def total(self) -> float:
        return self.true_damage + self.quantum_damage + self.break_damage


@dataclass(frozen=True, slots=True)
class EnhancedBasic:
    groups: tuple[HitGroup, ...]
    break_group: int | None  # One-based
    stacks_after: int
    exit_damage: float       # Separate Steam Wash event

    @property
    def toughness_after(self) -> float:
        return self.groups[-1].toughness_after

    @property
    def total(self) -> float:
        return sum(group.total for group in self.groups)

    @property
    def display(self) -> int:
        return floor(self.total)


def enhanced_basic(phase: int, toughness: float, stacks: int, *,
                   vulnerability: float = 0.0, quantum_immune: bool = False,
                   inherited_break: bool = False) -> EnhancedBasic:
    """Calculate the five hit groups against a surviving King.

    Supply additive vulnerability (e.g. 0.16 + 0.12 + 0.15), excluding the
    stage's +100% while broken. A zero Toughness input means already broken.
    The caller owns boss HP, ability callbacks and the separate exit event.
    """
    if phase not in BOSS_TOUGH or not 0 <= toughness <= BOSS_TOUGH[phase]:
        raise ValueError("Invalid phase or boss Toughness")
    if not 0 <= stacks <= ANTIBAC_STACKS[phase]:
        raise ValueError("Invalid number of Antibac stacks")
    max_hp = BOSS_HP[phase]
    true_base = max_hp * 0.015
    normal_base = _POMMY_HP * 3.0
    break_base = _LV90_BREAK_BASE * 0.5 * (0.5 + BOSS_TOUGH[phase] / 40)
    # The lv.90 helper and target have equal level, with no DEF shred here.
    defense = 0.5
    antibac = 1.0 - ANTIBAC_DR[phase] * stacks
    quantum = 0.0 if quantum_immune else defense * antibac
    groups = []
    break_group = None
    for i, share in enumerate(_HIT_SHARES, start=1):
        broken = toughness == 0
        safeguard = 1.0 if broken else 0.5
        taken = 1.0 + vulnerability + (1.0 if broken else 0.0)
        multiplier = quantum * safeguard * taken * toughness_multiplier(broken, inherited_break)
        # In the script each True and Quantum pair comes before DamageStance.
        # The break burst uses the previous modifiers. Only later groups get
        # the broken multipliers, with all stacks held until the attack ends.
        amount = 100.0 * share
        toughness = reduce_toughness(toughness, amount, bypass=True)
        burst = 0.0
        if not broken and toughness == 0:
            break_group = i
            burst = break_base * multiplier
        groups.append(HitGroup(true_base * share, normal_base * share * multiplier,
                               burst, amount, toughness))
    return EnhancedBasic(tuple(groups), break_group, max(0, stacks - 1),
                         max_hp * 0.10 if stacks == 1 else 0.0)
