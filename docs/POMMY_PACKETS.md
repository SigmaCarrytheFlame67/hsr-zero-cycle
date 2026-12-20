# Alloy Pommy in Apocalyptic Shadow IV

[The recording](https://www.bilibili.com/video/BV1ThsT6aE5P/) shows ten Enhanced Basics. [The calculator](../solver/pommy.py) predicts all ten counters from the encounter state. The [tests](../solver/test_pommy.py) supply the observed states separately from the expected counters. This checks the damage calculation. Generating the correct combat state is a separate test of the simulator.

## Each Enhanced Basic has five hit groups

[Battle event 20058][event] uses 90 base HP and the [level 90 HP ratio][level] of 236.53471. [Skill 2005802][skill] and its [execution script][packets] split damage and Toughness into 20%, 10%, 10%, 10%, 50%. In each group the script applies True DMG, then Quantum DMG, then forced Toughness reduction. This last effect bypasses weakness protection. [Antibac is removed after the final group][remove].

For share `s`, the model uses these quantities.

- True DMG is `s × 0.015 × King max HP`, including during Quantum immunity.
- Quantum DMG is `s × 3 × 90 × 236.53471 × M`. In this fight `M = 0.5 × (1 − stacks × DR) × safeguard × toughness × (1 + vulnerability + breach)`. The first 0.5 is equal-level DEF. The Quantum Ranger's active field sets this damage to zero.
- [Antibac DR][antibac] is 0.44 in phase 1 and 0.22 in phase 2. Safeguard starts at 0.5 and becomes 1 on break. Breach starts at 0 and becomes 1. The showcase has 0.16 Woe, 0.12 Fox and 0.15 cone vulnerability. Other teams must pass their active debuffs.
- Reduce Toughness by `100 × s`. The group that reaches zero also deals Quantum Break DMG of `6020.884 × 0.5 × (0.5 + max Toughness / 40) × M`, using [level 90 break damage][break]. The model uses the previous modifiers for that burst. The remaining groups use the broken state. This timing is inferred from the counters.

Keep fractional damage through the attack, then truncate the sum for the HUD. The last stack causes a **separate** [max HP True DMG event][exit]. Its [Skill03 parameter at index 3][exit-value] gives 10%, producing the Steam Wash exit displays of 1,935,799 and 2,322,959.

| Time | Phase | Stacks before | Toughness before | Break group | Calculated damage | Video counter |
|---|---:|---:|---:|---:|---:|---:|
| 0:47 | 1 | 2 | 460 | — | 292,835.777 | 292,835 |
| 1:09 | 1 | 1 | 265 or 270¹ | — | 301,877.056 | 301,877 |
| 1:22 | 1 | 0 | 45 or 50 | 4 | 351,549.382 | 351,549 |
| 1:51 | 2 | 4 | 840 | — | 348,443.968 | 348,443 |
| 2:32 | 2 | 3 | 740 | — | 356,206.683 | 356,206 |
| 2:41 | 2 | 2 | 610 | — | 361,229.616 | 361,229 |
| 2:45 | 2 | 1 | 490 | — | 366,252.548 | 366,252 |
| 2:52 | 2 | 0 | 360 | — | 371,275.481 | 371,275 |
| 2:59 | 2 | 0 | 210 | — | 371,275.481 | 371,275 |
| 3:03 | 2 | 0 | 90 | 5 | 394,414.491 | 394,414 |

¹ Assumes five of Evanescia's seven bounces on her second Ultimate reached King. The fourth-group break constrains the combined boss bounces from Yao Guang's Elation Skill, Aha's first Ultimate and Evanescia's second Ultimate to nine or ten. It cannot identify each target.

## Why the bars matter

The [template][template] and [difficulty IV record][king] give phase 1 HP of `32550 × 1.142857 × 236.53471 × 2.2 = 19,357,998.24665` with [elite group 92][elite]. Toughness is `(1200 + 240) / 3 = 480`. [Phase 2][phase] scales these by 1.2 and 1.75, giving 23,229,597.89598 HP and 840 Toughness.

In the [archived 1280×720 frames](../archive/legacy_solver/frames/phase2/video_1s/), the phase 2 white bar runs from about x=421 to 844. After the last [field lock][lock] disappears, the observed and inferred sequence is 740 → 640 → 620 → 610 → 510 → 490 → 390 → 360 → 260 → 210 → 110 → 90 → 0. The 490 is inferred between attacks. Disregard the targeting preview. The 20, 30 and 50 drops on Evanescia's Ultimates imply **0, 2 and 6** boss bounces at 20 AoE plus 5 per bounce.

**Phase carry is a hypothesis.** [Breaking][monster] removes the usual 10% reduction. [Normal recovery][recovery] restores it. King [silently dispels status][transition] on the phase change, then [resets Toughness][reset]. With phase 1 ending broken, using a 1.0 Toughness multiplier in phase 2 matches every Quantum-sensitive counter, including attacks before Steam Wash ends. The scripts alone do not prove whether silent dispel skips the restoration callback. The caller must opt in with `inherited_break=True`.

Run `python -B solver/test_pommy.py -v` from the project root.

[event]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/BattleEventConfig.json#L16301-L16327
[level]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/HardLevelGroup.json#L3174-L3184
[skill]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/BattleEventSkillConfig.json#L1780-L1833
[packets]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Activity/Avatar/Avatar_AvatarChange_W5_PamPart_00_Ability.json#L1228-L2434
[remove]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Activity/Avatar/Avatar_AvatarChange_W5_PamPart_00_Ability.json#L2449-L2455
[antibac]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterSkillConfig.json#L110103-L110147
[exit]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Pam_00_Ability.json#L10678-L10715
[exit-value]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Monster/Monster_W5_Pam_00_Config_IF.json#L395-L401
[break]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarBreakDamage.json#L537-L539
[template]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterTemplateConfig.json#L26916-L26945
[king]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterConfig.json#L175632-L175653
[elite]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/EliteGroup.json#L1605-L1614
[phase]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterSkillConfig.json#L110327-L110358
[lock]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Ranger_00_Ability_IF.json#L12017-L12174
[monster]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_Common_Ability.json#L12-L32
[recovery]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalModifier/GlobalModifier_Common_Specific.json#L52-L89
[transition]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Pam_00_Ability_IF.json#L8449-L8509
[reset]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalTaskListTemplate/GlobalTaskListTemplate.json#L19-L76
