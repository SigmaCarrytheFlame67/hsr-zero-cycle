
## Revision: YG Ults right after her Basic in phase 1

User correction: in phase 1, Pearl's Ult goes on YG, and YG Ults **immediately after the Basic from that extra turn**,
before Master Fox and the break resolve. Modelled with `yg_ult_after_basic_p1` (default on): Fox follow-ups and
natural turns are held until YG's Ult and its Instant have resolved. In the search this shows as one step,
`Pearl>YG+YG`.

Why it matters: YG spends her Ult (146 Energy before + about 37 from the Basic, with ERR) **before** Ruinous Embers.
The refill then gives her another one, and Firewall gives Pearl +90 (YG is the Archetype). In the model, YG's
40-Punchline Instant drops both forcefields and kills both adds: Pommy ×2, then Steam Wash ends, then the boss breaks
and Ruinous fires. The two held Foxes then finish phase 1 **in that same step**. Phase 2 starts with every Ult full
(Eva 480, YG 180, Pearl 180, Aha 9/8).

| Settings that clear (of 12) | Route (each step is an Ult at 0.0 AV) |
|---|---|
| 12 | Eva > Pearl→YG + YG Ult > Eva > Eva > Aha > YG |
| 10 | Eva > Pearl→YG + YG Ult > Eva > Eva > YG > Aha |
| 10 | Eva > Pearl→YG + YG Ult > YG > Eva > Eva > Aha |
| 10 | Eva > Pearl→YG + YG Ult > Eva > Pearl→Eva > Eva > Aha |

Top route in phase 2, at the defaults (forcefield DR 0.9, damage ×5.0):
1. Two Eva Ults bring the adds to 8/16.
2. Aha's Ult ascends her and gives a natural turn. Its Instant kills Imaginary, Fire and Quantum (3 Pommy hits) and
   drops the Physical add's forcefield.
3. YG's Ult Instant gives the fourth Pommy hit. Steam Wash ends, the boss breaks, and Fox kills the Physical add and
   then the boss.

At one of the 12 settings the run clears a step early.

