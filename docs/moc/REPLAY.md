# Replaying the 4.7 Hoolay clear

[Showcase](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=10s) · [Recorded inputs and builds](README.md) · [Stage sources](../MOC_DATA.md) · [Controls](../../solver/README.md#replay-the-hoolay-showcase)

**What works** — The simulator can execute all 50 recorded commands in less than 150 AV per wave. The example takes **147.688 AV** and **149.847 AV**. It assumes [one different pair of gloves on Tingyun](README.md#the-end-card-puts-tingyun-ahead-of-trailblazer). The printed build swaps two turns and fails at command 13. The model still disagrees with some damage numbers in the video. The actual equipped gloves and hidden rolls remain unknown.

The [earlier blind attempts](README.md#what-could-be-recovered-without-seeing-the-run) predicted parts of the rotation. This replay uses the commands from the video. The [separate planner](SEARCH.md) finds different rotations from scratch with the printed gloves.

## Try it

Run `python solver/web_ui.py --port 8790` from the repository root, then open [MoC · Hoolay replay](http://127.0.0.1:8790/moc). For a terminal log or a packet-by-packet JSON export use Python 3.12.

| Experiment | Command | First result to check |
| --- | --- | --- |
| [Unforced clear](http://127.0.0.1:8790/moc?seed=52) | `python tools/moc_run.py --seed 52 --inputs` | 50 commands. An early Sableclaw blast supplies the Energy that the first Aha turn did not. |
| [Same rolls, printed gloves](http://127.0.0.1:8790/moc?seed=52&gear=card) | `python tools/moc_run.py --seed 52 --gear card` | Tingyun acts at 87.648 AV. Trailblazer needs 88.225. |
| [Missed Ult](http://127.0.0.1:8790/moc?seed=1) | `python tools/moc_run.py --seed 1` | Trailblazer has 151.664/160 at the first Ult. |
| Fix enemy choices only | `python tools/moc_run.py --seed 1 --condition enemies` | Trailblazer has 156.466/160 at the next Ult. |
| [One interpretation of the footage](http://127.0.0.1:8790/moc?seed=1&condition=example&reset=carry) | `python tools/moc_run.py --seed 1 --condition example --carry --out ../hoolay.json` | Inspect both Aha attacks, the phase change and the last four HP values. |
| Repeat the fixed strategy | `python tools/moc_run.py --seed 1 --trials 350` | Shows winning seeds and the first rejected input for every loss. |

The [driver](../../solver/moc_replay.py) requests a button press or waits for a prompt. The [engine](../../solver/moc.py) checks each request and computes all damage, AV, SP, Energy and charge. No HP thresholds, encounter timestamps or victory flags are supplied by the input script. The example target overrides are listed at the top of the driver. With `--condition example` it sets the wolf types, eight chosen enemy targets and two lists of ten Aha bounces. CRITs, Welt's debuffs and other attack bounces still roll. Seed numbers are local to this implementation.

## What actually has to go right?

**Wave one, 1:02–1:15.** At [the first blast](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=62s), Rebel hits Trailblazer, Mem and Tingyun. Mem routes its Energy to Trailblazer. In the controlled example, Trailblazer goes from 127.776 to 151.664. One more hit on either Trailblazer or Mem adds 10 base Energy at 119.4394% ERR. Only 8.336 fits. The model counts that amount toward Mem's charge. It predicts 11% before Trailblazer's Ult, 52% immediately afterward and 96% on the last Trailblazer turn of this wave.

If Shadow survives unbroken and gets its action, two of the five eligible targets work. With aggro weights 75, 100, 100, 100 and 100, their combined probability is **200/475 ≈ 42.1%**. Breaking Shadow early removes the roll entirely. This is a conditional probability for one attack.

**Aha and the next Ult.** At [1:49](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=109s) the damage display reaches 186,806. The [event parameters](../MOC_DATA.md#ahas-natural-turn-without-an-elation-ally) and the modeled target effects give the following calculation when the unbroken reduction is absent.

```text
Per enemy bounce = 9398.516 × 3 × (1 + 5P / (P + 240)) × 0.625 × 1.10 × 1.16
Wave 1, P = 20    6 × 31,134.392 ≈ 186,806
Wave 2, P = 35    7 × 36,795.190 ≈ 257,566
```

That leaves four ally bounces in wave one. Each gives 2 base Energy. Keep the Eclipse wolf and the other incoming hits from the example. Two bounces reaching Trailblazer or Mem leave **158.854/160** at the next Ult. Three give **161.243 before the cap**. With four independent uniform selections among five allies, the conditional chance of at least three on those two targets is 17.92%. This does not identify the order or split between owner and Mem.

**A counterexample matters.** Seed 52 has only one qualifying ally bounce. Its Sableclaw wolf hits Trailblazer, Mem and Tingyun, giving Trailblazer another 20 base Energy. The three-bounce requirement is specific to the previous scenario. Rejecting every run with fewer than three would lose a winning route.

**Last Ult.** With the example's attacks, 5 Energy after Himeko's prior Ult, 60 from Tingyun, two 5-Energy turn starts and four 18-Energy Assists sum to **147/150**. Hoolay's final area attack adds 15 base Energy. An alternative earlier source can change this requirement.

## The second bar

Hoolay's two bars share wave two's clock. The first bar ends at 81.758 AV in the controlled replay. The next automatic Decimation hits the new bar. The 4% delay on a Weightless enemy at 250.8 SPD gives 1.595 AV, which appears as 2 on the HUD.

`--carry` tests two linked hypotheses. Late hits can reduce Toughness between lethal damage and the phase insert. If they break, the new bar can retain the broken damage multiplier while its Toughness resets. The default keeps the normal 10% reduction on an unbroken new bar. Neither option assigns HP from the recording.

| Remaining HP after each attack | [Video, 3:52–5:15](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=232s) | Seed 1, example targets, normal reset | Same rolls, late break and carry |
| --- | ---: | ---: | ---: |
| First automatic Decimation | 89% | 90% | 89% |
| Second automatic Decimation | 83% | 84% | 83% |
| Welt calls Himeko | 78% | 80% | 78% |
| Himeko Ult | 58% | 62% | 58% |
| Aha | 52% | 57% | 52% |

Both versions can clear. The agreement on rounded HP supports testing the hypothesis. It does not prove the mechanism. For example the first automatic reads 647,360 in the video and the carry model deals 646,261. The final Ult display is 1,124,403, while the carry model counts 839,527 toward damage through the lethal hit. Late hits, True DMG, buff expiry and display accounting need independent checks.

## Scope and ways to help

The first 350 seeds with the alternate gloves, normal reset and no fixed targets gave **13 simulated wins**. Of the failures, 222 stopped at the first Trailblazer Ult, 43 at Himeko's Ult after Mem's attack and 21 at the following Trailblazer Ult. These are counts for this input script under a specific model. They cannot establish the chance of clearing in the game, or rule out any other rotation.

This experiment covers the four characters, cones, set effects, traces and first-cycle actions described in [the build section](README.md#equipment-as-shown). Enemy selection, Mem's fractional charge and buff expiry are modeled assumptions. The full range of Moon Rage and mark branches, kill Energy, targeting exceptions, and Ultimate input windows still need tests. The driver reports the first unavailable command. Its failure cannot establish that a team is incapable of clearing.

A short recording of a lethal multi-hit attack on a nearly broken first bar would help distinguish the two phase rules. Include the first attack after the bar resets and the debuff icons. See [clips and tests we need](../HELP_WANTED.md) and [the automated checks](../../solver/test_moc.py).
