# A blind reconstruction of a one-cost Hoolay clear

[EiDehGaming’s annotated clear](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=10s) · [Archive entry](https://theherta.com/archive?id=run_1gvr8ma) · [Build cards](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=1610s) · [Stage data and assumptions](../MOC_DATA.md)

The 4.7 Hoolay filter in the archive returned no cost-zero entry and three entries at cost one when checked. This is one of them. The archive doesn't establish a minimum for all players. The stage is Memory of Chaos 12, Survival of the Fittest, first side. Each wave has a fresh 150 AV budget for a zero-cycle attempt. Hoolay's second HP bar shares the second wave's clock.

**[Search the end-card gear](SEARCH.md)** for a new rotation or **[run the replay](REPLAY.md)** to check the recorded commands, change target rolls and compare gear. The following predictions were frozen before the replay existed.

## What could be recovered without seeing the run?

The person or program predicting a run should never receive the complete video or a saved rotation before freezing its prediction. Here a separate agent worked from staged disclosures. I kept each submission, including incorrect predictions, for comparison. The tables in those files are hypotheses.

| Frozen attempt | What was supplied | What happened |
|---|---|---|
| [1](attempt1.md) | Stage, characters, investments, cones | Predicted Welt's dimension and 167 SPD without Eagle. The showcase uses Trailblazer's dimension and a much faster Eagle Welt. |
| [2](attempt2.md) | Opening Ultimate and action sidebar | Estimated 176 SPD on Welt. The card reads 176.53. The prediction still spent SP on Welt's first attack. |
| [3](attempt3.md) | Four build cards and opening through Himeko's pre-turn Ultimate | Correctly expected Tingyun and Welt to bank Ultimates for wave two. Missed the early Trailblazer Ultimate and the switch to Verdict at the end of wave one. The predicted final fourth Welt turn never occurs in the video. |
| [4](attempt4.md) | Wave-one hit conditions and the second turns up to Tingyun's Basic | Recovered the 11% Mem checkpoint. Expected Welt to call the next Assist and leave two SP for wave two. The player saved the Assist for Trailblazer and spent the last SP on Skill. |

**The main mistake was assuming the last few SP and the two protocol counters were interchangeable.** Storing seven Decimation stacks, swapping to Verdict, opening the boss with two allies’ Ultimates and returning to Decimation produces two automatic Assists very early in the second wave. The opening also requires pressing Welt and Himeko’s Ultimates before Himeko’s Technique-triggered Skill is queued. A solver that offers a choice only at ordinary turn starts will miss this route.

## Equipment as shown

| Slot | Character · Light Cone | SPD | HP / ATK / DEF | CRIT Rate / DMG | ERR | Relics · Planar |
|---|---|---:|---|---|---:|---|
| 1 | E0 Himeko • Nova · S5 Today Is Another Peaceful Day | 104.90 | 2711 / 4052 / 1024 | 89.7 / 153.6 | 100.0% | As Navigator Isee Sees It · Fallen Star Anchorage |
| 2 | E4 Welt · S5 Holiday Thermae Escapade | 176.53 | 3639 / 2125 / 930 | 40.6 / 86.2 | 119.4% | Eagle of Twilight Line · mixed planars |
| 3 | E6 Remembrance Trailblazer · S5 Fly Into a Pink Tomorrow | 159.93 | 3904 / 1534 / 1352 | 29.7 / 234.4 | 119.4% | World-Remaking Deliverer · Amphoreus, The Eternal Land |
| 4 | E6 Tingyun · S5 Dance! Dance! Dance! | 182.85 | 3069 / 2506 / 1027 | 13.4 / 103.1 | 124.4% | Sacerdos' Relived Ordeal · Lushaka, the Sunken Seas |

All four are level 80. Himeko runs CRIT Rate / ATK / ATK / ATK. Welt runs CRIT Rate / SPD / ATK / ERR with 52.6% Effect Hit Rate. Trailblazer runs CRIT DMG / SPD / HP / ERR. Tingyun runs ATK / SPD / ATK / ERR. Welt's traces read **7 / 12 / 9 / 10**, so a blanket max-traces assumption changes his damage and delay. The SPD substats by piece, in head / hands / body / feet / sphere / rope order, are 0 / 4.60 / 0 / 0 / 0 / 2.30 for Himeko, 11.20 / 8.60 / 6.90 / 0 / 7.20 / 15.60 for Welt, 6.90 / 6.90 / 4.00 / 0 / 7.20 / 6.90 for Trailblazer and 9.50 / 6.30 / 9.20 / 0 / 9.50 / 4.60 for Tingyun. The 15.60 rope takes six maximum rolls. The equipment display rounds or truncates several stats.

### The end card puts Tingyun ahead of Trailblazer

At [0:25](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=25s), before anyone takes damage or Dance! Dance! Dance! advances the party, Tingyun shows **2,929 HP and 56 AV**. [Her build card](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=1621s) gives 3,069 HP and 182.852 SPD, which would show 55 AV. The card also predicts Tingyun's second turn at 87.648 AV, ahead of Trailblazer at 88.225. In the recording Trailblazer acts first.

Run `python tools/moc_gear.py` from the repository root. It reconstructs all 24 legal +15 relics using the [printed substats](../../solver/moc_builds.py) and [roll tiers](../../solver/card_relics.py), then tests the smallest equipment change that could explain the difference. The stated card stats are preserved. Himeko's calculated 89.80% CRIT Rate is right on a display boundary versus the card's 89.7%.

**Assumptions** — Same main stats and sets, exactly one piece differs, no damage reduction or shields, and the input and enemy hit order below. We apply the 24% Dance! Dance! Dance! advance, 25% Eagle advance, Amphoreus' 8% of base SPD while Mem is present and Tingyun's one-turn 20% haste after Skill. We use a continuous gauge, round up only for the AV display and keep full precision when subtracting incoming damage.

1. Only the hands can lose enough HP and speed together. Removing the printed HP rolls removes 7.776% of 1,799.28 base HP. Wave one's nine observed countdowns leave **4.30 SPD** on that piece. This gives 180.852 SPD and a second turn at **88.520 AV**, 0.295 after Trailblazer.
2. The first hit leaves four legal combinations of flat and percentage DEF. All four predict the same four wave-two countdowns. The final HP reading separates the last three possibilities. Only **10.26% DEF** with no flat DEF gives 1,109.363 DEF and the complete HP sequence.
3. The example keeps the card's ATK% and CRIT Rate lines. They are **unidentified**. Other simultaneous changes to gear, team effects or the assumed hit list could also explain the observations. This is a constrained reconstruction. Confirmation requires a combat stat screen or the equipment used at the time.

| HUD measurement in playback order | Recording | End card prediction | Single-piece example |
|---|---|---|---|
| Wave one AV, 0:25–2:05 | 56, 14, 2, 84, 47, 6, 11, 5, 41 | 55, 13, 2, 85, 46, 5, 9, 3, 39 | 56, 14, 2, 84, 47, 6, 11, 5, 41 |
| Wave two AV, 2:54–5:19 | 9, 7, 19, 23 | 8, 6, 18, 25 | 9, 7, 19, 23 |
| HP after Rebel, Eclipse, Hoolay splash, Hoolay AoE | 2037, 1443, 965, 329 | 2144, 1527, 1032, 371 | 2037, 1443, 965, 329 |

The [calculation](../../solver/moc_gear.py) gives the timestamp and clock reference for each reading. It checks timing and damage **received** only. Turn order and how many enemies each attack hits also affect Energy, which needs a separate check.

## Rotation from the video

Timestamps identify sections to inspect. They are playback times, independent of the action clock. H means Himeko • Nova, W means Welt, R means Remembrance Trailblazer, and T means Tingyun. “Call” spends the shared Assist. W and R get their own action afterward. “Self” is Himeko's own Assist. “Auto” is the free attack triggered by the current protocol.

### Wave one

| Video | Inputs and intervening events | Checkpoint |
|---|---|---|
| [0:10](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=10s) | R's Technique field. Enter with H's Technique. T Ult → H immediately. | DDD advances the team. Start with enough Technique uses to fill T. |
| [0:24](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=24s) | R Skill summons Mem. T Skill → H. W calls H for Decimation, then Basic on Rocking Rebel. | 2 SP. Using Skill here costs two SP relative to Basic. |
| [0:36](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=36s) | Mem Support → H. W Ult, H Ult **before H's turn starts**. H self, auto Decimation. | The turn-start 5 Energy avoids the cap. Decaying Shadow needs enough Toughness left to act. |
| [1:02](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=62s) | Rebel's blast reaches R, Mem and T. Shadow needs to hit R or Mem. | R's Ult is ready on W's turn. Mem reads 11%. |
| [1:15](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=75s) | R Ult before R's own turn. W calls H and uses Skill on Rebel. | Mem reads 52% after R Ult. Shadow breaks during this sequence. |
| [1:38](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=98s) | R enhanced Basic with Mem, auto Decimation. T Basic on Rebel. | 0/9 before T's Basic. 3 SP afterward. |
| [1:46](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=106s) | Mem attacks. H self. W **saves the call** and uses Skill on Rebel. T Skill → H. | W's bounces need both enemies for the shown recharge. W and T bank their Ultimates. 1 SP, 7/9 and 96% Mem on R. |
| [2:06](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=126s) | R calls H to switch to Verdict. Shadow dies. R Skill. Mem Support → H. H self finishes Rebel. | 0 SP. Verdict 0/2. Decimation's 7/9 stays banked. H, W and T have Ults for the next wave. |

### Wave two, first HP bar

| Video | Inputs and intervening events | Checkpoint |
|---|---|---|
| [2:21](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=141s) | Queue W Ult then H Ult before H's free entry Skill. T Ult → H after H spends her bar. | W and T supply the two Verdict charges. The auto lands before the first wolf spawns. |
| [2:50](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=170s) | Wolf spawns. W calls H to re-enable Decimation. The call hits two targets, filling 7/9 to 9/9. Auto. W Basic then T Basic on Hoolay. | Two Basics rebuild to 2 SP. |
| [3:05](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=185s) | R Skill. Mem attacks. H Ult before her next action. R Ult, H self. | 1 SP. Hoolay is around 12%. The player relies on Hoolay getting his action for Energy. |
| [3:34](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=214s) | Hoolay's attack pair. W calls H and uses Skill. Mem Support → H. H self finishes the first bar. | Hoolay at 3% before the final self. 0 SP. Decimation reaches 9/9 as the bar changes. |

### Wave two, second HP bar

| Video | Inputs and intervening events | Checkpoint |
|---|---|---|
| [3:49](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=229s) | Decimation carries into the new bar. Hoolay attacks. T Basic because there is no SP. Wait for two wolves. | 89% boss HP. 1 SP. |
| [4:09](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=249s) | W Ult on R's turn, then R enhanced Basic with Mem. Auto Decimation. One wolf acts. | 2 SP. 83% boss HP. |
| [4:28](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=268s) | W calls H. The Assist kills both wolves. **H Ult on W's extra turn before W spends SP**, then W Skill. | 78% before H Ult, 58% after. 1 SP after W Skill. |
| [5:13](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=313s) | Aha Instant. Hoolay attacks. T Skill → H then T Ult → H. Mem attacks. | HP reads 891 / 1634 / 2115 / 329 after the enemy sequence. R Ult available. 0 SP. H is ahead of R. |
| [5:34](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=334s) | H self command, R Ult in the insert window, H's queued Assist damage, Mem Support → H, H self again, auto Decimation. | The order of input and damage differs here. 6/9 → 7/9 → 8/9 → 9/9. |
| [5:53](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=353s) | R calls H for Verdict, R enhanced Basic, H Ult. | The last Ult includes rejected inputs. The screen shows Battle Over around [6:19](https://www.youtube.com/watch?v=SbUpj1LnkG4&t=379s) with 1,124,403 total damage displayed for that sequence. |

## What still needs measurement

- Verify Tingyun's equipment during this attempt. A screenshot of her raw stats before entering or active stats with buffs visible would narrow down the other substats.
- The player's last-bar Energy claim gives a useful independent test. Remove Hoolay's last hit on H and the expected pre-Ult Energy is **147/150**. The 15-base-energy hit reaches the cap. Overcap cannot be saved for a future ordinary Ultimate.
- A displayed damage total can include several hits and True DMG. The clip alone does not identify all bounce, critical and debuff rolls. The [simulation](REPLAY.md) can finish with several different rolls. Several damage totals still differ from the recording.
