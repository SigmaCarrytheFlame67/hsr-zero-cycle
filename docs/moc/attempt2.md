# Hoolay floor 12, blind attempt 2

This revision uses the supplied entry and sidebar hints only. The detailed play after the opening is a prediction. I have not seen the showcase, a guide, or a rotation log. The checks below are for actions, resources and timing, not a verified damage clear. Attempt 1 remains separate.

## Reconstructing the start

My test build in team order is **Himeko 105.5, Welt 176, RMC 164, Tingyun 180** sheet SPD. The readings constrain ranges rather than exact decimals.

* Take RMC's dimension, two Tingyun Techniques and Himeko's attacking Technique. Himeko receives the free entry Skill. Queue Tingyun Ultimate on Himeko immediately at zero AV. Himeko starts at 75 + 30, so the 60-energy refill caps at 150 and wastes 15 if the free Skill resolves first. RMC has not established Verdict yet. This opening Tingyun Ultimate cannot count toward it.
* DDD advances all by 24%. RMC's 30% trace leaves 4600 gauge, so RMC acts at 4600 / 164 = 28.05 AV. The other characters have 7600 gauge. Before Amphoreus, subtract 28.05 from their opening AV. Tingyun has 14.17 remaining, Himeko has 43.99, and Welt has 15.13. With an 80 SPD Aha, the Aha marker has 96.95. These match the supplied readings within displayed precision.
* The stage's MonsterTemplateConfig has InitialDelayRatio 0.25 for Rocking Rebel 5013010 and 1 for Decaying Shadow template 8003040. RMC adds 0.50. Rocking Rebel first acts at 7500 / 174.24 = 43.04, or **+15.00** from RMC. Shadow first acts at 15000 / 227.04 = 66.07, or +38.02. The +15 icon must be Rebel under these assumptions. The +144 icon remains unidentified. A true cycle marker here would show about 122, so I did not use +144 as a clock.
* With Mem and Amphoreus, add 7.84 / 8.16 / 8.24 / 8.96 SPD from base stats. At the summon, preserve the distance already traveled. Welt now acts at 28.05 + (7600 − 176 × 28.05) / 184.16 = **42.51**, ahead of Rebel by 0.53 AV. Without Amphoreus Welt would act at 43.18, too late. Tingyun now acts at 41.55. RMC really does need to go first.
* For an RMC turn at 28.05, Welt sheet SPD must be about 173.72 to under 176.56 to cross Rebel only after Mem appears. A further constraint if Welt gets three wave-two turns with one DDD and no Eagle is (30000 − 2400) / 150 − 8.16 = 175.84. I choose 176 to satisfy both. Slightly lower is possible with Eagle or a different number of turns.

## Gear assumptions to test

Himeko wears ATK boots and ATK rope with an offensive four-piece such as As Navigator Isee Sees It and Fallen Star Anchorage. Prioritize CRIT and ATK. Her cone grants 60% DMG. Welt and Tingyun use ERR rope plus Lushaka for about 124.44% ERR and two 12% ATK transfers to slot one. Both can use two SPD pairs, especially to get 176 Welt and 180 Tingyun. Aim for enough Effect Hit Rate on Welt to land Slow and the cone's Vulnerability. RMC uses Eagle, Amphoreus and an ERR rope for 119.44% ERR. Eagle is a prediction to place the third RMC turn. The sidebar excludes ordinary Vonwacq on all three supports at these speeds and excludes Eagle on Tingyun if it triggers from her zero-AV Ultimate.

Use the opening three Source Energy immediately in every Himeko Ultimate, then three beams, pulse at three, three more beams, automatic final pulse and three random final hits. Choose Rebel in wave 1 and Hoolay in wave 2 if a focus prompt exists. The area packets and random bounces are not freely targetable.

## Wave 1, proposed play

SP assumes three on entry. I favor opening with RMC's manual Assist even though Himeko's energy is capped, because it establishes Verdict and gets RMC's first 4 energy. If the source shows a direct RMC Skill, this is the first place I would revise.

