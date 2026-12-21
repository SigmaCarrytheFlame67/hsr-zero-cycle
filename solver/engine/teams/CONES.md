# Light Cones for the three featured teams

The King Pom-Pom and Floor 12 simulators share the same slot rules. [cones.json](cones.json) lists the available IDs, names, S1–S5 coefficients, static properties and level 80 base stats. Each character's first ID is the preset choice. Other same-Path cones outside this list return an error.

| Slot | Available Light Cones |
|---|---|
| Silver Wolf LV.999 | 23057, Elation pool |
| Yao Guang | 23054, Elation pool |
| Sparxie | 23053, Elation pool |
| Pearl | 23055, 24006, 21064, 21065, 22007, 22009, 20024 |
| Himeko • Nova | 23060, 21013, 21034, 20006 |
| March 7th (Hunt) | 21010, 21003, 20000 |
| Tribbie or Tingyun | 21018, 20012, 21004, 20005, 21046, 21011 |
| Aventurine • Waveflair | 23064, Elation pool |
| Robin • Summeretto | 23063, 20021, 21052, 21057 |
| The Dahlia | 23050, 21015, 21061, 21044 |
| Aeon ★ Aha | 23065, 24006, Elation pool |

The Elation pool contains 21064 Mushy Shroomy's Adventures, 21065 Today's Good Luck, 21066 A Little Getaway, 22007 Tomorrow, Together, 22009 See You at the World's End!, 20023 Sneering and 20024 Lingering Tear. Pearl's Elation Skill targets allies. Her list excludes attack bonuses that would have no effect on that cast.

## Request and panel rules

To obtain the same catalog directly from the browser engine, send `{"op":"cones","team":"silver-wolf","stage":"pompom"}`. The response's `supported` keys are character IDs. A selected Light Cone ID is a string. The superimposition is an integer from 1 to 5.

* **Build Relics** starts from full preset records. Change `units[i].cone_id` and `units[i].superimposition` before the `build` or `tune` request. Pass all four returned `units` unchanged to search, replay and verification. They include `generated: true`, final sheet stats and the new Light Cone. The combat engine calculates conditional bonuses, Elation, and effects scaling from the character plus Light Cone base stats.
* **Fixed panels** use final level 80 values including static gear properties. When switching cones or ranks manually, update those stats as well. Changing the ID alone keeps the entered values fixed while changing combat effects and underlying bases. Supply displayed percentages with `percent_points: true`. For example, 19.4% additional Energy Regeneration is `"err":119.4`. If Break Effect is omitted, the model uses trace and unconditional cone values.
* This list applies to the featured `silver-wolf`, `nova` and `waveflair` teams. Other party builders have their own compatibility lists. The Python simulator remains a reference for the original preset cones.

## Trigger details

* Yao Guang's signature grants fixed Energy at wave entry. Pearl's signature heals each living ally once and grants fixed Energy on her friendly Elation Skill. Its vulnerability has an enemy turn counter. Silver Wolf's signature cooldown counts Basics. Sparxie's signature raises the SP cap, tracks real and virtual SP use, and unlocks the party Elation buff after four points in one turn.
* Today's Good Luck ramps before Elation Skills. A Little Getaway applies during an actual Elation Skill. Sneering requires an Instant. Tomorrow, Together and Elation Brimming With Blessings track source and recipient separately. See You at the World's End! checks who is in the party. The off-team Aha switch does not count as a party member.
* Dance! Dance! Dance! advances allies on the wearer's Ultimate boundary, before immediate follow-up advances. Meshing Cogs and Memories of the Past track one charge per wearer per turn. Only Cogs triggers on an incoming hit. Both use Energy Regeneration Rate. Make the World Clamor applies its Energy on wave 1 only. The Hunt choices depend on same-target stacks, enemy count or opening turns.
* Summer Rides the Surf restores one SP at the start of each wave, up to the party cap. The King changing HP bars does not trigger a second grant. Rise and Sing gates Robin's wave 1 advance, SPD aura and Ultimate SP. Shadowburn grants SP and Energy on the first summon only. The other Remembrance choices track the Songbirds. The Dahlia's Resolution checks on a hit until Ensnared. Holiday Thermae checks after the attack for each distinct affected enemy. Boundless Choreo recognizes her DEF reduction. These checks use the modeled attack packets, so grouped hits can affect debuff odds.
* Modeled ranks, effects and durations come from the [pinned equipment scripts](https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip) and the [catalog exporter](../../../tools/teams_cones.py). Remaining approximations include simultaneous action advances and the existing encounter-specific damage and targeting assumptions. Replay consistency cannot establish all in-game timing rules.

### Mushy Shroomy's Adventures on King Pom-Pom

Before each Elation Skill, the [4.7 equipment script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip40.json#L202-L313) applies a modifier to every enemy. `ReplaceByCaster` refreshes the casting wearer's copy. [The rank table](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/EquipmentSkillConfig.json#L21327-L21475) specifies 6–10% additional Elation damage taken per copy for two turns. S1 and S5 together give a target 16% while both effects remain.

Both Rust teams and the Python reference count two normal turns **of each affected enemy**. If the King has acted twice while a Daybreak has acted once, the Daybreak still has one turn left. A new enemy phase starts with no copies. The model treats forced opening attacks as separate from normal turns. The target and caster rules come directly from the script. The end-of-turn boundary and opening treatment remain assumptions to check against footage.

## Reproduce the checks

After building the release Wasm, run `node tools/teams_cones_check.cjs` from the repository root. It checks static S1 versus S5 changes with locked main stats, builds 375 legal slot and rank combinations, and compares search and exact replay events across all five stages. Width 1 probes move legality and deterministic replay. A plan may end before the stage clears.

Run `node tools/wasm_tests.cjs --offline --check-harness` for the Rust tests, including [passive-specific checks](src/cones/tests.rs). With the pinned Python game data installed, `python -B tools/teams_cones.py --check` verifies the catalog. Omit `--check` to regenerate it after adding an implemented cone.
