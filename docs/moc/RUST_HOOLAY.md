# Memory of Chaos in the browser

[hsr_hoolay](../../solver/engine/hoolay) simulates the Himeko Nova, Welt, Remembrance Trailblazer and Tingyun lineup against group 1036, floor 12 side 1, stage 30126121. The same engine supplies party mechanics, input timing, planning and replay to the other floor 12 stage scripts. Each calculation runs locally in WebAssembly.

## Try the planner

```json
{"op":"search","stage":"hoolay","team":"nova-moc","seed":186,"width":10,"gear":"card","elite_energy":15,"finish_assists":true,"avoid_rage":true,"verify":10000,"first":1001}
```

With the printed gloves, this search examines 1,716 choices. It finds 50 player inputs over **147.688 AV** and **149.847 AV**. Each wave must finish strictly before 150 AV. Replaying this exact input sequence on seeds 1001 through 11000 wins **16 of 10,000** trials in the model. The planning seed is excluded. The resulting 0.16% describes this fixed script and these assumptions. A player who adjusts to the actual targets can play differently.

The planner starts at entry, expands legal actions and passes, and keeps a limited number of promising states per decision. It can reopen the last fifth of wave two. Every selected plan runs again on an independent battle instance before reporting. The search can see the simulated random outcomes for its planning seed. A clear means the sequence worked for those outcomes. An incomplete result means the search did not find a clear within the limits.

| Request setting | Effect |
| --- | --- |
| `width`, `depth` | States per decision and decision layers per wave. Defaults are 10 and 75. Ranges are 1–256 and 1–150. |
| `wide` | Allows other buff recipients and Himeko Basics when SP is available. Default off. |
| `refine` | Retries a late second-bar ending at triple width. Default on. |
| `finish_assists` | When on, search completes pending Assists before further inputs. The free wave-entry Skill remains interruptible. |
| `avoid_rage` | When on, search drops branches entering Moon Rage. Playback always simulates the actual events. Both search preferences default on. |
| `elite_energy` | 10 or 15 base Energy per elite kill. Defaults to 15. This value is uncertain. |
| `gear` | `card` uses the printed equipment. `hands` tests a reconstructed pair of Tingyun gloves with different SPD, HP and DEF. |
| `max_traces` | Defaults off to match the card. Welt has Ultimate level 9 at E4 or 11 at E5–6. Turning it on uses 10 or 12. The other traces use maximum levels with applicable eidolon upgrades. |
| `trace` | Include packet damage, Toughness, crits, rolls, Energy sources, clocks and pending actions in a separate diagnostic log. |

## Tune a build

Copy the four records for your glove choice from [defaults.json](../../solver/engine/hoolay/defaults.json) into `units`. Only `eidolon`, `superimposition` and `spd` are editable. Unspecified fields retain the preset. The slot order and Light Cones stay fixed. All four characters support E0 through E6 and S1 through S5.

```json
{"op":"search","stage":"hoolay","seed":186,"units":[{"eidolon":2},{},{"superimposition":4},{"spd":180.852}]}
```

| Slot | Cone | Card panel SPD | Allowed test range |
| --- | --- | ---: | ---: |
| Himeko Nova | Today Is Another Peaceful Day | 104.900 | 98–191.6 |
| Welt | Holiday Thermae Escapade | 176.532 | 127.032–205.032 |
| Trailblazer | Fly Into a Pink Tomorrow | 159.932 | 128.032–206.032 |
| Tingyun | Dance! Dance! Dance! | 182.852 | 143.752–221.752 |

A panel SPD override tests timing while keeping every other relic stat unchanged. The bounds use the equipped boots and at most six SPD rolls per eligible piece. A speed inside the bounds may be unattainable on the actual relics, particularly alongside their other substats. For the reconstructed pieces see the [build cards](README.md).

## Rerun the inputs

- `op: replay` accepts `path` from a previous run. Every move, including a wait, must be legal at that moment. The first unavailable command stops the replay.
- `op: verify` runs a fixed path on `verify` seeds starting at `first`. The limit is 10,000 trials per call. Use the same unit settings as the search. Keep the planning seed outside the sample.
- `op: saved` plays one of the explicit exports, chosen with `route` 186, 1, 16, 28 or 181. The recorded seed is the default. A different seed tests the same inputs against new rolls.
- `op: showcase` follows the [video command script](REPLAY.md). Seed 52 with `hands` gives a natural clear. The same rolls with `card` stop after 12 inputs because Tingyun moves first. Only showcase mode supports `condition` set to `enemies` or `example` and experimental `carry`. The default condition is `none`.

## Model limits

The engine uses the public [stage reconstruction](../MOC_DATA.md). Rebel's first sweep uses the inferred formation. The [stage notes](STAGES_47.md#hoolay) describe the charge interruption, Wolftrooper Bleed and Hoolay's Terror Grip. A Terrified actor skips one turn automatically. Bleed on Mem and some Rage interrupts still stop the branch. Set `shared_shadow` to `true` to include Decaying Shadow's Fleeting Veil and Imprisonment in a fresh search. Damage and enemy choices in the original footage are partially uncertain.

Default phase behavior clears the Toughness reduction on a new bar and preserves Weightless. The optional carry experiment permits late Toughness damage and inherited Break. Nova's automatic Pulse policy is fixed. The planner does not enumerate manual Pulse masks.

Each recorded action contains `input`, `actor`, `action` and the target where applicable. The event `hp` field sums all current enemies. `enemy_hp` counts the wave-one enemies or just the current boss bar. `remaining` also counts future bars. `barrier` tracks separate shields where applicable. Use `trace` for separate enemy bars and delayed hits. Simulated damage includes overkill. Display-only late packets use a separate random stream.

## Check a change

Run these commands from the repository root with Rust, Node and Python 3.12 installed.

```sh
rustup target add wasm32-unknown-unknown
cargo test --manifest-path solver/engine/hoolay/Cargo.toml --release --test contract
cargo build --manifest-path solver/engine/hoolay/Cargo.toml --release --target wasm32-unknown-unknown --example wasm
python tools/hoolay_parity.py
```

The parity script sends JSON to the site's own Wasm runner. It checks five archived replays, five fresh searches, 50,000 fixed-path trials, showcase scripts, E/S and speed variations, and replays under changed rolls. The corrected Rebel interruption changes one archived outcome. On route 181, seed 10427 now ends wave one before the 19th input. The test checks that transition against Python. Searching seed 181 at width 9 finds the same commands with one Wait moved before Tingyun's last Ultimate.

Use `--wasm path/to/hsr_engine.wasm` to check the combined browser build. Use `--native path/to/cli` with the release `cli` example to test a native executable. The trace comparison uses every logged field, with no damage or time tolerance.
