# Memory of Chaos 12, Hoolay side

[moc_data.py](../solver/moc_data.py) contains static encounter data for the
first node of floor 12 in group 1036. It imports no simulator state and
performs no file or network access. Its source is the
[pinned public 4.7 release](https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25).
The data covers decisions that scripts can request. No player rotation,
damage result or successful clear is assumed.

## Stage and stats

[ChallengeMazeConfig](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/ChallengeMazeConfig.json)
row 5512 points to stage 30126121 in EventIDList1. The second node has a
different stage. [StageConfig](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/StageConfig.json)
selects level 95, HardLevelGroup 3 and EliteGroup 164. Use the stage groups
in place of the monster rows' generic defaults.

| Actor | Variant / template | HP per bar | SPD | Toughness | Initial ratio | Weakness |
|---|---|---:|---:|---:|---:|---|
| Rocking Rebel | 5013010 / 5013010 | 4,085,146 | 174.24 | 120 | 0.25 | Physical, Fire, Wind |
| Decaying Shadow | 800304016 / 8003040 | 3,404,289 | 227.04 | 100 | 1 | Fire, Lightning, Wind |
| Borisin Warhead Hoolay | 2034010 / 2034010 | 6,241,196 × 2 | 264 | 240 | 1 | Physical, Fire, Wind |
| Sableclaw Wolftrooper | 203201003 / 2032010 | 453,905 | 158.4 | 30 | 1 | Fire, Imaginary |
| Eclipse Wolftrooper | 203202004 / 2032020 | 453,905 | 158.4 | 30 | 1 | Physical, Wind |

Each stat starts at the template base times the variant's modify ratio,
the level ratio and the elite ratio. The HP scale is 375.4385 × 6.5.
Shadow has a further 1.5 multiplier. The module exposes the unrounded
product as `raw_hp` and the nearest integer as `hp`. The Hoolay actor has
two phase entries with no separate bar multipliers. Both use the same
base stats. The wolftrooper rows assume spawned monsters use the stage
scaling and give the template gauges before spawn-specific overrides.

The attack ratio is 34.75065. Wolves have a 0.666667 attack modifier.
DEF rounds to 1,150. SPD uses 1.32 and Toughness divides the internal
stance value by three. Effect RES is base plus the level's 0.10, giving
0.30 on the three main enemies and 0.20 on the wolves. The level's
status probability bonus is 0.36. Elemental RES is 0.20 on each listed
non-weak element and zero on the omitted ones. `res.get(element, 0.)`
handles that convention. Hoolay also has 0.75 extra resistance to Frozen,
Confine and Entangle. The keys in `debuff_res` are the source identifiers.

For the natural first action, use `enemy.initial_av(delay)`. With an
additive half-gauge delay the two elites reach 43.0441 and 66.0677 AV.
That calculation excludes changes to SPD and subsequent advances or
delays. An engine should preserve gauge distance when speed changes.

## Turbulence and summon events

* [BattleEventConfig](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/BattleEventConfig.json)
  30149 and MazeBuff 3030149 both supply 5 and 20. In
  [BattleEventAbility_2](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEventAbility_2.json),
  Month_49 listens for TeamLight Ultra before skill use and adds 5
  Punchlines. The event actor's OnPhase1 requests an extra Aha turn with
  a 20-point override and no consumption. The English buff text, hash
  14652491655030416437, says this occurs at each **cycle start**. Do not
  fire another copy on wave entry or on a boss HP transition. The neutral
  actor's configured SPD is 100. Its action and Aha's natural turn are
  separate.
* Hoolay also has a TeamDark AssistEvent, ID 20008, SPD 105. Its
  [ability script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_LycanKing_00_Ability.json)
  sets the actor's action delay to zero on add. OnPhase1 checks for fewer
  than five dark-team entities before requesting a MonsterChangeState
  insert. The ordinary branch chooses either wolf with equal weights.
  One request is unconditional within the boss branch and a second
  applies from phase two. Actual results depend on available places,
  side, the insert gate and native handling. A special custom-value branch
  uses 0.75/0.25 instead and has additional delay fields. The regular
  first and second requests use SkillP03 parameter indexes 1 and 2,
  0.15 and 0.33. These are request positions, not wolf species.

