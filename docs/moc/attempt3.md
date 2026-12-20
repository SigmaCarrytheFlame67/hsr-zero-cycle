# Hoolay floor 12, blind attempt 3

**Prediction frozen after the build cards and the corrected opening.** I have not inspected the actual run. Only the opening through the pre-turn Himeko Ultimate was supplied. Later actions, enemy hits, charge triggers, kills, and phase timings are hypotheses. The ledger below is a calculated test case with explicit assumptions, not an observation or a claim that the HP bars die.

## Main prediction

I would bank both Tingyun and Welt Ultimates as wave 1 ends. In wave 2 the exact speeds line up for **two DDD uses, three Welt Ultimates, three RMC turns and four Welt turns**. I would try Decimation for most of the battle, then change to Verdict on RMC's last boss turn. There is a 0.133 AV gap in which to insert RMC and Welt Ultimates, trigger a free Assist, get Mem's advance, and refill the shared use before Welt's last turn.

| Character | Sheet SPD | SPD after Mem | Other assumptions |
|---|---:|---:|---|
| Himeko • Nova | 104.90 | 112.74 | 4052 ATK, 89.7/153.6 CRIT, 100% ERR, Navigator Isee and Fallen Star Anchorage, ATK feet/orb/rope |
| Welt | 176.53 | 184.69 | 119.44% ERR, Eagle, mixed planars, 52.6% EHR, Basic 7 / Skill 12 / Ultimate **9** / Talent 10 |
| Remembrance Trailblazer | 159.93 | 168.17 | 119.44% ERR, World-Remaking Deliverer and Amphoreus, 234.4% CRIT DMG |
| Tingyun | 182.85 | 191.81 | 124.44% ERR, Sacerdos and Lushaka, 2506 ATK. After Skill, add 22.4 to reach 214.21. |

The cards display ERR to one decimal. I used 19.44% from a max rope plus 5% where applicable. Himeko gains 19.6 SPD for the E1 interval when she uses Ultimate under Benediction. RMC's aura from 234.4% CD adds about 57.34 percentage points of CD before any further changes. Mem's Support gives Himeko 40% True DMG and 10% CRIT Rate. Tingyun's nominal Benediction cap is about 676.62 ATK at the supplied 2506 ATK, below 55% of Himeko's combined base ATK.

For Himeko's Ultimate use a three-charge pulse immediately, three beams, another three-charge pulse, three beams, automatic last pulse and final hits. Where enemy selection exists, use Rocking Rebel or Hoolay. Bounces are random. H is Himeko, W is Welt, R is RMC, and T is Tingyun. Numbered turns restart at each wave. Energy columns always follow the team slots. SP, energy and Mem are **after** each row. Assists by Welt or RMC consume one shared use and give the caller an extra action. Self Assists and automatic attacks do not spend that use.

## Wave 1

Use RMC's dimension, Tingyun's Technique twice and Himeko's attacking Technique. At entry, Himeko's free Skill takes her from 75 to 105. Tingyun immediately uses Ultimate on Himeko, wasting 15 energy but giving everyone 24% advance. Starting resources just after that Ultimate are 3 SP and **150 / 95.83 / 80 / 6.22** energy.

The first three times below come from preserving the distance already traveled when Amphoreus appears at 4600 / 159.93 = 28.763. For example, Welt acts at 28.763 + (7600 − 176.53 × 28.763) / 184.69 = 42.421. On the original gauges, Welt had 43.052 versus Rebel's 43.044. The crossing margin before Mem was only 0.008 AV in Rebel's favor. The two enemy templates start at 0.25 and 1.00 of a full interval. With RMC's 0.50 delay they act at 43.044 and 66.068 before additional delays.

The numbers assume a 10-base-energy hit on Himeko, a 15-base-energy hit on Tingyun, no other required wave-one hits, and two 10-energy kill credits to Himeko after her second Ultimate. These are resource inputs for a test, not inferred enemy targets. If Himeko gets the kills before that Ultimate, move those credits earlier and deduct any overflow. The two hits can occur later than shown as long as their energy is available when needed.

