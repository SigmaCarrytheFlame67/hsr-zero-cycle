# Encoding a team

Start from [team.json](team.json). Use final combat stats before equipping the relics under comparison. Include max level, traces, fixed light cone, technique and initial effects in those stats or the action definitions. The software does not look up a character, eidolon or cone from its name. One to four units are accepted in party order. Name them uniquely.

## Rules and conventions

| Field | Meaning |
|---|---|
| Team `sp`, `max_sp` | Starting and maximum skill points, default 3 and 5 |
| Team `opening_only` | If true, stop before any player's first regular or extra turn, allowing pre-turn ultimates |
| `speed`, `advance` | Combat SPD and opening gauge reduction from 0 to 1 |
| `taunt` | Effective positive target weight. A single target is drawn proportionally among living units unless locked. Blast includes living adjacent slots |
| `hp`, `atk`, `defense` | Total initial and maximum HP, total ATK and DEF. Incoming damage in the stage is already mitigated |
| `energy`, `max_energy`, `err` | Initial amount, cap and full regeneration multiplier, e.g. 1.194394. Omit for no resource |
| `crit_rate`, `crit_dmg` | Fractions, e.g. 0.72 and 1.6. Actions can override either |
| `actions` | Object keyed by unique move names. Give each move a `kind` of `basic`, `skill` or `ult` |
| `unsupported` | Use a nonempty reasons list at team, unit or stage level for uncertain mechanics |

The [action gauge](https://hsr.keqingmains.com/misc/speed-guide/) begins at 10,000 before advances. The next event consumes the minimum time to readiness. During that time each living actor loses SPD × elapsed AV gauge. A 30% advance removes 3,000 gauge, clamped to zero. A 10% delay adds 1,000. Speed changes preserve remaining gauge. Time equal to the deadline fails. Exact ties use stage event order before party slot order. Inputs are fractional and no queue rounding occurs before comparison.

At battle start, after actions and when an ordinary ally turn opens, ultimates may be used or held. An active turn retains priority until its action resolves. Extra turns are queued separately, and do not reset normal gauge, decrement buffs or allow ultimates. This is a defined interrupt model. Add custom code for different queue priorities, chained attacks without interrupt windows or specials triggered mid-hit.

## Moves

- `sp` is the signed change. Supply every cost and recovery, including +1 for a typical basic. `cost` defaults to max energy for an ultimate. Pay before receiving `energy` × ERR and unscaled `fixed`. Clamp at the cap. `gift` gives unscaled energy to recipients.
- An attack targets `enemy` (choose a living enemy), `boss`, `aoe` or `bounce`. Use a `damage` object as in [duel.json](duel.json). Set either `stat` and an optional `factor`, or a raw `base`. See [hit parameters](DAMAGE.md). A numeric `damage` is a fixed non-crit amount after ordinary mitigation. `hits` repeats the amount, per target for AoE. True damage skips crits and multipliers. A bounce chooses uniformly among living targets each hit. Stage `kill_energy` goes to the attacker per kill before ERR.
- Support moves target `self` (default), `ally`, `other` or `all`. Use fractional `advance`, `extra` (boolean), flat `heal`, or `buff` with `turns`, flat `speed` and/or `multiplier` (e.g. 1.4). On an attack, the recipient for these effects is the attacker. `other_advance` also pulls allies other than caster and designated recipient. `remove_delay` only trims gauge above 10,000.
- Buff effects apply after damage, refresh by source and action, stack across different sources, and count down at the end of affected regular turns. Enemy actions are defined in [the stage file](STAGES.md). Every phase has shared mitigation parameters for its targets, and fresh timers on phase entry. Excess damage and remaining hits do not carry between phases.

## Eidolons and inventory

Set `eidolon` to an integer from 0 to 6. Define every intervening rank under `eidolons`. The implementation recursively applies changes to the baseline in rank order. An empty patch means you have reviewed that rank and it has no effect on this objective. A null value removes a field. Missing ranks produce UNSUPPORTED. For example the synthetic Relay's E1 adds an extra turn to Pass. Switching the rank changes the search tree. A new trigger such as a conditional extra action every 120 MMR needs a dedicated state variable and logic.

The [base scaling file](bases.json) maps each optimized unit to base HP, ATK, DEF including cone and base SPD. Equipped total = profile stat + flat rolls + base × percentage rolls. The inventory takes a `pieces` array. Optionally restrict assignment with `"allowed":{"Striker":["id1","id2"]}` listing all eligible IDs, at least one per slot. For each activated set, supply cumulative threshold effects such as `"sets":{"Musketeer of Wild Wheat":{"2":{"atk_pct":0.12}}}`. Use explicit empty objects for reviewed irrelevant thresholds. Missing rules block that candidate. Stat-only rules support flat stats, percentage stats, speed_pct, crit_rate, crit_dmg, err, dmg_bonus, elation, def_ignore and res_pen. A damage sphere is assumed to match. Inventory EHR, Effect RES, healing bonus and break effect are recorded only. The engine has no automatic break, CC, DoT, set trigger, revive or follow-up system.

## Extend the model

For mechanics beyond these definitions, give [planner.solve](planner.py) an immutable-state model implementing `initial()`, `terminal(state)` (True, False or None), `choices(state)`, `branches(state, action)` (probability, observation, next state), and `describe(state)`. Put all consequential effects, internal cooldowns and trigger counters in the state. Preserve observable information constraints or restrict the policy explicitly. Add one positive replay, one counterfactual and one failure test for each new rule. Unknown effects must remain marked unsupported until implemented.
