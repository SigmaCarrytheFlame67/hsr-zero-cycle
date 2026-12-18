# Finding a 300 AV Asat rotation

> **Historical experiment.** After a tie-order correction, the seed-17 regression test returned `INCOMPLETE`. Earlier successful traces and timing figures are preserved for comparison. See [the results index](results/README.md).

This experiment searches all three phases of the [4.7 normal King](https://www.hsrarchive.cc/endgame/aa/11/) using the four E0 characters in [HoS's video](https://www.youtube.com/watch?v=I097o7uXkRw&t=510s). It uses the displayed build cards. Hidden speed fractions, ERR ropes and several enemy mechanics are uncertain. Use the result to design an in-game test.

## Run the experiment

Use Python 3.12 or later in the project directory. No external packages are needed.

```sh
python blind.py --seed 1 --seeds 32 --width 12 --seconds 120 --out candidate.local.json
python audit.py candidate.local.json --out audit.local.json
python blind.py --seed 17 --trace
python speed_grid.py --seed 17 --width 12 --seconds 15
python -m unittest discover
```

The first command searches successive seeded scenarios until a candidate appears or the budget runs out. Use the audit only after a clear. The third command reruns the successful seed independently. Use the [grid](GRID.md) to compare speed changes with the same seed list. A matched seed controls the initial random streams. Different actions can change which events actually occur and which draws they use.

## Result on a development machine

A clean directory containing only the eight runtime files listed below yielded a candidate after **49,412 successor states in 14.495 seconds** plus **0.032 seconds** for replay. The first hit was seed 17. An isolated search of this known seed expanded 2,423 states. These are Python wall times measured inside the search, excluding startup, file export, earlier development searches and separate audits. Time varies by machine.

| Event | Elapsed AV |
|---|---:|
| Entry with Pearl targeting Yao Guang | 0 |
| Phase two | 101.895735 |
| Phase three | 203.791469 |
| Himeko assist | 265.402844 |
| Final attack through Voracity | 289.532294 |

The candidate spends 4 Silver Wolf, 3 Yao Guang, 6 Pearl and 5 Aeon Aha ultimates and starts 11 enhanced Silver Wolf basics. A continuation counts toward its original basic. It uses six scheduled Instants. This differs substantially from the human example. In particular, check the extra turns, the ordering of same-AV commands and whether buffs truly persist across each resumed attack.

The audit first reconstructs the entire event history. It then varies both Mocked Gaze recipients over all 16 ordered pairs and keeps the same commands including waits and forced steps. The successful pairs start with Pearl and end with SW, Yao Guang or Aha. Removing Pearl's first Gaze energy alone leaves 175.6917/180 at 69.767442 AV. Removing Yao Guang's energy from The Game Is On leaves 170.5493/180 at 181.640551 AV. A failure can mean the queue changed or a command became illegal. Another rotation could recover. Three successes in sixteen are conditional on this trace and all its other rolls. This does not estimate a player's overall win chance.

## What the search can see

- [showcase.json](showcase.json) contains displayed stats, level 80, assumed max traces, fixed cones and sets, stage bonuses and selected passive settings. The stage profile implements Supreme Joy only. Editing its ID alone cannot select another effect.
- [blind.py](blind.py) starts with three possible initial archetypes. It scores and prunes a beam of possible next actions using remaining enemy HP, AV, buffs, resource economy and turn readiness. No learned rotation, observed phase times or combat totals are inputs. Repeating a seed after learning that it succeeds measures reproduction time.
- [encounter.py](encounter.py) schedules gauges, independent Gaze targets, incoming delays, enemy events, actions, extra turns, interrupts, Instants, energy and defense. It stops on team loss, boss defeat, an event guard or the 300 AV deadline. The search requires all allies alive and a finish strictly before 300. Ally gauge ties use party index after enemy clocks and the Instant. [settings.py](settings.py) handles account passives. A character in the party activates its own passive.
- [king.py](king.py), [party_actions.py](party_actions.py), [hits.py](hits.py) and the pure hit formula from [damage.py](damage.py) implement the stage, actions and damage. See [enemy assumptions](KING.md), [party timing](ACTIONS.md) and [damage rules](HITS.md). No calls use the old final-hit example in damage.py.

`--speed sheet` uses whole displayed SPD plus the stage bonus. `mid` adds 0.5 each. `fitted` uses a separate queue-based sensitivity estimate. Four comma-separated combat speeds with matching integer parts are accepted. `--pearl eagle` removes the Dreamlit set's 5.94 SPD and Pearl's set buffs and gives Pearl 25% advance on ult. `--delta 0 0 2.3 0` changes Pearl's SPD by one hypothetical roll. Gear feasibility and the cost in other stats require a separate check. Use `--gaze Pearl YG` to condition targets or omit it to sample them. Use `--castorice on`, `--sw on` and `--aha on` for global settings. Castorice survival handling is approximate. The main example leaves her off.

## Interpreting results

**MODEL_CLEAR** means a seeded sampled route replayed through the same code successfully. **SCENARIO_CLEAR** uses a diagnostic crit mode. **INCOMPLETE** means search failed to establish a clear within its limits. Replay checks implementation consistency. A beam can discard a winning branch and can favor a route using future random outcomes. It gives neither an impossibility proof nor an optimal adaptive policy.

The most consequential remaining checks are partial-turn interrupt rules, the order of Elation Skills inside an Instant, enemy control and Meme timing, per-hit target selection, kill attribution, ordinary weakness breaks, reserve refills and Himeko timing. A speed tie can disappear with exact relic rolls. Confirm these before spending resources on the candidate.
