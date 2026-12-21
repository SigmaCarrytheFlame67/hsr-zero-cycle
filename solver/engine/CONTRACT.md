# Beta combat engine protocol

The public entry point in `src/lib.rs` exports `pub fn dispatch(req: &serde_json::Value) -> Result<serde_json::Value, String>`. Use serde_json with the float_roundtrip feature. Unknown stages, operations, unsupported options or invalid bounds return a readable error. The host isolates calls in a Web Worker. No file access, timers, network, threads or host imports in the simulation. Each job is deterministic.

## Try a full search

After [building the site](../../browser/README.md), pipe one JSON request per line to the browser binary.

```sh
echo '{"op":"search","stage":"pompom","team":"evanescia","seed":21,"width":48,"buff":"banana","max_av":0,"first":33,"verify":500}' | node tools/engine_run.cjs browser/dist/engine.wasm
```

The browser's [planner](../../browser/planner.js) starts on seed 1 by default. It never passes a recorded path to search. The seed above isolates one successful case for regression testing. The ABI accepts at most 1 MiB of request JSON. `reserve` allocates its buffer, `execute` returns the length of the response and `output` gives its address until the next request.

## Requests

The host supplies one planning seed per call. It can call the engine with another seed if the current search does not win. It can call verify in chunks to show progress and support cancellation.

```json
{"op":"search","stage":"pompom","team":"evanescia","seed":21,"width":48,"buff":"banana","max_av":0,"first":33,"verify":0}
```

- `stage` is `pompom` for Apocalyptic Shadow IV. [4.7 MoC Floor 12](../../docs/moc/STAGES_47.md) accepts `hoolay`, `yabuli`, `swarm-nightmare` or `lance-of-fury`. Run each side separately.
- `team: "party"` works on King Pom-Pom and [all four MoC sides](party/MOC.md) with the [17-character roster](party/README.md). Use `op: "catalog"` with this team to list panels and cones. Supply four distinct `char_id` strings in the unit records. Each object overrides its matching catalog panel. All percentage inputs in this roster use percentage points. `active_dim_slot` selects an enabled Welt or Gilgamesh technique by slot. The default of −1 takes the first enabled Dimension in team order.
- `team` for a preset is `evanescia`, `silver-wolf`, `nova` for Himeko/March, `waveflair`, or `nova-moc` for Himeko/Welt. The low-level API defaults to Evanescia in AS and Nova with Welt in MoC. The [web presets](../../browser/profiles.js) explicitly choose complementary teams for each MoC pair. The [Evanescia adapter](pompom/MOC.md) and [three other featured teams](teams/MOC.md) accept the same player builds across all five fights. A preset carries all its equipment, techniques and team order. If supported, `units` overrides the preset with four unit records from solver/roster.py. Reject overrides that cannot be modeled faithfully.
- `op: "cones"` with a featured team (`silver-wolf`, `nova`, or `waveflair`) returns its [compatible Light Cones](teams/CONES.md). `supported` lists choices per character ID. Manual panels supply the final displayed stats. Generated gear includes the chosen Light Cone’s static stats before combat.
- `seed` is an integer in 0–2147483647. `width` bounds search. `buff` is banana, magic or empire. `max_av` is AV spent in AS (0 for strict 0 AV). MoC uses a strict 150 AV per wave. `forced` is an optional ordered list of targets, zero-based ally slots or null for natural targeting. For Waveflair replay and diagnosis only, slot 4 picks Summeretto’s flock while present and falls back to a natural roll if absent. Internal actor ID 11 maps to probability row 4.

