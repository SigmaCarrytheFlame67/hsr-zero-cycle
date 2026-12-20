# Choosing a stage buff

Use the same team and inventory to compare one stage choice at a time.

```sh
python zero.py gear --stage training_buff.json --buff plain
python zero.py gear --stage training_buff.json --buff pace
python zero.py gear --stage training_buff.json --buff force
```

The [training stage](training_buff.json) is synthetic. Its three choices give a baseline, a faster opening and a crit boost. The solver searches builds and actions for the selected option. A stage with choices requires exactly one explicit ID, even if there is only one option. An unknown ID or a missing selection returns `UNSUPPORTED`. Stages without choices can omit both fields.

To save a selection in a stage file, add these fields alongside `name`, `deadline` and `phases`. The command-line flag overrides the saved selection.

```json
{
  "buffs": [
    {"id": "plain", "name": "No bonus", "speed": 0},
    {"id": "pace", "name": "Fast start", "speed": 12, "sp": 1},
    {"id": "force", "name": "Critical boost", "crit_rate": 0.10, "crit_dmg": 0.20}
  ],
  "selected_buff": "pace"
}
```

## Effect fields

Every option needs a unique string `id` and a readable `name`. Its numeric fields are nonnegative additions. Static bonuses affect all allies from battle start through all phases.

| Keys | Meaning |
|---|---|
| `hp`, `atk`, `defense`, `speed` | Flat points. Damage responds to a flat stat only when its formula references that stat. |
| `crit_rate`, `crit_dmg`, `err` | Fractional additions. For example, `err: 0.05` moves a multiplier of 1.19 to 1.24. CRIT Rate caps at 1. Explicit attack-specific crit values also receive the bonus. |
| `sp` | Integer added once to the party's opening Skill Points, capped at `max_sp`. |
| `dmg_bonus`, `elation` | Fractional additions to ordinary DMG Bonus and Elation respectively. |
| `def_ignore`, `res_pen` | Fractional additions to defense ignore and resistance penetration for ordinary and Elation hits. |

The last two rows require every attack to carry a damage formula. A fixed damage number gives insufficient information to reconstruct those modifiers. True damage skips these hit bonuses. For details see [DAMAGE.md](DAMAGE.md). If the gear report shows unbuffed equipment stats, the stage effect still applies when the battle begins.

Use optional text fields `source` and `notes` for provenance. For a trigger or effect missing from the engine, add `"unsupported": "Reason this effect needs encounter logic"`. Selecting it stops the simulation. The [4.7 King options](https://hsrtierlist.net/anomaly-arbitration/4-7) need such triggers. Their IDs come from [release group 1104](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/ChallengePeakBossConfig.json) and their parameters from [MazeBuff](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MazeBuff.json).

Python callers can inspect a choice with `buffs.select(stage)` or obtain a separate buffed team with `buffs.apply(team, stage)`. The engine calls `apply` itself, so pass it the original team to avoid counting a bonus twice.
