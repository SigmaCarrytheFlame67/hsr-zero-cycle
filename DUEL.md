# Which relics let Serval defeat all three targets with one Ultimate?

Run from this directory. The first command searches the eight combinations in the supplied example inventory. The second checks the unequipped baseline.

```sh
python zero.py gear --team duel.json --stage duel_stage.json --bases duel_bases.json --relics demo_relics.json
python zero.py fight --team duel.json --stage duel_stage.json
```

This is a constructed opening against three full-health, level 73 Antibaryons. It isolates one decision with real character and enemy parameters. The sample relics are synthetic. The result applies only to this opening and this inventory.

## Why the winner works

Use **Here Comes the Mechanical Fever** immediately at 100 Energy. All eight builds share the HP head, ATK hands and a Lightning DMG sphere. The search evaluates each combination of two bodies, two pairs of boots and two ropes. Each piece has a different set name within the six slots, so no set effect activates.

| Body | Boots | Rope | All three defeated |
|---|---|---|---:|
| CRIT Rate | ATK | Energy Regeneration Rate | **76.3953%** |
| CRIT Rate | SPD | ATK | 70.0795% |
| CRIT Rate | ATK | ATK | 68.5569% |
| CRIT Rate | SPD | Energy Regeneration Rate | 0% |

The winning build has 2,087.96 ATK, 91.416% CRIT Rate and 143.96% CRIT DMG. The Energy Regeneration Rate rope wins because its CRIT Rate substats are higher. Regeneration has no value in a single cast from full Energy.

Per-target damage before a critical hit is approximately

```text
2087.9621568 × 1.8 × (1 + 0.56 + 0.388803) × (1000 / 1930) × 0.80 × 0.90
= 2732.36
```

A critical hit deals about 6,665.87 against 6,188 HP. With other multipliers held fixed, the critical hit needs about 1,938.28 ATK. Each target must receive a critical hit, so the modeled probability is 0.91416³ = 76.3953%. The last row has the highest CRIT Rate at 92.064%, but even its critical hit deals only 5,347.85. Without relics the chance is also zero.

## Inputs and scope

* [E0 Serval](https://www.prydwen.gg/star-rail/characters/serval) is level 80 with all traces, including 18.7 percentage points of CRIT Rate. [Data Bank S5](https://www.prydwen.gg/star-rail/light-cones/data-bank) is level 80 and adds 56% Ultimate DMG. Combined base ATK is 652.68 + 370.44, HP is 917.28 + 740.88 and DEF is 374.85 + 264.60. Speed is 104. These pre-relic totals are the percentage scaling bases.
* Starting Energy is an explicit assumption. There is no technique, opening damage, Shock, ally effect, food or enemy debuff. The level 10 Ultimate deals 180% ATK in one Lightning hit to each enemy. E0 only extends existing Shock, so the talent adds nothing. The model treats the three critical rolls as independent and resolves the AoE together before any post-kill effects. Energy after the attack is outside the objective.
* [Antibaryon](https://honkai-star-rail.fandom.com/wiki/Antibaryon) has 20% Lightning RES and remains unbroken. With normal group 1 scaling, 55.8 × 110.894325 rounds to 6,188 HP and 83 × 1.1 gives 91.3 SPD. The first enemy action would occur at 109.529 AV. The exclusive deadline is the earliest natural turn among the supplied builds, 10000 / 145.132 = 68.902792 AV. No enemy actions fall inside the window.
* The profile omits regular turns, Shock and all post-cast interactions. The `opening_only` flag ends the objective at the first player turn even if a new inventory makes Serval faster. A new character, encounter or longer window needs its own profile.

## Reproduce the inputs

The [4.7 release tables](https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput) are a community extraction. In `AvatarPromotionConfig` 1103 and `EquipmentPromotionConfig` 20006 use promotion 6 and add 79 level increments. In `AvatarSkillTreeConfig` add nodes 1103201, 1103203, 1103205, 1103207 and 1103210. [Serval's attack script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Serval_00_Ability.json) contains one damage operation targeting AllEnemy under Skill03_Phase02. The [character binding](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Avatar/Avatar_Serval_00_Config.json) resolves hash −56289053 to Skill03 parameter 0, given by `AvatarSkillConfig` 110303 at level 10. Enemy inputs come from `MonsterTemplateConfig` and `MonsterConfig` 8011020 plus `HardLevelGroup` 1 at level 73.
