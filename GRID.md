# Comparing SPD and Pearl's relic set

> **Historical experiment.** After a tie-order correction, the seed-17 regression test returned `INCOMPLETE`. Earlier successful traces and timing figures are preserved for comparison. See [the results index](results/README.md).

Run `python speed_grid.py --out grid.json` to search six variations of the [fixed E0 team](showcase.json). Each run starts with the displayed integer speeds and independently searches for actions. The grid passes no move order, enemy outcomes or timing targets to the search.

| Pearl's set | No change | +2.3 SPD | +4.6 SPD |
|---|---:|---:|---:|
| Dreamlit Actor | 172 | 174.3 | 176.6 |
| Eagle of Twilight Line | 166.06 | 168.36 | 170.66 |

These are Pearl's combat speeds including the stage bonus. The [set effects](https://hsr.gachabase.net/relics/release/4.7.0/17128178?lang=en) are handled by the simulator. Eagle removes 6% of Pearl's 99 base SPD, or 5.94, and grants 25% action advance after each Ultimate. Pearl loses her own Dreamlit buffs, while Aha can still provide hers. **Supply only the substat difference** in the grid.

## Custom comparisons

```sh
python speed_grid.py --sets eagle --seed 5 --seeds 3 --width 12 --seconds 5
python speed_grid.py --delta 0 0 0 0 --delta -2.3 0 2.3 0 --out changes.json
```

Repeat `--delta` for each candidate. The four numbers are flat SPD changes for Silver Wolf, Yao Guang, Pearl and Aha in that order. Explicit changes replace the default list. Use `--sets dreamlit` or `--sets eagle` to limit the comparison to one set. In Python, `speed_grid.compare()` returns the same report.

The default uses one seed starting at 1, beam width 6, at most 10,000 explored states and two seconds **per candidate and seed**. Adjust these with `--seed`, `--seeds`, `--width`, `--limit` and `--seconds`. Each build gets the same consecutive seeds. Different turn orders can consume a seed's random draws differently. A time limit may also yield different state counts on different machines.

## Reading the report

The console lists per-trial combat speeds, states explored, progress score, phase, elapsed AV, Ultimate counts, enhanced basics and status. The JSON adds budgets, per-build totals and individual trial details. The score is 100 × (1 − remaining modeled boss HP / starting modeled boss HP), using the encounter's estimate for later phases and Voracity. It describes the returned state. Phase 4 means all three phases ended. On an incomplete search, the returned state may precede the deadline. If no state is available for a seed, the mean score is left blank.

Count a `MODEL_CLEAR` only when its actions replay successfully in the simulator. A count over seeds measures how often a fresh search found a model clear. Each seed can get a different strategy, so the count cannot establish the success probability of one rotation. `INCOMPLETE` leaves open the possibility of a better route.

This experiment keeps non-SPD stats fixed. A positive change may require replacing other useful rolls, and a negative change may remove a roll the original build never had. No row guarantees a feasible relic allocation. Check actual pieces with the [relic rules](ROLLS.md) before applying a suggestion.