On King Pom-Pom, single-target events include `targeting` with pre-hit `weights`, `total`, `chances`, rolled `natural` slot, final `slot` and `pinned`. Forcing still consumes the ordinary RNG draw. The worker’s `hitTests` task uses one fresh replay per changed target. It verifies the event prefix and the identity of the changed roll. The probability mass reported per hit covers exact clears on one seed. Later rolls can diverge.
- MoC settings are `gear` (card or hands), `elite_energy` (10 or 15), `finish_assists`, `avoid_rage`. For Hoolay video playback support `condition` and `carry` as in the current site.
- `op` search plans without a rotation, then independently replays the best path. The request may include `verify` fresh trials from `first`. Use 0 as default verification count.
- `op` replay takes `path` from a prior run. Hoolay also accepts `op` saved and `route` (186, 1, 16, 28, 181) or `op` showcase for explicit playback. Never use saved inputs in search.
- `op` verify takes `path`, `first` (first verification seed), `verify` (number of seeds, 1–10000). Return just `{"verification":{"first":33,"count":500,"wins":[...], "clears":13}}`, with all winning seeds and no combat log. No new planning. Count a win only when the requested objective holds.

## Replay audit

For any beta party and encounter, `op:"resume"` requires an explicit `seed`, `path` and zero verification trials. Supply only the locked prefix, including its passes. It is replayed before search. A rejected decision is an error. A successful response contains a complete path starting with that prefix. Wave clocks, enemy state, resource counters and RNG continue from the same battle. Normal `op:"search"` ignores any path. A resumed search is conditional on the seed and prefix. Test the resulting full path separately using `op:"verify"` for new rolls. If a Silver Wolf volley resumes automatically, its event carries `automatic_decision:true`. It is present in the path but does not count as another player button.

For the Evanescia team, send `op:"rolls"` on a winning path and seed with zero verification trials. The result contains `rows` and a total number of alternative outcomes in `tests`. Each row has a zero-based event index and packet index into that event’s `details.hits` or `details.bounces`. For crits, 0 and 1 represent a non-crit and crit. For bounces the choice is an enemy ID from that particular pool. `chance` describes the original outcome. Only uncertain crits and bounces with alternatives enter the table.

Use the same job, path and seed with `op:"replay"`, `trace:true`, and `roll_change:{id,bounce,original,choice}` for a complete replay of one alternative. The engine consumes the natural draw first. The override must be reached, match the roll type and original outcome, and select another legal result. An explicit resume may retain an override already reached inside the prefix. Ordinary search and verification batches reject damage overrides. Each row may have several alternatives. The remaining timeline follows from the changed outcome, including any later changes to available targets, kills and prompts. A failed replay reports `mismatch`. Inputs and passes stay fixed. Use ordinary verification for natural win rates.

Send `op:"diagnose"` with the same `path`, `first`, `verify` and build as verification. The engine returns `audit.exact` for original wins, `audit.extra` for additional wins and up to six `examples` of recovered paths. `failures` groups every original miss by the first blocked decision, reason and next player input. Decisions include passes. Visible input numbers exclude them.

The [alignment rule](common/src/audit.rs) sees the current legal actions only. If the requested command is absent, it skips a missing wait or makes a legal wait until the original input can be used. It stops on a mandatory mismatch. No alternative attack or target is allowed. The planner independently replays each example from its seed and checks its non-wait commands against the original prefix. The exact count remains the search metric.

### Paired replay sample

The browser worker accepts `task:"paired"` with `a` and `b` records, each containing the selected `job`, exact `path` and `next` seed after its original verification. The plans must clear on their own seeds and use the same encounter. The worker uses the Rust replay, verification and diagnostic operations. It never requests a new search. The common range starts at `max(a.next,b.next)+60000` to avoid the earlier trial, diagnostic, opening and recovery blocks for these runs. It returns both winning seed lists and one replay-checked example per nonempty group. Repeating the same comparison is deterministic. An expanded comparison includes the earlier prefix.

### Inspect a replay

With `team: "evanescia"`, add `"trace":true` to a search or replay request. The response includes `details` in the same order as `events`. Search records only the final replay. Keys can be absent on events without those effects. See [the trace tests](tests/inspection.rs) for examples of reconciling damage and Energy. The planner requests these details for the displayed route and leaves them off during candidate evaluation and fresh trials.

