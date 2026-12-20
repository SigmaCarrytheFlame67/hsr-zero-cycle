# HSR Zero Cycle

This is the original offline planner. Run its commands from `archive/asat/`. The [live optimizer](../../README.md) uses the [active solver](../../solver/).

Find relics and a rotation for a fixed team before an action value (AV) deadline. The search can branch on hit targets, delays, crits and bounces. It reports a winning path, the probability of that path and bounds on the best adaptive clear rate.

**Experimental, offline, Python 3.12+.** The solver needs a combat profile for each character and encounter. It cannot infer a complete kit from a name or reconstruct hidden AI from a video. The general planner provides probability bounds for its small supported profiles. A separate [300 AV simulation](FULL.md) searches for possible rotations against Asat Pramad using HoS's displayed team. Its candidate clears need in-game validation.

**Known test failure.** 116 of 117 tests passed. The seed-17 Asat replay in `test_blind.FullSearch.test_reproducible_example` currently returns `INCOMPLETE` after a tie-order correction. The earlier clear remains a historical result.

## Recorded runs

[King Pom-Pom and HoS results](results/README.md) include the action transcripts, resource simulations, kill-credit checks and reproducible tables. Both encounter models still have unresolved mechanics.

## Try it

No packages, account access or game installation required.

```sh
git clone https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle.git
cd hsr-zero-cycle/archive/asat
python party.py --interactive --out report.json
python zero.py gear --first
python zero.py gear --policy --out training.local.json
python hos_gear.py
```

Use `py -3.12` on Windows if needed. **Start with [the four-character search](PARTY.md)** to choose account passives and a King buff, then compare ten permitted combinations from the [relic catalog](catalog.json). The other commands find a first training win, optimize the training clear probability and rank individual Silver Wolf builds.

| What you want to check | Command or guide |
|---|---|
| Search all three Asat phases and Voracity | `python blind.py --seeds 32 --seconds 120 --out candidate.local.json` · [scope](FULL.md) |
| Test boss target swaps and individual hit Energy | `python audit.py candidate.local.json --out audit.local.json` |
| Compare Pearl speed and Eagle over 300 AV | `python speed_grid.py --seed 17 --width 12 --seconds 15` · [speed grid](GRID.md) |
| Four-character set search with Supreme Joy | `python party.py --buff 3033095` · [fixed investments](hos_team.json) |
| Choose global passives and a training buff | `python zero.py gear --stage training_buff.json --interactive` · [buff rules](BUFFS.md) |
| Search a fixed team against a 150 AV training boss | `python zero.py gear` |
| Generate legal candidate pieces without an inventory | `python craft.py -o generated.json` then `python zero.py gear --relics generated.json` · [generator](CRAFT.md) |
| Require a minimum clear probability | `python zero.py gear --min-rate 0.4` |
| Use fully equipped combat profiles as written | `python zero.py fight --team team.json --stage stage.json` |
| Compare Serval loadouts | `python zero.py gear --team duel.json --stage duel_stage.json --bases duel_bases.json` · [damage check](DUEL.md) |
| Compare Pearl E0 and E2 in a four-character opener | `python hos.py` · [opening and assumptions](HOS.md) |
| Validate the enemy script against visible AV labels | `python stages.py asat.json` · [stage format](STAGES.md) |
| Measure search cost on this machine | `python benchmark.py --nodes 25000 --seconds 10` · [benchmarks](PERFORMANCE.md) |
| Run the regression suite | `python -m unittest discover -v` |

## What the examples show

**Silver Wolf, Yao Guang, Pearl and Aeon Aha.** In [HoS's showcase](https://www.youtube.com/watch?v=I097o7uXkRw&t=44s), Silver Wolf needs to wait for an add at about 65.88 AV for the opening objective. The [eight sample builds](sw_relics.json) give a useful speed breakpoint. A build with 179.432 combat SPD covers 640 of 2,048 target and delay combinations. The 185.732 SPD version covers 204. Both figures allow a choice of opening and subsequent reactions. Slowing down costs Elation and changes later turns. These are conditional first-attack counts only. [See the 56 opening choices, energy assumptions and excluded timings.](HOS.md)

**E0 Serval, S5 Data Bank.** At full energy against three unshocked level 73 Antibaryons, the top example uses CRIT Rate body, ATK boots, Lightning sphere and ERR rope. Its modeled win chance is 76.3953%. The [ropes have different substats](demo_relics.json). Higher CRIT Rate matters only after clearing the damage threshold. [Check the arithmetic.](DUEL.md)

**Training boss.** With synthetic attacker and support rules, eight candidates and 56,000 HP, CRIT DMG body, ATK boots and ATK rope reach 49.0663%. Change the HP or the deadline and run again. The default team has no relics on Striker until gear mode equips them. Relay stays fixed.

## Adapt a team or stage

1. Start with [team.json](team.json) and [the combat profile guide](PROFILES.md). Fix levels, traces, light cone and rank. Enter the relevant effects and assign each character an eidolon. Rank changes are cumulative and may change action availability, targets, costs, buffs and turns.
2. List the pre-relic percentage scaling bases of every character being optimized in [bases.json](bases.json). Other team members keep their equipped stats. Supply [legal pieces](ROLLS.md) or use the generator. The allocation cannot reuse a piece.
3. Enter a [stage](STAGES.md) using versioned enemy stats and showcase observations. Record the deadline in game AV. Keep unresolved mechanics in `unsupported`. Use a fresh phase clock if an earlier kill changes the next wave's timing.
4. Run `python zero.py gear --team team.json --stage stage.json --bases bases.json --relics demo_relics.json --seconds 30 --nodes 100000 --max-builds 5000 --policy --out report.json`.

## Read the result

| Result | Meaning for the supplied model and candidate pool | Exit |
|---|---|---:|
| FOUND | At least one legal success, or the requested probability threshold was reached | 0 |
| NONE | Upper bound excludes success or the requested threshold | 1 |
| UNSUPPORTED | Missing rules, invalid inputs or no valid allocation | 2 |
| INCOMPLETE | Budget, precision or a loop prevented a conclusion | 3 |

`optimal` means the lower and upper bounds agree within the computational model. A partial result can already include a winning route. `rotation` is one branch. `path_probability` covers only that sequence of observed outcomes. `bounds` concern the best policy across rolls, including alternative continuations. In gear mode check `best.battle` for the selected build and `comparisons` for alternatives. A positive score never certifies every roll.

A search can use exact gauges and energy internally. Treat results as optimistic if the player cannot distinguish two states from the HUD. Damage uses floating-point math. Unmodeled mechanics, continuous equipment space and a complete roster are outside the guarantee.

## Code map

- [planner.py](planner.py) searches player decisions and random outcomes, memoizes solved states and handles cutoffs.
- [engine.py](engine.py) schedules units and phases. [damage.py](damage.py) resolves [damage, kills and bounces](DAMAGE.md).
- [relics.py](relics.py) applies disjoint builds before combat. [rolls.py](rolls.py) checks 5-star +15 rolls.
- [hos.py](hos.py) and [hos_gear.py](hos_gear.py) are a separate, narrower opening model. [asat.json](asat.json) records the encounter clocks and current blockers.

Unofficial fan research. No game client interaction. Source links and scope are documented with each example.
