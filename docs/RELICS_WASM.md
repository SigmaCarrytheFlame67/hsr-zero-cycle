# Auto SPD and equippable relics

The [Rust relic planner](../solver/engine/relics) constructs six five-star +15 pieces per unit. It rebuilds the panel from those pieces, character stats, the selected Light Cone and unconditional relic-set bonuses. The solver can then simulate that panel. Conditional effects such as Eagle's action advance stay in the combat engine.

All 99 characters, 172 Light Cones, 34 cavern sets and 30 planar sets in the local 4.7 roster have static data. Combat support is narrower. Use an encounter's supported team, cones and set combinations when passing the generated panels into a fight.

## What a speed target means

A four-line piece has nine total rolls at +15. At least three rolls go to the other lines, leaving at most six on SPD. A three-line piece has eight rolls and can put at most five on SPD. A substat cannot repeat the piece's main stat. SPD boots therefore contribute their 25.032 main stat and zero SPD substat rolls.

| Initial lines | Total rolls on six pieces | Max SPD rolls with SPD boots | Max SPD rolls with other boots |
| --- | ---: | ---: | ---: |
| 3 | 48 | 25 | 30 |
| 4 | 54 | 30 | 36 |

The `max_subs` budget counts useful rolls, including SPD, across one character's six pieces. A budget of 40 never permits 40 SPD rolls. Filler rolls occupy the remaining lines and upgrades, and their stats affect the final panel. For example, a four-line build with 40 useful rolls still has 14 filler rolls.

The planner evaluates allowed boots and all discrete SPD roll totals under that budget. SPD rolls add 2.0, 2.3 or 2.6. It chooses the closest attainable total, breaking ties by fewer SPD rolls, a tier sum closer to medium and then higher speed. It allocates useful upgrades across pieces using a bounded knapsack and picks stats by the character's priorities and the requested panel. It checks all six pieces before returning any build.

The resulting build is an equippable suggestion. The planner does not know which pieces an account owns, estimate drop probability or prove global damage optimality. A desired CRIT or ATK panel is a preference. A particular speed target may change several other stats.

## Choosing a speed by turn number

