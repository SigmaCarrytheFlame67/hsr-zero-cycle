"""Static release 4.7 data for MoC 12, group 1036, node 1.

No I/O or simulator dependency. Numeric parameters are in release order,
Toughness is displayed, and Thunder is normalized to Lightning. See
docs/MOC_DATA.md for inferred values and the scope of tools/moc_check.py.
"""
from __future__ import annotations

from dataclasses import dataclass

REV = "957e082a26122ad5a9f41d7b7746a363c7fcef25"
GROUP_ID, MAZE_ID, FLOOR, NODE = 1036, 5512, 12, 1
STAGE_ID, LEVEL, HARD_LEVEL_GROUP, ELITE_GROUP = 30126121, 95, 3, 164
CYCLE_AV = 150.0  # First cycle in each wave. Subsequent cycles are shorter.
MAZE_BUFF_ID, EVENT_ID = 3030149, 30149
EVENT_ABILITY = "BattleEventAbility_Challenge_Month_49"
EVENT_SPD = 100
PUNCHLINE_PER_ULT = 5  # TeamLight Ultra before skill use.
AHA_PUNCHLINE = 20  # An extra, non-consuming Aha turn at each cycle start.
AHA_CONSUMES_PUNCHLINE = False
# BattleEventSkillConfig 7000102/3. Skill41 indexes 1,2,3,4 supply the
# multiplier, ally/enemy odds and Energy. Index 0 is not the multiplier.
INSTANT_SPD = 80.
INSTANT_COEF = 3.
INSTANT_ODDS = (.5, .5)
INSTANT_HITS = 10
INSTANT_ENERGY = 2.
INSTANT_BASE = 9398.516  # ElationBasicLevelDamage at the stage's level

REBEL, SHADOW, HOOLAY = 5013010, 800304016, 2034010
WOLF_1, WOLF_2 = 203201003, 203202004
WAVES = ((REBEL, SHADOW), (HOOLAY,))
SUMMONS = (WOLF_1, WOLF_2)
SUMMON_EVENT_ID, SUMMON_EVENT_SPD = 20008, 105
SUMMON_EVENT_ABILITY = "BattleEventAbility_W2_LycanKing_00_Summon"
SUMMON_TEAM_LIMIT = 5  # Check performed before requesting the insert.
SUMMON_EVENT_INITIAL_RATIO = 0.0
SUMMON_WEIGHTS = (.5, .5)  # Ordinary branch, in SUMMONS order.
SUMMON_REQUESTS = {1: 1, 2: 2}  # Before space, insert and placement checks.

# HardLevelGroup[3,95] and EliteGroup[164]. The latter changes only HP.
LEVEL_HP, ELITE_HP = 375.4385, 6.5
LEVEL_ATK, LEVEL_DEF, LEVEL_SPD = 34.75065, 5.47619, 1.32
LEVEL_EFFECT_RES, LEVEL_EFFECT_HIT = .10, .36


@dataclass(frozen=True)
class Skill:
    """MonsterSkillConfig row plus attack scope from the actor script.

    energy is SPHitBase, not an award for each individual animation frame.
    Zero denotes an absent SPHitBase field. phases preserves even an empty
    PhaseList, which is not proof that an AI branch cannot call that skill.
    """

    id: int
    key: str
    params: tuple[float, ...]
    energy: float
    phases: tuple[int, ...]
    element: str | None
    target: str
    delay_ratio: float = 1.0


@dataclass(frozen=True)
class Enemy:
    """One stage variant. hp is the nearest integer for a single HP bar."""

    id: int
    template_id: int
    name: str
    rank: str
    hp: int
    phases: int
    spd: float
    toughness: float
    atk: float
    defense: float
    effect_res: float
    initial_ratio: float
    weaknesses: frozenset[str]
    res: dict[str, float]
    debuff_res: dict[str, float]
    skills: dict[str, Skill]
    kill_energy: float
    raw_hp: float
    effect_hit: float = LEVEL_EFFECT_HIT
    kill_energy_inferred: bool = True

    def initial_av(self, delay: float = 0.) -> float:
        """Initial gauge at native speed, before any later speed changes."""
        return 10000 * (self.initial_ratio + delay) / self.spd

    @property
    def phase_hp(self) -> tuple[int, ...]:
        return (self.hp,) * self.phases


