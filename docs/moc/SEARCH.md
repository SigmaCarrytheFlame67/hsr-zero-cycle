# Five Hoolay rotations found from the printed gear

[Replay route 186 locally](http://127.0.0.1:8790/moc?mode=plan186) · [Search from scratch](http://127.0.0.1:8790/moc?mode=settle&gear=card&seed=186) · [Showcase](README.md#rotation-from-the-video) · [Damage differences](REPLAY.md) · [Source data](../MOC_DATA.md)

**Try [route 186](card-186.txt) first.** Himeko • Nova E0, Welt E4, Remembrance Trailblazer E6 and Tingyun E6 clear both waves within 150 AV each in the simulator. Leave Tingyun on her printed 182.852 SPD. She acts just before Trailblazer on her second turn. This swap prevents the exact showcase inputs with the printed gear, but allows other rotations.

The [planner](../../solver/moc_search.py) receives the four [builds](README.md#equipment-as-shown), a roll seed and search limits. The showcase informed the model. The search reads no saved rotation, forces no targets and uses the normal phase reset. It replays each solution in a fresh battle. These are simulations awaiting an in-game test.

| Inputs and interactive replay | Commands | AV spent in waves 1 and 2 | Branches tried | Planning and replay on one machine | Same inputs on seeds 1001–11000 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Route 186](card-186.txt) · [replay](http://127.0.0.1:8790/moc?mode=plan186) | 50 | 147.688 / 149.847 | 1,716 | 4.08 s | **16 / 10,000** |
| [Route 1](card-1.txt) · [replay](http://127.0.0.1:8790/moc?mode=plan1) | 50 | 147.688 / 149.847 | 2,198 | 4.71 s | **11 / 10,000** |
| [Route 16](card-16.txt) · [replay](http://127.0.0.1:8790/moc?mode=plan16) | 49 | 147.688 / 149.847 | 1,676 | 3.97 s | **5 / 10,000** |
| [Route 181](card-181.txt) · [replay](http://127.0.0.1:8790/moc?mode=plan181) | 50 | 147.688 / 149.847 | 1,658 | 3.48 s | **5 / 10,000** |
| [Route 28](card-28.txt) · [replay](http://127.0.0.1:8790/moc?mode=plan28) | 48 | 147.688 / 149.847 | 1,690 | 3.98 s | **0 / 10,000** |

Routes 186, 16 and 181 let every pending Assist and restart finish before another Ult. They keep the wave-entry Ult window before the free Skill. The planner also drops any branch entering Moon Rage on these three searches. All replays include the [enemy mechanics](../MOC_DATA.md#bloodlust-moon-rage-and-irate), including when a different roll triggers Moon Rage.

All five win on the original seed. The finishing margins there are roughly 40,696, 6,871, 30,837, 48,825 and 46,383 damage in table order. The closest route 186 repeat had only 1,401 damage to spare. These differences are small relative to the unresolved damage discrepancies. A planning win stays visible even with no repeats. Zero repeats in a sample cannot establish impossibility.

The trials fix all player choices and waits. They reroll enemy targets, wolf types, bounces, debuffs and CRITs. If a changed schedule requires a new decision, the route stops. The planner can see the simulated future for one seed. A player can react to changed prompts, which this strict test never does. These counts measure replayability inside the model. They are too small to establish which plan is best in game.

## Compare the elite Energy reward

The table uses **15 base Energy per elite kill**, inferred from enemy rank. Select **Energy per elite kill** to try 10 instead. Both values are model assumptions. The replay holds commands, waits, gear and seed fixed and reports the first unavailable action under the other setting.

- [Seed 186](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/moc.html?mode=plan186&seed=186&elite=10) stops after command 22 at the lower reward. Himeko has 148 of the 150 Energy she needs.
- [Seed 1326](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/moc.html?mode=plan186&seed=1326&elite=10) clears on the same 50 commands under both assumptions.

```sh
python tools/moc_solve.py --load docs/moc/card-186.json --seed 186 --compare
python tools/moc_solve.py --load docs/moc/card-186.json --seed 1326 --elite-energy 10 --compare
```

## Playing route 186

1. **Inputs 7–10.** Press Himeko's self Assist. Let the attack land, then use Welt Ult → Himeko Ult. Shadow needs to hit Trailblazer or Mem for the next Ult. Himeko, Welt or Tingyun taking that hit left Trailblazer at 151.664/160. With this formation Trailblazer and Mem together have 200/475 aggro, approximately 42.1%.
2. **Inputs 22–26.** On wave two, Welt Ult → Himeko Ult before Nova's free Skill. Wait for the first wolf attack, then use Tingyun's Ult on Himeko. Welt calls Nova. Himeko needs to be at 150 before Welt takes his extra action.
3. **Input 37.** Use Welt's Ult when both new wolves arrive. All four species orders occurred across the 16 fresh wins.
4. **Inputs 45–50.** At 149.847 AV, Trailblazer calls Nova, uses Basic on Hoolay and Ults. Let automatic Verdict resolve. Use Himeko Ult, Mem Support on Himeko and Himeko's self Assist.

The [controlled replay](../../tools/moc_hits.py) changes the first wolf on the original seed and 16 repeat seeds, keeping the other decisions fixed. Sableclaw centered on Welt preserved all 17 wins. Centering on Himeko kept 15. No other wolf and target pair won in these trials. Two Eclipse hits on Himeko got past the immediate Energy check but later failed. The probability of rolling Sableclaw centered on Himeko or Welt alone is 0.5 × (75 + 100) / 475 ≈ 18.4% under equal wolf weights. It leaves out the kill and every other condition.

## Why route 9 was rejected

The [old 48 commands and earlier winning seeds](rejected-9.json) are kept for testing only. The first model gave Hoolay his ordinary sequence even after six enemy attacks in one bar. On seed 9, attack six happens at 121.231 AV. Moon Rage brings Hoolay to zero remaining AV with three Irate. Even allowing immediate Ult inputs, Welt Ult → automatic Decimation → Trailblazer Ult only postpones him. Irate goes 3 → 2 → 1 → 4. Hoolay loses 60 Toughness and takes 25% delay.

He uses Skill04 at 130.972 AV and delays the team. Among the 40 former wins, including the planning seed, 23 now lose an ally and 17 cannot issue the scheduled Tingyun Basic after input 42. The [regression test](../../solver/test_moc_rage.py) replays all 40. This rejects that sequence under the revised rules. It says nothing about a player adapting the ending.

## Two quick tests for players

1. Use Himeko's own Assist at 42.420 AV. Try to queue Welt's Ult **before the Assist damage** and Himeko's Ult **after it**. Keep the turn list and Decimation counter on screen. The model predicts 3 → 5 → 7 → 9, followed by automatic Decimation. This tests the openings of routes 1 and 28.
2. For route 28, finish the first wave partway through Himeko's Ult. Try to insert Welt's Ult when the new enemies appear and before Starblazer resumes. The [restart script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_HimekoNova_00_Ability.json#L10206-L10303) has wave and phase callbacks and allows an Ult insertion. A [player's guide](https://www.hoyolab.com/article/45832934) also describes carrying unused attacks into the next wave. The exact timing relative to the free entry Skill still needs a clip.

A failed attempt with the button visible is useful. Share [the first difference](../CONTRIBUTING.md#report-the-first-mismatch), with your UID hidden. No full clear required.

## Other reset cues and Energy math

In this formation Himeko has 75 aggro. Welt, Trailblazer, Mem and Tingyun each have 100. Probabilities assume the attack uses ordinary aggro and everyone is alive.

Routes 16 and 181 wait longer for Trailblazer's first Ult. In the single-target intervention on seed 16, Shadow hitting Welt, Trailblazer or Mem all worked. On seed 181 a hit on Himeko also worked. Tingyun failed later in both. Those experiments keep the rest of the decisions and the seed fixed.

| Check | Route 1 | Route 28 |
| --- | --- | --- |
| Wave 1 · Shadow's opening attack | Trailblazer or Mem. Either gives the last 8.336 Energy to Trailblazer for input 10. Conditional probability 200 / 475 ≈ 42.1%. | On seed 28 the successful target is Himeko. Every other target leaves Mem at 99% at 147.688 AV. Conditional probability for Himeko is 75 / 475 ≈ 15.8%. |
| Wave 2 · first wolf | Sableclaw's blast centered on Himeko or Welt. Watch for Himeko to be hit, then for the wolf to die by the end of Welt's Assist. | The example has Eclipse hitting Tingyun. This is an observed simulated outcome. Its necessity has not been established. |

**Why Himeko needs the hit and the kill on routes 1 and 186.** At command 26 she needs 150 Energy. Her previous Ult leaves 5. The free Skill adds 30, Tingyun's Ult 60 and two Assists 18 each. That is 131. The wolf hit adds 10 and the kill adds 10 in the model, for 151 before the cap. Either source alone leaves 141. The hit value comes from the attack data. [Prydwen](https://www.prydwen.gg/star-rail/guides/introduction-to-the-game) describes the usual 10 on a kill. The specific stage's kill reward still needs direct confirmation.

If the first wolf is equally likely to be either type, the Sableclaw-and-hit condition alone has probability 0.5 × (75 + 100) / 475 ≈ **18.4%**. That excludes whether the wolf actually dies, prerequisites in wave one and every later roll.

[The controlled experiment](../../tools/moc_hits.py) changes only the indicated choice and continues from the same seed. The number of following draws can change when an enemy survives. It tested both species and all five targets on seed 1 and its 11 fresh wins. Sableclaw centered on either Himeko or Welt preserved the win on all 12. In two cases Eclipse hitting Himeko also got the Ult ready, then failed after command 34. No other combination cleared in these tests. A different set of CRITs or bounces could change the result.

**A non-obvious SP decision** matters near the end. On route 1, Tingyun uses the last SP to buff Himeko. At 145.934 AV Himeko uses Basic for one SP and 20 base Energy, consistent with [her level-six Basic](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarSkillConfig.json) and the [attack script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_HimekoNova_00_Ability.json#L81-L225). Trailblazer spends that SP on Skill at 149.847 AV and reaches 160 Energy. The Ult triggers Verdict and gives Mem enough charge to advance Himeko for another Assist and the final Ult.

## Reproduce the result

Run with Python 3.12 from the repository root. Choose fewer workers on a smaller machine.

```bash
python tools/moc_solve.py --seed 186 --finish-assists --avoid-rage --verify 10000 --workers 6 --out ../route-186.json
python tools/moc_solve.py --seed 181 --finish-assists --avoid-rage --verify 10000 --workers 6 --out ../route-181.json
python tools/moc_solve.py --seed 16 --finish-assists --avoid-rage --verify 10000 --workers 6 --out ../route-16.json
python tools/moc_solve.py --seed 1 --verify 10000 --workers 6 --out ../route-1.json --inputs-out ../route-1.txt
python tools/moc_solve.py --seed 28 --verify 10000 --workers 6 --out ../route-28.json
python tools/moc_solve.py --load docs/moc/card-1.json --seed 1284 --trace-out ../events.json
python tools/moc_hits.py
python -m unittest discover -s solver -p "test_moc*.py"
```

[Plan 1](card-1.json), [plan 16](card-16.json), [plan 28](card-28.json), [plan 181](card-181.json) and [plan 186](card-186.json) include the raw decisions, original enemy hits, Instant bounces, winning verification seeds and first failure counts. The saved random outcomes are diagnostics only. Replay uses the action list and generates the rolls again.

[The automated tests](../../solver/test_moc_search.py) run the planner with access to the showcase driver and saved-path loader disabled, replay all five examples and every published fresh win, compare the player prompts, and change opening targets independently. The solver retains ten states per decision layer, compares carried resources at wave entry, and can retry the last fifth of wave two at triple width. The ranking is a heuristic. It prefers Himeko for single-target buffs and favors her Assist over a Basic while SP is available. `--wide` relaxes those two filters. Himeko's individual Pulse choices still use the kit's automatic policy. A failed search leaves other possibilities open.
