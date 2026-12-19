# Handoff: why don't Evanescia's phase-1 Ult numbers match the video?

This file stands on its own: every stat, kit text, formula and measurement needed is in it. The game data was read
from the 4.7 data files (TurnBasedGameData / StarRailRes). Wiki pages are summarised where they matter. Code is in
`solver/` of github.com/SigmaCarrytheFlame67/hsr-zero-cycle (branch `claude/pompom-0av`): `phase1_check.py` makes
the table in section 6.

**The task:** make Evanescia's computed damage match the on-screen numbers for her four phase-1 Ults, without
fitting values to the video. Phase 2 comes after.

---

## 1. The fight and the run

- **Fight:** Honkai: Star Rail 4.7 Apocalyptic Shadow, node 4: King Pom-Pom ("The Long-Suffering Conductor",
  monster 501402404), Difficulty IV, stage 420564, enemy level 90.
- **Video:** the world-record 0-AV clear by 小风-QAQ, Bilibili BV1ThsT6aE5P. Every action happens at 0.0 AV.
- **Selected buff:** "Teaching and Learning Go Banana in Peel Demon City's Collapse" (MazeBuff 3111096):
  - all allies' Skill DMG and Ultimate DMG dealt +50%;
  - +10 Punchline whenever an Ult is used;
  - the game script gives the +50% as attacker DMG Boost (`Attacker_AllDamageTypeAddedRatio`) on attack types
    BPSkill and Ultra only.
  - It is NOT Magic Time (+60% Elation) or Empire of Wealth.
- **Stage effect, Ruinous Embers** (MazeBuff 3110018), on every enemy all fight:
  - +25% DMG taken on BPSkill (Skill) hits only;
  - +15% DMG taken on ElationDamage hits;
  - both go in the vulnerability bucket (`Defender_AllDamageTypeTakenRatio`);
  - breaking an enemy that has Steadfast Safeguard also activates every ally's Ult.

## 2. Team and builds (before-battle panel stats, all traces and levels maxed, level 80)

| Unit | Eidolon / Light Cone | Relics / Planar | SPD | CRIT Rate | CRIT DMG | Other |
|---|---|---|---:|---:|---:|---|
| Evanescia (Physical, Elation) | E1, Until the Flowers Bloom Again S1 | Eagle of Twilight Line 4 / Punklorde Stage Zero 2 | 111 | 70.3% | 277.1% | ATK 3206 (includes her ATK% orb and ATK% boots), Max Energy 480 |
| Yao Guang | E1, Mushy Shroomy's Adventures S5 | Diviner of Distant Reach 4 / Sprightly Vonwacq 2 | 177 | 84.2% | 92.7% | |
| Aha (Aeon ★ Aha) | E2, Mushy Shroomy's Adventures S5 | Eagle of Twilight Line 4 / Sprightly Vonwacq 2 | 138 | 78.8% | 181.2% | |
| Pearl | E0, Mushy Shroomy's Adventures S5 | Dreamlit Actor 4 / Broken Keel 2 | 166 | 5.0% | 77.2% | DEF 3071, Effect RES ≥ 30% (Keel active) |

## 3. Kit text that matters (game data, level 10 unless noted)

**Evanescia**
- **Ultimate:** Physical DMG equal to 160% ATK to all enemies, then 5 instances of 120% ATK, each to a random enemy.
- **Talent:**
  - She gains Elation equal to 20% of her CRIT DMG.
  - Energy and Certified Banger (CB) are gained together, 1 for 1, capped at 100 CB per instance.
  - Every 240 Energy accumulated, Master Fox does a 100% ATK AoE follow-up.
  - While she holds CB, her Ult also deals 24% Physical Elation DMG to all enemies, and 28% Physical Elation DMG
    to each target its bounces hit.
  - **When her Ult deals Elation DMG, the CB counted is at least her Max Energy (480).**