_P1, _P2, _BOTH = (1,), (2,), (1, 2)
_IM, _LT, _PH = "Imaginary", "Lightning", "Physical"
_ROWS = {
    REBEL: (
        Skill(501301001, "Skill01", (2.8,), 10, _P1, _IM, "blast"),
        Skill(501301002, "Skill02", (2.8,), 10, _P1, _IM, "blast"),
        Skill(501301003, "Skill03", (6, 10, .4, 2), 0, _P1, None, "self"),
        Skill(501301004, "Skill04", (5,), 20, _P1, _IM, "all"),
        Skill(501301005, "Skill05", (.5, .5, 2, 1, 1, .1, 120, 10), 0, _P1, None, "team"),
        Skill(501301006, "PassiveSkill01", (), 0, _P1, None, "passive"),
    ),
    SHADOW: (
        Skill(800304001, "Skill01", (), 0, (), None, "self"),
        Skill(800304002, "Skill02", (3,), 10, _P1, _IM, "single"),
        Skill(800304003, "Skill03", (5,), 15, _P1, _IM, "single"),
        Skill(800304004, "Skill05", (), 0, _P1, None, "self", delay_ratio=2),
        Skill(800304005, "Skill04", (2.25,), 5, _P1, _IM, "projectile"),
        Skill(800304006, "PassiveSkill01", (.1, .2, .5), 0, _P1, None, "passive"),
        Skill(800304007, "Skill06", (), 0, (), None, "self"),
    ),
    HOOLAY: (
        Skill(203401001, "Skill01", (2,), 10, _BOTH, _LT, "single"),
        Skill(203401002, "Skill02", (1.8, 1.5), 15, _BOTH, _LT, "blast"),
        # Skill IDs 003 and 004 have transposed trigger keys in this release.
        Skill(203401003, "Skill04", (.2, .3, .5, 1000), 0, _P2, None, "all"),
        Skill(203401004, "Skill03", (2,), 15, _BOTH, _LT, "all"),
        Skill(203401005, "Skill05", (5, 1, 60), 15, _BOTH, _LT, "single"),
        Skill(203401006, "SkillP01", (.4, 4, 6, .8), 0, _BOTH, None, "passive"),
        Skill(203401007, "SkillP02", (8, 3, 180, 4, .25), 10, _BOTH, None, "passive"),
        Skill(203401008, "SkillP03", (0, .15, .33), 0, _BOTH, None, "passive"),
    ),
    WOLF_1: (
        Skill(203201001, "Skill01", (1.8,), 10, _P1, _PH, "blast"),
        Skill(203201002, "Skill02", (.3, 1, 2, 6, .3, 3), 0, _P1, _PH, "self"),
    ),
    WOLF_2: (
        Skill(203202001, "Skill01", (2.8,), 10, _P1, _PH, "single"),
        Skill(203202002, "Skill02", (.3, .4, 6, 3), 0, _P1, _PH, "self"),
    ),
}
SKILLS = {s.id: s for rows in _ROWS.values() for s in rows}

# GameCoreConstValue.MonsterRankScore is a verified field. Its conversion
# to kill energy is a simulator inference, separate from SPHitBase.
RANK_SCORE = {"MinionLv2": 1., "Elite": 1.5, "LittleBoss": 2.}
_ELEMENTS = (_PH, "Fire", "Ice", _LT, "Wind", "Quantum", _IM)
_HOOLAY_RESIST = {"STAT_CTRL_Frozen": .75, "STAT_Confine": .75, "STAT_Entangle": .75}


def _enemy(mid, template, name, rank, hp, speed, stance, delay, weak, *,
           hp_scale=1., atk_scale=1., phases=1, base_res=.2, debuff_res=None):
    raw_hp = hp * hp_scale * LEVEL_HP * ELITE_HP
    return Enemy(
        id=mid, template_id=template, name=name, rank=rank, hp=round(raw_hp),
        phases=phases, spd=round(speed * LEVEL_SPD, 6), toughness=stance / 3,
        atk=18 * atk_scale * LEVEL_ATK, defense=round(210 * LEVEL_DEF),
        effect_res=round(base_res + LEVEL_EFFECT_RES, 6), initial_ratio=delay,
        weaknesses=frozenset(weak), res={e: .2 for e in _ELEMENTS if e not in weak},
        debuff_res=dict(debuff_res or {}), skills={s.key: s for s in _ROWS[mid]},
        kill_energy=10 * RANK_SCORE[rank], raw_hp=raw_hp,
    )


ENEMIES = {
    REBEL: _enemy(REBEL, 5013010, "Rocking Rebel", "Elite", 1674, 132, 360, .25,
                  (_PH, "Fire", "Wind")),
    SHADOW: _enemy(SHADOW, 8003040, "Decaying Shadow", "Elite", 930, 172, 300, 1,
                   ("Fire", _LT, "Wind"), hp_scale=1.5),
    HOOLAY: _enemy(HOOLAY, 2034010, "Borisin Warhead: Hoolay", "LittleBoss",
                   2557.5, 200, 720, 1, (_PH, "Fire", "Wind"), phases=2,
                   debuff_res=_HOOLAY_RESIST),
    WOLF_1: _enemy(WOLF_1, 2032010, "Sableclaw Wolftrooper", "MinionLv2",
                   186, 120, 90, 1, ("Fire", _IM), atk_scale=.666667, base_res=.1),
    WOLF_2: _enemy(WOLF_2, 2032020, "Eclipse Wolftrooper", "MinionLv2",
                   186, 120, 90, 1, (_PH, "Wind"), atk_scale=.666667, base_res=.1),
}

