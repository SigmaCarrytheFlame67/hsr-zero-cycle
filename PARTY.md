# Fixed-investment party search

Run `python party.py --interactive --out report.json` or use explicit settings.

```sh
python party.py --buff 3033095 --castorice off --sw on --aha on --out report.json
python catalog.py
python zero.py gear --stage training_buff.json --interactive
```

The first command compares **the opening through the first SW enhanced basic**. It uses the [HoS benchmark](HOS.md), not a complete Asat fight. Use [hos_team.json](hos_team.json) to change the supported eidolons (SW E0, Yao E0–1, Pearl E0–2, Aha E0–1). The four characters and cones are level 80 with max traces. The specific cones below are fixed. No search over copies or superimpositions occurs.

| Slot | Cone | Allowed cavern set | Planar choice |
|---|---|---|---|
| Silver Wolf Lv.999 | S5 Today's Good Luck | Ever-Glorious Magical Girl | Punklorde Stage Zero |
| Yao Guang | S1 When She Decided to See | Diviner of Distant Reach | Lushaka, the Sunken Seas |
| Pearl | S1 Colors for Tomorrow | Dreamlit Actor or Eagle of Twilight Line | One of five support sets |
| Aeon Aha | S1 Upon the First Echo of "Aha" | Dreamlit Actor | God's Moment of Joy |

[The catalog](catalog.json) contains a curated shortlist, not usage statistics. It fixes Yao Guang and Aha to the reference sets. The shared support group contains Sprightly Vonwacq, Broken Keel, Lushaka, the Sunken Seas, City of Converging Stars and Penacony, Land of the Dreams. The commas in the last three names are part of their official names where applicable. See [release set definitions](https://github.com/Mar-7th/StarRailRes/blob/03907e798b46f9eb109a1f882055cdf49ce3d374/index_new/en/relic_sets.json) and [Pearl build options](https://hsr-navigator.github.io/star-rail-builds/en/pearl/).

For a new character, register set IDs and names and add an entry under `characters`. Reference a named group with `@support`. Set `gear_profile` on a general combat unit to filter its inventory by a catalog key. The optimizer intersects owner permissions with complete four-piece and two-piece groups **before** combining individual relics. Set effects in the general solver must still be provided independently. If no complete allowed allocation exists, the solver reports unsupported inputs. An excluded combination never becomes evidence that the entire game has no solution.

## Ten comparisons

[hos_pool.json](hos_pool.json) supplies hypothetical legal pieces with fixed substats, including nine high SPD rolls and SPD boots on SW. These produce combat SPD 179.432 / 211.772 / 172.872 / 172.620 on Dreamlit Actor. Eagle loses 5.94 Pearl SPD, puts her at 166.932 and advances her by 25% after her Ultimate. Vonwacq adds 5% ERR and advances her opening action by 40%. The model uses an enhanced basic on an early Pearl turn. It holds hit coverage, the add and the first boss sequence fixed. The clock includes the separate Big Help stage bonus of 12 SPD. Aha's S1 adds 12 to base SPD before percentage bonuses.

With Supreme Joy the ten builds produce six distinct timing and energy inputs. A sample run took 3.71 seconds. Dreamlit Actor plus any of the four non-Vonwacq options covers 640 of 2,048 combinations. The other six builds cover 448. Each number uses the best of the same 56 restricted prefixes. Tied opening scores say nothing about later damage, energy or the clear rate. Keel's team buff, Lushaka's first-slot buff, City kill buffs, Penacony's matching type requirement and the sets' damage effects are outside this opening objective.

## Pick one King buff

The three options come from the [release encounter table](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/ChallengePeakBossConfig.json). The party search applies only their effects relevant to this proxy.

- `3033095` Supreme Joy grants 30 Punchline for each character's first Ultimate. The opening precedes the final assist.
- `3033074` Finale's Kiss adds 45 Energy to Yao Guang and Pearl on the first ally turn. The model assumes special resources do not receive that refill.
- `3033008` Hammer and Anvil has damage and defensive effects outside the opening objective.

The latter two do not grant Supreme Joy's Punchline. A zero score means no tested prefix met the same 120 MMR and timing requirements. Damage, alternate objectives and later rotations could change the outcome. Use [BUFFS.md](BUFFS.md) to add static options for other encounters. The general fight engine blocks the unresolved Asat mechanics.

## Global settings

The [4.7 notes](https://www.hoyolab.com/article/47394097?reply=1) specify that an active party member overrides the off-team switch. Reports show requested and effective settings separately. An enabled off-team switch assumes the character is owned. In custom profiles use numeric `character_id` 1407, 1506 or 1511 for Castorice, SW Lv.999 or Aeon Aha. Global passives default off outside their party unless the team file says otherwise.

- [Castorice](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_Castorice_00_Ability.json) protects all allies lethally hit in one action once per battle. The general engine models 1 HP and one natural turn. Another lethal hit can kill. A heal or a new `shield` cancels the countdown. Shields here are nonstacking flat HP pools.
- [Silver Wolf](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_SilverWolf999_00_Ability.json) clears ordinary enemy control once per wave, leaving applied delays. Use `cc: true` on a stage attack for one lost turn and `new_wave: true` on a phase for a new trigger. The model grants immunity through each ally's next natural turn. Forced control, resistance rolls and named status variants need custom logic.
- [Aeon Aha](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_Nihilux_10_Ability.json) replaces the Instant's base SPD of 80 with Aha's base. In the fixed team that is 106. An optional general team block `"instant":{"participants":["D"],"aha_base":94,"energy":5,"damage":100}` models a scheduled Instant using sorted participant speeds. It uses static per-target damage and per-participant base energy supplied by the profile. This simple block has no Punchline, kill rewards or bonus Instants. The HoS opener uses its own resource model.

No deaths or control attacks occur in the modeled HoS opening, so Castorice and SW have no opportunity to trigger there.