### Aha's natural turn without an Elation ally

The [event skill table](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/BattleEventSkillConfig.json)
row 7000103 and the [event configuration](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/BattleEvent/BattleEvent_Elation_Config.json)
bind the values used by [Skill41](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L1262-L1429).
The replay uses ten bounces, a 50/50 team choice, 2 base Energy per ally
hit and a coefficient of 3 for enemy Elation damage. The level 95
[base](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/ElationBasicLevelDamage.json)
is 9,398.516. At 80 SPD it takes 125 AV from gaining Punchline.
[Event creation and suspension](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L1671-L2104)
require positive Punchline for the neutral clock to run.
Within a team the replay samples with replacement. This is an interpretation
of [bounce selection](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalTaskListTemplate/GlobalTaskListTemplate.json#L3281-L3326).
The [replay notes](moc/REPLAY.md) distinguish the visible enemy hit count
from the inferred ally targets. The controlled example omits an extra
cycle-start action at entry, consistent with the opening HUD. Further
cycle starts are outside this first-cycle simulation.

## Attacks and conditional decisions

The numeric source is
[MonsterSkillConfig](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterSkillConfig.json).
Use `ENEMIES[mid].skills[key]` or `SKILLS[skill_id]`. Identity comes from
SkillTriggerKey. Skill04 on Hoolay is 203401003, while Skill03 is
203401004. On Shadow, 800304004 is Skill05 and 800304005 is Skill04.
An empty PhaseList is retained. Skill parameters are in the original
order. Their meanings depend on the ability. For instance Hoolay Skill04
has no DamageType in the row but the ability itself contains Lightning
packets. A missing SPHitBase is represented by zero.

| Actor | Ordinary AI path and important conditions | Energy per connected target before ERR |
|---|---|---|
| [Rebel](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAI/Monster_W4_Claymore_02_AI.json) | Flag 1 normally selects Skill01 and sets 3. At 3, OneMore or a mark can request Skill02 with a formation fallback. Without either, Skill03 leads to 4. Skill04 sets 2, Skill02 sets 5 and Skill05 returns to 1. | Skill01 and Skill02 give 10 to each struck position. Skill04 gives 20. |
| [Shadow](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAI/Monster_XP_Elite02_01_AI.json) | Flag 1 starts with Skill02, then Skill03 and Skill05. At flag 5 the EnergyLayer test picks Skill06 at zero or Skill04 otherwise. Passive changes and flag 7 can alter this path. | Skill02 gives 10. Skill03 gives 15 in two half shares. Skill04 has base 5 on projectile contact. |
| [Hoolay](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAI/Monster_W2_LycanKing_00_AI.json) | Flags 1–4 request Skill01, Skill02, Skill01, Skill03. Flags 5–10 request Skill04, Skill02, Skill01, Skill02, Skill01, Skill03. The rage state can change the flag. | Skill01 gives 10. Skill02 gives 15 on the center and adjacencies, with 1.8/1.5 damage coefficients. Skill03 and Skill05 have base 15. |
| Wolftroopers | Each template binds a single ordinary Skill01 in AISkillSequence. Their Skill02 entries are conditional self inserts. | Both ordinary attacks have base 10. |

Rebel and Hoolay install OneMorePerTurn. Its presence alone cannot
guarantee an extra attack through interruption. Rebel's
[targeting script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Claymore_02_Ability.json)
selects the second living target by formation order for Skill01 and
reverses that order for Skill02. Damage goes to left, center and right.
Include eligible memosprites in formation order before applying that
selection. Do not award SPHitBase separately for every animation frame.

The Rebel's first sweep leads into Performance Rehearsal. An Aha Instant
interrupts it, grants 10 Punchline and increases damage taken by 40% for
two turns. If Welt’s Imprisonment blocks the interruption, the Instant arms
a retry. An intervening Break pays the bonus. Otherwise the model puts the
[retry before the next sweep](moc/STAGES_47.md#hoolay) and defers Get Hyped!
until the following turn. An ordinary Break cancels the charge without the
bonus. An uninterrupted rehearsal releases Skill04, granting each
struck ally 20 Energy. The next sweep leads into Get Hyped! See the
[shared Rebel script](../solver/engine/hoolay/src/rebel.rs).

## Bloodlust, Moon Rage and Irate

The [wolf listener](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_Lycan_00_Ability.json#L3654-L4085) adds one Bloodlust per TeamDark attack. A blast, a multi-hit AoE and a single-target strike each count once. A wolf summon adds nothing. On the sixth attack, the normal Hoolay branch requests Skill07 at MonsterChangeState priority. [Changing bars](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_LycanKing_00_Ability.json#L6920-L7050) clears this counter. The distinction matters because a 3 + 4 sequence across bars never reaches six.

[Hoolay's listener](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_LycanKing_00_Ability.json#L501-L748) sets his gauge to zero. It sets the current skill cost to zero too if he owns the turn. His Moon Rage SPD bonuses are 40% and 80% by bar. This makes the second-bar rate 475.2 before debuffs. The second bar starts its rage sequence at AIFlag 5. The countdown is event 20009 at 105 SPD. Each affected wolf receives its own mark and 30% SPD. Weakness Break removes an individual mark.

[Irate](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_LycanKing_00_Ability.json#L1175-L1998) starts at three. Each attacking wolf adds one. Hoolay adds two via the team and personal callbacks. A player attack removes one, including an attack by Mem or a damaging Assist. Pressing the Assist button alone changes nothing. The ordinary filter uses TeamLight. The [event table](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/BattleEventConfig.json) assigns Aha 70001 and 70002 to TeamNeutral, so the simulator leaves Irate unchanged on Aha's natural turn.

When allies reduce Irate to zero, the [reaction](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_LycanKing_00_Ability.json#L9691-L9850) adds a 25% action delay, removes 180 internal stance units (60 displayed Toughness) and resets Irate to four unless the mark has ended. At eight, Hoolay can request Skill05. The [Skill04 script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_LycanKing_00_Ability.json#L5638-L5810) separately delays the player team by 20% and other enemies by 30%. It references parameter index 2 for player damage. Treating the first parameter as damage loses both the correct damage and the delay.

The [implementation](../solver/moc_rage.py) applies the state change before the next input and permits an Ult before Hoolay spends the new turn. When the last mark disappears on Break or death, Moon Rage ends and the delayed pack summon keeps its clock. Enraged Sableclaw can apply a two-turn Bleed. Skill05 can inflict Terror Grip. A hit on Hoolay removes the status before the affected character's second regular turn. See the [stage notes and source links](moc/STAGES_47.md#hoolay).

Native timing between paired attacks, friendly fire, break attribution on the stage reaction and countdown ties need clips. The simulator stops on unsupported interrupts, Bleed on a summoned ally or a turn skipped by Fear. No published success in the [printed-gear sample](moc/SEARCH.md) enters Moon Rage. The [rejected route](moc/rejected-9.json) exercises it in a [regression test](../solver/test_moc_rage.py).

**Kill energy remains inferred.** GameCoreConstValue contains rank scores
of 1, 1.5 and 2 for the corresponding enemy ranks. A working assumption
of ten times that score gives 10 per wolf, 15 per elite and 20 on final
boss defeat. The examined tables do not establish that conversion.
`kill_energy_inferred` marks it separately from the verified SPHitBase.
A phase change is not itself a confirmed kill-energy award.

## Verification

Run from the project root with Python 3.10 or newer.

```text
python -B -m unittest discover -s solver -p test_moc_data.py
python -B tools/moc_check.py --offline ../work/backend-map
python -B tools/moc_check.py --strict
```

The checker uses the same release reader as stage_check.py. Offline mode
never fetches missing files. The compact cache can lack
`Config/ConfigAbility/BattleEventAbility_2.json` and both
`Config/ConfigCharacter/Monster/Monster_W2_Lycan_0{0,1}_Config.json`.
Those missing auxiliary files are reported as skips. Use `--strict` to
make skips fail the check or omit `--offline` for pinned public JSON.
The audit checks source columns, target metadata, selected packet
references, AI skill/reset sets and script hooks. It does not run the
native AI, prove the kill-energy assumption or predict a clear.
