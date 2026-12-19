# King Pom-Pom 0-AV clear: findings

**Fight:** 4.7 Apocalyptic Shadow, The Long-Suffering Conductor (King Pom-Pom), Difficulty IV, buff "Teaching and Learning Go Banana in Peel"
(MazeBuff 3111096: Skill and Ult DMG +50%, +10 Punchline whenever an Ult is used). Not Magic Time.
**Team:** Evanescia E1S1, Aha E2 + Mushy S5, Yao Guang E1 + Mushy S5, Pearl E0 + Mushy S5.
**Goal:** every action at 0.0 AV.
**Reference run:** 小风-QAQ's record clear, Bilibili BV1ThsT6aE5P (AV counter stays at 2000 the whole fight).

This file collects everything found so far. The chronological working notes are in `POMPOM_0AV.md`, and the
simulator's action-by-action log of the clear is in `POMPOM_ROUTE_VIDEO.txt`. The simulator is `pompom.py`.

Each fact is tagged by where it came from:

| Tag | Source |
|---|---|
| **DATA** | the game's own data files (TurnBasedGameData / StarRailRes) |
| **KIT** | kit text |
| **VIDEO** | read from frames of the record run |
| **USER** | told by the user |
| **FIT** | a value chosen so the model matches the video |
| **HYPOTHESIS** | an explanation that fits the numbers but isn't stated anywhere |

---

## 1. Result

**Update 2026-12-18: this no longer holds.** The results below came from a model that wrongly used Magic Time
(+60% Elation) as the stage buff. The real buff is Go Banana in Peel, and its +10 Punchline per Ult fills Pommy's
charge sooner:
- Pommy now acts right after Evanescia's first Ult (0:30), not at 0:47 as in the video.
- So the boss breaks one Ult early in phase 1, and the video's phase-2 order runs out of Energy at its 15th Ult.

**Update 2026-12-18 (later): why the simulator's opening is wrong.** `pompom.py` gives Evanescia an extra turn from
Pearl's Technique before Ult 1 (+60 Punchline, a Skill). Pearl's Technique only applies Deep Learning with 2
Charge; only her Ult gives an extra turn. The video has no such turn, and the phase-1 damage check confirms that
Aha's 40-Punchline CRIT DMG is not up at 0:30. That early +60 Punchline is why Pommy fires at 0:30. The simulator also
pins Evanescia's Energy to a calibrated 221 at 0:24, while the verified Energy transcript (`transcript.py`, 14 Master
Fox checks) has 450, because the simulator's opening leaves out the 0:14 Master Fox and the E1 Elation Skill.
Removing the extra turn alone leaves Ult 1 unaffordable. The simulator needs its opening rebuilt from
`transcript.py` before its route results mean anything. It now uses the in-combat stats (Aha's Big Help: +300 ATK,
+12 SPD, +30% CRIT DMG; no Physical DMG orb).

The fitted knobs below (Toughness points, add HP, the opening Punchline counts) were tuned under the wrong buff and
need redoing. The Energy transcript (`transcript.py`) and the damage simulation don't use Punchline, so they are
unaffected.

Earlier result, under Magic Time: the record run's exact action order cleared in the simulator in all **54** settings
tried:

| Setting | Values tried |
|---|---|
| Forcefield damage reduction | 0.8, 0.9, 0.95 |
| Add HP | ×1.25, ×1.5, ×2.0 |
| Overflow refund counts toward Master Fox | yes, no |
| Post-break damage multiplier | ×2.5, ×3.0, ×3.5 |

The route has no RNG apart from where bounce hits land. The model uses the expected split.

---

## 2. Builds (VIDEO: character panels, out of combat)

| Unit | HP | ATK | DEF | SPD | CRIT Rate | CRIT DMG | Set / Planar | Light Cone |
|---|---|---|---|---|---|---|---|---|
| Evanescia E1 | 2821 | 3206 | 1020 | 111 | 70.3% | 277.1% | Eagle of Twilight Line 4 + Punklorde Stage Zero 2 | Until the Flowers Bloom Again S1 |
| Yao Guang E1 | 3217 | 1868 | 1111 | 177 | 84.2% | 92.7% | Diviner of Distant Reach 4 + Sprightly Vonwacq 2 | Mushy S5 |
| Aha E2 | 2897 | 1708 | 946 | 138 | 78.8% | 181.2% | Eagle of Twilight Line 4 + Sprightly Vonwacq 2 | Mushy S5 |
| Pearl E0 | 2923 | 1452 | 3071 | 166 | 5.0% | 77.2% | Dreamlit Actor 4 + Broken Keel 2 | Mushy S5 |

