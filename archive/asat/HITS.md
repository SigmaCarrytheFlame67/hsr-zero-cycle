# Four-character damage model

> **Historical experiment.** After a tie-order correction, the seed-17 regression test returned `INCOMPLETE`. Earlier successful traces and timing figures are preserved for comparison. See [the results index](results/README.md).

`hits.damage` resolves **one hit on one enemy** for the E0 team in [showcase.json](showcase.json). The inputs are the [displayed builds](https://www.youtube.com/watch?v=I097o7uXkRw&t=510s), combat state, level-80 scaling and release skill coefficients. The calculation uses no observed attack totals, action times or phase checkpoints.

```python
from types import SimpleNamespace
import hits

s = SimpleNamespace(cb=(100, 120, 40, 100), mmr=180, god=3, points=40,
                    luck=2, zone=1, diviner=True, echo=True, punchline_total=100)
one = hits.damage(s, "sw_bounce")
box_total = sum(hits.damage(s, "sw_box", targets=2, resistance=r) for r in (0, .2))
sword = hits.damage(s, "sw_sword", total=box_total)
```

Use `mode="expected"` for mean hit damage with crit probability held fixed. `"high"` chooses a crit whenever possible. `"low"` retains guaranteed crits. `"sample"` draws a crit from `rng` or `s.rng`, a caller-supplied seeded generator. The default is `s.mode`, falling back to expected damage. Killing an enemy can change the remaining attack, so a trajectory of expected hits generally differs from the average outcome across whole simulations.

## Packet reference

Coefficients are fractions. ATK and DEF packets use the named character stat. Elation packets use [level scaling and the Punchline multiplier](DAMAGE.md). The host controls the number and order of calls, which targets are eligible, and the proc conditions.

| Packet | Basis and use |
|---|---|
| `sw_basic`, `sw_skill`, `sw_extra` | 1.00 and 1.60 ATK. Add 0.40 Elation on each enemy hit when holding Certified Banger. |
| `sw_bounce`, `sw_finisher` | 100 × 0.024 on random targets, then 1.00 divided across living enemies. Elation while holding Certified Banger, otherwise ATK. |
| `sw_box`, `sw_tech`, `sw_sword` | 0.90 Elation split across enemies. The technique uses 99 points. Pass `enhanced=False` for a normal SP-triggered box outside the enhanced basic. Sword hits one enemy for 20% of summed box damage. |
| `sw_instant` | Enhanced Elation Skill fires six 0.90 hits. The regular version gives MMR without direct damage. Set `enhanced` explicitly or use `s.god`. |
| `yg_basic`, `yg_adjacent` | 0.90 ATK on the main target and 0.30 per neighbor. |
| `yg_instant`, `yg_bounce` | 1.00 Physical Elation per enemy and five random 0.20 hits. |
| `yg_boon` | 0.20 Elation or 0.24 while ascended, against one enemy hit by the triggering attack. Repeat for an SP-spending attack. |
| `pearl_basic`, `pearl_eba`, `pearl_extra` | 0.90 DEF, or 1.00 DEF per enemy with her enhanced basic and another 0.15 Ice Elation while holding Banger. |
| `pearl_copy` | 0.60 Ice Elation using the designated archetype's stats. |
| `pearl_instant`, `pearl_proc` | No immediate damage. The next eligible attack gains 0.40 Elation per target in a four-Elation team. |
| `aha_basic`, `aha_skill`, `aha_extra` | 0.50 Quantum Elation for the basic or follow-up. The follow-up adds 0.20 Elation using the designated ally's stats and element. |
| `aha_ult`, `aha_bounce` | 2.00 Quantum Elation per enemy and five 0.60 random hits. |
| `aha_instant`, `aha_true` | 0.60 Quantum Elation per enemy. Split 20% of summed non-True Instant damage among living enemies. |

The [skill table](https://github.com/Mar-7th/StarRailRes/blob/03907e798b46f9eb109a1f882055cdf49ce3d374/index_new/en/character_skills.json) supplies level 6 basics and level 10 skills, talents and ultimates. Innate traces use level 1 at E0. [Aha E2](https://www.prydwen.gg/star-rail/characters/aha) changes those values. The [release scaling table](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/ElationBasicLevelDamage.json) gives 7,535.107 for level 80.

## Inputs and assumptions

- Unit order is Silver Wolf, Yao Guang, Pearl, Aha, indexed 0 through 3. Supply tuples `s.speed`, `s.atk`, `s.defense`, `s.cr` and `s.cd` after flat event bonuses. CR and CD are fractions. Defaults use the displayed numbers plus 12 SPD, 300 ATK, 240 DEF and 0.30 CD. Rounded menus leave hidden decimals uncertain. Optional `s.dmg_bonus` contains each unit's ordinary damage bonus and defaults to zeros.
- `points` overrides the effective resource. Otherwise Instant skills read `s.points` and outside attacks read `s.cb[unit]`. A fixed-count Instant must pass its count before consumption. Supply `targets` for split attacks. Use `total` for the summed source damage of True hits, which bypass defense, resistance, crit and vulnerability.
- For `yg_boon` and `pearl_proc`, supply the triggering ally as `actor`. Great Boon uses that ally's crit and element, the higher of their Elation and Yao Guang's, and Yao Guang's Banger. See [Yao Guang's release script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_YaoGuang_00_Ability.json). The working assumption for Pearl's proc is the attacking unit's Banger. For `pearl_copy` and `aha_extra`, `actor` defaults to `s.archetype` and `s.owner` respectively. See the release scripts for [Pearl](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Pearl_00_Ability.json) and [Aha](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json).
- `hits.element(s, skill, actor)` gives the element for enemy lookup. Supply `resistance`, `broken`, `enemy_level`, `reduction` and extra `vulnerability` per target. Defaults assume level 100, zero Imaginary RES, 20% other team-element RES, `s.broken` or false, and no extra modifiers. Woe's Whisper and Pearl's cone add 16% and 22% vulnerability when `s.woe` and `s.pearldebuff` are active. `s.respen` adds 20% penetration. Target HP, shields, suppression and weakness breaks belong to the encounter.

## Buff accounting

The [trace data](https://github.com/Mar-7th/StarRailRes/blob/03907e798b46f9eb109a1f882055cdf49ce3d374/index_new/en/character_skill_trees.json), [cone data](https://github.com/Mar-7th/StarRailRes/blob/03907e798b46f9eb109a1f882055cdf49ce3d374/index_new/en/light_cone_ranks.json) and [set data](https://github.com/Mar-7th/StarRailRes/blob/03907e798b46f9eb109a1f882055cdf49ce3d374/index_new/en/relic_sets.json) are pinned. Switching gear can change these rules even if the menu stats match.

- `s.luck` counts up to two S5 stacks. [Silver Wolf](https://www.prydwen.gg/star-rail/characters/silver-wolf-lv-999) spends MMR on crit rate in whole points until capped, then gains 0.8 percentage points of CD per remaining MMR. Her enhanced basic gains 15% original damage per 60 MMR up to two stacks. Magical Girl ignores 10–20% DEF from `s.punchline_total`. Punklorde uses current Elation or the optional high-water mark `s.peak_elation`. Lushaka assumes Silver Wolf in slot one.
- `s.diviner` activates 10% team Elation. The model adds Yao Guang's conditional 18% CR at 160 pre-entry SPD and her 60% CD trace in combat. This matches legal roll increments for her displayed stats. Her active `s.zone` shares 20% of her Elation with all allies once, without recursive self-scaling. Speed and defense conversions use complete increments.
- `s.fortune` enables 10% CR and 30% CD, `s.certified` grants 40% CD, and `s.city` grants 12% CD after the first kill. `s.echo` activates Aha's S1 team DEF ignore. `s.owner` gains another 20% Elation. The damage model accepts per-recipient timers for both `s.certified` and `s.respen`.
- The [Dreamlit Actor release script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip46.json) refreshes the 16% Elation and 12% CD effects separately by caster. Aha uses `s.dreamlit` and `s.dreamcd`. Pearl uses `s.pearl_lit` and `s.pearl_cd`. These effects can overlap. Equipping Eagle on Pearl (`s.pearl_eagle=True`) disables both of her Dreamlit contributions. She still benefits from Aha's active bonuses.
- `s.ascend` enables Aha's own 12% CR and 30% DEF ignore, Silver Wolf's 40% CD and Great Boon's higher coefficient. Resources and durations are supplied by the caller. Every packet uses current values, with no implicit snapshots or simulated buff expiry. Multi-hit animations represented by a single listed coefficient use one crit roll in sampled mode.