- **Trace "Watch All Revels":** CRIT Rate +30%. Ult bounce count +1/+2/+4 with ≥3/2/1 enemies on the field.
- **Trace "Weigh All Truths":** each Master Fox attack applies Vulnerability (DMG taken +12%) for 3 turns.
- **Ascension trace, "Faces of Elation ★ Pages to Petals"** (active from Aha's Ult at 1:05):
  - Her DMG ignores 10% DEF, and every 480 Party Trick boosts her next Ult by +75%.
  - The user's in-game text reads 24% DEF ignore and +150%: Aha's E2 enhances the ascension effects.
  - So the model uses **24%** and **×2.5**.
- **E1:** All-Type RES PEN +20%. After each Master Fox attack she also triggers 1 Elation Skill.
- **Signature cone, S1:** CRIT DMG +60%. When she uses an Elation Skill, all enemies take +15% DMG for 2 turns.

**Yao Guang**
- **Skill:** a Zone for 3 turns. All allies gain Elation equal to 20% of Yao Guang's Elation.
- **Ult:** all allies get All-Type RES PEN +20% for 3 turns (each holder's own turns). It also gives Aha an extra
  turn: an Aha Instant.
- **Elation Skill:** Woe's Whisper on all enemies, DMG taken +16% for 3 turns.
- **Talent, Great Boon:** after any ally attack, 1 extra 20% Elation DMG hit, using Yao Guang's stats and CB. This
  is the "extra hit" in the counter; ignore it for Evanescia's numbers.
- **E1:** in Elation DMG, all allies ignore 20% DEF.
- **SPD trace:** Elation +30% at SPD ≥ 120, +1% per SPD above 120.

**Aha**
- **E1:** while Aha is present, all allies' Elation DMG merrymakes by 15% (an extra ×1.15).
- **Talent:** the first time the team's Punchline reaches 40, Aha gains 1 Wishpower and all allies get CRIT DMG
  +40% for 3 turns. This can trigger again after Aha's turn ends.
- **Ult:** Faces of Elation, which ascends the Path. Its own CRIT Rate and DEF ignore apply to Aha only.
- **Skill:** "Emanator of Elation" on one ally, +20% Elation. That's in phase 2 only.

**Pearl**
- **Ult:** "Deep Learning" on one ally, which gets an extra turn. In phase 1 the target is Yao Guang (0:35).
- **E6** (inactive, she's E0): +20% RES PEN while Deep Learning.

**Sets and cones**
- **Punklorde 2-pc:** Elation +8%. CRIT DMG +20% / +32% once Elation reaches 40% / 80% (read as 32% in total).
- **Broken Keel:** all allies' CRIT DMG +10%.
- **Dreamlit Actor:** when Pearl uses her Ult on an ally, that ally gets Elation +16% for 3 turns, and all allies
  get CRIT DMG +12% (Pearl holds ≥ 10 CB).
- **Diviner of Distant Reach:** all allies' Elation +10% when Yao Guang first uses an Elation Skill.
- **Mushy S5:** the wearer's Elation +20%. On the wearer's Elation Skill, enemies take +10% Elation DMG for 2 turns.
  Each of the 3 wearers applies its own 10%: the video confirms they stack (×3.40426 predicted, ×3.40431 measured).

## 4. Enemies

- **Boss:**
  - DEF 1100.
  - RES: Ice, Lightning and Wind 60%; **Physical 0%** (weak to Physical, Fire, Quantum and Imaginary).
  - HP 19,357,998 in phase 1. The video's Steam Wash exit hit of 1,935,799 is exactly 10% of that.
- **Steadfast Safeguard** (Apocalyptic Shadow): the boss takes −50% DMG (`AllDamageReduce`) until its Weakness is
  broken.
- **Safeguard Breach:** once broken, the boss takes +100% DMG (vulnerability bucket).
  - These two together reproduce Ult 3 → Ult 4 exactly: ×3.7762 predicted, ×3.7770 measured.
- **Lasting Antibac:** −44% DMG per stack, 2 stacks in phase 1. Each Pommy Enhanced Basic removes a stack. It's gone
  from 1:10, so it isn't up for any Ult compared below.
- **Phase-1 summons:** Daybreak Squadron, Blazeweaver (Fire) and Cinderborne (Physical).
  - **Protection:** 75% DMG reduction (skill 501402414 param 0.75) and immunity to their own Type, until each has
    taken 16 attacks (Elation hits count as 2).
  - **While both are protected, the boss is immune** to Fire and Physical, and has Weakness Protected.
  - **Blazeweaver:** RES Fire 80%; Ice, Lightning and Wind 60%; Physical 0%.

## 5. Formulas used

All Evanescia's hits crit: her in-combat CRIT Rate is 70.3% + 30% = 100.3%.

```
DEF mult  = 1000 / (1000 + 1100 * (1 - DEF ignore))        # level-80 attacker vs level-90 enemy
RES mult  = 1 - (0 - RES PEN)                              # Physical RES 0
regular   = ATK x coef x (1 + CRIT DMG) x DEF x RES x (1 + DMG taken) x reduction x toughness x (1 + DMG Boost)
Elation   = 7535.107 x coef x (1 + CRIT DMG) x DEF(+20% YG E1) x RES x (1 + DMG taken + Elation DMG taken)
            x reduction x toughness x (1 + Elation) x Punchline x 1.15
Punchline = 1 + 5 x CB / (CB + 240)                        # wiki; CB counted = max(CB held, 480)
toughness = 0.9 unbroken, 1.0 broken
```

- **7535.107** is the level-80 Elation base (ElationBasicLevelDamage).
- **Elation DMG takes no DMG Boost** (wiki). The video confirms it: with Go Banana's +50% applied, Ult 1's Elation
  hits would come out 47% too high.

**Values used**

| Value | Ult 1 (0:30, Fire add) | Ults 2–3 (1:12, 1:18, boss) | Ult 4 (1:31, boss) |
|---|---|---|---|
| CRIT DMG | 359.1% = panel 277.1 + Punklorde 32 + Aha 40 + Keel 10 (no Dreamlit yet) | 371.1% (+ Dreamlit 12) | same |
| Elation | 133.2% = traces 18 + Punklorde 8 + 20% of CRIT DMG + YG zone (20% of Yao Guang's 127%) + Diviner 10 | 138.8% (Yao Guang 143% with Dreamlit) | same |
| DMG Boost on regular hits | +50% Go Banana | same | same |
| DEF ignore (regular / Elation) | 0% / 20% | 24% / 44% (ascension from 1:05) | same |
| RES PEN | 20% (E1) | 40% (+ Yao Guang's Ult from 0:49) | same |
| DMG taken, all hits | +43%: Woe 16, cone 15, Fox 12 | +43% | +143% (+ Breach 100) |
| Extra DMG taken, Elation hits | +45%: 3 × Mushy 10, Ruinous 15 | +45% | +45% |
| Reduction / toughness | Fire add: ×0.25, ×0.9 | Safeguard ×0.5, ×0.9 | none, ×1.0 |
| CB held, and the CB counted | 413 → 480 counted (Punchline 4.333) | 617 / 638 (4.600 / 4.634) | 1,105 (5.108) |
| Ult boost | – | – | ×2.5 (480 Party Trick) |

The CB comes from an Energy/CB transcript of the run (every Ult is affordable, and it matches 14 on-screen Master
Fox % readings). Evanescia takes no turn between 0:24 and 2:01, so no CB expires in phase 1.

## 6. Measured vs computed (nothing calibrated)

**How the video was read.** The top-right "总伤害" (total damage) counter was read frame by frame. One bounce is the
step between two counter readings; it lands its regular and Elation parts together.

**Ult 1.** Both summons are still protected, so the boss shows 免疫 (immune) and so does the Physical add. The Fire
add's numbers are tagged 高抗 (its 75% reduction). Its four numbers sum to the counter: 6,952 + 25,535 + 5,212 +
29,791 = 67,490. Their ratios identify each hit: 29,791 / 25,535 = 7/6 = 0.28/0.24 (Elation), and 6,952 / 5,212
≈ 4/3 = 1.6/1.2 (regular). So the Fire add took the AoE plus 1 bounce.

| Time | Target | Hit | Computed | Video | Video ÷ computed |
|---|---|---|---:|---:|---:|
| 0:30 Ult 1 | Fire add | AoE, regular | 6,495 | 6,952 | **1.070** |
| 0:30 Ult 1 | Fire add | AoE, Elation | 26,053 | 25,535 | **0.980** |
| 0:30 Ult 1 | Fire add | 1 bounce, regular | 4,871 | 5,212 | **1.070** |
| 0:30 Ult 1 | Fire add | 1 bounce, Elation | 30,395 | 29,791 | **0.980** |
| 1:12 Ult 2 | boss | 1 bounce | 105,380 | 116,366 | **1.104** |
| 1:18 Ult 3 | boss | AoE | 97,253 | 108,233 | **1.113** |
| 1:18 Ult 3 | boss | 1 bounce | 106,051 | 117,650 | **1.109** |
| 1:31 Ult 4 | boss | AoE | 913,398 | 1,016,205 | **1.113** |
| 1:31 Ult 4 | boss | 1 bounce | 995,666 | 1,104,164 | **1.109** |

Computed damage per 1.0 coefficient: Ult 1, regular 4,059 / Elation 108,554; Ults 2–3, regular 11,117 / Elation
about 330,000; Ult 4 (×2.5 not included), regular 41,979 / Elation 1,242,471.

**Raw counter readings** (each step is one hit):
- **Ult 2:** 978,193 → 1,094,559 → 1,365,987 → 1,529,816. The first reading holds about 328k more than its hits;
  unexplained.
- **Ult 3:** 461,184 → 578,834 → 814,134 → 931,785 → 1,049,435 → 1,214,548. That's an AoE of 108,233, 9 bounces of
  117,650, and Great Boon extra hits of 47,463.
- **Ult 4:** 4,328,697 → 5,432,861 → 6,537,025 → 7,641,189 → 8,745,353 → 11,115,260. That's an AoE of 1,016,205,
  bounces of 1,104,164, and an extra hit of 161,579.

## 7. The problems

1. **On the Fire add (Ult 1), regular hits come out 7% low and Elation hits 2% high.** Their split doesn't fit a
   change shared by both, such as RES, DMG reduction, toughness or DMG taken. So the gap is in a bucket that only
   one hit type has:
   - for regular hits, DMG Boost or ATK;
   - for Elation hits, the Elation stat, Punchline/CB, or the ×1.15 merrymake.
2. **On the boss (Ults 2–4), every hit comes out about 11% low, the same at all three Ults.** So the changes between
   them (Safeguard, break, Breach, ×2.5) are right, and one constant is missing on the boss side, or on everything
   added after 0:30.
   - **What's new after 0:30:** Pearl's Ult (0:35), Yao Guang's Ult (0:49) and Aha's ascension (1:05).
   - **The boss also differs from the Fire add:** Safeguard instead of a 75% reduction, and no Weakness Protected.
3. The counter splits Ults 2–4 only into whole bounces, so their regular and Elation parts can't be separated.
   Ult 1 is the only Ult where they can.

## 8. Already checked and ruled out

- **Enemy RES:** the boss and the Fire add have 0% Physical RES. The 60% is Ice, Lightning and Wind.
- **The selected buff:** Go Banana's +50% is applied to regular Ult hits only. Applying it to the Elation hits
  makes them 47% too high.
- **Relic DMG%:** her orb and boots are ATK%, already in the 3206 panel. There's no Physical DMG% orb.
- **Pearl's RES PEN:** that's her E6, inactive.
- **Aha's E2 ascension upgrade:** it changes Aha's own CRIT Rate and DEF ignore only (and, per the user's in-game
  text, Evanescia's ascension values: 24%, ×2.5).
- **A bigger DEF ignore on the boss:** it can't fix regular and Elation hits by the same amount.
- **The Safeguard and Breach values:** 0.5 and +100% reproduce Ult 3 → Ult 4 to 0.02% on regular hits and 0.001% on
  the extra hit.

## 9. Open questions worth checking

- **Does Aha's +40% CRIT DMG last through 1:31?** It lasts 3 turns; the model assumes it's up at all four Ults.
  Without it at Ult 1, regular hits come out 0.955 and Elation 0.989 of the video (with the old CB floor of 240).
- ~~Is Punklorde 32% or 52%?~~ **Settled by the user: 32% in total.**
- **Is the Punchline formula `1 + 5·CB/(CB+240)` right for Ult Elation hits,** and does the 480 floor apply before
  it?
- **Does the Fire add have any DEF difference, a Weakness Protected effect, or a toughness multiplier other than
  0.9?**
- **Is anything else active on the boss at 1:12–1:31:**
  - a debuff from the summons dying (both phase-1 adds die at about 1:05–1:10);
  - an Apocalyptic Shadow "Finality's Axiom" boss trait;
  - Aha's "Elation Debt";
  - or another DMG-taken effect?
- **Is Evanescia's Elation right?** The model has it at 133–139%. A wiki number for "Evanescia gains Elation equal
  to 20% of CRIT DMG" in combat would settle it.

---

## 10. Update (2026-12-18): which kind of missing factor fits

The video's regular and Elation parts were solved per 1.0 coefficient for each Ult. Ult 1 gives them directly.
Ults 3 and 4 give them from the AoE and bounce numbers (2 equations, 2 unknowns; Ult 4 divided by 2.5).

| Ult | Video regular | Model regular | Ratio | Video Elation | Model Elation | Ratio |
|---|---:|---:|---:|---:|---:|---:|
| 1 (Fire add) | 4,345.0 | 4,059.2 | 1.0704 | 106,395.8 | 108,554.1 | 0.9801 |
| 3 (boss) | 12,932.8 | 11,116.6 | 1.1634 | 364,752.5 | 331,109.9 | 1.1016 |
| 4 (boss, ×2.5 boost taken out) | 48,845.1 | 41,978.8 | 1.1636 | 1,368,041.0 | 1,242,471.0 | 1.1011 |

Several kinds of missing factor were fitted against all six numbers. The script is in the scratchpad (`fit3.py`).
It is not in the repo.

| Hypothesis | Largest miss |
|---|---:|
| Aha's +40% CRIT DMG **off at Ult 1, on at Ults 3–4**; **+33.5% CRIT DMG** missing everywhere (feeding Elation through 20% of CRIT DMG); **×1.086 on regular hits only** | **0.04%** |
| Same, with Aha's 40% on at all three Ults | 7.8% |
| Same, with Aha's 40% off at all three Ults | 7.8% |
| Missing CRIT DMG plus an Elation-only multiplier | 0.66% |
| Missing CRIT DMG plus a missing Elation stat (additive) | 0.64% |
| Missing Elation stat plus a regular-only multiplier | 0.56% |
| Regular-only and Elation-only multipliers, nothing else | 0.70% |

With round CRIT DMG values and the regular multiplier left free, the largest miss is:

| Missing CRIT DMG | Regular multiplier | Largest miss |
|---|---:|---:|
| +20% | ×1.117 | 4.2% |
| +30% | ×1.094 | 1.1% |
| +32% | ×1.090 | 0.46% |
| +33.5% | ×1.086 | 0.04% |
| +36% | ×1.081 | 0.79% |
| +40% | ×1.072 | 2.0% |

**What this says:**
- **Aha's 40-Punchline CRIT DMG buff is not up at 0:30, but is up at 1:18 and 1:31.** The team's Punchline
  probably hasn't reached 40 by 0:30.
- **About +33% CRIT DMG is missing on Evanescia, from the start of the fight.** It's unknown where it comes from;
  Punklorde is settled at 32% in total (user), so it is not the source. The fit can't separate a little more CRIT DMG from a
  little more Elation.
- **Regular hits need another ×1.086, constant all fight.** That's about +276 ATK (3,482 instead of 3,206), or
  about +13% DMG Boost (1.63 instead of 1.50). Its source is also unknown.
- **The same fit predicts Ult 2's bounce at 116,868 against the video's 116,366 (+0.43%).** That's about 14 less
  Certified Banger held at 1:12.

---

## 11. Update (2026-12-18): a real code bug fixed — Aha's +40% CRIT DMG wasn't up yet at Ult 1

Gemini (reviewing section 10 plus the verbatim code) found that `phase1_check.py`'s `per_coef()` only ever
subtracted Dreamlit's CRIT DMG for "first" (Ult 1); Aha's +40% CRIT DMG buff (`AHA_PUNCHLINE_CD`) stayed baked
into Evanescia's CRIT DMG even at Ult 1. That's wrong: the transcript (`POMPOM_ACTIONS.md` line 81) has the
team's Punchline hitting 40 **at 0:40**, ten seconds *after* Ult 1 at 0:30 — so Aha's CRIT DMG buff cannot be up
yet at Ult 1. This was a real bug, not a modeling choice, and it's now fixed (both `phase1_check.py` and
`work.py`, which had its own duplicate copy of the same logic — refactored into one shared `eva_cd_el()`).

**With the fix, Ult 1's ratios now line up almost exactly with Ults 3 and 4:**

| Ult | Regular ratio (video ÷ computed) | Elation ratio |
|---|---:|---:|
| 1 (0:30, Fire add, Aha's 40% now correctly excluded) | 1.173 | 1.112 |
| 3 (1:18, boss) | 1.113 | 1.109 |
| 4 (1:31, boss) | 1.113 | 1.109 |

(Ult 1's own ratios run a bit higher than Ults 3–4 even after the fix — about 1.17 vs 1.11 for regular, 1.112 vs
1.109 for Elation — but all four are now in the same narrow band, not 1.07/0.98 split in opposite directions
like before.)

**The missing-factor fit from section 10 still applies and is now consistent across all four Ults**: about
+33.5% CRIT DMG (feeding 20% into Elation, per the Talent) plus a ×1.086 multiplier on regular hits only,
fits Ult 1, 3 and 4 to within ~0.04–0.1%. **This is the one remaining open question**: what in the build supplies
roughly +33.5% CRIT DMG and roughly +8.6% extra on regular-hit damage (ATK, or a DMG Boost not yet in the model)
that isn't in `builds.py` or anywhere we've found in the game data for this team.

Still unresolved, still worth a screenshot of Evanescia's in-battle panel if one exists in the video.

---

## 12. SOLVED (2026-12-18): the missing factor was "Aha's Big Help"

The record run is in a special event that adds the stage buff **"Aha's Big Help"** (MazeBuff 3034013,
`ChallengePeakBattle_GluttonyAbility_BUFF_LV3`; the user confirmed it's present). Game text: "increases all
allies' ATK by 300, DEF by 240, Max HP by 600, SPD by 12, and CRIT DMG by 30%." (LV1: 150/120/300/0/15%;
LV2: 150/120/300/8/15%; LV3 is the one that fits.) It's not in the before-battle panels, so it goes on top:

- **ATK +300:** Evanescia's ATK is 3,506 in combat. That's the regular-only ×1.086 the fit found (3,506 / 3,206 = 1.094).
- **CRIT DMG +30%:** the missing CRIT DMG. It also raises her Elation by 6%, through 20% of CRIT DMG.
- **SPD +12:** Yao Guang goes from 177 to 189 SPD, so her Elation rises by 12% (her SPD trace), and her Zone passes
  20% of that on to Evanescia (+2.4% Elation). That closed the last 1% on the Elation hits.

**Phase 1 now, from the build alone (nothing fitted):**

| Time | Hit | Computed | Video | Video ÷ computed |
|---|---|---:|---:|---:|
| 0:30 Ult 1 | AoE, regular | 6,948 | 6,952 | 1.001 |
| 0:30 Ult 1 | AoE, Elation | 25,529 | 25,535 | 1.000 |
| 0:30 Ult 1 | 1 bounce, regular | 5,211 | 5,212 | 1.000 |
| 0:30 Ult 1 | 1 bounce, Elation | 29,784 | 29,791 | 1.000 |
| 1:12 Ult 2 | 1 bounce | 116,862 | 116,366 | 0.996 |
| 1:18 Ult 3 | AoE | 108,189 | 108,233 | 1.000 |
| 1:18 Ult 3 | 1 bounce | 117,600 | 117,650 | 1.000 |
| 1:31 Ult 4 | AoE | 1,016,167 | 1,016,205 | 1.000 |
| 1:31 Ult 4 | 1 bounce | 1,104,145 | 1,104,164 | 1.000 |

**Still open:**
- **Ult 2 is 0.43% high.** That's about 14 less Certified Banger held at 1:12 than the transcript has.
- **The +12 SPD goes on every ally:** Evanescia 123, Yao Guang 189, Aha 150, Pearl 178. The route ledger
  (`pompom.py`) still uses the panel speeds, so the action order and the Energy/CB transcript should be rechecked
  with the in-combat speeds.
- **Aha reaches 150 SPD, which triggers his trace for +150% Elation** (instead of +120%). That matters for Aha's
  own damage and for phase 2.