- **Energy Regeneration Rate** (ER ropes on everyone except Aha, per the USER): Evanescia 140.2%, YG 124.4%, Pearl 119.4%.
- **Aha's opening advance:** 40% (Vonwacq), not 70%.

---

## 3. The rotation (VIDEO)

Bold steps are Ultimates. Each one is used at 0.0 AV.

### Phase 1

| Time | Action | On screen |
|---|---|---|
| 0:00–0:20 | Techniques; Aha's technique Instant (20 Punchline) | adds 8/16 |
| 0:24 | Evanescia's extra turn: Skill | adds 10/16 |
| 0:27 | Pom-Pom hits YG (3817 → 3460), then enters Steam Wash | |
| 0:30 | **Evanescia Ult** | adds 12/16 |
| 0:35 | **Pearl Ult → YG** | |
| 0:40 | YG's extra turn: Basic (+60 Punchline) | Pommy charge complete; Punchline 40 → Aha 7/8, team +40% CRIT DMG |
| 0:44 | Master Fox + Elation Skill | Fire forcefield down |
| 0:47 | Pommy Enhanced Basic | 292,836 True |
| 0:49 | **YG Ult** → Aha Instant (40) | Quantum forcefield down; Instant 2.75M; Aha 8/8 |
| 1:05 | **Aha Ult** (Path ascends) | adds die; Evanescia 139% → 197% Energy |
| 1:10 | Pommy → Steam Wash ends | 1,935,799 True; boss 82%, **not broken** |
| 1:12 | **Evanescia Ult** | |
| 1:18 | **Evanescia Ult** | |
| 1:23 | Pommy → **Weakness Broken** → Ruinous Embers | every Ult ready |
| 1:27 | Master Fox + Elation Skill | |
| 1:31 | **Evanescia Ult** | 63% → 5% |
| 1:36 | **Aha Ult** | ends phase 1 |

### Phase 2

| Time | Action | On screen |
|---|---|---|
| 1:49–1:54 | Pom-Pom's AoE, then he acts again | |
| 1:55 | Aha's natural turn (Instant) | adds 4/16 |
| 2:01 | Evanescia's natural turn: Skill | adds 5/16 |
| 2:04 | **YG Ult** | |
| 2:08 | **Pearl Ult → Evanescia**, Aha Instant (40) | |
| 2:22 | Evanescia's extra turn: Skill | three forcefields down 2:28–2:31 |
| 2:34 | **Evanescia Ult** | |
| 2:47 | **Evanescia Ult** | Steam Wash ends (2,322,959 True); she kills the Quantum add ~2:49 (USER) |
| 2:54 | **Evanescia Ult** | |
| 3:01 | Evanescia's natural turn: Skill | |
| 3:03 | Pommy → **Weakness Broken** | |
| 3:09 | **Evanescia Ult** | 58% → 0, clear |

Pommy acts about 7 times in phase 2: 2:33, 2:41, 2:45, ~2:47, 2:52, 2:59 and 3:03.

**Ult order**
- **Phase 1:** Eva > Pearl→YG > YG > Aha > Eva > Eva > (break) > Eva > Aha
- **Phase 2:** (Aha turn, Eva turn) > YG > Pearl→Eva > Eva > Eva > Eva > (Eva turn, break) > Eva

---

## 4. Mechanics established

### The boss and Steam Wash
- **Max HP:** 19,357,990 per bar, two bars (DATA).
- **Lasting Antibac:** 2 stacks in phase 1, 4 in phase 2. Each stack cuts the damage the boss takes (DATA params 0.44 / 0.22 per stack).
- **Steam Wash ending:** when the last stack goes, the boss takes 10% of Max HP as True damage (1,935,799, VIDEO).
- **Steam Wash ending is not the break.** The boss still has Toughness to deplete afterwards. The break triggers Ruinous Embers, which makes every Ult ready.
  - Modelled as points after Steam Wash ends: Evanescia Ult 1, Evanescia Skill 0.5, Pommy 1.
  - The break comes at 3 points in phase 1 and 4.5 in phase 2 (FIT).
