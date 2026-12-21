# King Pom-Pom team search

The [Rust crate](../solver/engine/teams) searches both phases of Apocalyptic Shadow IV from battle entry. It chooses attacks, targets, Ultimate windows and when to wait. These demos use the Banana buff, width 48, a 300 AV budget and unforced hits. All three spend AV. The [Evanescia team](POMPOM_0AV.md) has its own 0 AV engine.

| Team ID | Party in slot order | Seed | AV spent | Clears on seeds 1001–1500 |
|---|---|---:|---:|---:|
| `silver-wolf` | Silver Wolf LV.999, Yao Guang, Sparxie, Pearl | 118 | 117.065 | 191/500 |
| `nova` | Himeko Nova, March 7th (Hunt), Tribbie, Tingyun | 32 | 98.945 | 41/500 |
| `waveflair` | Aventurine • Waveflair, Robin • Summeretto, The Dahlia, Aeon ★ Aha | 24 | 109.361 | 201/500 |

These are reproducible results for the fixed panels in [roster.py](../solver/roster.py). The search has no saved rotation. Each verification seed replays the exact path, including waits. An unavailable command ends that trial. The simulation samples targeting, bounces, crits and kit rolls. It uses the Python simulator's RNG, so the rates describe this model. The Waveflair preset has [Dreamlit Actor](KITS_PEARL.md#gear) on Aha. Its seed 24 route cleared 111 of 134 trials when The Dahlia took the first hit and 90 of 111 when Aha did. All 255 trials opening on Robin or Aventurine failed. Other plans can have different requirements.

## Requests

Send a [combat job](../solver/engine/CONTRACT.md) such as this one to the worker.

```json
{"op":"search","stage":"pompom","team":"waveflair","seed":24,"width":48,"max_av":300,"buff":"banana","active_dim_slot":3,"first":1001,"verify":500}
```

* `units` can override four fixed panels in order. Keep each preset's character. Pick a [supported Light Cone](../solver/engine/teams/CONES.md) for each slot. The crate supports E0–E6, S1–S5, maximum traces, panel SPD and the supported sets in [data.rs](../solver/engine/teams/src/data.rs). When changing equipment manually, update static panel values too. Only the relic builder checks individual piece rolls. Use its returned `units` unchanged, including `generated`, so Broken Keel checks the wearer's 30% Effect RES.
* Slots are zero-based. `tech_starter` defaults to 0 and `use_tech` defaults to four enabled slots. With both Dimension Techniques on, Waveflair uses Aha's Dimension by default. Set `active_dim_slot` to 2 for The Dahlia or 3 for Aha.
* `forced` accepts one ally slot or `null` per targeted hit. Pins also apply to verification. `verification.openings` and `verification.by_opening` count trials and clears by first target. A later hit on Summer Songbirds has target code 11.
* `all_targets: true` expands Silver Wolf targeting, Sparxie click limits and Himeko Pulse timing. Default search narrows these choices. `max_av: 0` still permits the opening queue and zero-time actions.
* `path` is the machine replay. Show the player the events with `input: true`, including their timing cues. The full log contains automatic actions and resource snapshots. `op: "verify"` accepts the original settings plus `path`, `first` and `verify` for a new batch.

## Search limits and validation

[Search](../solver/engine/teams/src/search.rs) runs a bounded beam. One pass ranks every input. The second explores consecutive holds so a delayed Ultimate can compete with an immediate cast. The search keeps the lowest AV clear it finds. `incomplete` reports the best progress after pruning or a limit. `none` means all modeled choices on this seed were exhausted. A small verification sample can miss rare clears.

The browser and native builds share [the clock and action queue](../solver/engine/teams/src/turns.rs), [hit resolution](../solver/engine/teams/src/combat.rs) and [stage logic](../solver/engine/teams/src/stage.rs). Current uncertainties include Silver Wolf's split hits, Himeko's mid-Ultimate phase restart, simultaneous Fever and Fervor inserts, and Songbird stat inheritance. See the kit notes for [Arcade](KITS_ARCADE.md), [Pearl](KITS_PEARL.md), [Nova](KITS_NOVA.md), [Summer](KITS_SUMMER.md) and [Aeon](KITS_AEON.md). A matching Python replay establishes implementation consistency. In-game validation still needs footage and exact panels.

Run these commands from the repository root with Python 3.12, Rust, the `wasm32-unknown-unknown` target and Node installed.

```sh
python -B tools/teams_data.py --check
cargo test --manifest-path solver/engine/Cargo.toml -p hsr_teams
cargo build --manifest-path solver/engine/Cargo.toml -p hsr_teams --features parity --example teams_native
cargo build --manifest-path solver/engine/Cargo.toml -p hsr_teams -p hsr_relics --features hsr_teams/parity --target wasm32-unknown-unknown --release --example teams_wasm --example relics_wasm
python -B tools/teams_parity.py --runner both --count 12 --generated --varied --search 20 --tune
```

The differential runner compares legal choices, gauges, HP, Toughness, kit resources and the next combat RNG draw after each decision. `--generated` tests the panel interface with varied synthetic stats. `--tune` also uses real six-piece builds from the relic planner. To reproduce the table and compare every winning seed and first-hit count with Python, run `python -B tools/teams_parity.py --runner wasm --count 0 --search 500`. Regenerate the bundled coefficients with `python -B tools/teams_data.py` after roster or data changes.