Still a mismatch: phase 2 breaks before any post-break Eva Ult, so the model doesn't reproduce the user's split
(Eva about 58% after the break, Aha's last 5%). Fox and the Instants hit a broken boss too hard relative to Eva's Ult.

## The record run, read from the video (小风-QAQ, Bilibili BV1ThsT6aE5P)

Frames were pulled with ffmpeg at 1–2 fps. The AV counter reads 2000 the whole fight (0 AV spent).

### Builds (character screens at the end of the video, out of combat)

| Unit | HP | ATK | DEF | SPD | CRIT Rate | CRIT DMG | Set / Planar shown | Light Cone |
|---|---|---|---|---|---|---|---|---|
| Evanescia E1 | 2821 | 3206 | 1020 | 111 | 70.3% | 277.1% | Punklorde | Until the Flowers Bloom Again S1 |
| Yao Guang E1 | 3217 | 1868 | 1111 | 177 | 84.2% | 92.7% | Vonwacq | Mushy S5 |
| Aha E2 | 2897 | 1708 | 946 | 138 | 78.8% | 181.2% | (Eagle + Vonwacq per the user) | Mushy S5 |
| Pearl E0 | 2923 | 1452 | 3071 | 166 | 5.0% | 77.2% | Broken Keel | Mushy S5 |

### Phase 1 (each bold step is an Ult at 0.0 AV)

| Time | Action | Seen on screen |
|---|---|---|
| 0:00–0:20 | Techniques; Aha's technique Instant (20) | adds 8/16 |
| 0:24 | Evanescia's Deep Learning turn: Skill | adds 10/16 |
| 0:27 | Pom-Pom hits YG (3817 → 3460), then enters his special mode | |
| 0:30 | **Evanescia Ult** | adds 12/16 |
| 0:35 | **Pearl Ult → YG** | |
| 0:40 | YG's extra turn: Basic (+60 Punchline) | adds 13/16 and 14/16; Pommy charge complete; Punchline 40 → Aha 7/8 and the team's +40% CRIT DMG |
| 0:44 | Master Fox + Elation Skill | Fire forcefield down (14 → 16); Quantum 13 → 15 |
| 0:47 | Pommy Enhanced Basic | 292,836 True |
| 0:49 | **YG Ult** → Aha Instant (40) | Quantum forcefield down; Instant total 2.75M; Aha 8/8 |
| 1:05 | **Aha Ult** | adds die |
| 1:10 | Pommy Enhanced Basic → Steam Wash ends | 1,935,799 True; boss 82%, **not broken** |
| 1:12 | **Evanescia Ult** | |
| 1:18 | **Evanescia Ult** | |
| 1:23 | Pommy's action → **boss Weakness Broken** → Ruinous Embers | every Ult ready |
| 1:27 | Master Fox + Elation Skill | |
| 1:31 | **Evanescia Ult** | 63% → 5% |
| 1:36 | **Aha Ult** | ends phase 1 |

### Phase 2

| Time | Action | Seen on screen |
|---|---|---|
| 1:49–1:54 | Pom-Pom's AoE, then he acts again | |
| 1:55 | **Aha's natural turn** (Instant) at 0 AV: 40% (Vonwacq) + 2 Ults × (20% + 25% Eagle) | adds 4/16 |
| 2:01 | **Evanescia's natural turn**: Skill (four Eagle advances in phase 1) | adds 5/16 |
| 2:04 | **YG Ult** | |
| 2:08 | **Pearl Ult → Evanescia**, then an Aha Instant (40) | |
| 2:22 | Evanescia's extra turn: Skill | three forcefields down (2:28–2:31); Pommy hit |
| 2:34 | **Evanescia Ult** | |
| 2:47 | **Evanescia Ult** | Steam Wash ends (2,322,959 True) |
| 2:54 | **Evanescia Ult** | |
| 3:01 | Evanescia's natural turn: Skill | |
| 3:03 | Pommy's action → **boss Weakness Broken** → Ruinous Embers | |
| 3:09 | **Evanescia Ult** | 58% → 0, clear |

Ult order:
- Phase 1: Eva > Pearl→YG > YG > Aha > Eva > Eva > (break) > Eva > Aha
- Phase 2: (Aha turn, Eva turn) > YG > Pearl→Eva > Eva > Eva > Eva > (Eva turn, break) > Eva

### Model changes made from the video

- **Steam Wash ending is not the break.** The boss then has Toughness. I modelled it as points after Steam Wash ends: Eva Ult 1, Eva Skill 0.5, Pommy 1. The break comes at 3 points in phase 1 and 4.5 in phase 2 (`tough_pts`, `tough_need`). Ruinous Embers fires only at the break.
- **Damage scaling.** The global ×5 is gone (`dmg_scale` 1.0). Pre-break damage matches the formula. `broken_scale` is the post-break multiplier.
- **Natural turns are explicit route steps** ("Aha turn", "Eva turn"), so Ults can be inserted ahead of them.
- **Aha starts at a 40% advance**, not 70%.
- **Forcefield tallies:** Fox and its Elation Skill add +2 together. YG's Basic adds +2 to the main target and +1 to the other add.
- **Kills feed Pommy's charge** (+40 each) instead of each triggering an Enhanced Basic.
- **Builds:** ATK and CRIT DMG are from the panels above.

### Still not reproduced

With the video's order the model gets stuck at phase 1 step 6. Evanescia has 63 Energy where the video lets her Ult twice (1:12 and 1:18) before the break. That is a gap of roughly 420 Energy. Scaling her Energy gain by up to ×1.8 doesn't close it, so a whole source is missing from my kit model, not a rounding difference.

Two other mismatches:
- Aha is Quantum in the character data, so her Ult can't hurt the Quantum add, yet both adds die around her Ult in the video.
- The slot-1 percentage in the HUD is Master Fox's charge, not Energy. It drops after each Fox, so it doesn't show Evanescia's Energy.

### Update: Evanescia's Energy from Aha's ascension

- **Ascension Energy (user):** Evanescia gains Energy when Aha's Ult ascends the Path (`ascend_eva_energy`). The exact amount isn't known. 360 is the smallest tested value that lets the video's phase 1 play step for step: 330 is not enough, and 360, 480 or a refill to the cap all work.
- **Phase 1 now replays the video's order exactly:** Eva > Pearl→YG > YG > Aha > Eva > Eva > (Pommy breaks the boss, Ruinous Embers) > Eva > Aha.
- **Phase 2 matches the user's 2:49 note:** Evanescia's second Ult kills the Quantum add (together with Fire and Imaginary).
- **Phase 2 still stalls at the last step.** The model gets only 3 Pommy actions in phase 2, but the video shows about 7: 2:33, 2:41, 2:45, ~2:47, 2:52, 2:59 and 3:03. So Steam Wash never ends and the boss never breaks.
  - The HUD says gaining Punchline speeds up Pommy's charge (获得笑点加速充能「合金保姆」), and it shows a 33% / 66% / complete meter.
  - My charge rule (80 Punchline, +40 per kill) is too slow.

### Update: Pommy's charge from the game data, and the video's order clears

- **Pommy (合金保姆), from MonsterSkillConfig 501402408 and 501402409 (Apocalyptic Shadow, The Long-Suffering Conductor):**
  - Each Punchline the team gains gives 1 Charge.
  - At **80** Charge, Pommy takes an extra turn with Enhanced Basic, which consumes 80. Overflow carries over, so Pommy can act several times in a row.
  - Defeating a Daybreak Squadron member gives Pommy an **immediate free** Enhanced Basic.
  - The Enhanced Basic ignores Weakness Protected and forces Toughness damage.
  - The "Flash Charge 33% / 66% / complete" messages are progress toward 80.
  - The wiki text with **20** Charge and 30%/45% Antibac reduction per stack is the regular *Alloy Mechatron: King Pom-Pom* fight, not this Apocalyptic Shadow one. The video's own tooltip also says 80.
- **The fight ends when the phase-2 boss dies,** whether or not adds are still standing. In the video the Physical add is still alive at the end; Evanescia and YG are Physical, so they can't damage it.
- **Post-break damage multiplier:** `broken_scale` is 3.0. The video's exact order clears for values from 2.25 to 4.0.
- **Result:** the video's exact order clears in the model. Varying forcefield reduction (0.8 / 0.9 / 0.95), add HP (×1.25 / 1.5 / 2.0) and ascension Energy (360 / 480) gives 18 combinations. All 18 clear: 13 need every step, and 5 finish one step early.
- **Full log:** `POMPOM_ROUTE_VIDEO.txt`.
- **Known differences from the video:**
  - The model breaks the phase-1 boss on Evanescia's second Ult after Steam Wash. The video breaks it on Pommy's next action, one step later.
  - So the post-break damage split is spread over more Ults: 30% + 22% in the model, against one ~58% Ult in the video.

### Update: Evanescia's ascension overflow (kit text pasted by the user)

> When the Path of Elation ascends, overflow Energy can accumulate up to 240. After using Ultimate, clears this
> accumulation to regenerate an equal amount of Energy (no Certified Banger gain). Ignores 24% DEF. Every 480
> Party Trick: the next Ultimate's multipliers +150% (no stacking).

- **How it's modelled:** while ascended, Energy past 480 goes into a bank (at most 240). After each Evanescia Ult, the bank refills her Energy without any Certified Banger gain. This replaces the old flat ascension grant and the 720 cap. Whether the refund counts toward Master Fox isn't stated, so `overflow_feeds_fox` covers both cases, and the run clears either way.
- **Result:** the video's exact order clears in all 54 settings tried: forcefield reduction 0.8/0.9/0.95 × add HP ×1.25/1.5/2.0 × refund counts or not toward Fox × post-break damage ×2.5/3.0/3.5.
- **Remaining gap:** the bank only fills after Aha ascends at 1:05, and Evanescia has just 296 Energy then. So the order still needs about **+140 Energy** by Aha's first Ult; 130 is not enough. That is `ascend_eva_energy` = 140, marked UNEXPLAINED. Some Energy source before 1:05 is still missing or undercounted.

### Update: the Energy gap explained (user, from the WR HUD)

- **The slot-1 percentage is Evanescia's Energy out of 240.** My earlier reading of it as Master Fox's charge was wrong.
- **What the HUD shows at Aha's first Ult:** just before it, Evanescia is at 139% (333.6 Energy). Right after, she is at 197% (472.8). That jump is +139.2 Energy, which is **100 Energy × her ERR of 1.402**.
- **How it's modelled:** `ascend_eva_energy` = 100, before ERR, given when Aha ascends. The unexplained flat +140 is gone.
- **Why it works:** that 100 pays for the Ult at 1:12. Master Fox's follow-up then refills her for the Ult at 1:18, as the user described.
- **Result:** the video's exact order clears in all 54 settings again. The log is in `POMPOM_ROUTE_VIDEO.txt`.
- **Small remaining gaps:**
  - Just before Aha's Ult the model has Evanescia at 296 Energy, against 333.6 on the HUD, so she is about 38 short.
  - The opening value `eva_energy_after_instant` = 221 came from reading "46%" against 480. It should be re-read against 240, which gives 110.4, but that doesn't fit the Ult at 0:30. That reading needs checking against the video.

### Correction: where the +100 at Aha's ascension comes from

- **The user's correction:** the overflow trace is 60 / 240 (and 10%/24% DEF ignore, +75%/150% multiplier); the higher values apply with Aha E2. It doesn't grant a flat 100 Energy.
- **Neither kit grants Energy on ascension.** I checked Aha's kit and Evanescia's kit in the local data.
- **Evanescia's Talent:** every Certified Banger she gains also gives her that much Energy, capped at **100 per instance**.
- **Working hypothesis:** when the Path ascends, her held Certified Banger is re-gained as Party Trick. That counts as one Certified Banger gain, so it turns into Energy capped at 100, then multiplied by ERR.
  - She holds 405 CB at the phase-1 ascension and 648 at the phase-2 one, so both give the full 100.
  - That is +140 at ERR 1.402, which matches the HUD's 139% → 197%.
  - It would give less only if she held under 100 CB.
- **How it's modelled now:** `min(held CB, 100)` × ERR. Whether that re-gain also adds Party Trick (and so changes the 480 Party Trick threshold) is still open; the model doesn't add it.
- **Result:** the video's exact order still clears in all 54 settings.
