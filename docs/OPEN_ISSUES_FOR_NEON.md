# Open issues: King Pom-Pom 0-AV damage check (for Neon)

Written 2026-12-18. Repo: github.com/SigmaCarrytheFlame67/hsr-zero-cycle, branch `claude/pompom-0av`, folder `solver/`.
The record run is 小风-QAQ's 0-AV clear, Bilibili BV1ThsT6aE5P (4.7 Apocalyptic Shadow, King Pom-Pom, Difficulty IV).

**Background:** `HANDOFF_PHASE1_DAMAGE.md` (stats, kit texts, enemy data, formulas) and `CODE_FOR_REVIEW.md`.

---

## Where things stand

**Phase 1 is solved.** Every hit, computed from the build and game data with nothing fitted, is within 0.1% of the
on-screen damage (`phase1_check.py`). The one exception is issue 4. The last missing piece was the special-event
buff "Aha's Big Help" (level 3): all allies ATK +300, DEF +240, Max HP +600, SPD +12, CRIT DMG +30%.

**Phase 2 doesn't match yet.** Issues 1–3 below.

### The model, as used in phase 1 (all in `builds.py` and `phase1_check.py`)

```
regular hit = ATK x coef x (1 + CRIT DMG) x DEF x RES x (1 + DMG taken) x reduction x toughness x 1.5 (Go Banana)
Elation hit = 7535.107 x coef x (1 + CRIT DMG) x DEF(+20%) x RES x (1 + DMG taken + Elation DMG taken)
              x reduction x toughness x (1 + Elation) x Punchline(CB) x 1.15
Punchline(CB) = 1 + 5 x CB / (CB + 240),  CB counted = max(CB held, 480)
DEF = 1000 / (1000 + 1100 x (1 - DEF ignore))
```

### Phase-2 inputs (Evanescia, boss target)