# SummonMonster.DelayRatio inputs, separate from the natural template gauge.
# The release script supplies the ratios, not the native gauge calculation.
_BOSS = ENEMIES[HOOLAY].skills
WOLF_DELAYS = _BOSS["SkillP03"].params[1:]
RAGE_SPEED_BONUS = {1: _BOSS["SkillP01"].params[0], 2: _BOSS["SkillP01"].params[3]}
RAGE_ATTACK_LIMIT = _BOSS["SkillP01"].params[2]
RAGE_EVENT_ID, RAGE_EVENT_SPD = 20009, 105.
(BLOOD_RAGE_LIMIT, IRATE_INITIAL, _STANCE, IRATE_RESET,
 IRATE_DELAY) = _BOSS["SkillP02"].params
IRATE_TOUGHNESS = _STANCE / 3
WOLF_RAGE_SPEED = {mid: ENEMIES[mid].skills["Skill02"].params[0] for mid in SUMMONS}
REBEL_BLAST_INDEX = 1  # Zero-based in the sorted, living AllLightTeam list.
REBEL_HIGHEST_FIRST = {"Skill01": False, "Skill02": True}
SHADOW_SKILL03_ENERGY_SHARES = (.5, .5)


@dataclass(frozen=True)
class Decision:
    """Conditional AI edge. next_flag=None means the old flag is retained."""

    skill: str
    next_flag: int | None
    when: str = ""


# Trigger keys, not suffixes of skill IDs. Multiple choices encode branches
# of the same flag. Their order is descriptive, not a probability distribution.
INITIAL_FLAG = {REBEL: 1, SHADOW: 1, HOOLAY: 1}
ONE_MORE = frozenset((REBEL, HOOLAY))
AI = {
    REBEL: {
        1: (Decision("Skill01", 3, "any living in first three positions"),
            Decision("Skill02", 3, "otherwise")),
        2: (Decision("Skill02", 5, "any living in last three positions"),
            Decision("Skill01", 5, "otherwise")),
        3: (Decision("Skill02", None, "OneMore without mark, last three available"),
            Decision("Skill01", None, "OneMore without mark, fallback"),
            Decision("Skill02", 5, "marked, last three available"),
            Decision("Skill01", 5, "marked, fallback"),
            Decision("Skill03", 4, "neither OneMore nor marked")),
        4: (Decision("Skill04", 2),),
        5: (Decision("Skill05", 1),),
    },
    SHADOW: {
        0: (Decision("Skill01", 1),),
        1: (Decision("Skill02", 3),),
        2: (Decision("Skill02", 3),),
        3: (Decision("Skill03", 4),),
        4: (Decision("Skill05", 5),),
        5: (Decision("Skill06", 6, "EnergyLayer == 0"),
            Decision("Skill04", 6, "EnergyLayer != 0")),
        6: (Decision("Skill03", 1),),
        7: (Decision("Skill02", 5, "Battle_02 and no Accelerate or layer < 5"),
            Decision("Skill03", 5, "Battle_02 layer 5-6 and flag_02 == 0, set flag_02"),
            Decision("Skill02", 5, "Battle_02 layer 5-6 and flag_02 != 0"),
            Decision("Skill04", 5, "Battle_02 layer >= 7"),
            Decision("Skill01", 5, "without Battle_02")),
    },
    HOOLAY: {
        1: (Decision("Skill01", 2),), 2: (Decision("Skill02", 3),),
        3: (Decision("Skill01", 4),), 4: (Decision("Skill03", 1),),
        5: (Decision("Skill04", 6),), 6: (Decision("Skill02", 7),),
        7: (Decision("Skill01", 8),), 8: (Decision("Skill02", 9),),
        9: (Decision("Skill01", 10),), 10: (Decision("Skill03", 5),),
        11: (Decision("Skill01", 1),), 12: (Decision("Skill01", 5),),
    },
    # The common sequence template supplies one ordinary skill per wolf.
    WOLF_1: {1: (Decision("Skill01", 1, "template AISkillSequence"),)},
    WOLF_2: {1: (Decision("Skill01", 1, "template AISkillSequence"),)},
}