| AV | Decision and target | SP |
|---|---|---:|
| 0 | Free Himeko entry Skill. Tingyun Ultimate immediately to Himeko. | 3 |
| 28.05 | RMC calls Himeko, then on the extra turn uses Skill to summon Mem. | 2 |
| 41.55 | Tingyun Skill to Himeko. | 1 |
| 42.51 | Welt Skill on Rocking Rebel to Slow it before it moves. Seek bounces that also Slow Shadow. | 0 |
| 42.51 | Mem reaches 100%. Select Himeko. Insert Welt Ultimate on both enemies as soon as his bar fills, before Himeko attacks. Ideally let Mem reset first so Welt's refund contributes to the next advance. This is Verdict count one. | 0 |
| 42.51 | On the advanced Himeko turn, use her first Ultimate with Mem's Support, Benediction, Tingyun's opening buff and Weightless. Then use Himeko's own Assist. I want the Ultimate inside her turn so Tingyun E1 covers the trip to the next turn. | 0 |
| 86.11 | RMC calls Himeko again, then Basics Rebel. Cast RMC Ultimate after this Basic. That gives Epic, 40% Mem charge and the second allied Ultimate for an automatic Verdict Assist. | 1 |
| 88.86 | Tingyun Basic into Decaying Shadow, preferably to push its Lightning toughness toward break. | 2 |
| 96.81 | Welt Basic into the higher-HP slowed target, preferentially Rebel. This is the SP-saving branch. | 3 |
| 117.73 | Himeko own Assist. Her start restores another shared call. | 3 |
| 119.43 nominal | If not previously advanced, Mem attacks automatically and adds 5% plus RMC energy. | 3 |
| 129.65 | RMC calls Himeko and uses the Epic enhanced Basic into both. | 4 |
| 141.78 | Tingyun refreshes Skill on Himeko, then sends her second Ultimate to Himeko. DDD brings Welt into the cycle. This Ultimate starts the next Verdict pair. | 3 |
| 141.78 | Welt Skill into the higher-HP survivor. Bank his full bar for Hoolay. | 2 |
| 141.78–150 | If Mem fills again, advance Himeko. Use Himeko's second Ultimate before this last self Assist if both are needed. Prefer finishing the wave with a self Assist and keeping the Ultimate for Hoolay if damage allows. | 2 |

### Why this order

* First Mem starts at 90%. After summon, RMC Skill gives 35.83 energy, Tingyun's first turn 43.55, and filling Welt from 60 + 30 × 1.2444 to 120 contributes 22.67. About **102.05 total** supplies the final 10%. Neither the entry Tingyun Ultimate nor RMC's first 4-energy call happens after Mem arrives, so neither is part of this 102. If Welt's entry 30 is fixed, there is more room. If RMC's initial Skill energy does not count, this timing changes.
* At RMC's second turn, 80 + (4 + 30 + 10 + 4 + 20) × 1.1944 = **161.22**. This narrowly affords RMC Ultimate after a Basic. The two manual Assist refunds and Mem's first support action are important. RMC Eagle then places turn three at 86.11 + 7500 / 172.24 = 129.65.
* Himeko's post-Ultimate bar follows 5 refund + 18 self + 18 RMC + 18 Verdict + 5 turn start + 18 self + 18 RMC = **100**. The second Tingyun Ultimate supplies 60. This rotation is no longer waiting for a hit on Himeko for her second Ultimate.
* The first Tingyun Ultimate refund, three turn-start traces and Skill / Basic / Skill give (5 + 35 + 25 + 35) × 1.2444 = **124.44**. One 5-energy hit is enough. If Tingyun cannot be hit, use a second Skill on her second turn and keep Welt's second turn a Basic. That advances Tingyun's third turn to about 136.18 and costs two extra SP. In that branch the wave ends at zero SP and both first boss support turns need reconsideration.
* With both elites already Slowed before Welt's first Ultimate, his own refund and four E2 hits give 22 base. A slowed Basic and a full slowed Skill then give (22 + 23 + 45) × 1.2444 = **112.00**. A 10-energy hit on Welt is enough. If one elite was not Slowed, allow more incoming energy. Alternatively use two Welt Skills after his Ultimate, at a cost of two extra SP. Losing the two-SP carry is a serious boss-wave constraint.
* Mem's second pull is close. The RMC Ultimate, Epic Basic and Mem attacking give 55% directly. The other 45% needs about 450 energy after the first reset. RMC contributes about 98, Welt up to 120, Tingyun about 86 including her next refund, Himeko up to 150 before her second Ultimate. That lands near 100% if Welt's first refund occurs **after** the initial Mem reset and the party gains enough energy. Overflow, including Himeko's capped bar, must not be double counted. If Welt casts before the reset, another few percent may be needed from hits or kills.
* The shared stock is one, refreshed at the start of each Himeko turn under Semaphore. Himeko's own and automatic Assists consume no stock. All three paid calls here are by RMC, the only teammate that both maintains Verdict and gets the extra action. Welt would change to Decimation. Tingyun would give up her regular action. Himeko's own Ultimate resets the allowance of two free Assists but is not itself a teammate Ultimate.