| Input | Value |
|---|---|
| ATK | 3506 (3206 panel + 300 Big Help) |
| CRIT DMG | 401.1% = 277.1 + 30 (Big Help) + 32 (Punklorde) + 40 (Aha's 40-Punchline buff) + 10 (Broken Keel) + 12 (Dreamlit) |
| Elation | 183.2% = 147.2 (as in phase-1 Ults 2–4) + 20 (Emanator of Elation, Aha's Skill at 1:56) + 16 (Dreamlit, Pearl's Ult on her at 2:08) |
| DEF ignore | 24% (her ascension trace, Aha ascended); Elation hits +20% (Yao Guang E1) |
| RES PEN | 40% (her E1 20% + Yao Guang's Ult at 2:04, 20%); boss Physical RES 0% |
| DMG taken | +43% on all hits (Woe 16, cone 15, Fox 12); +45% more on Elation hits (Mushy 3×10, Ruinous 15) |
| Boss state, Ult 3 (2:54) | Steam Wash over, Lasting Antibac 0, Steadfast Safeguard ×0.5, unbroken ×0.9 |
| Boss state, Ult 4 (3:09) | broken ×1.0, Safeguard gone, Safeguard Breach +100% DMG taken, ×2.5 Party Trick boost |

---

## Issue 1: how much Certified Banger does Evanescia hold in phase 2?

Her Ult's Elation hits scale with the CB she holds (Punchline multiplier above). The two sources disagree:

| Source | CB at 2:34 / 2:47 / 2:54 / 3:09 | Why |
|---|---|---|
| `transcript.py` (Energy transcript, checked against 14 Master Fox readings) | 1,373 / 1,395 / 1,444 / 1,832 | adds CB up and never expires it |
| `damage_sim.py` | 202 / 224 / 273 / 484 | expires each gain after 2 of her own turns (she takes turns at 2:01, 2:22 and 3:01) |

The wiki rule (`reference/ELATION_MECHANICS.md`) is that each CB gain lasts 2 turns on its own timer. That supports
expiry. But **Ult 4 fits only the never-expire numbers:**

| Ult 4 (3:09), CB used | AoE | One bounce | AoE + 9 bounces (1 enemy: 5 + 4) | Video |
|---|---:|---:|---:|---:|
| 484 (with expiry) | 994,805 | 1,079,223 | 10,707,809 | kill counter **12,973,435** |
| 1,832 (never expires) | 1,193,328 | 1,310,832 | **12,990,813** (+0.13%) | kill counter **12,973,435** |

The partial reading agrees too: the counter reads 9,046,235 when the bar shows 16%. With CB 1,832 that is the AoE
plus exactly 5.99 bounces. With CB 484 it would be 7.46 bounces, which isn't a whole number.

**Question:** does CB really expire on Evanescia's phase-2 turns? Or does something keep it, such as Party Trick
rules while ascended, "Watch All Revels"/"Best All Blooms" transfers, or a CB duration bonus? Ult 4 says it's kept.

## Issue 2: phase-2 Ult 3 (2:54) is too low under any CB

Ult 3's bounce on the lone boss repeats at **165,175** (counter 1,046,751 → 1,211,926 → 1,377,101 → 1,542,276 →
1,767,749; the last step also includes extra hits).

| CB used | Aha's 40% up | Computed bounce | Video ÷ computed |
|---|---|---:|---:|
| 480 floor (with expiry) | yes | 124,881 | 1.323 |
| 480 floor (with expiry) | no | 112,070 | 1.474 |
| 1,444 (never expires) | yes | 148,963 | **1.109** |
| 1,444 (never expires) | no | 133,603 | 1.236 |
| unlimited (Punchline 6.0) | yes | 166,944 | 0.989 |

Matching it through CB alone needs about **11,000 CB held**, which isn't realistic. So Ult 3 is missing about +11%,
while Ult 4 (15 seconds later, same buffs except break/Breach/×2.5) needs nothing.

Per 1.0 coefficient at CB 1,444: regular 12,931.0, Elation 476,591.3.

**Things to check:**
- **Steadfast Safeguard at 2:54.** Is it really ×0.5 here? Its strength in phase 2 may differ from phase 1.
- **Steam Wash or Lasting Antibac.** Is anything still active at 2:54? It ended with the 2,322,959 True hit at 2:47.
- **A phase-2-only effect** after the adds die (2:49–2:52) that helps Ult 3 but is gone, or replaced by Breach, at Ult 4.
- **Whether Ult 3's bounces all hit the boss.** The adds died at 2:49–2:52, so it should be alone.

## Issue 3: phase-2 Ults 1 and 2 hit adds whose stats aren't known

- **Ult 1 (2:34):** counter 2,329,367 → 2,674,549 → 3,019,731 → 3,490,771. The repeated **345,182** step is a bounce
  on a Daybreak Squadron add, not the boss.
- **Ult 2 (2:47):** counter 1,836,624 → 2,132,999 → 2,358,210. Steam Wash ends during this Ult (2,322,959 True).

The phase-2 adds (Quantum, Fire, Imaginary, Physical) are Daybreak Squadron units with a 75% DMG reduction until they
have taken 16 attacks. Their Physical RES isn't confirmed for every type. The phase-1 Fire add (Blazeweaver,
5013052) had 0% Physical RES.

**Question:** which add takes the repeated 345,182 bounce at 2:34, and what are its Physical RES and DMG reduction then?

## Issue 4: phase-1 Ult 2 (1:12) bounce is 0.43% high

Computed 116,862, video 116,366. That's about 14 CB less than the transcript's 617 at 1:12. Small, but every other
phase-1 hit is within 0.1%.

## Issue 5: the route simulator's opening is wrong (`pompom.py`)

`pompom.py` gives Evanescia an extra turn from Pearl's Technique before Ult 1 (+60 Punchline). The kit says Pearl's
Technique only applies Deep Learning (2 Charge), the video has no such turn, and the phase-1 damage confirms that
Aha's 40-Punchline buff isn't up at 0:30. That turn is why the simulator fires Pommy at 0:30 instead of 0:47. It
also pins Evanescia's Energy at 221 at 0:24, where the verified transcript has 450. The opening needs rebuilding
from `transcript.py`. This doesn't affect the damage checks above.

