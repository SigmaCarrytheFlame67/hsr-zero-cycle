# King Pom-Pom 0-AV clear: action list to check against the video

Record run: 小风-QAQ, Bilibili BV1ThsT6aE5P. 4.7 Apocalyptic Shadow, King Pom-Pom, Difficulty IV, buff "Teaching and Learning Go Banana in Peel" (Skill/Ult DMG +50%, +10 Punchline per Ult).
Special-event buff **"Aha's Big Help"** (level 3) is also active: all allies ATK +300, DEF +240, Max HP +600, SPD +12, CRIT DMG +30%.
Every action happens at 0.0 AV: the AV counter reads 2000 for the whole fight.

**How to use this list.**
- *Time* is the video timestamp.
- *Check on screen* gives what the video should show there.
- *Fox % (model / video)*: Evanescia's slot-1 HUD number is Master Fox's charge. The model value comes from
  `transcript.py`, which is built from kit data only. The video value is the reading I took. ✓ means they're within
  1.5 points.
- *Not yet checked* marks steps I inferred and haven't seen clearly in a frame. Those are the ones worth looking at.

---

## 1. Builds (read from the video's character screens, 3:20–3:40)

The video shows each unit's stat panel and the set-bonus page. It never opens a single relic piece or the
"属性详情" (detailed stats) page. **So the substats of each piece aren't in the video.** What is exact is the
panel totals and the sets below. The relic split under each table is worked out from those totals and the
game's base stats.

| Unit | HP | ATK | DEF | SPD | CRIT Rate | CRIT DMG | ERR | Relics (4-pc) | Planar (2-pc) | Light Cone |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| Evanescia E1 | 2821 | 3206 | 1020 | 111 | 70.3% | 277.1% | 140.2% | Eagle of Twilight Line | Punklorde Stage Zero | Until the Flowers Bloom Again S1 |
| Yao Guang E1 | 3217 | 1868 | 1111 | 177 | 84.2% | 92.7% | 124.4% | Diviner of Distant Reach | Sprightly Vonwacq | Mushy Shroomy's Adventures S5 |
| Aha E2 | 2897 | 1708 | 946 | 138 | 78.8% | 181.2% | 105% | Eagle of Twilight Line | Sprightly Vonwacq | Mushy Shroomy's Adventures S5 |
| Pearl E0 | 2923 | 1452 | 3071 | 166 | 5.0% | 77.2% | 119.4% | Dreamlit Actor | Broken Keel | Mushy Shroomy's Adventures S5 |

