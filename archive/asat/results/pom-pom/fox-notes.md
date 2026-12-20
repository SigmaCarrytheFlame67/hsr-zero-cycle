# King Pom-Pom replay checkpoints

[Recording](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/). Playback positions are approximate. Rows distinguish filmed actions from unresolved automatic triggers. The player showed 360p. A cropped or obscured number cannot establish a hit target or a crit.

| Time | Evidence or action |
|---|---|
| 0:08–0:11 | Aha transition, then battle starts. 4,050 and 8,153 are visible, total 12,203. The Fox display already appears to read 129% before the first field counters. The order of all technique button presses cannot be read from this cut. |
| 0:12–0:15 | Two fields at 0/16. Master Fox cut-in, then charge near 35%. |
| 0:15–0:26 | Technique Instant and pink automatic attack. E1 attribution is inferred. No extra Pearl Ult input. |
| 0:27–0:30 | Yao Guang takes single-target hit, Steam Wash, Evanescia Ult 1. |
| 0:35–0:49 | Pearl Ult on Yao Guang, Yao Guang Basic, Fox sequence, Fire field falls, Pommy attacks. |
| 0:49–1:10 | Yao Guang Ult, 40 Instant, Quantum field falls, Aha Ult, Pommy and Steam Wash end. |
| 1:12–1:25 | Evanescia Ult 2, Fox attack near 1:17 (charge falls from about 106% to 12%), Evanescia Ult 3, Pommy break, Ruinous Embers. |
| 1:27–1:38 | Fox sequence, Evanescia Ult 4 (11,115,260 displayed), Aha Ult finishes bar. The preceding Fox occurred before the break. |
| 1:46.9–2:02 | Evanescia Elation Skill banner before the boss deals damage. Boss actions, playable Aha Skill on Evanescia, Evanescia natural Skill. Pool 103 at Aha Skill. Adds at 4/16 before Evanescia Skill. |
| 2:04–2:31 | Yao Guang Ult, Pearl Ult on Evanescia, 40 Instant, Evanescia extra Skill, fields fall. A Fox spend is inferred near the Instant settlement. At 2:22.6 the right add has 12/16 and the displayed total is 217,274. |
| 2:33–2:46 | Pommy, Evanescia Ult 1, 1,344,818 displayed at 2:40.9, Pommy around 2:41, Evanescia Elation Skill at 2:43.1, Pommy around 2:45. Individual automatic counts unresolved. |
| 2:47–2:51 | Evanescia Ult 2, Steam Wash ends. Last add kill attribution unresolved. |
| 2:52–2:53 | Pommy on screen, one add remaining. Pool 199 then 209. 371,275 displayed at about 2:53. No confirmed intervening Fox. |
| 2:54–2:59 | Evanescia Ult 3, displayed total 1,767,749 near 2:58, Pommy. |
| 3:01–3:22 | Evanescia natural Skill, Pommy break, Evanescia Ult 4, result 4,000. |


## Interpreting the replay

Run python fox.py in the extracted folder. No HUD percentage or damage total is passed to the calculation. The input rotation is transcribed. The program checks resource availability at selected events, without modeling all competing actions or choosing the rotation. The reference branch is an illustrative hypothesis selected after reviewing the footage. It does not prove that branch was played.

The 4.7 script [requests a single pending insert](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L6708-L6810), [subtracts charge on attack](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L2095-L2126) and has a separate E1 retry path. [Refund handling](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L3350-L3460) suppresses CB synchronization. The [charge check](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L3820-L3958) is outside that conditional. The reference credits the actual positive Energy change to Fox and banks excess separately. Fox balance can exceed 240 before the next legal insert.

At 1:31, charge starts at 35.379798 units. The normal gain adds 7.011970, then the fixed bank adds 42.071820. Dividing by 2.4 predicts 14.74%, 17.66%, 35.19%. The later 1:47 Elation attack adds another 7.011970 before its 15 CB, predicting 38.11% then 46.88%. The footage supports the attack timing. It cannot establish which prior Fox generated each delayed E1.

Reference flags in fox-ledger.csv are 0,1,1,0,1,1,3,2. They mean actual gain credited to Fox, refunds counted, Aha transfers, no extra-turn Pearl tick, conditional 10 base kill credit in each phase, Fox spend before the 2:43 Elation Skill, E1 deferred across the phase transition and two 10-base boss Energy packets. Kill attribution, E1 parentage and the boss hit credit are unresolved. Other timing flags 0/1/2 respectively test immediate, same-phase delayed and omitted E1. Packet counts test one, two, five and nine payments as sensitivity cases. These are model variants, with no RNG probability attached. The model assumes the user-specified 20-base initiating hit, ERR rope, S1 and a full 480 break refill. It omits other expirations, shield consumption and individual kill timing. CB is a running total excluding Pearl's temporary removal, not verified held CB. Read boost availability as conditional on these assumptions.

## Unresolved validation checks

The branch predicts 60.03% by the Aha Skill versus approximately 65% visible, 96.55% before settlement versus approximately 102%, and 36.79% around 2:52 versus approximately 54%. Exact timing and small digits at 360p limit those comparisons. A 54% reading would mean 129.6 charge units versus 88.29 predicted. No artificial credit is added. Full charge at one checkpoint can conceal an earlier error through clipping.

direct-hit-cases.csv applies level-10 multipliers and conditional 2.5x boosts to hypothetical boss bounce counts at a fixed target count. These are pre-modifier components, not final damage. It excludes retargeting when adds die, immunity, actual held CB, in-combat buffs, DEF, RES, vulnerability, crit and Toughness. For U4 in phase one, all nine hits must target the lone boss. At 3,206 sheet ATK the direct component before modifiers is 99,386, and the separate Elation coefficient is 6.9. The displayed 11,115,260 remains an observation. Exact HP damage and a zero-AV win are unverified.
