# King Pom-Pom • How the 0-AV clear works

A review of [小风-QAQ’s run](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/), the supplied findings, the printed action log and the revision notes. Difficulty IV, The Long-Suffering Conductor, 4.7 Apocalyptic Shadow, Magic Time. At [3:22](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=202) the first node scores **4,000 with 2,000 AV left**. That confirms the clear. The supplied log takes a different route. This review uses footage, published kits and game data. I did not run a simulation or inspect the unavailable pompom.py source.

**The main discovery is a pair of action-advance thresholds.** Evanescia reaches her natural turn twice while the clock stays frozen. Playable Aha reaches a separate natural turn, targets Evanescia and leaves the shared pool intact. Replacing that action with an Aha Instant changes the entire second phase.

## How to read the evidence

Times are approximate playback positions. “Visible” refers to what I could distinguish at 360p. Calculations use the supplied builds unless stated otherwise. Some of the final findings already correct the earlier log, particularly the order of Fox and Pommy and the phase-one finisher. Keep those corrections when revising the implementation.

## 1. Reconstruct the queue first

The supplied lineup is E1S1 Evanescia, E1 Yao Guang, E2 Aeon ★ Aha and E0 Pearl. The three supports use S5 Mushy Shroomy’s Adventures. Keep **four-piece Eagle on Evanescia** in addition to her Punklorde planar. The creator describes using Eagle for the extra Punchline-generating actions. Aha also uses Eagle and Vonwacq in the supplied setup. The [relic effects](https://hsr.keqingmains.com/misc/relics-overview/) grant 25% advance per Ultimate and 40% at entry with at least 120 SPD, respectively.

At zero elapsed AV, a character cannot cover any of the remaining action distance through ordinary speed. For each natural turn, count action advances since the last reset. A granted extra turn has its own place in the queue.

| Unit and window | Advance arithmetic | Predicted action |
|---|---|---|
| Playable Aha at entry | 40% Vonwacq + 30% trace = 70% | At 138 + 12 SPD, remaining AV is 10,000 / 150 × 0.30 = **20**, visible around [0:26](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=26). Vonwacq alone gives 40 AV. |
| Playable Aha after Ult 1 | 70% + 25% = 95% | 3.33 AV remaining, displayed as **4** around [1:11](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=71). |
| Playable Aha after Ult 2 | 95% + 25% = 120% | Ready. Resolves after the phase change at [1:56](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=116). |
| Evanescia, first natural turn | Four phase-one Ults × 25% = **100%** | Skill around [2:01](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=121). Her initial 123 SPD would otherwise show about 82 AV. |
| Evanescia, second natural turn | 30% from Pearl + three phase-two Ults × 25% = **105%** | Skill around [3:01](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=181). At two Ults she has only 80%. |

The [Aha entry trace](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json#L12545-L12575) targets the caster. The [20% advance on Ultimate](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json#L2675-L2695) targets **Elation_BE**, the Aha Instant entity. Track two gauges. With just the two Ult advances that entity receives 40%. The [Aha kit](https://www.prydwen.gg/star-rail/characters/aha) also distinguishes the playable character and the Instant.

[Pearl’s Ultimate](https://www.prydwen.gg/star-rail/characters/pearl) supplies **both** 30% advance and an inserted turn in this team. Do not reset Evanescia’s natural gauge at the inserted Skill around 2:22. Each of the two natural [Evanescia Skills](https://www.prydwen.gg/star-rail/characters/evanescia) supplies 10 Punchline. Removing the 30% or one Eagle proc loses the second threshold on this route. This establishes what the filmed timing requires under these effects, without ruling out other teams or routes.

## 2. Corrected action sequence

This table records the consequential actions and checkpoints. It does not assign every bounce or identify a killer from an obscured damage number.

| Playback | What to reproduce |
|---|---|
| [0:13](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=13)–0:24 | Opening Fox charge near 129%. Master Fox attacks around 0:14, leaving about 35%. Aha’s Technique supplies the fixed 20-point Instant. The pink attack near 0:24 strongly resembles the E1 Elation Skill following Fox. Its exact queue position is less certain. There is no evidence for an inserted Pearl turn here. |
| [0:27](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=27)–0:30 | Shared pool shows 11, SP 4, Aha 6/8. King targets Yao Guang, HP 3,817 → 3,460. Steam Wash begins. Evanescia Ult 1. |
| [0:35](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=35)–0:49 | Pearl Ult on Yao Guang → Yao Guang extra-turn Basic → Master Fox and E1 attack → Fire field breaks → Pommy Enhanced Basic. Aha reaches 7/8 during the Yao Guang sequence. Antibac drops from 2/2 to 1/2. |
| [0:49](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=49)–1:10 | Yao Guang Ult → fixed 40-point Instant → Quantum field breaks → Aha Ult 1 around 1:05. Adds die and Pommy removes the remaining Antibac. Steam Wash ends for 1,935,799 True DMG. Boss still has Toughness. |
| [1:12](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=72)–1:27 | Evanescia Ults 2 and 3 → Pommy breaks around 1:23–1:25 → Ruinous Embers refreshes Ults → Master Fox and E1 attack. Preserve the gap between removal of Antibac and break. |
| [1:31](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=91)–1:38 | Evanescia Ult 4 takes the boss from about 63% to 5%. Displayed total 11,115,260. **Aha Ult 2 finishes phase one.** Running this Ult against fresh phase-two adds changes their counters. |
| [1:49](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=109)–2:02 | Boss opener → **playable Aha Skill on Evanescia**. Ally selection is visible around 1:56. SP goes 5 → 4 → 5, pool stays at 103. As Evanescia’s natural Skill starts, adds show **4/16**, Antibac **3/4**. The observed next counter is about 5/16. |
| [2:04](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=124)–2:31 | Yao Guang Ult → Pearl Ult targets Evanescia before the 40-point Instant resolves → Instant → Evanescia inserted Skill near 2:22. Multiple fields fall around 2:28–2:31. Keep separate timestamps for queuing and resolving an action. |
| [2:34](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=154)–2:54 | Evanescia Ults 1, 2 and 3 of this phase, interleaved with Pommy. Steam Wash ends around the second Ult, near 2:49, for 2,322,959 True DMG. The exact finishing hit on Quantum is less certain than the timing. |
| [3:01](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=181)–3:22 | Evanescia natural Skill → Pommy breaks → Evanescia Ult 4 at about 3:09 finishes from roughly 58%. Result screen confirms the score. |

### Why the printed log diverges

- **Opening.** [Pearl’s Technique and Ultimate](https://www.prydwen.gg/star-rail/characters/pearl) have different effects. The Technique initializes Deep Learning, its target and charges, and gives Pearl 20 Certified Banger (CB). The [inserted turn](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Pearl_00_Ability.json#L2417-L2439) belongs to the Ultimate. Remove the invented opening +30 CB, +60 Punchline and SP-consuming Skill. They make the 40-Punchline trigger fire too early. The [E1 follow-up handler](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L2490-L2520), Elation badge and unchanged SP support the automatic attack interpretation.
- **Pearl’s actual extra turns.** The +30 CB and +60 Punchline are temporary. Apply the end-of-turn removal and the ascended trace’s 10% retention when applicable. Yao Guang’s Basic itself generates 3 Punchline. The +60 comes from Pearl.
- **Phase two.** The printed log inserts a 35-point natural Instant and reaches 12/16 by the time the footage shows 4/16. That is eight counts early. The log then removes three adds before Pearl’s Ult. Fix the event order and counters before increasing HP or forcefield reduction to keep them alive.

## 3. Evanescia’s percentage and the alleged free 100 Energy

**The percentage beside Master Fox tracks accumulated charge.** Evanescia’s spendable Energy is a separate resource. Her Ult costs 240 and her storage limit is 480. Fox triggers per 240 accumulated and restores 10 base Energy. See the [kit and portrait explanation](https://www.prydwen.gg/star-rail/characters/evanescia), [entry initialization](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L5040-L5079), [Energy listener](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L3790-L3960) and [Fox charge spend](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L2099-L2128).

| Observed change | Check using the supplied 140.2% ERR |
|---|---|
| [0:13](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=13) 129% → about 35% after Fox | 129 − 100 + 100 × 10 × 1.402 / 240 = **34.84%**. |
| [0:29](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=29) about 88% with Ult available → about 91% after Ult | The Ult spends 240 actual Energy. The portrait increases by about 2.92 points, consistent with 5 base Energy. |
| [0:43](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=43) about 110% → about 15–16% as Fox attacks | 110 − 100 + 5.84 = **15.84%**. The large fall follows Fox. |

**Why the 139% → 197% reading can still be useful.** If both meters start equal and receive identical gains, then before clipping, special refunds or other differences,

    current Energy = Fox charge in Energy units + 240 × (Fox spends − Ult spends)

After two Fox spends and one Ult, add 240 to the charge estimate. A visible 39% → 97% would imply roughly 334 → 473 current Energy. This is a conditional reconstruction. The small digits around [1:04](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=64) are difficult to resolve. Likewise, a 46% reading after one Fox and zero Ults would imply roughly 350 Energy under the same assumptions. Neither 221 nor 110 is established by that reading alone.

**Do not award +100 base Energy on every ascension from this evidence.** A 58-point change implies about 139.2 Energy. A 100-base gain at this ERR gives 140.2. Those are compatible with rounded readings, but the size alone cannot identify the source. Yao Guang’s 40-point Instant is settling in the same window.

A competing explanation to test is 40 CB for Evanescia plus 20 per qualifying teammate transfer. Two transfers give 80, three give 100. The [Elation Skill order data](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/ElationSkill.json) and [Evanescia’s event handlers](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json) make eligibility and ordering important. Do not silently count a third transfer. Compare a recording with Aha’s Ult delayed until after the Instant has fully settled, then compare different held CB totals. Log each CB delta, Energy source, Fox gain, overflow and Party Trick increment separately. A change of state alone does not establish that all held CB was granted again.

Keep the [overflow bank](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L3340-L3465) separate from ordinary Energy and the 480 Party Trick threshold. The two claimed held-CB totals and the refund’s effect on Fox remain unverified for this route.

## 4. Which RNG actually matters?

**Yao Guang getting hit is the strongest candidate for a required roll on this exact opener.** The hit is visible at [0:27](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=27). The [enemy data](https://www.hsrarchive.cc/enemies/5014024/?monster=501402404) assigns 10 base Energy to the hit. Using the supplied start of 90, 124.4% ERR and [Yao Guang’s gains and 180 cost](https://www.prydwen.gg/star-rail/characters/yao-guang), count 30 for the Technique Skill, 5 for the opening Elation Skill and 30 for the Basic.

| Before the first Yao Guang Ult | Energy |
|---|---|
| No hit | 90 + 65 × 1.244 = **170.86** |
| Only 5 additional base Energy | 90 + 70 × 1.244 = **177.08** |
| Filmed hit | 90 + 75 × 1.244 = **183.30**, capped at 180 |

Without the hit she needs another **9.14 actual Energy**, or about **7.35 base** at that ERR. Unless another source covers that gap before she queues Ult, a miss prevents the filmed timing. If the move chooses among four equal-weight eligible targets, her chance is **25% for this one hit**. One recording cannot establish the targeting rule, the full clear probability or whether a different rotation recovers a miss.

Expected bounce damage can put every add just above a death threshold even when individual outcomes kill one. An early kill can insert a Pommy turn, remove Antibac and move the break. Critical hits also matter wherever the effective rate is below 100% and a threshold is sensitive to the damage. The supplied **54/54** covers 3 × 3 × 2 × 3 choices of model parameters on a scripted route. It provides no empirical estimate of RNG success and cannot validate a replay that misses the checkpoints above.

## 5. Boss and damage checks to preserve

- The [difficulty-IV listing](https://www.hsrarchive.cc/endgame/as/3023/?encounter=30234) gives 19,357,998 nominal HP and 480 nominal Toughness. Rounding the HP by eight has negligible impact. The invented 3 and 4.5 break points are fitted placeholders. Track actual Toughness damage by hit, protection, immunity and break source.
- The two Steam Wash totals differ. 1,935,799 is about 10% of the nominal bar. 2,322,959 is about **12%** of that same value, also consistent with 10% of a 1.2× base. The footage alone does not distinguish those formulas. Do not apply 10% of identical bars to both.
- Keep Pommy’s 80-charge attack and the separate kill-triggered attack distinct. The [3:04](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/?t=184) tooltip and [4.7 fight guide](https://www.taptap.cn/moment/871409527583409024?group_id=311675) support the encounter-specific rule. A field breaking, an add dying, Antibac reaching zero and a Weakness Break are four different events.
- Compare the phase-one 11,115,260 displayed total with the boss’s HP loss and the remaining 5%. A tuned post-break multiplier can reproduce a kill while putting the damage on the wrong Ultimate. Verify the stage modifiers, Party Trick threshold and hit targets before accepting a multiplier.

**Acceptance test for a future replay.** First match the opening SP, Wishpower, Fox and Yao Guang Energy. Then match both Aha queue values, the two break sources, phase-one finisher, phase-two 103 pool and 4/16 counters, Pearl’s insertion and both Eagle turns. Only then use alternate targets, crits and bounces to distinguish mandatory rolls from recoverable ones. A match would reproduce the filmed strategy. Independent route discovery is a separate test.