| AV | Action | SP | H | W | R | T | Mem |
|---:|---|---:|---:|---:|---:|---:|---:|
| 28.763 | R1 Skill, summon Mem | 2 | 150.00 | 95.83 | 115.83 | 6.22 | 93% |
| 40.966 | T1 Skill on H | 1 | 150.00 | 95.83 | 115.83 | 49.78 | 97% |
| 42.421 | W1 calls H, enabling Decimation | 1 | 150.00 | 100.61 | 115.83 | 49.78 | 98% |
| 42.421 | W1 extra Basic on Rebel | 2 | 150.00 | 120.00 | 115.83 | 49.78 | 100% |
| 42.421 | Mem supports and advances H | 2 | 150.00 | 120.00 | 127.78 | 49.78 | 1% |
| 42.421 | W Ultimate on both before H starts | 2 | 150.00 | 11.94 | 127.78 | 49.78 | 2% |
| 42.421 | H Ultimate before her turn starts | 2 | 5.00 | 11.94 | 127.78 | 49.78 | 3% |
| 42.421 | H1 self Assist and free Decimation #1 | 2 | 46.00 | 11.94 | 127.78 | 49.78 | 7% |
| ~59 | Assume 10 hit energy on H | 2 | 56.00 | 11.94 | 127.78 | 49.78 | 8% |
| ~82 | Assume 15 hit energy on T | 2 | 56.00 | 11.94 | 127.78 | 68.44 | 10% |
| 83.029 | W2 call then Skill on Rebel, seek both targets | 1 | 74.00 | 70.47 | 127.78 | 68.44 | 17% |
| 87.649 | T2 Basic on Shadow | 2 | 74.00 | 70.47 | 127.78 | 99.55 | 20% |
| 88.226 | R2 Skill for charge | 1 | 74.00 | 70.47 | 160.00 | 99.55 | 34% |
| 88.226 | R Ultimate, bank Epic | 1 | 74.00 | 70.47 | 5.97 | 99.55 | 74% |
| 119.344 | Mem attacks, free Decimation #2 | 1 | 92.00 | 70.47 | 17.92 | 99.55 | 82% |
| 131.120 | H2 self Assist | 1 | 115.00 | 70.47 | 17.92 | 99.55 | 85% |
| 137.174 | W3 call then Skill on the higher-HP enemy. Hold Ultimate | 0 | 133.00 | 120.00 | 17.92 | 99.55 | 91% |
| 139.784 | T3 Basic on Shadow if alive. Hold Ultimate | 1 | 133.00 | 120.00 | 17.92 | 130.00 | 94% |
| 147.690 | R3 enhanced Basic on both, fills Mem | 2 | 133.00 | 120.00 | 53.75 | 130.00 | 100% |
| 147.690 | Mem supports H | 2 | 133.00 | 120.00 | 65.69 | 130.00 | 1% |
| 147.690 | H3 self Assist | 2 | 150.00 | 120.00 | 65.69 | 130.00 | 3% |
| 147.690 | H Ultimate before the cycle ends | 2 | 5.00 | 120.00 | 65.69 | 130.00 | 3% |
| 147.690 | Conditional queued free attack and two kill credits | 2 | 43.00 | 120.00 | 65.69 | 130.00 | 7% |

### Wave 1 checks

