# Build a four-character party

The same roster also works on [all four Memory of Chaos Floor 12 sides](MOC.md).

This beta searches both phases of the 4.7 Apocalyptic Shadow King Pom-Pom encounter. Choose any four distinct kits from the 17 in [catalog.json](catalog.json), in any order. All 2,380 quartets use the same stage, scheduler, combat rules and search. For the dedicated Elation or other featured squads, use their existing team IDs.

For Acheron (1308) and Ashveil (1504), see the [striker examples, input controls and cone timing](STRIKERS.md).

For Dan Heng • Permansor Terrae (1414), see [Souldragon, Bondmate and shield examples](SOULDRAGON.md).

## Try the unforced search

Send the following request to the browser engine.

```json
{
  "op": "search",
  "stage": "pompom",
  "team": "party",
  "seed": 16,
  "width": 24,
  "max_av": 300,
  "buff": "banana",
  "global_castorice": false,
  "tech_starter": 0,
  "use_tech": [true, true, true, true],
  "units": [
    {"char_id": "1015"},
    {"char_id": "1508"},
    {"char_id": "1403"},
    {"char_id": "1306"}
  ],
  "first": 1001,
  "verify": 1000
}
```

The current model found **209.708 AV** from these panels and controls. Phase 1 took 95.931 AV and phase 2 took 113.777 AV. It searched from battle entry with no supplied route or forced hits. The selected planning seed is favorable. Replaying all 95 inputs and 25 holds exactly cleared **0 of 1,000** other trials on seeds 1001–2000. A user could respond to different enemies, damage or Energy by changing the rotation. Strict replay disallows those adaptations.

The earliest visible RNG requirement is Tribbie’s Ultimate after Archer’s first Skill, Freeform and Mind’s Eye. Tribbie needs the first Soulmend Shears in this rotation. Her 100 aggro out of 350 gives a 28.57% chance. In those 1,000 other trials the attack hit her 290 times. The other 710 fell short at 114.131 out of 120 Energy. Later inputs diverged even on the 290 favorable openings.

This result describes the Python combat model and its Rust port. Game accuracy still depends on the underlying character, gear and stage models. A modeled 209.708 AV clear spends 209.708 AV. The same stage also supports a separate 0 AV challenge.

| Slot | Character | ID | Investment | Light Cone | Cavern and planar | SPD |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | Archer | 1015 | E1S1 | Baptism of Pure Thought | Eagle and Vonwacq | 148 |
| 1 | Rin Tohsaka | 1508 | E1S1 | Flickering Stars | Genius and Rutilant | 148 |
| 2 | Tribbie | 1403 | E1S5 | Dance! Dance! Dance! | Eagle and Vonwacq | 120 |
| 3 | Sparkle | 1306 | E1S5 | Dance! Dance! Dance! | Eagle and Vonwacq | 175 |

Rin’s preset uses a planner target of 95% CR and reaches 86.728% with 40 or fewer useful rolls. Rutilant checks her live CR against 70%.

Dan Heng • Imbibitor Lunae (1213), Pela (1106), Huohuo (1217) and Tingyun (1202) are also available. The six additional kits below use their own counters and event hooks. See [examples/party_requests.json](examples/party_requests.json) for twelve requests without supplied rotations. Ten should find a clear. Two exercise progress reporting, alternative slot orders and forced hits.

| Character | ID | Preset | What to look for |
| --- | --- | --- | --- |
| Ruan Mei | 1303 | E1S1 | The Skill sets Overtone. The Ultimate marks attacked enemies with Rebloom, which can delay each enemy’s first recovery. |
| Welt | 1004 | E2S5 | Novaflare Slow, Imprisonment, Weightless and Retribution affect enemy clocks and damage. Separate counters limit delays per target and per attack. |
| Saber | 1014 | E1S1 | Cores, Mana Burst, overflow refunds, enhanced Basics and Excalibur bounces. |
| Gilgamesh | 1509 | E1S1 | Interest opens the Skill. With Saber, Permission queues two attacks with distinct damage owners and boosts Saber’s next Ultimate. |
| Cerydra | 1412 | E1S1 | Her technique marks the starter. A copied Skill from Peerage goes first, keeps the original buffs and pays no extra SP or Energy cost. |
| Seele | 1102 | E1S1 | Novaflare’s automatic Skill and Resurgence use the action queue. Her E6 mark tracks the damage from its own Ultimate. |