- **The fight ends when the phase-2 boss dies,** even with adds standing (the Physical add survives in the video).
- **Phase 2 opening:** Pom-Pom's phase-2 AoE gives +10 Energy each and +2 Punchline (VIDEO).

### Daybreak Squadron adds
- **Forcefields:** adds sit in a forcefield until their tally reaches 16. Breaking the forcefield (Dispersal) costs them 30% HP (DATA).
- **Immunities:** while an add is in its forcefield, the boss is immune to that add's element and has Weakness Protected (DATA). Adds are immune to their own element, so the Quantum add has to die to Evanescia (USER: about 2:49), not Aha.
- **Add HP:** ×1.5 of the listed values (FIT, so both phase-1 adds survive YG's Instant as in the video).

### Pommy (合金保姆, the ally Alloy Pommy): DATA, MonsterSkillConfig 501402408/409
- **Charge:** each Punchline the team gains gives 1 Charge. At **80** Charge it takes an extra turn with Enhanced Basic, which consumes 80.
- **Overcharge carries over,** so it can act several times in a row (USER, as in phase 2).
- **Kills:** killing a Daybreak Squadron member gives Pommy an **immediate free** Enhanced Basic.
- **Enhanced Basic:**
  - Removes 1 Antibac stack.
  - Deals True damage: 292,835 in phase 1 and 174,221 in phase 2 (VIDEO).
  - Ignores Weakness Protected and forces Toughness damage.
- **HUD messages:** "Flash Charge 33% / 66% / complete" is progress toward 80.
- **The 20-Charge text is a different fight.** The wiki text with 20 Charge and 30%/45% Antibac per stack is the regular *Alloy Mechatron: King Pom-Pom* fight, not this one.

### Evanescia
- **Talent:**
  - Energy and Certified Banger (CB) feed each other one for one, capped at **100 per instance**.
  - Master Fox attacks after every 240 Energy gained and gives +10 Energy back.
- **Ult:** costs 240 Energy, and she can store two Ults (480 Energy) (USER).
- **Ascension trace** (KIT, pasted by the USER) has values 60 / 240, with the higher values applying when Aha is E2:
  - Overflow Energy past her cap accumulates up to 240 while the Path is ascended.
  - After each Ult, the overflow is cleared and refunded as Energy, with no CB gain.
  - Her damage ignores 24% DEF.
  - Every 480 Party Trick makes her next Ult hit ×2.5.
- **Energy at Aha's Ult:** the jump on the HUD at Aha's Ult is +139.2 (139% → 197% of 240, USER/VIDEO).
  - Neither kit grants Energy on ascension.
  - **HYPOTHESIS:** when the Path ascends, her held CB is re-gained as Party Trick. That counts as one CB gain, so the Talent turns it into Energy, capped at 100 and then multiplied by ERR. 100 × 1.402 = +140.
  - She holds 405 CB (phase 1) and 648 CB (phase 2) at the two ascensions, so both give the full 100.
- **HUD:** the slot-1 percentage is her Energy out of 240.

### Aha
- **Wishpower:** E1 starts at 5 Wishpower; 8 are needed to Ult.
- **Punchline 40 threshold:** reaching 40 Punchline gives +1 Wishpower (once per Aha turn) and team +40% CRIT DMG.
- **Ult:** Aha's Ult ascends the Path and advances her action, which gives her natural turn at 0 AV in phase 2.

### Yao Guang and Pearl
- **YG's Ult** gives an Aha Instant with 40 Punchline. That Instant is what drops the forcefields.
- **Pearl's Ult** gives an extra turn: +30 CB and +60 Punchline to the target.
- **Aesthetic Firewall:** gives Pearl +90 Energy when YG Ults.

---

## 5. Mistakes corrected along the way

1. **YG's Ult was moved ahead of Master Fox in phase 1.** The video shows Fox and Pommy resolve first.
2. **Steam Wash ending was treated as the break.** It isn't; Toughness still has to be depleted afterwards.
3. **A global ×5 damage fudge was used.** Pre-break damage matches the formula, so that was replaced by a post-break-only multiplier.
4. **Aha's opening advance was 70%.** It's 40%.
5. **Natural turns fired automatically.** They are now explicit route steps.
6. **The slot-1 HUD percentage was read as Master Fox's charge.** It is Evanescia's Energy.
7. **Pommy's charge was +40 per kill.** Kills give a free Enhanced Basic, and Charge carries over past 80.
8. **Evanescia's ascension Energy was a flat 360, then a flat 100.** It is now the CB → Energy cap (see the hypothesis above).
9. **The ally Pommy and the enemy King Pom-Pom were mixed up** in wording.

---

## 6. Where the model still differs from the video

- **Phase-1 break:** the model breaks the boss on Evanescia's second Ult after Steam Wash. The video breaks it on Pommy's next action (1:23).
- **Damage split after the break:**
  - The model splits it over two Ults: 30% + 28% in phase 1, and 28% + 4% in phase 2.
  - The video shows one ~58% Evanescia Ult, then Aha finishing the last 5%.
  - The ×3 post-break multiplier is a FIT. Clears happen anywhere from ×2.25 to ×4.0.
- **Phase-1 finish:** in the model Evanescia's Ult ends phase 1, and Aha's Ult lands at the start of phase 2. In the video Aha's Ult ends phase 1.
- **Phase-2 kills:**
  - With the current rules, YG's Instant drops all four forcefields and Pommy's free turns kill Fire, Quantum and Imaginary.
  - In the video Evanescia's second Ult kills the Quantum add at about 2:49.
  - The phase-2 add HP or forcefield reduction is probably too low in the model.
- **Opening Energy:**
  - Evanescia's opening Energy (221) came from reading "46%" against 480. Against 240 it would be 110, which can't pay for the 0:30 Ult.
  - The model has her at 296 Energy just before Aha's first Ult, against 333.6 on the HUD.
  - So an early Energy source is slightly undercounted.

## 7. Open questions

1. Does the CB re-gained on ascension also count as Party Trick? That would move the ×2.5 Ult threshold.
2. Does the overflow refund count toward Master Fox's 240? The run clears either way.
3. What is Evanescia's exact Energy just before her first Ult (0:30)?
4. What are the exact Toughness values after Steam Wash ends? They are FIT at 3 and 4.5 points.

---

## 8. Update: corrections from the replay checkpoints (second assistant's notes)

Applied to `pompom.py`:

- **Boss Max HP is 19,357,998,** not 19,357,990. floor(19,357,998 × 0.10) = 1,935,799 gives the phase-1 Steam Wash value exactly.
- **The phase-2 bar is 1.2× (23,229,597).** Its Steam Wash end is floor(1.2 × 19,357,998 × 0.10) = **2,322,959**, matching the video. The model had used the phase-1 HP for phase 2.
- **Aha's phase-2 natural turn (about 1:55) is her Skill on Evanescia, not an Instant.** The Punchline pool is kept (103 on screen). The Skill gives +1 Wishpower and re-arms the 40-Punchline bonus.
- **Pommy now acts as soon as Charge reaches 80 after a natural turn.** Before, it could sit at 88/80.
- **Post-break damage multiplier is now ×7.5.** It is fitted to Evanescia's Ult that displays **11,115,260** (1:31): the model's first post-break Ult deals 11.08M, which is 57.3% of the bar. That matches the user's "about 58%".
- **Result:** the video's order clears in all 18 settings tried (forcefield reduction × add HP × refund-to-Fox). In every one, the phase-2 boss dies one step before the final Evanescia Ult.

Still different from the video:
- **Phase-1 break:** the model still breaks the boss on the Ult at the 1:18 position, one step before the video's Pommy break (1:23). So the 57% Ult lands at the 1:18 position, not 1:31.
- **Opening Energy:** the other notes say that **without unconfirmed extra Master Fox attacks, the Energy doesn't add up** (94.3 short at the third phase-2 Ult). My model covers that with the ascension CB → Energy hypothesis (section 4), which the notes don't consider. Both remain unconfirmed.