The [breakpoint planner](../solver/engine/relics/src/pace.rs) uses the [action gauge formula](https://hsr.keqingmains.com/misc/speed-guide/) to propose panel speeds. The combat engine independently applies the actual advances, delays, buffs and resource gates.

```text
advance = 4,000 for an eligible opening Vonwacq + 2,500 per full Eagle trigger
estimated AV = max(0, 10,000 × turns − advance) / (panel SPD + flat bonus)
```

The model counts Vonwacq only for set 308 with entry enabled and adjusted SPD of at least 120. Eagle requires set 110. The estimate assumes each advance lands before the deadline and can be fully used. With speed changes or an early Ultimate that pushes the gauge below zero, a constant-speed estimate can miss the actual turn order. See [KQM's relic notes](https://hsr.keqingmains.com/misc/relics-overview/).

Pass the same unit as a build request to `{"op":"breakpoints","unit":…,"max_subs":40,"turns":2,"deadline":150,"bonus":0,"eagle":0,"entry":true}`. The planner visits every boot and SPD total permitted by the locks, tier choices, line count and useful roll budget. It retains the lowest speed strictly inside the deadline, the least expensive qualifying speed in SPD rolls, and the fastest speed outside it. Equal panels collapse. An unreachable goal returns only the fastest build, marked with `meets: false`. This is a result about the speed estimate only.

For a team, `variants` accepts `gear.mode = "pace"` and a `gear.pace` object with `deadline`, `entry`, `slower` and four `slots`. Each slot has `turns`, `bonus` and `eagle`. The planner tries the two main objectives together and one cheaper slot at a time. With `compare_eagle`, it also tries all set substitutions for those two objectives. With `slower` it varies one failing neighbor at a time. The combat search receives generated panels without any assumed speed adjustment or free advances.

## Request a build

```json
{
  "op": "build",
  "max_subs": 40,
  "grid": true,
  "units": [
    {
      "char_id": "1505",
      "cone_id": "23058",
      "eidolon": 1,
      "superimposition": 1,
      "cavern_id": "110",
      "planar_id": "325",
      "spd_target": 111,
      "cr": 70.356,
      "cd": 277.184,
      "atk": 3206,
      "hp": 2821,
      "defense": 1020,
      "dmg_bonus": 0,
      "err": 140.23940078
    }
  ]
}
```

Each request accepts one to four records. `op` can be `build` or `tune`. Both construct legal gear. The host may change `spd_target` for another simulation. If omitted, the target comes from `spd` or the roster default.

| Setting | Values |
| --- | --- |
| `max_subs` | 0–54 useful rolls. Default 40, with per-unit overrides. |
| `initial_substats` | 3 or 4 per unit. Default 4. |
| `substat_tier` | 0 low, 1 medium, 2 high for useful non-SPD rolls. Default 1. |
| `speed_tier` | −1 permits mixed individual tiers. Use 0, 1 or 2 to lock quality. Default −1. |
| `relic_mains` | Per-unit object with optional `body`, `feet`, `sphere` and `rope` locks. `boots` and `orb` are aliases. Examples include `cr`, `cd`, `atk`, `SPD`, `element`, `err` and `be` when legal on that slot. |
| `grid` | Include all distinct attainable speed totals in ascending order. Default off. |
| `compact` | Omit piece details during repeated trials. All piece checks still run. Default off. |

Supply CRIT Rate, CRIT DMG, ERR, DMG bonus, Effect Hit Rate, Effect RES, Break Effect and healing in **percentage points**. A 70% CRIT Rate is `70`, a 119.44% ERR is `119.44`. The original small-ratio convention for CRIT, ERR and DMG bonus is also accepted.

## Use the response

- `units` contains solver-ready panels in percentage points with the original set and cone IDs. `generated` is true and `auto_spd` is false so the host can pass the fixed panel directly to combat.
- `builds` contains the actual speed, target, delta, speed range, roll counts, budget and optional `speed_grid`. Detailed mode includes six `pieces` with main stat, substat tiers and values. The diagnostic `panel` uses fractional ratios to match [the Python reports](../solver/relic_builds.py).
- `notes` calls out mismatched Light Cone Paths, Broken Keel below 30% Effect RES and Vonwacq below 120 SPD before combat. A Path mismatch keeps base stats and disables the cone passive.

For a speed sweep, request `grid: true` once. Sample selected values with `compact: true` and the original preferences. Request the selected target again with compact mode off to display the exact pieces. Reusing a generated panel as new preferences can alter the allocation.

## A counterintuitive speed breakpoint

An Evanescia example illustrates why nearby speeds deserve a second look. Start with the [Evanescia preset](../solver/engine/pompom/src/data.json), 40 useful rolls, four starting lines and medium quality. Change only Yao Guang's requested speed. These are two separate builds generated from those preferences.

| Yao Guang target | Equipped SPD | SPD rolls | ATK% rolls | CRIT DMG rolls | CRIT DMG |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 177.0 | 176.992 | 16 | 4 | 10 | 108.320% |
| 176.9 | 176.892 | 14 | 5 | 11 | 114.152% |

Choosing the slightly slower point frees two useful rolls. With seed 21, width 48 and the Banana buff, the second team found a 0 AV route from scratch against King Pom-Pom. Replaying that route on seeds 1001–2000 succeeded 11 times. The first build ran out of search budget. This is one simulated example, and its result can change as combat mechanics are refined.

## Character set lists

[preferred_sets.json](../solver/engine/preferred_sets.json) maps character IDs to cavern and planar choices for the featured and custom teams. These are editable suggestions, without usage statistics. The shared support list contains Sprightly Vonwacq, Broken Keel, Lushaka, Converging Stars and Penacony. Pearl compares two caverns against those five planars. Silver Wolf LV.999 has one recommended pair. A manually selected off-list pair remains available.

Use **Compare investment → Test sets** to compare the pairs at the requested speed. Each row gets fresh legal pieces. A different set can change the rolls left for other stats. Check the [custom team model](../solver/engine/party/README.md) for conditional effects that are still missing. When changing the JSON, run `node browser/check-beta.cjs` after the build. It verifies that every listed choice can be equipped, shared and rebuilt.

### Team search example

[Auto sets](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?example=sets) rebuilds the current choices first. It interleaves single-character changes across the active slots and then samples up to eight joint changes, alternating between halves of each list. All candidates use the same targets, main stat locks, useful roll cap, tier settings and planning seed range. The worker starts with the first seed and checks the candidates in order. Strict 0 AV stops at the first clear. The repeatability goal ranks all successes on another 128 seeds. The final replay seeds never choose the plan.

The Evanescia example has 39 team builds, including the starting one. Every selected character has 40 useful rolls and six four-line pieces. The starting combination alone misses on seeds 1–32. A Yao Guang change from Diviner to Eagle still reaches 177 SPD with 26 SPD rolls. The other three use 1, 15 and 12 SPD rolls.

| Goal | Planning searches | First seed of chosen route | 500 fresh trials | Next 10,000 |
| --- | ---: | ---: | ---: | ---: |
| Strict 0 AV | 524 | 14 | 6 on seeds 33–532 | 84 on 533–10,532 |
| Repeatable 0 AV | 1,248 | 17 | 8 on seeds 161–660 | 224 on 661–10,660 |

On a shared set of 10,000 more seeds (10,661–20,660), the first route won 66 times and the repeatability choice won 215 times, including 11 wins in common. The two paths use identical six-piece builds. These are simulated counts and neither result proves the best combination. A checked slot always gets rebuilt. An unchecked slot keeps its original manual panel. Use **Keep these sets** before retuning speed to apply the gear choices to the editable setup.

## Relics that depend on combat

The six-piece panel includes always-on properties. Conditional effects run during the search and replay, so a fixed panel must exclude those bonuses. Changing a fixed panel's set keeps its other numbers unchanged. Use **Build relics** to recalculate them.

* [City of Converging Stars](https://www.prydwen.gg/star-rail/relic-sets/city-of-converging-stars) checks for a follow-up **before** its first hit. The wearer gets 24% of base ATK for two turns. Another follow-up refreshes the bonus. An enemy defeat separately unlocks 12% party CRIT DMG for the battle, once even with multiple wearers. The model counts full normal turns after the grant. An extra turn does not consume one. Master Fox’s ordinary damage uses this ATK boost, while its Elation damage uses the Elation formula. Aha’s extra Emanator packet borrows the ally’s stats without starting a second attack. [Equip41 pre-attack and death callbacks](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip41.json#L1204-L1365)
* [Punklorde Stage Zero](https://www.prydwen.gg/star-rail/relic-sets/punklorde-stage-zero) adds 8% Elation. The wearer gains 20% CRIT DMG at 40% Elation and a total of 32% at 80%. Each search branch remembers the highest tier per wearer, including after a buff expires. A lower tier can push Evanescia over the second threshold through her talent. The model checks entry, hits and action boundaries. An effect that starts and ends entirely between those checks may need another listener. [Equip41 activation flags](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip41.json#L700-L1144)
* [God's Moment of Joy](https://amphoreus.info/en/relic-set/329) checks at least 40% Elation for 40% action advance at battle entry. Later increases cannot grant it. The 6% SPD belongs to the equipment panel. [Equip47 entry check](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip47.json#L415-L494)
* Lushaka buffs the leader by 12% of that character's base ATK per other wearer. Penacony gives 10% DMG to other allies of the wearer's element. [Relic ability data](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/RelicAbility.json)
* The [custom party table](../solver/engine/party/README.md) documents the supported conditional cavern and planar bonuses. The featured teams have separate combat models.

## Verify or update the planner

Run from the repository root with Python 3.12, Node and Rust.

```sh
python tools/relics_data.py --check
rustup target add wasm32-unknown-unknown
cargo test --manifest-path solver/engine/relics/Cargo.toml --release --test contracts
cargo build --manifest-path solver/engine/relics/Cargo.toml --target wasm32-unknown-unknown --release --example relics_wasm
python tools/relics_parity.py --samples 1000
```

The parity script checks the four preset teams, all roster characters and cones, starting-line limits, both boot types, quality locks, varied budgets, invalid requests and mixed planars. It reconstructs the returned pieces in Python, validates them and compares every report field and speed grid. Pass `--wasm path/to/hsr_engine.wasm` to test the integrated site build. The native runner is the `relics_cli` release example.

Add `--pipeline` when checking the combined Wasm to build both Yao Guang variants, search the resulting teams and verify the winning plan on 1,000 trials.

After updating the roster, run `python tools/relics_data.py` to regenerate [the embedded data](../solver/engine/relics/data.json). Recheck the parity tests before publishing.
