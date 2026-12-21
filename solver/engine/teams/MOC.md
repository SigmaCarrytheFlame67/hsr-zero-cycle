# Three more teams for Memory of Chaos 12

Choose one of these fixed party orders. The slots, level 80 panels, Light Cones, ranks and trace values come from [data.json](data.json). The Nova preset here uses Hunt March. The separate Nova/Welt showcase uses a different planner and party.

| Team | Slot 0 | Slot 1 | Slot 2 | Slot 3 |
|---|---|---|---|---|
| `silver-wolf` | Silver Wolf LV.999 E2 | Yao Guang E1 | Sparxie E0 | Pearl E0 |
| `nova` | Himeko • Nova E6 | March 7th E6 | Tribbie E1 | Tingyun E6 |
| `waveflair` | Aventurine • Waveflair E1 | Robin • Summeretto E1 | The Dahlia E6 | Aeon ★ Aha E0 |

## Try a search

Send this through the [engine API](../CONTRACT.md). No recording or rotation is needed.

```json
{"op":"search","stage":"yabuli","team":"silver-wolf","width":10,"seed":16,"first":1001,"verify":1000}
```

Each wave must end **before 150 AV**. Changing a boss HP bar keeps the current clock. A fresh wave resets AV, player and enemy gauges, the Instant clock and any Songbirds or Fever clocks. Energy, Skill Points, buffs, HP, summons and kit counters can carry over. Defeat of any of the four avatars after modeled saves ends the candidate. The Songbirds can die separately.

The search keeps a bounded set of promising states at each decision. It returns the first qualifying two-wave clear it finds. `incomplete` leaves other seeds and decisions open. The route with the fewest actions or the highest chance of a clear may require a different search.

* `width` defaults to 10. The quick search includes each legal enemy for basic attacks and tests one click or the maximum on Engagement Farming. `all_targets: true` adds the intermediate click limits and all Himeko Pulse masks. This increases the number of branches.
* `units` overrides the four corresponding panels. Keep each preset's character and select a [supported Light Cone](CONES.md) for that slot. The same E0–E6, S1–S5, fixed panels, supported sets and [relic generator](../../../docs/RELICS_WASM.md) apply as in [the King version](../../../docs/TEAMS_BETA.md).
* `use_tech`, `tech_starter` and `active_dim_slot` keep their existing meanings. Aha and The Dahlia cannot both have active Dimensions. Two Tingyun Techniques count when her box is checked.
* `global_castorice`, `global_sw`, `global_aha` and `global_aha_base_spd` represent account passives. A present Silver Wolf or Aha supplies her own ability. `elite_energy` takes 15 by default or 10 for a sensitivity check. `nemesis` takes a zero-based party slot on Swarm only.
* The stage ID selects the turbulence. King-specific stats, buffs, Daybreaks, Pommy and break rewards are absent. The AS fields `buff` and `max_av` are ignored. MoC rejects enemy target pins.
* `op: "replay"` needs the exact `path` with the same combat settings. Enemy arguments use `-10 - id`. IDs remain stable within a wave even as enemies die or spawn. For duplicate enemies the log shows the pre-attack position from the left. The formation in a `trace: true` event gives each living enemy’s index and name after the action. For Sparxie, `farm` encodes `id × 100 + click limit`. A wait declines the open Ultimate window.
* `op: "verify"` replays that path over `verify` consecutive seeds starting at `first`. It never chooses a substitute for a missing action. `op: "diagnose"` also checks sensitivity to skipped or extra Ultimate prompts. A fifth target column can appear when the Songbirds are present. Some runs end before the first enemy attack.

## Reproducible examples

These are simulated outcomes. The search sampled planning seeds 1–24, then screened candidate paths on seeds 20001–20096. The last column replays a single chosen path on **1,000 separate seeds, 1001–2000**. The same seeds are used as a regression sample across rows. Counts depend on the implementation, panel, seed, width and exact wait inputs.

| Team | Stage | Planning seed | Width | Wave 1 AV | Wave 2 AV | Clears / 1,000 |
|---|---|---:|---:|---:|---:|---:|
| Silver Wolf | `hoolay` | 21 | 10 | 66.357 | 126.677 | 225 |
| Silver Wolf | `yabuli` | 16 | 10 | 66.357 | 137.111 | 474 |
| Silver Wolf | `swarm-nightmare` | 8 | 10 | 66.357 | 149.254 | 859 |
| Silver Wolf | `lance-of-fury` | 22 | 10 | 66.357 | 142.857 | 160 |
| Nova | `hoolay` | 12 | 12 | 60.459 | 125.000 | 27 |
| Nova | `swarm-nightmare` | 19 | 10 | 86.088 | 145.455 | 444 |
| Nova | `lance-of-fury` | 13 | 10 | 53.642 | 109.081 | 224 |
| Waveflair | `hoolay` | 1 | 10 | 57.978 | 83.333 | 242 |
| Waveflair | `yabuli` | 8 | 10 | 59.124 | 105.420 | 785 |
| Waveflair | `swarm-nightmare` | 7 | 10 | 57.978 | 96.339 | 541 |
| Waveflair | `lance-of-fury` | 7 | 10 | 57.978 | 96.407 | 435 |

The table uses fixed regression seeds. The site's automatic ranking uses a different sample. On Waveflair versus Yabuli at width 10, planning seeds 1–24 followed by screening seeds 25–152 selected seed 8 with 102/128 clears. Its next 1,000 replays on seeds 153–1152 cleared 766 times. This route assumes that an Instant can continue after the wave changes. Summer Rides the Surf restores one SP on each wave entry, subject to the cap.