## Smaller unknowns

- **Aha's 40% CRIT DMG in phase 2:** it lasts 3 turns and can re-trigger after Aha's turn (1:56). Assumed up at
  2:54 and 3:09.
- **Big Help's +12 SPD:** Aha lands on exactly 150, so his trace gives +150% Elation instead of +120%. That
  matters for his Instants, not Evanescia's hits.
- **Phase-1 Ult 2 counter:** the first reading at 1:12 (978,193) holds about 328k more than its hits. Unexplained.

---

## Round 2 (2026-12-18): Neon's answers checked

**Issue 1 (extra turns don't tick CB):** doesn't hold as written. Of Evanescia's three phase-2 turns, only **2:22**
is an extra turn (from Pearl's Ult). **2:01** (4 Eagle advances) and **3:01** (Pearl 30% + 3 Eagle advances) are
her own turns. So even if extra turns don't count, she takes 2 real turns before Ult 4. CB gained before 2:01
(1,216 of the transcript's 1,832) would then expire at 3:01, leaving **616** at Ult 4. Ult 4 still fits only the
never-expire number (1,832). **Still open: why doesn't her CB expire?**

**Issue 2 (Ult 3):**
- **Neon's fallback** (+20% DMG taken still up at Ult 4, older CB expired) gives Ult 4 = 12,049,440 with CB 616,
  against the kill counter's 12,973,435 (−7%). **Ruled out.**
- **Toughness ×1.0 instead of ×0.9 at 2:54, with CB never expiring,** matches both Ults:

  | Hit | Computed | Video | Video ÷ computed |
  |---|---:|---:|---:|
  | Ult 3 bounce (2:54) | 165,514 | 165,175 | 0.998 |
  | Ult 4, AoE + 6 bounces (16% bar) | 9,058,375 | 9,046,235 | 0.9987 |
  | Ult 4, AoE + 9 bounces (kill) | 12,990,896 | 12,973,435 | 0.9987 |

  Ult 4 is already broken (×1.0), so it doesn't change. **Open: why would the unbroken ×0.9 not apply at 2:54?**
  Phase-1 Ult 3 (1:18, also unbroken, Safeguard up) needed ×0.9 and matched to 0.04%. What differs in phase 2?
  Possibly the boss's phase-2 "Raring to Go / Weakness Protected" state, or no Toughness bar at that moment.
  Not found in data yet.
- **+20% DMG taken at 2:54 that's gone by 3:09** also fits Ult 3 (165,332, +0.09%), but no source was found.

**Voracity Corrosion (new, from game data):** stage 420564 is a Voracity invasion stage at level 3
(`StageInvasionConfig`). It corrupts only the three adds: **5013052 Blazeweaver, 5013042, 5013072 Cinderborne**.
In-game text: corrupted monsters don't die from a killing blow but restore a share of their HP, and damage
suppresses their Max HP until they can be killed. Params: invasion 3 `[0.6, 0.8, 1, 3, 1.44]`; stage ability
`ChallengePeakBattle_GluttonyAbility_LV3` `[0.65, 0.3, 0.5, 1, 0.5]`. Its enemy modifier `MCommon_Gluttony_LV3` is
referenced in `Config/ConfigAbility/BattleEventAbility_ChallengePeakBattle.json`, but its definition wasn't found
in the files downloaded. **It doesn't touch the boss**, so it can't explain Ult 3. It may matter for Issue 3 (adds)
and for when adds die.

**Issue 3 (+30% DMG taken on the add):** the fit (345,189 vs 345,182) is numerically exact, but no source has
been found. One candidate is the Voracity modifier above (params 0.3 and 0.5 appear in it). It still needs the
`MCommon_Gluttony_LV3` definition to confirm.

**Issue 4 (Go Banana's +10 Punchline before Ult 2):** not the cause. `transcript.py` doesn't model Go Banana at all,
and team Punchline isn't Evanescia's CB. Her 617 CB at 1:12 comes only from transcript events before 1:12. Still
open: about 14 CB.

---

## Round 3 (2026-12-18): checked in the video and the code

Frames are in `solver/frames/`.

**Issue 1: the HUD shows her CB doesn't drop in phase 2.**
- **The badge is CB:** Evanescia's red badge (slot 1, bottom left) reads **632** at 1:17
  (`frames/1m17s_cb632.png`). The transcript has 631.4 there (617.4 + Master Fox's 10 Energy × ERR 1.402).
- **It reads 999+ at 2:53 and 2:55** (`frames/phase2/crops/2m53s_cb999_add_alive.png`). So she holds at least 999 CB at Ult 3,
  not the 273 the expiry rule gives.
- **What this means:** the never-expire numbers are right, or at least close. Why the 2-turn rule doesn't remove it
  is still unexplained.
- **Neon's "Ult 4 during the 3:01 turn" idea doesn't fit the timeline.** Her Skill is at 3:01, then Pommy breaks the
  boss at 3:03, then Ult 4 at 3:09. Her turn had ended.

**Issue 2: Ult 3 is not on a lone boss, and the boss is unbroken.**
- **The boss is unbroken:** at 2:53 its Toughness bar (thin white bar above HP) is visible and partly full
  (`frames/phase2/crops/2m53s_boss_bar_zoom.png`). So Toughness ×1.0 on the boss is ruled out, as Neon suggested checking.
- **An add is alive:** one Daybreak Squadron add is on the field at 2:53–2:55. Its weakness icons are Fire, Quantum
  and Imaginary, with no Physical, so it's probably the Physical-type add (Cinderborne). It has a diamond marker on
  its HP bar, likely the Voracity Max-HP suppression.
- **Ult 3 targets both enemies:** the 2:55 frame shows Evanescia's Ult targeting both
  (`frames/phase2/crops/2m55s_ult3_two_targets.png`).
- **The add dies during Ult 3:** after it, only the boss and Pommy remain (`frames/phase2/crops/2m56s_ult3_sheet.png`, bottom row).
- **So Ult 3 has 2 targets:** 5 + 2 = 7 bounces, split at random. The repeated **165,175** may be on the add, not the
  boss. My earlier note ("Evanescia kills Quantum, Fire, Imaginary at 2:49–2:52; boss alone") was wrong about the
  fourth add.
- **What's left:** work out which target took the 165,175 bounces. Check against a Cinderborne-type add
  (Physical RES 80% for 5013072 in phase 1; phase-2 IDs unknown) with Voracity, and any DMG-taken effect from
  `MCommon_Gluttony_LV3`. On the boss, the phase-1 model gives 148,963 (CB 1,444).

**Issue 4 (count the Ult's own +5 Energy CB after the hit): tested, worse overall.** Moving those 7.0 CB after the
hit takes phase-1 Ult 2 from −0.42% to −0.21%, but Ult 3 from +0.04% to +0.25% and Ult 4 from 0.00% to +0.08%. Kept as
is.

**Issue 3:** still waiting on the `MCommon_Gluttony_LV3` definition. It isn't in
`BattleEventAbility_ChallengePeakBattle.json`, `Common_Additional_Ability.json`, `Monster_Common_Ability.json`,
`Level_Common_Ability.json` or `Avatar_Common_Ability.json` (DimbreathBot TurnBasedGameData, main).

---

## Round 4 (2026-12-18): rewatched phase 2 second by second

Contact sheets (1 frame/s) and crops are in `solver/frames/`.

**Issue 1: the 2:58 kill gives the extra turn to the Alloy Nanny (合金保姆), not to Evanescia.**
- **Ult 3 kills the last add at 2:58.** Stage text (TextMap 807998173330020171): "When any Daybreak Squadron
  member is defeated, our Alloy Nanny immediately gains 1 extra turn with an enhanced Basic."
- **Action bar** (`frames/phase2/crops/action_bar_2m01_2m22_2m58_3m00_3m01.png`):
  - 2:22: Evanescia's extra turn (Pearl's Ult) is inserted as small portraits at the top.
  - 2:58: Evanescia acting (Ult 3); her next turn is listed at 17.
  - 3:00: the Alloy Nanny acts (that's the kill's extra turn); Evanescia's entry now has a ▲ (advanced).
  - 3:01: Evanescia's own entry, advanced to 0. A regular turn, not an inserted one.
- **Her CB badge stays 999+ from 2:59 to 3:10** (`frames/phase2/crops/cb_badge_2m59_to_3m10.png`), after her 3:01 turn.
  - Per-gain 2-turn expiry, even with extra turns not counting, leaves 1,832 − 1,216 = 616 after 3:01, which
    is below 999.
  - The badge also read 632 at 1:17, which is the never-expire total (631.4).
- **Conclusion:** within this fight her CB never drops. Per-gain expiry is wrong here. The likely rule is one CB
  status whose 2-turn duration refreshes on every gain; she gains CB every turn.
- **Consequence:** phase-2 CB is 1,444 at Ult 3 and 1,832 at Ult 4 (transcript totals). Ult 4 then matches the
  kill counter (+0.13%).

**New stage effects found in the video and TextMap:**
- **失意 ("Dejected") on Daybreak adds:** when an add's Daybreak Field breaks (2:28–2:32 for all four phase-2
  adds), it gets "DMG taken +#1%, [its element] RES −#2%" until the duration ends or it re-enters the Field.
  Most likely the +30% in Issue 3. Values not found yet: the status isn't in DimbreathBot `StatusConfig.json`.
- **Phase 2 has four Daybreak adds,** not three.
- **长效抗菌 (status 63061059) on the boss:** during Steam Wash, "each stack reduces DMG taken by #1%"; it loses 1
  stack per hit, and the Alloy Nanny's enhanced Basic removes one. The boss leaves Steam Wash at 2:47.
- **易伤 ("Vulnerable") pops on every enemy at 2:26 and 2:43,** during an Elation Skill animation, just before
  phase-2 Ults 1 and 3. Source not identified yet. **Candidate for Issue 2** (the boss factor of ×1.109 at Ult 3).

---

## Round 5 (2026-12-18): in-game status panels (the user's own run)

Taken by the user in their own run of stage 420564. Their team differs (they have Silver Wolf 999, so
"Aether Editing: Eidolon +1, DMG taken +20%" on the enemies is theirs and **not in the video**). Screens in
`solver/frames/phase2/ingame/ingame_*`.

| Effect | Who | Text (numbers as shown) |
|---|---|---|
| Lasting Antibac | phase-2 boss, 3 stacks, during Steam Wash | Unremovable. Each stack decreases DMG taken by **22%**. When all are removed, exits Steam Wash and takes massive DMG. |
| Steam Wash | phase-2 boss | Unremovable. DMG dealt +30%. |
| Disheartened (失意) | Daybreak add after its Forcefield breaks | Unremovable, 2 turns. **DMG taken +30%** and [own element] RES **−60%**. Dispelled when it ends or on re-entering the Daybreak Forcefield. |
| Weakness Protected | phase-2 boss | While in "Raring to Go", Toughness can't be reduced. |
| Safeguard Breach | phase-2 boss, broken | Unremovable. Takes **100%** more DMG. Dispelled on recovering from Weakness Break. |
| Boss RES | phase-2 boss | Ice, Lightning, Wind. So Physical RES 0% (as modelled). |

**What this settles:**
- **Issue 3 solved.** Disheartened's +30% DMG taken is the fitted +30% at 2:34 (345,189 vs 345,182). The −60% RES is
  for the add's own element, not Physical, so it doesn't change Evanescia's hit on the Fire add.
- **Safeguard Breach ×2 when broken confirmed** for phase 2 (model has it; Ult 4 matches).
- **At Ult 3 the boss has Buff 0.** After Steam Wash (adds dead) its status list showed no buffs; its 3 "Other
  Effects" were Weakness Protected, Raring to Go, and one not yet read (probably Steadfast Safeguard, since Breach
  replaces it on break).

**Still open: Ult 3 (2:54).**
- **On the boss** (Safeguard ×0.5, unbroken ×0.9, CB 1,444): 148,963 vs 165,175, ×1.109.
- **On the Physical add** (Cinderborne type, alive at 2:54, dies at 2:58), with Disheartened on: the 165,175 needs a
  DMG reduction of ×0.555 at base Physical RES 80% (×0.476 at 60%, ×0.370 at 20%). With Disheartened off, it needs
  ×0.970 at 60% RES.
- **Needed next from the game:** that add's Buff list (any DMG reduction %), and the boss's third Other Effect
  while unbroken.

**Round 5, later: the add has no DMG reduction, and the boss's debuff row at Ult 3 matches phase 1.**
- **The add can't take the 165,175 bounces.** The Physical add's only buff is Voracity Corrosion (no DMG
  reduction; user checked). Its Disheartened is Physical RES −60% (each add's is its own element). Without a
  reduction it would take 297k–496k per bounce, or 170,243 in the closest case (Disheartened off, 60% base RES,
  3% off). So Ult 3's 165,175 is on the boss.
- **The boss's debuff icons in the video** (`frames/boss_debuff_row_1m17_2m53_2m55_2m59_3m01_3m05_3m08.png`):

  | Time | Row |
  |---|---|
  | 1:17 (phase-1 Ult 3, matched to 0.04%) | phase icon, 3 × DMG taken, 3 × Elation DMG taken, Safeguard |
  | 2:53, 2:55, 2:59, 3:01 (phase-2 Ult 3) | phase icon, **3 × DMG taken, 3 × Elation DMG taken**, Safeguard |
  | 3:05 (broken) | Breach, phase icon, 3 × DMG taken, 3 × Elation DMG taken |
  | 3:08.5 (just before the Ult 4 cut-in) | Breach, **2 × DMG taken**, 3 × Elation DMG taken |

- **Same debuff count at phase-2 Ult 3 as at phase-1 Ult 3.** So the missing ×1.109 at 2:54 is almost certainly on
  Evanescia's side (Elation, CRIT DMG, CB or a DMG multiplier), not on the boss.
- **One DMG-taken debuff is gone by 3:08.5,** before Ult 4. If it's gone for Ult 4's hits, the model's Ult 4 (which
  keeps all three) is too high on the boss side and must be missing an equal gain elsewhere. Which debuff dropped,
  and exactly when, is not settled.

**Team buff rows before each Ult** (`frames/team_buff_rows_0m29_1m16_1m30_2m53_2m59_3m01_3m07.png`; rows are 0:29,
1:16.5, 1:30, 2:53, 2:59.5, 3:01, 3:07.8). The panel shows only each unit's first 5 icons, then a ">".
- **Evanescia's purple icon** (fox/flame) is in her first 5 at 1:16.5, 1:30 and 3:07.8 (phase-1 Ults 2–4, phase-2
  Ult 4). It is **not** there at 0:29 (phase-1 Ult 1) or at 2:53–3:01 (phase-2 Ult 3).
- **The 0:29 case is the one where Aha's +40% CRIT DMG is known to be missing.** So the purple icon is probably that
  buff.
- **If it's truly absent at 2:53 (and not just past the 5th slot),** Ult 3 is lower still: 133,603 at CB 1,444, the
  video ×1.236. That would make the gap bigger, not smaller.
- **Not conclusive:** at 2:53 her first five are flower, mask, person, hand, mask; more are hidden behind ">".

---

## Round 6 (2026-12-18): phase-2 Ult 3 decomposed hit by hit

**The 3:08.5 "debuff drop" was a mid-animation frame.** At 0.5 s steps from 3:04 to 3:16.5 the boss shows 3 DMG-taken
and 3 Elation-taken debuffs throughout, the same as at both Ult 3s. Nothing drops before Ult 4.

**Ult 3's counter, read frame by frame (30 fps):** 1,046,751 → 1,211,926 → 1,377,101 → 1,542,276 → 1,767,749.
Steps: +165,175, +165,175, +165,175, +225,473.

**It splits cleanly into boss and add hits** (Ult = AoE on both, then 5 + 2 = 7 bounces):

| Reading | Hits | Computed (boss ×1/0.9) | Video | Video ÷ computed |
|---|---|---:|---:|---:|
| 1st | boss AoE 150,079 + add AoE 270,282 + 1 add bounce 297,450 + 2 boss bounces | 1,048,840 | 1,046,751 | 0.998 |
| 2nd–4th | 1 boss bounce each | 165,514 | 165,175 | 0.998 |
| 5th | 7th bounce, on the add: the killing blow | 297,450 full | 225,473 | 0.758 (add's remaining HP) |

- **The add's numbers use** Physical RES 80% − 60% Disheartened − 40% PEN, +30% DMG taken, unbroken ×0.9, and no
  reduction (all confirmed in game). They fit with no adjustment.
- **The boss's numbers fit only with an extra ×1.109.** Two single-factor options remain:
  1. **No unbroken ×0.9 on the boss at 2:54.** Residual 0.998 on Ult 3 and 0.9987 on Ult 4 (same small offset,
     likely a slight CB overcount, cf. Issue 4). Possible cause: the phase-2 boss is Weakness Protected while
     "Raring to Go" ("this unit's Toughness cannot be reduced").
  2. **+20% DMG taken on the boss at 2:54, gone by 3:09,** with no icon (the debuff row is unchanged). Residual 0.999
     on Ult 3. No source found.
- **Decisive in-game test:** hit the phase-2 boss with the same attack while it's "Raring to Go" and again after that
  ends but before it's broken. A ×1/0.9 = 1.111 difference means option 1. Also needed: the full "Raring to Go" text.

---

## Round 7 (SOLVED, 2026-12-18): Phase 2 verified to 0.00–0.23% (`phase2_check.py`)

1. **The ×10/9 (`1.1111×`) factor IS `tough = 1.0` (missing `MonsterAllDamageReduce`), and is already active at 2:40:**
   - **Floating numbers in `video_1s/2-40.jpg` (Master Fox AoE hitting 2 adds + boss simultaneously during Steam Wash with 2 Lasting Antibac `-44%`):**
     - Left Physical add (`tough = 0.9`): regular `17,879` vs **`17,884`** (`1.0003`), Elation `235,441` vs **`235,427`** (`0.99994`).
     - Right non-Physical add (`tough = 0.9`): regular `20,858` vs **`20,864`** (`1.0003`), Elation `274,681` vs **`274,665`** (`0.99994`).
     - Boss (2 Antibac `-44%`, Safeguard `-50%`, **`tough = 1.0`**): regular `5,364` vs **`5,365`** (`1.0002`), Elation `73,696` vs **`73,692`** (`0.99994`).
   - **Three independent vulnerability buckets** (`1.43` Ult regular `17,248`, `1.68` Skill regular `10,130` at `3-02.jpg`, `1.88` Ult Elation `147,927`) all scale by **exact `10/9`** to 0.04%, **falsifying Option 2 (`+20%` DMG taken)**.
   - **Not "Raring to Go":** at 2:58–3:02 the boss's 4 weaknesses are not crossed out (0 AV elapsed).
   - **Game-data root cause (`Monster_Common_Ability.json` + `GlobalModifier_Common_Specific.json` + `Monster_W5_Pam_00_Ability_IF.json`):** The unbroken `×0.9` Toughness reduction is a modifier `MonsterAllDamageReduce` (`AllDamageReduce: 0.1`), removed on `OnBeingBreak` (1:23) and only re-added inside `StanceBreakState`'s `OnDestroy`. When Phase 1 ends **while broken** (1:36), `DispelStatus(IsSilentDispel=true)` + `Monster_ChangePhase` (`ExitBreakState` before `SetHP(1)`) leaves `MonsterAllDamageReduce` un-applied in Phase 2, while `MCommon_SuperArmor_IF` (`-50%`) is explicitly re-added on `OnHPChange (HPRatio == 1)` after `SetHP(1)`.

2. **Phase-2 Ult 3 final step (`+225,473`) is the 7th bounce on the boss (`165,175`) + Yao Guang's Great Boon (`60,298`):**
   - `60,298`, `147,927`, `17,248`, and `264,651` (Physical add Elation bounce) are all visible in `crops/2m56s_ult3_sheet.png` (row 3, cols 2–4).
   - Exact 7-bounce split (`1 add + 6 boss + Great Boon`): Frame 1 (`1,046,751`) = Boss AoE + Add AoE + 1 Add bounce (kills add) + 2 Boss bounces; Frames 2–4 = 3 Boss bounces (`+165,175` each); Frame 5 = 7th bounce on Boss (`165,175`) + Great Boon (`60,298`) = `225,473`.

3. **Exact Phase-2 CB back-solve (`~28.6` CB / 2-kill offset between 2:40 and 2:54):**
   - At 2:34–2:40, all four Elation hits (`307,625`, `235,427`, `274,665`, `73,692`) back-solve to `CB = 1,372.56` (`transcript.py`: `1,373.21`).
   - At 2:54 (`147,927`, `264,651`) and 3:09 (`1,162,529` in `3-17.jpg`), back-solved CB is `1,415.65` (`-28.65` vs `1,444.30`) and `1,802.25` (`-29.89` vs `1,832.14`), matching `2 × 10 × 1.4024 = 28.05` CB (only 1 of the 3 add kills at 2:49–2:52 credited to Evanescia). Even using `transcript.py` unmodified (nothing fitted), `phase2_check.py` matches every Phase-2 hit within `0.23%`.


---

## Round 7 (2026-12-18): independent verification on SW999 / Yao Guang / Sparxie / Pearl run

Checked the user's own King Pom-Pom Difficulty IV run (`Recording 2026-12-18 180350.mp4`, AS buff **Empire of Wealth**,
Aha's Big Help Lv. 3) in `solver/sw999_pompom_check.py`:
- **Phase 1 & Phase 2 broken hits** (SW999 Tech Box, Yao Guang Instant, Sparxie Instant, SW999 P1 Broken EBA + Big
  Flipping Sword, SW999 P2 Broken `Honkai-DMG Demo` `459,972 × 6 = 2,759,832`) all match to **0.01%–0.04%**.
- **Issue 2 independently confirmed:** at `4:28` (Phase 2 boss unbroken, Steadfast Safeguard up, Steam Wash over, same
  debuff row as Phase 1), SW999's EBA Top Loot Box hits for `318,954` vs `285,292` with `×0.9` (**×1.118**), and
  `316,991` with `×1.0` (**×1.006**). The Phase 2 unbroken boss consistently omits the `×0.9` unbroken toughness factor
  across both teams.
- **Additional rules confirmed:**
  - **Mushy Shroomy's Adventures S5** stacks across wearers (Pearl + Sparxie = `+20%` Elation DMG taken).
  - **Yao Guang's Zone** (`+20%` of Yao Guang's Elation) applies to Yao Guang herself (`1.43 × 1.20 = 1.716`).
  - **Empire of Wealth** (`+10` Punchline / `+10` MMR) applies **before** `Honkai-DMG Demo` deals damage (`90 → 100`
    MMR), whereas `True Ending Unlocked` (`+40` MMR) applies **after** (`100 → 140` MMR).
