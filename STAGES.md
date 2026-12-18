# Encounter clocks and replay checks

Run these commands from this directory with Python 3.12 or later.

```sh
python stages.py asat.json
python stages.py asat.json --compile
python -m unittest test_stages
```

The first command checks visible countdown labels. The second prints normalized stage JSON with all timers expressed in phase-relative AV. Either command validates the input. A nonempty `unsupported` list means a timing reference only. The combat engine must reject it for clear estimates.

## Add an encounter

Record the game version, exact difficulty, source URL and level-scaled HP. Use one entry per successive phase. For a simultaneous group, give the first enemy's HP in `hp` and the remaining HP values in `adds`. The default objective is `boss`. Use `all` to require every target. The following data are illustrative.

```json
{
  "name": "Example",
  "deadline": 150,
  "phases": [{
    "hp": 5000, "adds": [750, 750], "objective": "all",
    "enemy_level": 80, "resistance": 0.2, "broken": false,
    "speed_scale": 1.25, "film_start": 0,
    "events": [
      {"name": "Swipe", "speed": 100, "gauge": 0.5, "repeat_gauge": 1,
       "target": "blast", "hit_energy": 5, "damage": 300,
       "delay": [0.05, 0.1], "film": {"time": "0:27", "remaining": 110}},
      {"name": "Pulse", "at": 10, "after": "Swipe", "repeat": 80,
       "target": "aoe", "hit_energy": 5, "damage": 100, "delay": []}
    ]
  }]
}
```

* `stages.load(path)` reads JSON and `validate(stage)` checks the schema. Each event needs a unique name within its phase. Use `metadata`, `notes` or `source` for provenance and mark all unsupported mechanics. Text and annotations never execute.
* `stages.events(phase)` produces tuples of first offset, interval (0 for once), and move data. The engine should add each offset to the actual phase entry time, discard obsolete events at phase changes, and preserve declaration order for ties. Use `at` for a fixed AV offset or `speed` for 10000 × gauge / (speed × speed_scale × scale). The gauge, phase speed scale and move scale each default to 1. If the source already reports effective SPD, leave both scales at 1.
* An optional `after` refers to the first occurrence of an earlier declared event. For further occurrences of this move set `repeat` in AV or `repeat_gauge` in units of its own full gauge. Example Swipe fires at 40 and 120, Pulse at 50 and 130. State-dependent AI and speed changes within a phase require extra logic.
* Targets are `single`, `blast`, `aoe` and `none`. The last is a marker with zero effects. Optional `lock` sets a zero-based target slot for single or blast. Provide per-target hit energy and damage. Delay choices are nonnegative gauge fractions with equal weights. An empty list means no delay. Model multiple attacks as separate events when each triggers a delay roll.
* Enter a video timestamp and its visible remaining AV for each observation. Omit `remaining` for obscured labels. `film_start` is the inferred absolute AV of phase entry. Only `checks(stage)` uses it, to compare the first occurrence against the ceiling of deadline minus elapsed AV. The label constrains a one-AV interval, not the exact time. Keep the film calibration separate from simulation.

## Asat Pramad, King in Check, version 4.7

The generic stage file `asat.json` is a timing reference. The [separate encounter model](KING.md) derives phase starts from damage, tracks add deaths, handles Hazard and Himeko effects, and implements an approximation of Voracity. That model uses no video timestamps or measured party damage.

[Replay](https://www.youtube.com/watch?v=I097o7uXkRw) phase boundaries are fitted at 0, 125.856 and 231.656 AV. Thirteen of thirteen scored labels match, including two attacks at the same time. Four entries are unscored. Phase-entry labels would reuse the calibration data, the first purple spawn is bounded between two actions and the late stage animation has an obscured timer. The check tests clocks conditional on these phase starts and the filmed script. It cannot establish that a given team earned the transitions.

| Phase | Event | Relative timing | Elapsed AV |
|---|---|---|---|
| 1 | Ensemble / boss / spawn | 167 / 140 / 115 base SPD | 45.364 / 54.113 / 65.876 |
| 2 | New spawn / stage attack | 115 × 1.15 / 95 | 183.140 / 205.601 |
| 2 | New Ensemble | Spawn plus one 167 SPD turn | 228.503 |
| 3 | Dice / face | Half gauge at 140 / 140 × 1.35 | 258.712 / 271.739 |
| 3 | Spawn / stage attack | 115 × 1.30 / 95 × 1.35 | 282.330 / 290.726 |
| 3 | Boss event 20050 | Full gauge at 120 | 294.787 |

All listed speeds also receive the level multiplier 1.32. The last row predicts [the boss action](https://www.youtube.com/watch?v=I097o7uXkRw&t=431s). The assist depends on charge. With 30 initial, an inferred 0.8 per AV and 2 per eligible attack, 63.131 AV yields 98.505 for nine attacks or 100.505 for ten. The rate conversion and actual attack count need independent verification. The stage never schedules the assist by fiat.

### Evidence and replication

[Pinned release data](https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25) are a community extraction. Use the following lookups under `ExcelOutput`.

* `ChallengePeakConfig` 1104 → `StageConfig` 30511021, normal mode, hard level group 3 at level 100. `StageInfiniteGroup` → `StageInfiniteWaveConfig` and `StageInfiniteMonsterGroup` 305110211 → `InfiniteEliteGroup` 369.
* `MonsterTemplateConfig` 8015030 × `MonsterConfig` 801503006 × `HardLevelGroup` × `InfiniteEliteGroup` gives 14880 × 0.375 × 484.69086 × 6.2. [Phase bindings](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Monster/Monster_W5_AsatPramad_00_Config.json) map phases 2 and 3 to SkillP01 indices 0 and 2. The encounter overrides `MonsterSkillConfig` 801503011 with 1.2 and 1.65. Rounding each estimate gives 16,768,365 + 20,122,038 + 27,667,802 = 64,558,205 raw HP.
* [Corrosion level 4](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalModifier/GlobalModifier_Common_Gluttony.json) uses the fifth parameter of `MazeBuff` 3034004 for a multiphase enemy. The initial Voracity pool is 65% of the final phase's nominal HP before Elation Debt. Its actual damage requirement depends on debt, suppression and refills.
* [Transition script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_AsatPramad_00_Ability.json) and `BattleEventConfig` 20045, 20046, 20050, 20051 supply event clocks. SkillP04 indices 2 and 3 govern spawn speed, Skill08 index 1 affects the stage attack, and SkillP01 index 5 affects face speed.
* [Stage logic](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEventAbility_ChallengePeakBattle.json) BaseAbility_0009 and `MazeBuff` 3033025 give each attacked target a 50/50 roll for 5% or 10% delay per attack. Plugins_0031 and buff 3033095 add 2% per eligible Elation attack after event 60061 exists. Its [charge callbacks](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/Avatar_MissionBattleEvent60044_Ability.json) use parameters 8 for delay conversion, 0 for minion death and 0.30 for starting charge.
