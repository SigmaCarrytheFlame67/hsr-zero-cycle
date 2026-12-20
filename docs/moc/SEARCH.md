# Two Hoolay rotations found from the printed gear

[Search locally](http://127.0.0.1:8790/moc?mode=search&gear=card&seed=1) · [Recorded rotation](README.md#rotation-from-the-video) · [Replay assumptions and damage differences](REPLAY.md) · [Source data](../MOC_DATA.md)

**The build card can clear in this simulation.** The card's 182.852 SPD Tingyun goes before Trailblazer on her second turn. This rules out the exact [showcase sequence](REPLAY.md) with those stats. The planner finds other ways to use the earlier turn. The video informed the character and encounter model. The [search](../../solver/moc_search.py) starts with the four [builds](README.md#equipment-as-shown), rolls all targets and uses the normal phase reset. It reads no saved inputs.

| Candidate | Commands | AV used in waves 1 and 2 | Branches tried | Planning and replay on one machine | Same inputs on seeds 1001–11000 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Route 1](card-1.txt) · [interactive](http://127.0.0.1:8790/moc?mode=plan1) | 50 | 147.688 / 149.847 | 2,198 | 4.65 s | **11 / 10,000** |
| [Route 28](card-28.txt) · [interactive](http://127.0.0.1:8790/moc?mode=plan28) | 48 | 147.688 / 149.847 | 1,690 | 3.82 s | **0 / 10,000** |

Both routes win again on their original planning seed. The last damage packets exceed remaining HP by approximately 6,872 and 46,383 respectively. Both are sensitive to errors in damage, turn priority and buff expiry. These are candidates for in-game testing. The gear card itself has rounding uncertainty. The simulator has not reproduced every damage number in the showcase.

The extra trials keep every target choice by the player, input and wait fixed. They use fresh enemy targets, wolf types, attack bounces, debuff rolls and CRITs. A wait can fail if the game asks for a different action. The planner sees one simulated future at a time. A player can react to changed prompts, which this strict test never does. The counts describe these particular strategies in the model. A planning win stays visible even with no repeats.

## Two quick tests for players

1. Use Himeko's own Assist at 42.420 AV. Try to queue Welt's Ult **before the Assist damage** and Himeko's Ult **after it**. Keep the turn list and Decimation counter on screen. The model predicts 3 → 5 → 7 → 9, followed by automatic Decimation. This one test covers both openings.
2. For route 28, finish the first wave partway through Himeko's Ult. Try to insert Welt's Ult when the new enemies appear and before Starblazer resumes. The [restart script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_HimekoNova_00_Ability.json#L10206-L10303) has wave and phase callbacks and allows an Ult insertion. A [player's guide](https://www.hoyolab.com/article/45832934) also describes carrying unused attacks into the next wave. The exact timing relative to the free entry Skill still needs a clip.

A failed attempt with the button visible is useful. Share [the first difference](../../CONTRIBUTING.md#report-the-first-mismatch), with your UID hidden. No full clear required.

## What to reset for

In this formation Himeko has 75 aggro. Welt, Trailblazer, Mem and Tingyun each have 100. Probabilities assume the attack uses ordinary aggro and everyone is alive.

| Check | Route 1 | Route 28 |
| --- | --- | --- |
| Wave 1 · Shadow's opening attack | Trailblazer or Mem. Either gives the last 8.336 Energy to Trailblazer for input 10. Conditional probability 200 / 475 ≈ 42.1%. | On seed 28 the successful target is Himeko. Every other target leaves Mem at 99% at 147.688 AV. Conditional probability for Himeko is 75 / 475 ≈ 15.8%. |
| Wave 2 · first wolf | Sableclaw's blast centered on Himeko or Welt. Watch for Himeko to be hit, then for the wolf to die by the end of Welt's Assist. | The example has Eclipse hitting Tingyun. This is an observed simulated outcome. Its necessity has not been established. |

**Why Himeko needs the hit and the kill on route 1.** At command 26 she needs 150 Energy. Her previous Ult leaves 5. The free Skill adds 30, Tingyun's Ult 60 and two Assists 18 each. That is 131. The wolf hit adds 10 and the kill adds 10 in the model, for 151 before the cap. Either source alone leaves 141. The hit value comes from the attack data. [Prydwen](https://www.prydwen.gg/star-rail/guides/introduction-to-the-game) describes the usual 10 on a kill. The specific stage's kill reward still needs direct confirmation.

If the first wolf is equally likely to be either type, the Sableclaw-and-hit condition alone has probability 0.5 × (75 + 100) / 475 ≈ **18.4%**. That excludes whether the wolf actually dies, prerequisites in wave one and every later roll.

[The controlled experiment](../../tools/moc_hits.py) changes only the indicated choice and continues from the same seed. The number of following draws can change when an enemy survives. It tested both species and all five targets on seed 1 and its 11 fresh wins. Sableclaw centered on either Himeko or Welt preserved the win on all 12. In two cases Eclipse hitting Himeko also got the Ult ready, then failed after command 34. No other combination cleared in these tests. A different set of CRITs or bounces could change the result.

**A non-obvious SP decision** matters near the end. On route 1, Tingyun uses the last SP to buff Himeko. At 145.934 AV Himeko uses Basic for one SP and 20 base Energy, consistent with [her level-six Basic](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarSkillConfig.json) and the [attack script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_HimekoNova_00_Ability.json#L81-L225). Trailblazer spends that SP on Skill at 149.847 AV and reaches 160 Energy. The Ult triggers Verdict and gives Mem enough charge to advance Himeko for another Assist and the final Ult.

## Reproduce the result

Run with Python 3.12 from the repository root. Choose fewer workers on a smaller machine.

```bash
python tools/moc_solve.py --seed 1 --verify 10000 --workers 6 --out ../route-1.json --inputs-out ../route-1.txt
python tools/moc_solve.py --seed 28 --verify 10000 --workers 6 --out ../route-28.json
python tools/moc_solve.py --load docs/moc/card-1.json --seed 1284 --trace-out ../events.json
python tools/moc_hits.py
python -m unittest discover -s solver -p "test_moc*.py"
```

[Plan 1](card-1.json) and [plan 28](card-28.json) include the raw decisions, original enemy hits, Instant bounces, winning verification seeds and first failure counts. The saved random outcomes are diagnostics only. Replay uses the action list and generates the rolls again.

[The automated tests](../../solver/test_moc_search.py) run the planner with access to the showcase driver and saved-path loader disabled, replay both examples and all published fresh wins, and change the opening targets independently. The solver retains ten states per decision layer, compares carried resources at wave entry, and can retry the last fifth of wave two at triple width. The ranking is a heuristic. It prefers Himeko for single-target buffs and favors her Assist over a Basic while SP is available. `--wide` relaxes those two filters. Himeko's individual Pulse choices still use the kit's automatic policy. A failed search leaves other possibilities open.