**In combat** (panel + Aha's Big Help), which is what the fight uses:

| Unit | SPD | ATK | CRIT DMG (panel + 30%) | What changes |
|---|---:|---:|---:|---|
| Evanescia | 123 | 3506 | 307.1% | +300 ATK and +30% CRIT DMG on every hit |
| Yao Guang | 189 | 2168 | 122.7% | SPD trace part of her Elation 99% (was 87%), so her Zone gives everyone +2.4% more Elation |
| Aha | 150 | 2008 | 211.2% | **reaches 150 SPD exactly**: his trace gives +150% Elation instead of +120% |
| Pearl | 178 | 1752 | 107.2% | DEF 3311 (3071 + 240): Panoptic Vision Elation about 59% instead of 52%, and her DEF-based hits are about 8% bigger |

The action order below doesn't change with the +12 SPD. Every action is at 0.0 AV, and turns come only from
percentage advances (Vonwacq 40%, Eagle 25%, Pearl's Ult 30%, Aha's 100% after his first Ult), which don't depend on
SPD. Vonwacq (≥120) and Diviner (≥160) were already met. The Energy transcript (`transcript.py`) doesn't use SPD.

The ERR column is worked out, not read from a panel. Each value matches the ERR the Energy transcript needs:
- **Evanescia:** 100% + ERR rope 19.44% + cone 10% + cone 10.8% (her 480 Max Energy) = 140.24%.
- **Yao Guang:** rope 19.44% + Vonwacq 5% = 124.44%.
- **Pearl:** rope 19.44% = 119.44%.
- **Aha:** Vonwacq 5% only, so no ERR rope (as you said).

### What each panel pins down about the relics

The base value is the character's level-80 base plus the cone's, plus traces and set bonuses.

| Unit | Relic SPD | Boots | Relic CRIT Rate | Relic CRIT DMG |
|---|---|---|---|---|
| Evanescia | +2.0 to 2.99 (base 104 + trace 5 = 109) | **not SPD** (one SPD roll at most) | 46.6% | 167.1% |
| Yao Guang | +60.9 to 61.9 (base 101 + trace 9 + Diviner 6% = 116.06) | SPD 25.03, then about 14 SPD rolls | 60.5% | 42.7% |
| Aha | +39.0 to 39.99 (base 94 + trace 5 = 99) | SPD 25.03, then about 6 SPD rolls | 61.8% | 93.9% (trace 37.3% removed) |
| Pearl | +52.1 to 53.1 (base 99 + trace 9 + Dreamlit 6% = 113.94) | SPD 25.03, then about 11 SPD rolls | 0 | 27.2% |

- **Roll sizes:** a SPD roll is 2.0, 2.3 or 2.6, so roll counts are approximate. CRIT Rate rolls are 2.59–3.24%
  and CRIT DMG rolls 5.18–6.48%.
- **Evanescia's crit:** 46.6% + 167.1% is one crit body (32.4% or 64.8%) plus about 34 crit rolls. That's near the
  ceiling for 6 pieces, so there's little room left for ATK substats.
- **Set thresholds:**
  - Vonwacq's 40% opening advance needs SPD ≥ 120. Aha (138) and Yao Guang (177) both meet it.
  - Diviner's +18% CRIT Rate needs SPD ≥ 160. Yao Guang meets it.
  - Broken Keel's team +10% CRIT DMG needs Effect RES ≥ 30%. Pearl's trace (10%) and the set (10%) give 20%, so
    she needs at least 10% from substats. Her panel doesn't show Effect RES.

### Set effects

All are in the damage model now (`builds.py`):
- **Dreamlit Actor (Pearl):** her Ult target gets +16% Elation for 3 turns; the team gets +12% CRIT DMG. The target
  is Yao Guang in phase 1 (0:35) and Evanescia in phase 2 (2:08).
- **Diviner of Distant Reach (Yao Guang):** +18% CRIT Rate (SPD ≥ 160); +10% Elation to all allies after her first
  Elation Skill.
- **Broken Keel (Pearl):** team +10% CRIT DMG. **Punklorde (Evanescia):** +8% Elation, +32% CRIT DMG in total.

---

## 2. Phase 1

| Time | Actor | Action → target | Check on screen | Fox % (model / video) |
|---|---|---|---|---|
| 0:00–0:10 | Team | Techniques. Evanescia's Technique attack (+20 Energy, 20 Certified Banger); Yao Guang's Technique; Pearl's Technique (10 Certified Banger). | | 129.2 / 129 ✓ |
| 0:10 | Aha, Yao Guang | Battle starts. Vonwacq gives both a 40% advance. | | |
| 0:14 | Master Fox | Follow-up | | 35.1 / 35 ✓ |
| ~0:20 | Aha | Technique Instant (20 Punchline) | adds 8/16 | |
| 0:24 | Evanescia | Extra turn: Skill (E1 Elation Skill) | adds 10/16 | 87.7 / 88 ✓ |
| 0:27 | Pom-Pom | Single-target hit on **Yao Guang** (her HP 3817 → 3460), then Steam Wash: 2 Lasting Antibac | | |
| 0:30 | Evanescia | **Ult 1** (Aha's +40% CRIT DMG not up yet) | Boss and Physical add immune; Fire add takes AoE + 1 bounce: counter **67,490** (computed 67,472); adds 12/16 | 90.6 / 91 ✓ |
| 0:35 | Pearl | **Ult → Yao Guang** (extra turn; Dreamlit +16% Elation to Yao Guang, team +12% CRIT DMG) | | |
| 0:40 | Yao Guang | Extra turn: Basic ATK (+60 Punchline) | adds 13/16 and 14/16; Pommy charge complete; Punchline 40 → Aha 7/8, team +40% CRIT DMG (the damage at 0:30 confirms it wasn't up before this) | 109.6 / 110 ✓ |
| 0:44 | Master Fox | Follow-up + E1 Elation Skill | Fire forcefield down; Quantum 13 → 15 | 15.4 / 16 ✓ |
| 0:47 | Pommy | Enhanced Basic | 292,836 True damage; Antibac 2 → 1 | |
| 0:49 | Yao Guang | **Ult** → Aha Instant (40 Punchline) | Quantum forcefield down; Instant about 2.75M; Aha 8/8 | 38.8 / 39 ✓ |
| 1:05 | Aha | **Ult 1** (the Path ascends) | Evanescia's Energy 139% → 197%; the Fire add dies | 97.2 / 97 ✓ |
| 1:05–1:10 | Master Fox | Follow-up. Kills the Quantum add (Aha's Quantum Ult can't hurt it); +10 Energy to Evanescia. | **Not yet checked:** that Fox is the one that kills the Quantum add | |
| 1:10 | Pommy | Two free Enhanced Basics (one per kill). Antibac 1 → 0, so Steam Wash ends. | 1,935,799 True damage; boss 82%, **not broken** | |
| 1:11 | Pommy | 10 ticks | 301,877 | |
| 1:12 | Evanescia | **Ult 2** (overflow refund 7.3 Energy) | counter 978,193 → 1,094,559 → 1,365,987 → 1,529,816; bounce **116,366** (computed 116,862, +0.43%) | |
| 1:17 | Master Fox | Follow-up | counter 146,583 | 11.8 / 12 ✓ |
| 1:18 | Evanescia | **Ult 3** | counter 461,184 → 578,834 → 814,134 → 931,785 → 1,049,435 → 1,214,548; AoE **108,233** (computed 108,189), bounce **117,650** (computed 117,600) | |
| 1:23 | Pommy | Action → **boss Weakness Broken** → Ruinous Embers (every Ult ready) | | |
| 1:27 | Master Fox | Follow-up + E1 Elation Skill | | 14.7 / 15 ✓ |
| 1:31 | Evanescia | **Ult 4** (×2.5 boost from 480 Party Trick) | counter 11,115,260; AoE **1,016,205** (computed 1,016,167), bounce **1,104,164** (computed 1,104,145); boss 63% → 5% | 35.2 / 35 ✓ |
| 1:36 | Aha | **Ult 2** | phase 1 ends | |

**Phase-1 damage:** every computed number above comes from the build and game data only (`phase1_check.py`), with nothing fitted. All are within 0.1% of the video except the 1:12 bounce (+0.43%, about 14 Certified Banger too many at 1:12).

**Check at 1:17:** my damage notes label the 146,583 as "Fox + its E1 Elation Skill". The Energy transcript puts
that Elation Skill at 1:47, in phase 2 (the Fox 38% reading there agrees). Does an Elation Skill fire at 1:17?

---

## 3. Phase 2

| Time | Actor | Action → target | Check on screen | Fox % (model / video) |
|---|---|---|---|---|
| 1:47 | Evanescia | Elation Skill (the delayed one from the 1:17 Fox) | | 38.1 / 38 ✓ |
| 1:49–1:55 | Enemies | Pom-Pom's AoE (+10 Energy each, +2 Punchline), then Steam Wash: 4 Antibac. Enemy Pommy hits, then Pom-Pom acts again. | **Not yet checked:** whether there is a third enemy hit on Evanescia | |
| 1:56 | Aha | Natural turn: Skill on Evanescia (+20% Elation), Instant | adds 4/16 | 65.9 / 65 ✓ |
| 2:01 | Evanescia | Natural turn: Skill | adds 5/16 | 84.9 / – |
| 2:04 | Yao Guang | **Ult** | | |
| 2:08 | Pearl | **Ult → Evanescia** (extra turn; Dreamlit +16% Elation to Evanescia), then an Aha Instant (40) | | 90.7 / – |
| 2:18 | Evanescia | Elation Skill from the Instant | | 102.4 / 102 ✓ |
| 2:22 | Master Fox | Follow-up | | 14.7 / – |
| 2:22–2:25 | Evanescia | Extra turn from Pearl's Ult: Skill | three forcefields down, 2:28–2:31 | |
| 2:26 | Evanescia | E1 Elation Skill | | |
| 2:33 | Pommy | Enhanced Basic | | |
| 2:34 | Evanescia | **Ult 1** (overflow refund 236.8 Energy) | counter 2,329,367 → 2,674,549 → 3,019,731 → 3,490,771; bounce 345,182 (adds still alive) | 114.7 / – |
| 2:41 | Master Fox, Pommy | Follow-up; Pommy acts | | 14.7 / – |
| 2:43 | Evanescia | Elation Skill (Pommy acts again at 2:45) | | |
| 2:47 | Evanescia | **Ult 2** (overflow refund 42.1 Energy) | counter 1,836,624 → 2,132,999 → 2,358,210; Steam Wash ends: 2,322,959 True damage | 35.2 / – |
| 2:49–2:52 | Evanescia | Kills the Quantum (2:49), Fire and Imaginary adds (+10 Energy each); Pommy acts at 2:52 | | 52.7 / 54 ✓ |
| 2:54 | Evanescia | **Ult 3** | counter 1,046,751 → 1,211,926 → 1,377,101 → 1,542,276 → 1,767,749; bounce 165,175 | 55.6 / – |
| 3:00 | Pommy | 10 ticks | 371,275 | |
| 3:01 | Evanescia | Natural turn: Skill | | 74.6 / – |
| 3:03 | Pommy | Action → **boss Weakness Broken** → Ruinous Embers | | |
| 3:09 | Evanescia | **Ult 4** (×2.5 boost from 480 Party Trick) | boss bar **55%** before the Ult; counter 9,046,235 at 16% → **12,973,435** at the kill (about 3:17); clear | 177.6 / – |

**Corrected this pass:** the boss bar before the finisher reads 55%, not 58%. The finisher's counter (12,973,435)
was in the video all along; my damage transcript had it as "not shown".

**Ult order**
- **Phase 1:** Evanescia → Pearl (on Yao Guang) → Yao Guang → Aha → Evanescia → Evanescia → (break) →
  Evanescia → Aha.
- **Phase 2:** (Aha's turn, Evanescia's turn) → Yao Guang → Pearl (on Evanescia) → Evanescia → Evanescia →
  Evanescia → (Evanescia's turn, break) → Evanescia.