* `hits` records per-hit targets, CRIT outcomes, damage, capped loss, Toughness changes and applicable multipliers. `actor` is the source and `stats` identifies the panel used. Stage hits can have fewer fields.
* `bounces` preserves selection order. `immune` contains blocked hits, including multiple components of the same bounce. They stop before CRIT rolls.
* `gauge` and `speed` give the four party distances and speeds. `instant` is the corresponding pair for Aha Instant. `formation` gives the current enemies. Distance divided by speed is the time to a normal turn assuming no intervening events.
* Resource records belong to the event that applied them. Match queued Ultimates to the later resolution before comparing damage or Energy changes.

## Equipment

The [relic engine](../../docs/RELICS_WASM.md) provides `build` and `tune`. For King Pom-Pom and all Floor 12 teams except Nova with Welt, `variants` takes four `units` and the `gear` controls from the planner. It returns a pool of unit panels and their individual pieces, plus a list of four-index combinations. The planner searches with the actual generated panels and returns the selected builds. Imported fixed panels do not prove that such pieces exist.

With `gear.mode="sets"`, the first team is rebuilt from the supplied sets. Later rows cover one slot at a time, followed by up to eight joint substitutions. `gear.active` selects which slots can change. This mode ignores `compare_eagle`. Its shortlists already include Eagle where applicable. The same generated panel is shared between candidates that equip that combination. The browser's **Keep these sets** copies the selected IDs back into `target` mode and starts a fresh search.

### Compare investment

`op: "alternatives"` takes the four editable `units`, `axis` of `eidolons`, `sets` or `rolls`, zero-based `start` and `limit` from 1 to 64. It returns the requested page of `options`, its exclusive `end` and the full `count`. The roll axis requires `gear`. Fixed inputs switch to nearby legal SPD tuning for that axis. A previous result, path or winning panel never controls enumeration.

The set axis also takes `team` and a zero-based `slot`. Its rows give `slot`, `cavern_id`, `planar_id` and `current`. The current pair comes first. The other rows come from [preferred_sets.json](preferred_sets.json). The worker compares them in `target` mode. It rebuilds the requested slot along with the slots already selected for generation. Fixed teammates keep their panels.

The [worker](../../browser/planner.js) applies each option to a separate copy of the source configuration. It runs the same planner, replay check and fresh trials as an ordinary search. Ranking uses a separate sample. Comparing the observed fresh rates across many rows can still introduce selection bias. Test another independent block before quoting a rate.

## Search and replay responses

```json
{
  "status":"clear",
  "reason":"Both waves cleared",
  "seed":186,
  "av":149.847,
  "waves":[147.688,149.847],
  "path":[["wait",-1,-1],["ult",1,0]],
  "expanded":1716,
  "events":[
    {"wave":1,"av":0.0,"actor":"Welt","action":"Ultimate","target":"Hoolay","input":true,"energy":[101,5,130,42],"sp":2,"damage":1000,"hp":6240196}
  ],
  "verification":{"first":1001,"count":0,"wins":[],"clears":0},
  "notes":["Experimental encounter mechanics"]
}
```

Numbers in this example illustrate types. `av` is the final wave's AV spent. `waves` holds AV spent per reached wave. `status` is `clear`, `incomplete` (limited search), `none` (exhaustion of the modeled choices), `stopped` (failed playback), or `unsupported` (an unmodeled mechanic blocked the route). Never label a partial path a clear. `reason` explains success, limitation or first unavailable input. Use an array of compact JSON actions for `path` including passes, understood by that engine. `expanded` is zero for playback. The UI shows `input:true` actions as the player instructions and has a toggle for automatic events. Include attack targets and explicit timing cues where applicable. Omit unavailable fields. `energy` is an ordered 4-slot array. `hp` is remaining enemy HP, `damage` is damage of this event. Include extra resource fields as desired. `notes` contains short, plain text findings. HTML is not required.