## Wave 2, proposed play

This is less constrained by the hints. My first test would carry two SP, a full Welt bar, one allied Ultimate toward Verdict, and the late W1 Mem buff. Keep Himeko's W1 second Ultimate if the elites died without it. Assume fresh action gauges and no second Vonwacq bonus.

| AV | Decision and target | SP |
|---|---|---:|
| 0 | Himeko free entry Skill. Fire Welt Ultimate on Hoolay, applying Weightless before the automatic Verdict Assist from the W1 Tingyun pair. If Himeko entered full, use her Ultimate once debuffs are present, ideally before the wolves can absorb bounces. | 2 |
| ~38–48 | Expect the boss to act. Do not count on Imprisonment. Prefer hits into Tingyun and Welt and avoid losing Mem. | 2 |
| 52.92 | Tingyun Skill on Himeko, for the next two-turn energy cycle and SPD. | 1 |
| 54.30 | Welt Skill into Hoolay, using the wolves as incidental targets. | 0 |
| 58.06 | RMC Assist then Basic into Hoolay. If RMC is already full, use the Ultimate between these and turn the Basic into the joint attack, provided Mem is not still full. | 1 |
| ~75–88 | Himeko own Assist on her first natural turn, earlier if Mem advances her. Use her first boss Ultimate as soon as full under Weightless and Support unless it would be squandered on the phase threshold. | 1 |
| 100.23 | Tingyun Skill on Himeko. If her Ultimate is ready, hold through the next RMC turn to keep the DDD advance. | 0 |
| 108.60 | Welt Basic on Hoolay for SP. Reserve his Ultimate for the second HP bar if it is reachable without another cast. | 1 |
| 116.12 | RMC Assist then Skill to charge Mem. If the Ultimate is already available, Ultimate then enhanced Basic instead. If the Skill fills the bar, Ultimate immediately after, provided the current Mem charge will not be wasted. | 0 or 2 |
| ~116–140 | Spend Himeko's available phase-one bar before refilling. Tingyun Ultimate on Himeko after RMC's turn. RMC and Tingyun Ultimates form the next Verdict pair. Use Welt Ultimate on the fresh second HP bar. Mem's next advance goes to Himeko, followed by a self Assist. | 0 or 2 |
| ~136–148 | Tingyun Basic to generate SP. If her Ultimate did not charge from enemy hits, use this turn to complete it and cast before the final RMC and Welt actions. | 1 or 3 |
| ~145.73 | RMC calls Himeko only if a Himeko turn has refreshed the stock. Use Epic enhanced Basic if still available. If not, Basic on Hoolay. | 2 or 4 |
| ~149.87 | Welt Skill directed into Hoolay. Cast remaining Ultimates and the last available Himeko attacks before 150. Do not spend the only remaining stock on an already-finished RMC turn. | 1 or 3 |

The boss wave's advertised third turns require one DDD and one RMC Eagle proc. RMC has 25100 / 172.24 = 145.73 AV, Welt 27600 / 184.16 = 149.87. These are the earliest third-turn times with full value from both advances. If the late DDD only arrives at 147.54, it may pull RMC to that timestamp and still save the run. A second RMC turn consumed before DDD and an Ultimate well before 150 are essential. Two consecutive Tingyun Skills reach the third turn at 52.92 + 2 × 10000 / 211.36 = 147.55. For Tingyun to cast at her **second** turn, she needs (130 / 1.2444) − (5 + 35 + 35) ≈ 29.5 base hit energy after her prior Ultimate. Without that, her third Basic requires about 4.5 base hit energy to close the gap.

## What remains uncertain

The marked weak points are the W1 hits on Tingyun and Welt, whether the first Mem reset precedes Welt's refund, whether E1 carries through the intended Himeko turn, and whether the Hoolay phase change strips buffs and delays. Hoolay has 75% Confine resistance in the pinned monster data. The boss opening attacks, summons and hit distribution can decide the final two Ultimates. The proposed two-SP route needs real damage checks, especially for 6,241,196 HP twice. I do not have evidence that this many attacks are lethal or that the actual run maintained Verdict throughout.

I found no confirmed wrong character coefficient from these hints. The concrete timing correction is to use each enemy template's own opening delay ratio and preserve traversed gauge when Amphoreus appears. For any solver comparison, verify RMC's first Skill and Mem refund order, the timing of automatic Verdict relative to the triggering Welt debuff, per-wave free Himeko Skills, and the one-versus-many attack settlement of Himeko's Ultimate. Those are checks, not claims that those code paths are wrong.