Nova on Yabuli is selectable. The tested default search did not find a clear. Many attacks struggle against the second barrier. A negative search result does not prove the team cannot clear.

## One roster for both rotations

Open [Hoolay + Yabuli](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay&example=fourstar) or [Swarm Nightmare + Lance of Fury](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=swarm-nightmare&example=fourstar). These examples use [fourStarFloor](../../../browser/profiles.js) to supply build targets and search limits. The engine generates the equipment and discovers each path. Neither a route nor a winning seed is stored in the preset.

| Character | Rank | Four-star Light Cone | Built SPD |
|---|---|---|---:|
| Waveflair | E2 | Today’s Good Luck S3 | 145 |
| Robin • Summeretto | E0 | Sweat Now, Cry Less S5 | 162.032 |
| The Dahlia | E0 | Resolution Shines As Pearls of Sweat S5 | 148.032 |
| Aeon ★ Aha | E0 | Tomorrow, Together S5 | 162.012 |
| Silver Wolf LV.999 | E2 | Today’s Good Luck S4 | 181 |
| Yao Guang | E1 | Mushy Shroomy’s Adventures S5 | 200.992 |
| Sparxie | E0 | A Little Getaway S5 | 140 |
| Pearl | E1 | Mushy Shroomy’s Adventures S5 | 178 |

Both teams keep all 48 pieces across rotations. Each character uses 35 useful rolls. This requires two copies each of Today’s Good Luck and Mushy Shroomy’s Adventures. Both account passives for Silver Wolf and Aha are enabled, with off-team Aha at 94 base SPD, Castorice off and 15 Energy per elite defeat.

| Encounter | Team | Winning seed | Wave 1 AV | Wave 2 AV | Site wins / 2,000 | Additional seeds | Wins / 10,000 |
|---|---|---:|---:|---:|---:|---|---:|
| Hoolay | Waveflair | 14 | 138.143 | 137.147 | 108 | 200001–210000 | 461 |
| Yabuli | Silver Wolf | 15 | 71.429 | 137.460 | 99 | 210001–220000 | 547 |
| Swarm Nightmare | Silver Wolf | 14 | 71.429 | 121.434 | 365 | 220001–230000 | 1,669 |
| Lance of Fury | Waveflair | 15 | 139.254 | 149.627 | 47 | 230001–240000 | 220 |

Search used seeds 1–16 and ranked routes on 17–144. The site reports 145–2144. We saw those site counts while comparing builds, so the final column checks the chosen sequences on separate seeds after fixing both teams. The counts measure strict replay of one sequence per fight in the simulator. A player can change the next move on a different roll. These trials cannot establish an in-game clear rate or a minimum cost.

The [regression test](../../../browser/check-four-star.cjs) compares complete panels and relic pieces across rotations, checks the equipment and account settings, and replays the selected path event by event.

## Combat implementation and limits

* The [adapter](src/moc/mod.rs) plugs the same party queue into the [shared enemy board](../hoolay/src/bridge.rs). The board supplies the formation, enemy clocks, incoming hits, stage status effects, barriers, Toughness, elemental Breaks and kill rewards. It borrows the party's RNG. The [party](src/moc/party.rs) applies each incoming packet once with its own DEF, shields, healing and survival mechanics. Enemy and player actions use the same random stream.
* [Attack packets](src/moc/hits.rs) credit HP damage and barrier damage separately. The adapter excludes absorbed and True packets from further damage copies. Dying targets and replacing summons receive separate per-enemy durations, Toughness and Debt. In the Waveflair party, Robin's Songbirds are an extra target beside her slot with assumed aggro 100. Enemy special effects that exclude servants still use the four avatars. Songbird damage, summon handling, Dance Partner and pre-Break conversion timing need live comparison. See the [summer kits](../../../docs/KITS_SUMMER.md).
* Yao Guang's signature restores 15 fixed Energy once per wave. [StageAbility_Elation](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L1671-L1905) grants the 20 Certified Banger entry layer on wave one. Positive Punchline enables the natural event. The [zero-point condition](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L2000-L2107) disables its action. The simulator pauses that gauge at zero. A non-Elation team on group 1037 has no automatic 125 AV Instant without Punchline. The 1036 neutral event uses ten random bounces. The timing when Punchline becomes positive midway through a wave remains inferred.
* The game has wave listeners for [Silver Wolf's remaining volley and loot boxes](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_SilverWolf999_00_Ability.json#L11697-L12430), [Starblazer](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_HimekoNova_00_Ability.json#L10244-L10256) and [paused Elation Time](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L2361-L2382). The model resumes unfinished volleys, remaining beams and the next participant of a paused Instant. It clears stale target selections. Precisely how simultaneous inserts, crowd control and extra turns cross the wave boundary still needs testing.
* [Stage assumptions](../../../docs/moc/STAGES_47.md) also apply here. Unsupported branches can end early. Clear rates describe these modeled rules and strict command replays. The in-game random stream and interrupt scheduler are unavailable.

To run the [contract tests](tests/moc.rs), use `cargo test --manifest-path solver/engine/teams/Cargo.toml --release` or `node tools/wasm_tests.cjs --offline solver/engine/teams/Cargo.toml` from the repository root. When reporting a discrepancy, include the job, the first differing event, visible enemy positions and the corresponding in-game clip.