* **Opening charge.** RMC's Skill gives 35.832, Tingyun's turn gives 43.554 and Welt actually fills 24.168 of his remaining capacity. That is 103.554 collective energy after Mem appears, enough to reach 100% from 90%. Welt has 60 + (30 + 4 + 20) × 1.1944 = 124.50 before capping. The 4-energy Assist refund makes this robust. A Basic alone gives 119.72 under the same reading. Treating Welt's 30 entry energy as fixed would instead give 118.67 even with the call, a discrepancy to investigate if the actual bar reaches full without a hit.
* **First Decimation trigger.** The manual attack hits two, Welt Basic one, Welt Ultimate two, Himeko Ultimate two, and Himeko's turn Assist two. That gives exactly nine. Automatic Decimation adds zero toward its replacement. Himeko's first post-turn bar should be 5 refund + 5 turn-start + 18 self + 18 automatic = **46**. If the game settles individual beams as separate attacks, that charge script is wrong.
* **Second trigger.** W2 Assist and Skill hitting both give four, T2 Basic one, RMC Ultimate two and Mem's attack two. That is another nine. If W2 only hits one enemy with his Skill, H2 can supply the missing count. After the second free attack the allowance is exhausted. The calculation banks the next nine hits for the reset on Himeko's second Ultimate. If the wave dies before the free attack resolves, the extra 18 may be delayed or lost. Carrying at least 42 Himeko energy is desirable because 42 + 30 entry + 60 Tingyun + 18 W1 Assist = 150.
* **Energy and SP.** Welt's refund of 10, two call refunds of 4 and two fully slowed five-hit Skills of 45 each give 108 × 1.1944 = 129.00. Two missed additional energy procs still fit, three do not. Tingyun's Skill/Basic/Basic and three turn starts with her Ultimate refund give 90 × 1.2444 = 112.00. She needs 14.47 base hit energy by the wave boundary, so the 15 in the example matters. RMC's second Skill is intentional. It supplies direct 10% charge and caps RMC before the 40% Ultimate. Without the 10-energy Himeko hit she reaches only 146 before the second Ultimate. A single 5-energy hit or qualifying kill makes up the difference.
* **Alternative SP branch.** If the hit goes to Welt instead, one Welt Skill can become a slowed Basic. A 15-base-energy hit plus both Assist refunds closes that budget. Spend the two saved SP on Tingyun's last Skill instead of Basic, reducing her required hit to 5 and refreshing Benediction for the finisher. If her second action is Skill, her third is 134.332 rather than 139.784.
* **Enemy timing.** At Welt Ultimate level 9 the delay is 11.25%, not 12%. Assuming both targets are Imprisoned and Weightless, three subsequent 4% delays put Rebel near 58.85 and Shadow near 82.29 before any break. Fire break, further attacks, failed debuffs and ban counters shift them. I would use the first Welt Basic on Rebel and the Tingyun Basics on Shadow to balance damage and toughness. Welt's imaginary damage cannot directly reduce these elites' toughness.

## Wave 2

I assume new normal action gauges, continued buffs and SP, and a new free Himeko Skill. This schedule aims to interleave the forced advances with Himeko's two natural actions. Opening Welt Ultimate can come immediately after Tingyun, or later before 27.614 so the Eagle advance has full value. If phase one dies early, prioritize using the second Welt Ultimate against the fresh HP bar. Its Eagle proc must occur by 122.367 for the listed third turn.

This is the **conditional high-energy branch**. The hit-budget rows aggregate possible energy by a checkpoint, not a prediction of four specific attack animations. They use base energy before ERR. The first group is 15 each, the second 15 each, the third 15 on Himeko and Welt, and the fourth 10 on Welt. Two 10-energy add kills by Himeko and one Tingyun E2 refund of 5 are assumed. I place the free Decimation attacks at illustrative checkpoints when two or more targets are available. Enemy summon timing, actual hit distribution and team survival have not been verified. The threshold checks below explain exactly which parts require those assumptions.