Try these additional default-panel searches. Each uses Banana, width 12, enabled techniques, no forced hits and no Castorice. The listed AV is for one selected seed and may change with other builds or inputs.

| Team in slot order | Seed | AV budget | Modeled clear |
| --- | --- | --- | --- |
| Archer, Rin, Tribbie, Welt | 6 | 350 | 329.690 AV |
| Archer, Rin, Ruan Mei, Huohuo | 2 | 500 | 483.928 AV |
| Archer, Rin, Cerydra, Huohuo | 2 | 600 | 565.132 AV |
| Archer, Rin, Seele, Huohuo | 5 | 800 | 739.965 AV |
| Gilgamesh, Saber, Tribbie, Huohuo | 4 | 800 | 796.947 AV |

The automatic relic picker uses ATK for [Saber](https://www.prydwen.gg/star-rail/characters/saber) and [Imbibitor Lunae](https://www.prydwen.gg/star-rail/characters/imbibitor-lunae). Both have HP traces. An HP trace by itself does not determine the damage stat.

For a speed-tuning example, send [examples/welt_speed.json](examples/welt_speed.json) to the engine. The preset Archer, Rin, Tribbie and Welt team cleared at 308.204 AV with seed 42, width 36 and a 350 AV budget. Rebuilding the relics for 167, 167, 138 and 174 SPD kept all four sets, Light Cones and ranks while changing the other panel stats. At the same seed and width, the search found a **283.180 AV** clear under 300 AV. The search took 32,049 nodes. Python reproduced 81 inputs, 34 holds and 987 packets. Exact replay cleared 0 of 100 other seeds, so this is a favorable example.

These builds use 40 useful rolls apiece, four starting substats, tier 1 for non-speed rolls and mixed speed tiers. The planner uses 25, 25, 18 and 30 SPD rolls respectively, with ATK%, ATK%, HP% and ATK% boots. Rin targets 95% CR. Welt targets 100% Effect Hit Rate and uses an ERR rope. The resulting panels reflect the attainable rolls, including lower CR or Effect Hit Rate where necessary. High-speed builds like these require rare pieces.

For a slower team with healing, keep Archer and Rin, then try the following slots at seed 1 and width 12. These examples use the supplied preset panels.

| Slot 2 | Slot 3 | AV budget | Modeled clear |
| --- | --- | --- | --- |
| Sparkle | Huohuo | 500 | 434.149 AV |
| Tribbie | Huohuo | 500 | 420.169 AV |
| Tingyun | Huohuo | 700 | 615.138 AV |

## Controls

The Rust entry point is `hsr_party::dispatch(&serde_json::Value)`. The shared browser engine routes `team: "party"` to it. The catalog uses string IDs throughout.

| Field | Default | Meaning |
| --- | --- | --- |
| `op` | `search` | `catalog`, `search`, `replay`, `verify` or `diagnose` |
| `stage`, `team` | `pompom`, `party` | Use this encounter and roster |
| `units` | First four catalog panels | Four distinct `char_id` entries. Their order sets the slots. |
| `seed` | 1 | Planning or replay seed, 0–2147483647 |
| `width` | 48 | Beam width, 1–256 |
| `max_av` | 300 | Inclusive AV spent, 0–2000 |
| `buff` | `banana` | Banana affects Skills and Ultimates. The Elation effects of `magic` and `empire` are inactive for this roster. |
| `tech_starter` | 0 | Attacking technique slot, 0–3. Cerydra uses this slot for Military Merit on entry. |
| `active_dim_slot` | −1 | Select the first enabled Welt or Gilgamesh by slot. Set 0–3 to select an enabled dimension explicitly. The catalog lists `dimension_ids`. The search result omits this slot when no dimension is active. |
| `use_tech` | All enabled | Four booleans, or a per-unit boolean. The array overrides per-unit settings. Tingyun uses her technique twice when enabled. |
| `global_castorice` | false | Enable off-team Mooncocoon. The Aha and Silver Wolf globals have no relevant activation in this roster and stage. |
| `all_targets` | false | Explore ordered triples of targets for Acheron's Rainblade. This can multiply the search cost. |
| `forced` | Empty | Up to 512 slot numbers or nulls. Pin enemy hits in order. Pins also constrain verification. |
| `path` | Required for playback | List of up to 1024 commands from search |
| `first`, `verify` | Next seed, 0 | First trial seed and number of consecutive trials. Use 1–10000 for `verify` and `diagnose`. Exclude planning seeds when estimating repeatability. |

Search uses two bounded beam passes with different handling of hold prompts. It prioritizes earlier clears. A wider beam can miss a path that a smaller one kept. The search has a shared 240,000-node limit and a 512-input limit. `clear` reports a successful replay. `incomplete` reports the best progress found under limits. `none` requires exhaustive failure on this seed under the modeled choices. `stopped` reports where a supplied path ended or became illegal. The solver gives no general optimality guarantee.

Each path entry is `[action, slot, argument]`. An ally uses 0–3, King uses −10, and the current Rangers use −11 through −14. Some skills use −1 for no target. A hold is `["wait", -1, -1]`. A queued Ultimate takes one input and can resolve later. Preserve the full `path` for playback, including holds. Filter `events` by `input` for the shorter player guide. Events show AV, phase, party HP, Energy, SP, Punchline, Pommy and boss HP and Toughness. Player decisions also show kit counters, targeting and timing.

Verification replays the path without replanning. `verification.openings` counts first hits per slot and `by_opening` counts clears among those first hits. `diagnose` reports divergence reasons and separately tests whether realigning hold prompts would rescue a trial.

## Panels and equipment

`op: "catalog"` returns `units`, `cones`, `default_ids`, `cavern_ids` and `planar_ids`. A row with only `char_id` uses the matching panel. Any supplied fields override that panel. The defaults come from the Python relic planner at a useful-roll budget of 40 with maximum levels and traces. Use the relic planner again when changing equipment, speed targets or Light Cones to obtain physically realizable panels. Direct fixed panels deliberately allow manual what-if values.

| Fields | Units and behavior |
| --- | --- |
| `char_id`, `cone_id`, `cavern_id`, `planar_id` | String IDs. Sets also accept `mixed`. Cones must share the character’s Path. |
| `eidolon`, `superimposition` | E0–6 and S1–5. Skill levels use the appropriate rank tables. |
| `spd`, `atk`, `hp`, `defense` | Absolute pre-battle values. Apply stage and in-battle effects separately. |
| `cr`, `cd`, `dmg_bonus`, `err`, `ehr`, `res`, `be`, `healing` | Percentage points. For example, 119.44 means 119.44% ERR. |
| `generated` | Catalog panels are generated. Generated Keel users require at least 30% Effect RES. Set false for manual panels that assume the bonus. |
| `auto_spd` | Pass false. Build or tune before combat. The combat engine uses `spd` and ignores the planner’s `spd_target`. |

The 35-cone catalog lists the modeled `effects` on each cone. Empty effect lists provide only base and panel values. The Python Light Cone model simplifies several conditional effects into static bonuses. Changing `cone_id` updates the modeled cone effects and base stats. Supply matching panel stats too, since the solver cannot infer a new relic loadout from the old panel alone.

The planner already applies unconditional properties from the pinned [4.7 relic tables](../../data/starrailres/relic_sets.json). These include Genius’s 10% Quantum DMG and Rutilant’s 8% CR. The combat host adds only the conditional effects below.

| Set IDs | Implemented combat effects for this roster |
| --- | --- |
| 101, 102, 110 | Passerby’s starting SP, Musketeer’s Basic bonus and Eagle’s Ultimate advance |
| 103, 128 | Knight raises shield strength by 20%. Recluse raises it by 22% and grants 15% CD to allies holding the wearer’s shield. |
| 108, 112 | Genius ignores 10% DEF and another 10% against a currently Quantum-weak defender, including implanted weakness. Wastelander grants target-specific CR against debuffed enemies. Welt’s Gravity imprisonment or Synthetic Black Hole adds Wastelander’s 20% CD. |
| 114, 121 | Messenger grants party SPD on allied Ultimates. Sacerdos applies separate two-stack CD grants per wearer on single-target allied casts. |
| 122, 131 | Scholar tracks the next Skill after an Ultimate. Navigator gains a stack at entry and on a Skill, then loses one on turn start or after an Ultimate. |
| 124, 130 | Poet and Diviner check the wearer’s pre-battle SPD. |
| 301, 302, 311 | Space Sealing Station, Fleet and Glamoth check current SPD. |
| 306, 309 | Salsotto checks current CR for Ultimates and follow-ups. Rutilant checks current CR for Basic ATKs and Skills. Target-only crit bonuses cannot activate these effects. |
| 308, 310, 312, 317 | Vonwacq’s opening advance, Keel’s party CD, Penacony’s damage for other same-type allies and Lushaka’s 12% of slot 0 base ATK per wearer outside that slot |
| 314, 319, 320, 328 | Izumo checks another character’s Path, Bone Collection checks current Max HP, Giant Tree checks SPD for outgoing healing and Cosmic Life Sciences checks Max Energy. |

[City of Converging Stars](../../../docs/RELICS_WASM.md#relics-that-depend-on-combat) (326) gives the wearer 24% ATK from the first follow-up packet for two turns. A refresh replaces that grant. An enemy defeat separately enables 12% party CD once. Punklorde (325) has no activation on these 17 non-Elation units. Other sets contribute panel stats only. The first-turn and duration rules are model assumptions where the public data does not settle exact timing.

## Extend and verify

Each file in `src/kits/` owns one character’s mutable state. Implement the `Kit` callbacks and add the type to `register!` in `src/kits/mod.rs`. Handlers get their actual slot and can find a teammate by role. Release mutable kit borrows before calling the shared Energy, SP, hit or heal services because these can emit nested events synchronously. Use the insert queues for deferred abilities or extra actions. Keep the search heuristic separate from combat rules.

Add panels and numeric source IDs to `party_data.py`. Regenerate `catalog.json` and `data.json` from the Python reference and include both in the build. Add the Python counter snapshot to `party_parity.py`, then exercise new event boundaries with focused Rust tests.

Run these commands from this crate with Python 3.12, Rust, Node and the wasm32-unknown-unknown target installed.

```sh
python party_data.py --check
cargo test -p hsr_party
cargo build -p hsr_party --features parity --example party_native
cargo build -p hsr_party --release --target wasm32-unknown-unknown --features parity --example party_wasm
python party_parity.py --runner both --examples --count 0 --verify 25
python party_parity.py --runner both --varied --all-teams --max-av 400 --seed 1437
```

The `--all-teams` sweep exercises 2,380 distinct teams in one shuffled order each, with independently selected commands, equipment, ranks, stage controls, pins and panel fields. For all 57,120 slot orders use `--count 57120` in place of `--all-teams`. Each state comparison includes legal moves, actor gauges, Energy, counters, buffs, the next RNG word and every emitted damage packet. The example check separately asks Rust to discover the route and replays it in Python. Compare this independently with in-game recordings before asserting game fidelity.

Run `node ../../../tools/wasm_tests.cjs Cargo.toml` to exercise the Rust unit tests through the same Wasm target as the site. Use `--runner wasm` for the standalone Node check or `--runner native` for the native adapter. The parity feature enables the test-only `probe` endpoint. Build the shared browser engine without the parity feature.
