# Evanescia on Memory of Chaos 12

Use `team: "evanescia"` with `hoolay`, `yabuli`, `swarm-nightmare` or `lance-of-fury`. The four slots are Evanescia E1, Yao Guang E1, Aeon ★ Aha E2 and Pearl E0. Their default level 80 panels, cones and trace values are in [data.json](src/data.json). The solver starts from the party and enemy data. It does not load a sample rotation.

The goal is to finish each wave before **150 AV**. A fresh wave resets gauges and AV. A boss changing HP bars keeps the existing clock. The results are predictions. In particular, a failed bounded search leaves other actions and random outcomes open.

## Try it

Send this job through the [engine protocol](../CONTRACT.md).

```json
{"op":"search","stage":"yabuli","team":"evanescia","seed":1,"width":10,"first":1001,"verify":1000}
```

To check the result, use the returned `path` and change `op` to `replay`. For fresh trials only, use `op: "verify"` with that same path, first seed and sample size. Keep the panel, techniques, stage and objective identical. An unavailable command ends that replay. Verification does not replan. A fast clear before the last instruction still counts.

Use `trace: true` to inspect the prompts, remaining gauges, enemy IDs, individual hits, break damage and status changes. Replay actions use zero-based party slots. A negative enemy argument encodes `-10 - enemy_id`. These IDs stay stable as summons enter and die. For identical enemies the text log shows the target's position among living enemies before the command. The search considers every legal enemy target in this mode.

| Option | Meaning |
|---|---|
| `units` | Four complete fixed or generated panels in the order above. The same roster and relic builder work across AS and MoC. |
| `use_tech` | Four booleans in party order. All four techniques start enabled. |
| `tech_starter` | Slot 0 by default. Evanescia's entrance attack requires her to start with her technique enabled. Other starters select Pearl's link. |
| `active_dim_slot` | Aha's dimension is active when this is −1 or 2 and Aha's technique is enabled. |
| `global_castorice` | Optional lethal-hit protection. The playable Aha already supplies the team's Aha passive. |
| `elite_energy` | 15 by default. Use 10 to test a different elite defeat reward. |
| `nemesis` | Swarm only. Choose 0 through 3 for Gene Duplication. Defaults to Evanescia. |
| `seed`, `width`, `depth` | Planning seed, states per layer and input depth. The defaults are 1, 10 and 96. |
| `first`, `verify` | First independent replay seed and number of trials. Keep verification seeds separate from planning and screening. |

Enemy targeting uses the party's combat RNG. This mode rejects target pins. The AS options `buff` and `max_av` have no effect. King-only fixed stats, Ruinous Embers, Daybreaks, Pommy and the King's break rewards are absent.

## Reference run

These are sample outputs for planning seed 1, width 10 and the default panels. Verification replayed each fixed instruction list on seeds 1001 through 2000. Counts measure agreement within this model. Changing wave timing or the combat formulas can change which plan is found.

| Stage | Wave 1 AV | Wave 2 AV | Expanded actions | Replays that clear |
|---|---:|---:|---:|---:|
| Hoolay | 60.241 | 64.236 | 638 | 349 / 1000 |
| Yabuli | 60.241 | 128.580 | 1,636 | 169 / 1000 |
| Swarm Nightmare | 60.241 | 72.464 | 905 | 396 / 1000 |
| Lance of Fury | 72.464 | 115.626 | 1,358 | 12 / 1000 |

A different plan can be much more forgiving. On Lance of Fury, planning seed 6 with width 10 found a path clearing 460 of the same 1,000 trials. The solver stops at the first two-wave clear it finds. It does not optimize the success rate.

## How the party and stage interact

- [The adapter](src/moc.rs) shares one random stream with [the enemy board](../hoolay/src/bridge.rs). The party owns HP, Energy, Punchline, Wishpower, Certified Banger, Fox, Party Trick, action advances and player input. The enemy board owns formation, summons, attack scripts, weaknesses, Toughness, stage clocks and barriers.
- [StageAbility_Elation](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L1819-L1862) grants 20 Certified Banger per Elation ally on wave one. Evanescia's and Pearl's techniques are separate. [Evanescia's entrance attack](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L5119-L5248) hits the entire formation. The displayed 20 Toughness is deducted only for Physical weakness.
- Aha's natural clock uses the party's live speeds. Aha's technique and Yao Guang's Ultimate grant separate fixed Instants. An [Instant dispels crowd control](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L454-L491) before Pearl, Yao Guang, Evanescia and Aha use their Elation Skills in that order. The neutral event for a team with no Elation units is absent.
- Group 1036 grants five Punchlines before each Ultimate. Group 1037 gives 50% Basic ATK damage to Normal packets. The [turbulence filter](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEventAbility_2.json#L30293-L30322) excludes [Aha's Elation-type Basic](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json#L128-L157).
- [Elation Debt](../../../docs/KITS_AEON.md) tracks allied HP damage separately for each enemy. The cap on phase carry is 10% normally and 20% with Aha E6. E6 also starts enemies at 80% usable HP. Debuffs from Fox, Woe and the cones expire on individual enemy turns. Summons enter with fresh durations.
- Yabuli uses a separate barrier pool. The model excludes absorbed hits from [Aha's damage tally](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json#L12102-L12161). Aha can still redirect True damage from attacks on Germs into the barrier. [Player tests of recording effects](https://www.hoyolab.com/article/47114674) and [additional reports](https://www.reddit.com/r/HonkaiStarRail/comments/1xle3k7/doesnt_true_damage_bypass_the_shield/) support that interpretation. A frame-by-frame measurement of Aha's own conversion would help verify it.

## Limits and checks

The native game does not expose all scheduling rules. The model resolves opening techniques before player Ultimates, discards pending inserts on a wave transition, retains the party's resources and checks Fox readiness again. For simultaneous natural arrivals the order is party, enemies, stage events, then Instant. For simultaneous full advances the earlier advance wins. Pearl's extra-turn targeting skips imprisoned allies. These choices, full debuff lifetimes, break effect snapshots and multi-hit grouping still need combat footage. See [encounter-specific limitations](../../../docs/moc/STAGES_47.md).

The original fixed panels omit some minor stats. Missing Break Effect and Effect Hit Rate default to zero. Missing Effect RES includes Pearl's trace and Broken Keel where applicable. Generated panels supply these stats directly. Repellency adds 50 percentage points of Effect RES while Pearl holds Certified Banger. An edited fixed stat panel is assumed to include its cone and static relic effects.

[Integration tests](tests/moc.rs) cover the entrance damage formula, elemental weakness, turbulence, E6, barrier handling, all four searches and deterministic verification. They also check the original King route. From the repository root run either command.

```sh
cargo test --release --manifest-path solver/engine/pompom/Cargo.toml --test moc
node tools/wasm_tests.cjs --offline --check-harness solver/engine/pompom/Cargo.toml
```

For a mismatch report include the job, returned path, first differing event and a clip showing the target, visible gauges and action queue. When the issue involves a shield, include the hit before it appears and the hit that removes it.