| AV | Action | SP | H | W | R | T | Mem |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | Wave-entry free H Skill | 2 | 73.00 | 120.00 | 65.69 | 130.00 | 10% |
| 0 | T Ultimate on H, DDD #1 | 2 | 133.00 | 120.00 | 65.69 | 6.22 | 17% |
| 0 | W Ultimate on Hoolay, Eagle #1 | 2 | 133.00 | 11.94 | 65.69 | 6.22 | 18% |
| 27.614 | W1 call then Skill on Hoolay | 1 | 150.00 | 70.47 | 65.69 | 6.22 | 26% |
| 39.623 | T1 Skill on H | 0 | 150.00 | 70.47 | 65.69 | 49.78 | 30% |
| 39.623 | H Ultimate on Hoolay after Benediction | 0 | 5.00 | 70.47 | 65.69 | 49.78 | 30% |
| 45.192 | R1 Basic on Hoolay | 1 | 5.00 | 70.47 | 89.58 | 49.78 | 33% |
| by H1 | Illustrative hit budget I | 1 | 20.00 | 88.39 | 107.50 | 68.44 | 40% |
| 63.296 | H1 self Assist | 1 | 43.00 | 88.39 | 107.50 | 68.44 | 42% |
| 76.923 | Mem attacks if its wave gauge resets | 1 | 43.00 | 88.39 | 119.44 | 68.44 | 48% |
| by W2 | Conditional Decimation #1, wolf kill and E2 | 1 | 76.00 | 88.39 | 119.44 | 68.44 | 52% |
| 81.759 | W2 call then Skill on Hoolay | 0 | 94.00 | 120.00 | 119.44 | 68.44 | 56% |
| 81.759 | W Ultimate #2, Eagle #2, ideally on the fresh phase | 0 | 94.00 | 19.11 | 119.44 | 68.44 | 58% |
| 86.306 | T2 Basic, target Hoolay or a weakened wolf | 1 | 94.00 | 19.11 | 119.44 | 99.55 | 62% |
| by R2 | Illustrative hit budget II | 1 | 109.00 | 37.03 | 137.36 | 118.22 | 68% |
| 104.656 | R2 Basic on Hoolay, hold Ultimate | 2 | 109.00 | 37.03 | 160.00 | 118.22 | 71% |
| by W3 | Illustrative hit budget III | 2 | 124.00 | 54.94 | 160.00 | 118.22 | 74% |
| 122.367 | W3 Skill on Hoolay, no shared stock. Hold Ultimate | 1 | 124.00 | 108.69 | 160.00 | 118.22 | 79% |
| by T3 | Conditional Decimation #2 and second wolf kill | 1 | 150.00 | 108.69 | 160.00 | 118.22 | 82% |
| by T3 | Illustrative hit budget IV | 1 | 150.00 | 120.00 | 160.00 | 118.22 | 83% |
| 138.441 | T3 Skill on H | 0 | 150.00 | 120.00 | 160.00 | 130.00 | 84% |
| 138.441 | H Ultimate #2 before receiving the next refill | 0 | 5.00 | 120.00 | 160.00 | 130.00 | 85% |
| 138.441 | T Ultimate on H, DDD #2 | 0 | 65.00 | 120.00 | 160.00 | 6.22 | 91% |
| 138.441 | H2 self Assist, restoring stock | 0 | 88.00 | 120.00 | 160.00 | 6.22 | 94% |
| 149.848 | R3 calls H to switch to Verdict | 0 | 106.00 | 120.00 | 160.00 | 6.22 | 96% |
| 149.848 | W Ultimate #3 while Verdict is active, Eagle #3 | 0 | 106.00 | 19.11 | 160.00 | 6.22 | 97% |
| 149.848 | R Ultimate for second allied cast and Epic | 0 | 106.00 | 19.11 | 5.97 | 6.22 | 100% |
| 149.848 | Free Verdict Assist | 0 | 124.00 | 19.11 | 5.97 | 6.22 | 100% |
| 149.848 | R3 extra enhanced Basic on all enemies | 1 | 124.00 | 19.11 | 41.80 | 6.22 | 100% |
| 149.848 | Mem supports H, order relative to extra Basic can vary | 1 | 124.00 | 19.11 | 53.75 | 6.22 | 2% |
| 149.848 | H3 self Assist, restoring shared stock | 1 | 147.00 | 19.11 | 53.75 | 6.22 | 4% |
| 149.981 | W4 call changes protocol to Decimation | 1 | 150.00 | 23.89 | 53.75 | 6.22 | 5% |
| 149.981 | H final Ultimate once full | 1 | 5.00 | 23.89 | 53.75 | 6.22 | 5% |
| 149.981 | W4 extra Skill on Hoolay if still alive | 0 | 5.00 | 77.64 | 53.75 | 6.22 | 11% |

### Boss-wave constraints and failure checks

