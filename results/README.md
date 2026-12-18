# Recorded runs and simulation results

## King Pom-Pom, 4.7 Apocalyptic Shadow

Start with the [recording](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/), [timestamped action notes](pom-pom/fox-notes.md), [reference Energy ledger](pom-pom/reference-branch.csv) and [kill-credit study](pom-pom/kill-branches.csv). The recording shows a 4,000-point clear. The model checks whether Evanescia can afford all eight Ultimates in the selected order. It has not reproduced the full damage and RNG sequence. The [direct damage cases](pom-pom/direct-hit-cases.csv) give coefficients before modifiers. No row certifies a clear.

Run the following from the repository root with Python 3.12. No account or network connection is needed.

~~~sh
cd results/pom-pom
python fox.py
python kill_check.py
~~~

The two JSON files are minimal parameter excerpts for the ERR rope and signature light cone from the [4.7 game tables](https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput). See [fox.py](pom-pom/fox.py) for the charge, bank and Party Trick updates. The [1,024 scenarios](pom-pom/fox-scenarios.csv) vary assumptions. The 298 that reach the final Ult are neither independent trials nor a win-rate estimate. E1 timing 3 is the cross-phase delay seen in the reference branch.

### Kill and shield checks

[Standard kill Energy](https://www.prydwen.gg/star-rail/guides/combat-and-exploration) is 10 base, or 14.02394 at this ERR before clipping. Each qualifying kill adds up to 5.84331 percentage points of Fox charge. I could not verify a separate reward for the [Daybreak Squadron variants](https://www.hsrarchive.cc/enemies/5014024/?monster=501402404). The model only grants the reward when the tested killer is Evanescia. A kill by Pommy or another ally supplies no direct reward to her. Five binary ownership flags separate the two phase-one deaths and three phase-two deaths. Early deaths are provisionally placed before the first phase-two Ult. The last death is processed after the second Ult. Actual last-hit ownership and ordering relative to each refund remain uncertain.

[Pearl](https://www.prydwen.gg/star-rail/characters/pearl) absorbs 60% with 200 Repellency per CB. [Evanescia](https://www.prydwen.gg/star-rail/characters/evanescia) converts half of ending teammate CB. Her [removal handler](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L4640-L4761) includes a PierceCost branch. Whether every shield debit contributes is under test.

The shield check uses independent, rounded HP observations as input and never uses target Fox readings to tune gains. It assumes no healing or other absorption in each interval. Total phase-two HP loss is 722 + 696 + 746 + 387 = 2,551. That implies about 3,826.5 absorbed damage, 19.1325 spent CB, 9.56625 transferred CB and 13.41565 Energy. The earlier 357 lost by Yao Guang implies another 1.33875 CB. These are observational diagnostics, not a forward damage simulation.

| Window | Previous reference | Same owners with shield recovery | Approximate video |
|---|---:|---:|---:|
| 0:30 | 87.65% | 88.43% | 88% |
| 1:56 | 60.03% | 66.40% | 65% |
| 2:18 | 96.55% | 102.92% | 102% |
| 2:52 | 36.79% | 41.82% | 54% |

The last two model columns use one phase-one kill, the phase-two Quantum kill and no re-banking of the clipped refund. Across all 128 combinations the largest 2:52 result is 50.58371%. The remaining gap rules out these specific variants if the 54% reading is accurate. The branches do not cover all damage, expiry and kill timings. Blank cells mean the branch stopped before that event or no kill was credited at that timestamp. Use the 2:54 pre-Ult column for a common comparison.

Older audits, ledgers and scripts in this folder preserve the investigation history. In particular Eva-ledger.csv used inferred opening grants. Use fox.py and kill_check.py for the current experiments.

## HoS and Asat Pramad

[Search design](../FULL.md) · [showcase](https://www.youtube.com/watch?v=I097o7uXkRw) · [recorded timeline](asat/timeline.csv) · [conditional AV replay](asat/hos_av.py) · [counterfactuals](asat/counterfactuals.py) · [speed grid](asat/speed-grid.json).

The [historical candidate](asat/candidate.json) and associated target checks predate a tie-order correction. Treat the saved MODEL_CLEAR label as an obsolete diagnostic. A current blind clear has not been validated. The filmed AV replay uses calibration. It is separate from the prospective search.
