# Building a relic inventory

Use [demo_relics.json](demo_relics.json) as a template. It contains nine synthetic five-star +15 items. The two bodies, two pairs of boots and two ropes give eight combinations for one DPS. Each combination mixes six sets, so none activates a set bonus.

```python
import rolls

piece = {
    "id": "feet-spd",
    "slot": "feet",
    "set": "Thief of Shooting Meteor",
    "main": "speed",
    "subs": {"atk_pct": [1, 1], "crit_rate": [2, 0], "crit_dmg": [0, 2], "effect_res": [2, 0]},
}
print(rolls.stats(piece))
# {'speed': 25.032, 'atk_pct': 0.07776, 'crit_rate': 0.05832,
#  'crit_dmg': 0.11664, 'effect_res': 0.07776}
```

Use a unique string ID for each physical piece. Every substat list includes its initial roll. Tiers 0, 1 and 2 mean low, medium and high. For instance, `[2, 0]` on CRIT Rate means 3.24% + 2.592% = 5.832%. The order within a list has no effect. There must be four distinct substats, each with one to six rolls, and eight or nine rolls in total. These counts follow from three or four substats at drop and five enhancements by +15. A substat cannot repeat the main stat. Flat ATK and ATK% are distinct. See the [relic rules](https://www.prydwen.gg/star-rail/guides/relic-stats/).

## Accepted main stats

| Slot | Main stat keys |
|---|---|
| `head` | `hp` |
| `hands` | `atk` |
| `body` | `hp_pct`, `atk_pct`, `defense_pct`, `crit_rate`, `crit_dmg`, `healing_bonus`, `ehr` |
| `feet` | `hp_pct`, `atk_pct`, `defense_pct`, `speed` |
| `sphere` | `hp_pct`, `atk_pct`, `defense_pct`, `dmg_bonus` |
| `rope` | `hp_pct`, `atk_pct`, `defense_pct`, `break_effect`, `err` |

## Accepted substats and units

- Flat numbers use `hp`, `atk`, `defense` and `speed`.
- Fractions use `hp_pct`, `atk_pct`, `defense_pct`, `crit_rate`, `crit_dmg`, `ehr` (Effect Hit Rate), `effect_res` and `break_effect`.
- The main-only keys `err`, `healing_bonus` and `dmg_bonus` also use fractions. An ERR rope adds 0.194394 to the character's energy regeneration multiplier. A damage sphere assumes the relevant element matches and adds 0.388803 to ordinary DMG Bonus.

`stats` returns a sparse dictionary with the main stat and the four substat totals. Combine flat stats and fractions separately. For example, multiply base ATK including the Light Cone by one plus all ATK% bonuses, then add flat ATK. Preserve full precision through speed and energy checks. Rounded in-game displays can correspond to multiple tier choices. Use separate scenarios for uncertain rolls.

## Data and limits

The constants follow the StarRailRes [main affix table](https://github.com/Mar-7th/StarRailRes/blob/03907e798b46f9eb109a1f882055cdf49ce3d374/index_new/en/relic_main_affixes.json) for groups 51–56 and [sub-affix table](https://github.com/Mar-7th/StarRailRes/blob/03907e798b46f9eb109a1f882055cdf49ce3d374/index_new/en/relic_sub_affixes.json) for group 5. Main stats use base + 15 × step. Each substat roll uses base + tier × step. The [wiki tables](https://honkai-star-rail.fandom.com/wiki/Relic/Stats) provide a second reference for availability and values. Minor differences in reported flat HP, ATK and DEF substats reflect source precision. This module uses the pinned coefficients consistently.

Validation checks the slot, stat choices, tiers and roll counts on an individual item. Invalid inputs raise `ValueError`. The optional `rarity` and `level` fields must equal 5 and 15 if present. The set field is a nonempty name. Set membership, set effects, character passives, elemental matching and duplicate IDs across an inventory are outside this function. No farming probabilities or ownership assumptions are inferred from a legal roll list.