1. **The narrow timing is real.** RMC at 168.17 SPD reaches turn three with two DDD uses at 25200 / 168.17 = **149.84837**. Welt at 184.69 reaches turn four with three Eagle and two DDD uses at 27700 / 184.69 = **149.98105**. His lower sheet threshold is 176.50667. The last Eagle can be held until after R3 has called H. With the first two Ultimates on the schedule above, without that last Eagle his fourth turn would be 163.517. The last Eagle advances by 13.536 AV. Both final turns are lost if a major advance clips too early. A single DDD gives RMC only two turns. The final 0.133 AV gap concerns queue order, not human reaction time.
2. **Himeko's clock.** In wave 1 Himeko's Ultimate before H1 lets E1 expire at H1's end, giving H2 at 42.421 + 10000 / 112.74 = 131.120. In wave 2 waiting for T1 before her Ultimate gives H1 at 39.623 + (7600 − 39.623 × 112.74) / 132.34 = 63.296. Her next natural turn would occur at 151.996 without another advance. At T3's 138.441, DDD immediately brings it forward. Earlier or later Ultimates move these two times.
3. **Welt's third Ultimate is the principal risk.** After his second cast, count 10 refund plus 3 per slowed hit of that Ultimate, then 30 plus 3 per slowed Skill hit. With a single slowed target for two Ultimate packets and five slowed Skill hits, this is 61 × 1.1944 = 72.86. He needs another **39.47 base** by 149.848. Two extra slowed Ultimate packets lower that by 6. A fresh phase with no Slow raises it by 6. The ledger puts 40 into this interval. An earlier hit that fills an already-capped first bar cannot be used again. Do not spend W Ultimate #3 early if it can instead complete the final Verdict pair.
4. **RMC and Tingyun energy.** RMC brings 55 base energy of prior actions into the wave. Two Basics and Mem's attacking turn make 105 before hits, requiring about 29 base more to cap before R3. The last Assist refund reduces this to about 25 base if needed. Tingyun gets 100 × 1.2444 = 124.44 without hits using Skill / Basic / Skill. A single 5-base hit suffices. The extra incoming energy assigned to her in the numerical example merely makes the bar available sooner.
5. **Himeko's second boss Ultimate is another risk.** From the first refund, H1 start/self, the W2 call and two free Assists, H has 5 + 23 + 18 + 36 = 82. She needs **68 additional energy**. The example uses 45 hit energy, 20 from kills and 5 from E2. Without wolves, getting two nine-target Decimation triggers before the refill is unlikely. A missing free Assist raises the deficit by 18. If she is below 150 at T3 the safe fallback is to use Tingyun to finish that bar and abandon the three-Ultimate claim unless other hits recover the deficit.
6. **The last pair.** Himeko's second boss Ultimate resets the free-attack allowance. She has 5 + 60 + 23 + 18 + 18 + 23 + 18 = **165** before capping, from her refund, Tingyun, H2, R3 call, Verdict, H3 and W4 call. Without Verdict she has 147. I would insert Welt before RMC Ultimate on the extra RMC turn so the full Mem gauge does not cut off Welt's queued Ultimate. If the RMC Basic lands after Mem rather than before, the next charge will be higher than shown. Use the last Himeko Ultimate inside the W4 extra-action window or after the Skill if that is the first legal input.
7. **Fallback on early Mem.** The calculation holds RMC Ultimate to avoid a premature advance. If Mem is already at 100% before R3, take Himeko's turn then and spend the renewed use strategically. If H2 has not spent its stock before that pull, the next reset does not give a second banked use. The final double call is then at risk.

## Modeling checks

* The numerical table uses actual credited energy, caps each bar and carries fractional energy toward Mem's next 1%. It assumes a fixed 60 from Tingyun and ERR-scaled regular gains, Assist refunds and kill credits. If the real game counts overcap energy toward Mem, or applies fixed amounts to any of those regular gains, compare first against **103.554**, the predicted opening total after summon. Mem's energy remainder carries through a reset in the supplied kit.
* Welt's level 9 Ultimate uses 1.425 ATK and 0.1125 delay. Maxing it to level 10 would overstate both. The default kit parameters alone do not encode this particular card's lower level. Keep the 52.6% EHR, no planar set for Welt, no Eagle on RMC or Tingyun, and the exact decimal speeds.
* The main Mem clock assumes a fresh 130 SPD wave gauge and no DDD on Mem. If DDD also advances active memosprites, the alternate natural attacks are 58.462 and 135.385 instead of 76.923. The second would add 5 direct charge while RMC is already energy-capped, potentially changing the predicted 96% after R3’s call to 100%. That would make the timing of Mem versus the two queued Ultimates particularly important. Also check whether Amphoreus changes Mem’s own native SPD. The hint only confirms the buff on Welt.
* The supplied Himeko kit settles an entire Ultimate as one attack for Decimation, with one counter per enemy hit. RMC's enhanced Basic issues separate attacks from RMC and Mem. Both the count and queuing a full Decimation meter across a quota reset matter. These are high-priority checks against a real action trace, not confirmed bugs.
* The stage template gives a 75% Confine resistance to Hoolay. Weightless and the LC debuff have different rules. Do not grant every Imprisonment or Slow automatically. In the kit, phase change clears Welt's target counters and calls the Himeko restart logic. A new wave must also establish the free entry Skill, reset appropriate gauges and preserve the correct resources.
* The marker read as +144 then +44 cannot be identified from the numbers alone. The elapsed difference between R1 and W1 is 13.658, which neither a 100 nor a 10 AV difference exactly matches. I used the confirmed speeds, the 150 AV clock and the enemy template ratios instead.

The action clocks, SP and capped energy arithmetic above were checked independently. I cannot verify actual enemy target selection, surviving HP, damage, timing of phase transitions, or that this particular route clears both bars. No project code was changed.
