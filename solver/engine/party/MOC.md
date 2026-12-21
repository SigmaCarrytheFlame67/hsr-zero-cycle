# Reorderable parties on Floor 12

Pick four different characters from the [17-kit party catalog](catalog.json) and choose one side of [4.7 Memory of Chaos](../../../docs/moc/STAGES_47.md). A modeled zero cycle requires **both waves to finish before 150 AV each**. The second wave gets a fresh clock. Clearing a boss HP bar keeps that wave’s clock running.

## Try a search

This request starts at battle entry with Saber, Gilgamesh, Tribbie and Sparkle. Each unit uses its catalog gear and E2. The search receives a planning seed and no rotation or forced enemy targets.

```json
{
  "op": "search",
  "team": "party",
  "stage": "lance-of-fury",
  "seed": 1,
  "width": 10,
  "units": [
    {"char_id": "1014", "eidolon": 2},
    {"char_id": "1509", "eidolon": 2},
    {"char_id": "1403", "eidolon": 2},
    {"char_id": "1306", "eidolon": 2}
  ],
  "first": 1001,
  "verify": 1000
}
```

The planner found 30 player commands and 11 holds. The two waves took 98.343 and 121.556 AV. Repeating the unchanged inputs on 1,000 fresh seeds succeeded 91 times. An earlier enemy death, different target or missed crit can make a later input illegal. The test allows no replanning.

All [six requests](examples/moc_requests.jsonl) use width 10, catalog gear, default techniques, off-team globals disabled, and the same verification range of 1001–2000. The first four use **Archer / Rin / Tribbie / Sparkle** in that order. Each row is a separate search.

| Stage | Eidolons by slot | Seed | Wave 1 / wave 2 AV | Fresh clears |
| --- | --- | ---: | --- | ---: |
| `hoolay` | 1 / 1 / 1 / 1 | 5 | 61.245 / 106.758 | 1/1,000 |
| `yabuli` | 6 / 6 / 1 / 2 | 2 | 31.554 / 145.681 | 1/1,000 |
| `swarm-nightmare` | 1 / 1 / 2 / 2 | 1 | 61.245 / 139.096 | 1/1,000 |
| `lance-of-fury` | 1 / 1 / 1 / 1 | 1 | 49.797 / 126.950 | 0/1,000 |
| `lance-of-fury` with Saber / Gilgamesh / Tribbie / Sparkle | 2 / 2 / 2 / 2 | 1 | 98.343 / 121.556 | 91/1,000 |
| `hoolay` with Archer / Rin / Sparkle / Cerydra | 2 / 2 / 2 / 2 | 1 | 61.245 / 79.411 | 6/1,000 |

The first three plans succeeded on fresh seeds 1254, 1989 and 1191 respectively. A favorable planning seed can still produce a useful candidate when none of the 1,000 replays clears. These are simulator results. In-game validation and a minimum-investment proof remain open.

## Controls and output

The [party controls](README.md#controls) apply with the following changes.

| Field | Meaning |
| --- | --- |
| `stage` | One of the four keys above. The encounter fixes the deadline and Memory Turbulence. Shadow’s `max_av`, `buff`, panel boosts, Pommy gauge and forced opening are absent. |
| `tech_starter`, `use_tech`, `active_dim_slot` | Zero-based slots. At most one attacking starter and one dimension. The default dimension uses the first enabled Welt or Gilgamesh. |
| `global_castorice`, `global_sw`, `global_aha` | Enable Mooncocoon, Firewall and the off-team Aha speed bonus separately. `global_aha_base_spd` accepts 94 or an even number from 106 through 114. The base speed without the global is 80. |
| `nemesis` | Swarm Nightmare only, slot 0–3. The default is 0. |
| `elite_energy` | Elite defeat reward of 10 or 15 base Energy. The default is 15. |
| `trace` | Add live formation IDs, gauges, hit packets and Energy changes to the compact events. A packet can show separate HP loss, shield loss, Break damage and recorded damage. |

The 1036 sides grant 5 Punchline per Ultimate. The two 1037 sides grant 50% Basic ATK damage. The neutral Aha clock is inactive at zero Punchline. None of the 17 kits generates Punchline independently here.

**Welt’s Dimension.** When selected, Gravitational Imprisonment rolls separately for each enemy at the start of each wave. Its 100% base chance uses Welt’s Effect Hit Rate and each target’s Effect RES and Imprisonment RES. A successful roll delays the enemy by 20% and lowers its SPD by 10% for one turn. The 30 Energy trace triggers once per battle. A new boss HP bar never restarts the Dimension.

The [Novaflare script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Advanced/Avatar_Advanced_Welt_00_Ability.json#L1860-L1921) checks `ByIsMazeSkillAffectCurrentWave` before applying one turn of `MCommon_Confine` to all enemies. [KQM’s Welt guide](https://hsr.keqingmains.com/welt/) confirms the per-wave trigger. We assume the Dimension resolves before queued AV-zero summons, following the [shared stage clock](../hoolay/src/clock.rs). The exact ordering against those summons still needs an in-game check.

Use `path` from a search with `op: "replay"` and the original seed to check the event sequence. Keep every hold and the original party order. Negative enemy codes start at −10 for enemy ID 0. IDs stay stable within a wave even when enemies die or new targets enter. Use the trace formation for adjacency and the displayed target for the current position.

| Result | Meaning |
| --- | --- |
| `clear` | Both waves passed the deadline check. |
| `incomplete` | The selected search branch fell short. The reported progress does not rule out other builds, seeds or inputs. |
| `unsupported` | This branch reached a missing mechanic. Read `reason` for the exact stop. |
| `stopped` | Playback ended without a clear. Check the allowed input, party survival and wave clock. |

`waves` reports elapsed AV per wave. `enemy_hp` and `barrier` show current enemies and active shielding. `remaining` also accounts for later phases according to each encounter. It can increase when summons enter.

## Checks and limits

From the repository root, run the six searches with the assembled release Wasm. Replace the path if Cargo uses a custom target directory.

```sh
node tools/engine_run.cjs solver/engine/target/wasm32-unknown-unknown/release/hsr_engine.wasm < solver/engine/party/examples/moc_requests.jsonl
```

The [party adapter tests](src/moc/tests.rs) exercise both waves, a second boss bar, Welt’s delays, Ruan Mei’s recovery extension, enemy-triggered Saber Energy, Yabuli’s barrier, width-limited search, deterministic replay and unsupported transitions. The [shared board](../hoolay/src/bridge.rs) owns combat clocks, phase transitions and enemy actions. The [party host](src/moc/host.rs) owns the player resource changes and kit reactions. The [encounter notes](../../../docs/moc/STAGES_47.md) list sources and assumptions.

Some combinations still stop at unmodeled control or interrupt timings. Examples include overlapping marks and certain Moon Rage transitions. The [Rebel interruption](../../../docs/moc/STAGES_47.md#hoolay) retries before the sweep when Imprisonment expires. [Carol of Heat Death](../../../docs/moc/STAGES_47.md#swarm-nightmare) resolves outstanding Corrosion for each character. The stage still stops if a summoned ally is present at Carol. Pela’s enemy buff removal is missing. Panel-only Light Cones are flagged in the response. A successful replay verifies the implemented rules. A recording that disagrees with them is especially useful if it includes the input, target, AV, Energy and visible enemy status just before the first difference.
