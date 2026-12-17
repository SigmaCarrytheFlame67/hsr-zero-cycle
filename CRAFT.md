# Trying hypothetical relics

Run this in the project directory to generate nine legal five-star +15 pieces for an ATK-scaling DPS. A search over this inventory compares eight six-piece builds. Supply the generated JSON wherever you would normally use `demo_relics.json`.

```sh
python craft.py -o generated.json
python zero.py gear --relics generated.json
python craft.py --style support --lines 4 --tier 1 --speed-rolls 2 -o support.json
```

With no output path, the command prints JSON. Python callers can use `craft.generate({"style": "hp", "lines": 4})`. Generation is deterministic and offline.

## Choosing a roll budget

| Option | Default | Effect |
|---|---|---|
| `--style` | `atk` | Use `atk`, `hp` or `defense` for a crit DPS with that scaling stat. Use `support` for HP, DEF and Effect RES. |
| `--lines` | 3 | Starting with three or four substats yields eight or nine total rolls per piece. |
| `--tier` | 1 | Set every substat roll to low (0), medium (1) or high (2). |
| `--speed-rolls` | 1 | Number of SPD rolls per eligible piece, including the first. Range 0–5 for three starting lines or 0–6 for four. SPD boots cannot roll SPD substats. |

The default DPS pool compares CRIT Rate and CRIT DMG bodies, scaling-stat and SPD boots, and scaling-stat and ERR ropes. It assumes a matching damage sphere. At base 100 SPD, one medium SPD roll per eligible piece gives 113.8 SPD on ATK boots or 136.532 SPD on SPD boots, before other modifiers. With no advance or delay, only the second reaches two turns before 150 AV.

## Custom candidates

Save a template such as the following to `template.json`. Then run `python craft.py --template template.json -o trial.json`. Explicit command flags override template settings.

```json
{
  "style": "atk",
  "lines": 3,
  "tier": 1,
  "speed_rolls": 2,
  "mains": {"sphere": ["dmg_bonus", "atk_pct"]},
  "priority": ["crit_dmg", "crit_rate", "atk_pct", "atk", "effect_res"]
}
```

The example adds an ATK sphere to give 16 builds. Each list under `mains` replaces that slot's choices. The generator reserves SPD first, skips the main stat, and fills the other substats from `priority`. Remaining upgrades alternate between the first two eligible non-SPD priorities. Five distinct non-SPD entries are enough for every main stat. See [ROLLS.md](ROLLS.md) for stat keys and the data sources used by `rolls.stats`.

**Scope.** These are examples of possible items under a fixed budget. The search covers only the supplied pieces. It does not enumerate every legal roll distribution, estimate drop rates or prove a minimum roll cost. Even medium-tier pieces can be rare when most rolls go to useful stats. The generator uses the six mixed sets from [demo_relics.json](demo_relics.json), so set bonuses stay inactive. Compare several budgets and priorities separately. If combining pools, assign distinct IDs to separate physical items and check that a shared inventory has enough pieces for every optimized unit.
