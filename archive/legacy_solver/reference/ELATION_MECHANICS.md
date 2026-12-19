# Path of Elation mechanics reference (HSR 4.x)

An offline copy of how Elation DMG, Punchline/Bliss and Certified Banger/Party Trick work, so later work can
read it here instead of fetching the wiki. Content is from three Honkai: Star Rail Fandom wiki pages
("Elation DMG", "Punchline", "Certified Banger"), under CC-BY-SA. Site navigation, ads, account prompts and unrelated
links are removed. Ability texts that appeared on several pages are merged and listed once per character.

Ability values written "a%-b%" are the range from ability level 1 to the max level. The value at a given level is in the game
data (`solver/data/`), not here. Example: Evanescia's Talent at level 10 gives 0.24 / 0.28 Ult Elation coefficients.

---

## 1. Elation DMG formula

```
Elation DMG = Base DMG
            × CRIT Multiplier
            × Elation Multiplier
            × Punchline Multiplier
            × Merrymake Multiplier
            × DEF Multiplier          (target)
            × RES Multiplier          (target)
            × Vulnerability Multiplier(target)
            × DMG Mitigation Multiplier (target)
            × Broken Multiplier       (target)
```

The wiki writes "Original Elation DMG Multiplier" as a separate factor; it is the ability multiplier inside Base DMG.

| Term | Formula |
|---|---|
| Base DMG | Level Multiplier × Ability Multiplier |
| Ability Multiplier | Base Ability Multiplier + Elation DMG Multiplier Increase |
| Elation Multiplier | 1 + Elation |
| Punchline Multiplier, hit produced by the Certified Banger state | 1 + 5 × CB / (CB + 240) |
| Punchline Multiplier, otherwise (Aha Instant hits) | 1 + 5 × Punchline / (Punchline + 240) |
| Merrymake Multiplier | 1 + Merrymake |
| CRIT Multiplier | 1 + CRIT DMG on a crit, else 1 |
| DEF Multiplier | (Level_attacker + 20) / [ (Level_enemy + 20) × max(0, 1 + DEF bonus − DEF reduction − DEF ignore) + Level_attacker + 20 ] |
| RES Multiplier | 1 − (RES_target − RES PEN_attacker) |
| Vulnerability Multiplier | 1 + Elation DMG Vulnerability + All-Type Vulnerability |
| DMG Mitigation Multiplier | (1 − mitigation₁) × (1 − mitigation₂) × … |
| Broken Multiplier | 0.9 if the enemy still has Toughness, 1.0 if its Toughness is broken |

Rules:
- **Elation DMG is not affected by DMG Boost or Weaken.** (ATK-based ability DMG is.)
- The Punchline Multiplier approaches 6 as CB or Punchline grows: 240 → 3.5, 480 → 4.33, 960 → 5.0.
- Elation DMG shows as rainbow-coloured numbers in combat.
- The Level Multiplier (table below) is about double the Break DMG level multiplier.

### Level Multiplier by attacker level

| Lv | Mult | Lv | Mult | Lv | Mult | Lv | Mult |
|---|---|---|---|---|---|---|---|
| 1 | 108.00000 | 21 | 298.66458 | 41 | 816.24800 | 61 | 3504.6430 |
| 2 | 116.00000 | 22 | 317.60223 | 42 | 903.57660 | 62 | 3723.8022 |
| 3 | 124.00000 | 23 | 336.35364 | 43 | 989.35956 | 63 | 3938.2483 |
| 4 | 135.05276 | 24 | 354.91880 | 44 | 1073.6376 | 64 | 4148.1320 |
| 5 | 141.01880 | 25 | 373.29770 | 45 | 1156.4498 | 65 | 4353.5967 |
| 6 | 147.04564 | 26 | 391.49036 | 46 | 1237.8344 | 66 | 4554.7810 |
| 7 | 153.13210 | 27 | 409.49677 | 47 | 1317.8276 | 67 | 4751.8170 |
| 8 | 159.27693 | 28 | 427.31693 | 48 | 1396.4651 | 68 | 4944.8320 |
| 9 | 165.47893 | 29 | 444.95080 | 49 | 1473.7810 | 69 | 5133.9478 |
| 10 | 171.73688 | 30 | 462.39847 | 50 | 1549.8082 | 70 | 5319.2812 |
| 11 | 182.98882 | 31 | 492.85513 | 51 | 1742.1199 | 71 | 5560.6090 |
| 12 | 194.13596 | 32 | 522.36194 | 52 | 1929.7411 | 72 | 5797.2046 |
| 13 | 205.17833 | 33 | 550.94666 | 53 | 2112.8413 | 73 | 6029.2060 |
| 14 | 216.11589 | 34 | 578.63580 | 54 | 2291.5820 | 74 | 6256.7460 |
| 15 | 226.94867 | 35 | 605.45496 | 55 | 2466.1170 | 75 | 6479.9517 |
| 16 | 237.67665 | 36 | 631.42880 | 56 | 2636.5930 | 76 | 6698.9463 |
| 17 | 248.29984 | 37 | 656.58093 | 57 | 2803.1501 | 77 | 6913.8470 |
| 18 | 258.81824 | 38 | 680.93427 | 58 | 2965.9216 | 78 | 7124.7686 |
| 19 | 269.23184 | 39 | 704.51074 | 59 | 3125.0356 | 79 | 7331.8200 |
| 20 | 279.54068 | 40 | 727.33160 | 60 | 3280.6135 | 80 | **7535.1070** |

Level 80 = 7535.107 matches the game table `ElationBasicLevelDamage.json` (level 90 there is 8661.771).

---

## 2. Punchline and Bliss

- **Punchline** is one tally shared by the whole team, shown above the Skill Points. It sets the
  Elation DMG of Aha Instants.
- **Bliss** is what Punchline becomes while Aeon ★ Aha has the Path of Elation ascended ("Faces of
  Elation" state). Bliss recovers a part of what was consumed when an Aha Instant ends (Aha's trace: 10%).
- **Aha in the action bar:** if the team has any Punchline, Aha appears in the Action Bar. Aha's turn is an
  **Aha Instant**: every Elation character uses their Elation Skill, using the team's Punchline tally. The
  tally can grow during the Instant.
- **End of an Aha Instant:**
  - The team's Punchline resets to 0.
  - Each participating character gains Certified Banger equal to the Punchline lost.
  - Then the team gains 1 Punchline per Elation character in the team.
- **Start of battle:** the team gains 1 Punchline per Elation character.
- **Aha Instants from extra turns or alternate Elation Skill uses** usually count a fixed amount of Punchline
  (for damage and the CB conversion) and do not reset the team's count. Examples are Yao Guang's Ult (fixed 20)
  and the Elation Trailblazer's Ult (fixed 20).
- **Enemies that grant Punchline:** some enemies give the team Punchline. Among them are "Alloy Pommy" and
  Alloy Mechatron: King Pom-Pom.

---

## 3. Certified Banger (CB) and Party Trick

- **Who gets it:** only Elation characters. Characters in an Aha Instant gain the "Certified Banger" state,
  worth that Instant's Punchline.
- **Duration:** each CB state **lasts 2 turns, and each has its own timer**. The CB values of all active
  states add together for damage. The status list shows when the points expire, and the total shows where
  the Talent info usually is.
- **Ways to gain it:**
  - From Aha Instants, as above.
  - +20 for every Elation character on entering battle.
  - From abilities (section 4).
- **What it does:** while CB > 0, the character's CB abilities are active. They usually deal extra Elation
  DMG, using Punchline Multiplier = 1 + 5 × CB / (CB + 240).
- **Party Trick:** when Aha ascends the Path of Elation, CB becomes **Party Trick**. Some Elation Innate Traces
  scale with Party Trick.

---

## 4. Kit text by character

Only abilities that deal Elation DMG or touch Punchline/CB are included (that is what the three pages list).

### Aeon ★ Aha
- **Basic ATK — Starfrost, Showtime!** Deals 25%-55% Quantum Elation DMG to one enemy.
- **Skill — This Emanator Was Certified by Aha™.**
  - One ally other than Aha gets "Emanator of Elation", and Aha then launches a Follow-up ATK for 25%-55% Quantum
    Elation DMG to all enemies.
  - The state lasts all battle until it moves to another ally.
  - Its holder gets +10%-22% Elation, and at the start of their turn Aha gains 1 "Wishpower".
- **Ultimate — Aha! Let There Be Laughter.**
  - Aha's action advances 20%, and Aha gets "Faces of Elation" for 3 turns (−1 at the start of each of Aha's
    turns).
  - Deals 120%-216% Quantum Elation DMG to all enemies, then 5 hits of 36%-64.8% to random enemies.
- **Elation Skill — Yes Aha At Full Moon.**
  - Always used at the end of an Aha Instant.
  - Deals 30%-66% Quantum Elation DMG to all enemies.
  - Then deals True DMG equal to 20% of all non-True DMG that allies dealt during this Instant, split evenly
    among all enemies.
- **Innate Trace — Faces of Elation ★ Ex Nihilo.**
  - While Aha is in "Faces of Elation", allies' Path of Elation ascends: Punchline → Bliss and CB → Party Trick.
  - Bliss recovers 10% of what was consumed when an Instant ends.
  - Aha's own CRIT Rate +(12%/20%), and Aha's DMG ignores (30%/60%) DEF.
  - The game data puts this DEF ignore on Aha only.
- **Bonus ability — A Prank on Aeons (A2).**
  - The Skill's Follow-up ATK also deals 20% Elation DMG of the Emanator holder's Type and recovers 1 Skill Point.
  - That extra hit does not count as an attack.
- **E6 — For THEY Said: You Are Elation.**
  - Enemies always carry "Elation Debt", which claims at least 20% of their Max HP.
  - After Aha's first Ult, Aha advances 100% and gains 100 Punchline.

### Evanescia
- **Skill — Discipline: Final Verdict.** Deals Physical DMG equal to 150%-330% ATK to one enemy and 75%-165% to
  adjacent enemies. Gains 10 Punchline.
- **Elation Skill — Scarlet: Elation or Execution.** Deals 55%-121% Physical Elation DMG to all enemies and gains 5
  CB.
- **Talent — Youth: Halcyon Evermore.**
  - Elation = 20% of her CRIT DMG.
  - **Energy and CB:** gaining Energy also grants the same amount of CB, and gaining CB also grants the same
    amount of Energy. At most 100 CB counts in one conversion.
  - **Master Fox:**
    - After 240 Energy has accumulated, she consumes that 240 and "Master Fox" launches a Follow-up ATK: Physical
      DMG equal to 50%-110% ATK to all enemies, then +10 Energy for Evanescia.
    - Each Energy regeneration adds at most 240 to the accumulation.
  - **While she holds CB:**
    - Skill: 8%-17.6% Physical Elation DMG to the enemies hit.
    - Ultimate: 12%-26.4% Physical Elation DMG to all enemies, plus 14%-30.8% Physical Elation DMG to each enemy
      the Ult's random hits strike.
    - **The Ult's Elation DMG counts at least Max Energy as CB** (240 → Punchline Multiplier ≥ 3.5).
    - Master Fox's Follow-up ATK: 12.5%-27.5% Physical Elation DMG to all enemies.
- **Technique — Petalfall: Floral Reminiscence.** After entering combat, deals Physical DMG equal to 100% ATK to
  all enemies and gains 20 CB.
- **Innate Trace — Faces of Elation ★ Pages to Petals** (values are (normal / Aha E2)).
  - Overflow Energy can accumulate up to (60/240). After the Ult, that accumulation is cleared and refunded as
    Energy. This refund does not trigger the Talent's CB gain.
  - Her DMG ignores (10%/24%) DEF.
  - For every 480 Party Trick accumulated, the next Ult's DMG multiplier and its Talent Elation multiplier rise by
    (75%/150%) of their original values. This does not stack.
- **A2 — Watch All Revels.**
  - CRIT Rate +30%.
  - The Ult's bounce count goes up by 1/2/4 when there are (≥3)/2/1 enemies on the field.
  - When a teammate whose Elation Skill Participant ID is lower than hers gains CB, she gains 50% of it as her own
    CB.
- **A6 — Best All Blooms.** When a teammate's CB ends, she gains 50% of it as her own CB.
- **E1 — Home: A Prayer in Dance.** All-Type RES PEN +20%. After Master Fox attacks, she triggers 1 more Elation
  Skill. Elation Skill gives her +10 CB.
- **E2 — Voyage: A Wish for Everbloom.** CRIT DMG +36%. The CB from Watch All Revels / Best All Blooms gets an
  extra 50% / 100%.
- **E6 — Maiden: A Step into Dreams.**
  - Her CB lasts 1 more turn.
  - Her Elation DMG merrymakes 15%, plus 2% per 100 CB held (counts up to 1000 CB).
  - After her first Ult in a battle she regenerates a fixed 120 Energy; this triggers again once every 4 more
    Ults.

### Yao Guang
- **Skill — Decalight Unveils All.**
  - Deploys a Zone for 3 turns (−1 at the start of each of her turns).
  - All allies get Elation equal to 10%-22% of Yao Guang's Elation.
  - After she uses a Basic ATK or Skill, the team gains 3 Punchline.
- **Elation Skill — Let Thy Fortune Burst in Flames.**
  - Inflicts "Woe's Whisper" on all enemies for 3 turns: they take +16% DMG.
  - Deals 50%-110% Physical Elation DMG to all enemies, then 5 hits of 10%-22% to random enemies.
- **Ultimate — Hexagram of Feathered Fortune.**
  - Gains 5 Punchline.
  - Aha gets 1 extra turn that counts a fixed 20 Punchline and does not consume Punchline.
  - All allies get All-Type RES PEN +10%-22% for 3 turns.
- **Talent — Behold Wherever Light Unfolds.** While she holds CB:
  - **Great Boon:** after an ally attacks, it deals 1 extra hit of 10%-22% Elation DMG of that ally's Type to 1
    random target the attack hit.
  - If the attack consumed Skill Points, Great Boon triggers 1 more time.
  - If the attacker's Elation is lower than Yao Guang's, that hit uses her Elation instead.
  - Great Boon does not count as an attack.
- **Innate Trace — Faces of Elation ★ Mind Reading.** When Elation ascends, Great Boon's multiplier rises by
  (20%/40%) of its original value. After her Ult she regenerates a fixed (12/30) Energy and gains 10 Bliss.
- **A6 — Felicity Ensemble.** Her CB lasts 1 more turn whenever she gains it.
- **E4 — Threads of Fate Colored by Plumes.** In Aha's extra turn from her Ult, all ally characters' Elation
  Skill DMG becomes 150%.
- **E6 — Ferried Along the Astral Arc.** All allies' Elation DMG merrymakes 25%. Her Elation Skill multiplier is
  doubled (+100%).

### Pearl
- **Skill — Relume Life's Light.**
  - Gains 15 CB.
  - Heals all allies for 6%-13.2% of Pearl's DEF + 120-264.
  - Heals the ally with the lowest HP% again by the same amount.
- **Elation Skill — Dissolve Reason into Elation.**
  - Each ally's **next attack** also deals Elation DMG of their own Type to the attack target.
  - Its size depends on how many Elation characters are on the team: 1 / 2 / 3 / (4+) give
    5%-11% / 7.5%-16.5% / 10%-22% / **20%-44%**.
- **Ultimate — Appraise Soul's Ground.**
  - Gains 20 CB and makes one other ally the "Aesthetic Archetype" ("Deep Learning").
  - **The Archetype's turn:** with 1/2/(3+) Elation characters it advances 10%/15%/30%. With 4+ it instead gets
    1 extra turn. At the start of that turn it gains 30 CB and 60 Punchline, which are removed when the turn
    ends.
  - **Pearl's enhanced Basic:**
    - While Deep Learning lasts, her Basic ATK becomes "Render the Great Wave", or "Imagenate the Starry Night"
      if the Archetype is Elation.
    - After attacking, it deals another 30%-66% Ice Elation DMG using the Archetype's stats.
  - **Charges:** Deep Learning has 3 Charges, and each Enhanced Basic uses 1. It ends when none are left after
    an action.
- **Enhanced Basic — Brushstroke: Imagenate the Starry Night.**
  - Deals Ice DMG equal to 50%-110% of DEF to all enemies.
  - Heals all allies for 4%-8.8% DEF + 80-176, and the ally with the lowest HP% again by the same amount.
  - While she holds CB, it also deals 10%-16.25% Ice Elation DMG.
- **Talent — Grow Grace from Grit.**
  - **Repellency:** Pearl can use her CB as Repellency, at 200 Repellency per CB. When an ally takes DMG, she can
    spend Repellency to offset 60% of it.
  - Her CB lasts indefinitely, max 50.
  - Allies at or below 50% HP take 15%-33% less DMG.
- **Technique — Recast Masterwork in Nacre.**
  - After the Technique, she gets "Aesthetic Archetype", which moves to whoever is the active character.
  - At the start of the next battle she gains 20 CB and applies a 2-Charge Deep Learning to that character.
    She cannot apply it to herself.
- **Innate Trace — Faces of Elation ★ Leaping Off the Page.** When Elation ascends, her Party Trick cap rises to
  75. When the Ult's extra turn ends, (10%/20%) of the CB and Punchline gained at its start are kept.
- **A4 — Sensory Latitude.**
  - While she holds CB, all allies get Effect RES +50%.
  - When an ally's turn begins, she gains 5 CB, up to 50 per cycle; this resets at the start of her turn.
  - Her Enhanced Basic and Skill each dispel 1 debuff from all allies.
- **E2 — Crop That Dappled Dawn.**
  - All allies' Elation DMG merrymakes 15%.
  - Her Ult also gives the advance effect to other Elation allies (not Pearl or the Archetype).
  - The CB and Punchline gained at the start of the extra turn are doubled.
- **E4 — Study That Veiled Smile.** The Elation DMG that her Elation Skill grants allies has its multiplier doubled
  (+100%).
- **E6 — Compute Life From One Shell.** While Deep Learning lasts, all allies get All-Type RES PEN +20%. Her
  Enhanced Basic also deals 240% Ice Elation DMG using the Archetype's stats.

### Other Elation characters (not in the Pom-Pom team)
- **Silver Wolf LV.999**
  - *Skill (Trigger Happy):* Gains 5 Punchline and deals Imaginary DMG equal to 80%-176% ATK to all enemies.
  - *Elation Skill (Honkai-DMG Demo):* Deals 6 hits of 45%-99% Imaginary Elation DMG to random enemies, then
    resets the Top Loot Box chance.
  - *Ultimate (God Mode: ON!):*
    - Enters "Godmode Player" and advances 100%.
    - Deploys a Zone in that state. While she holds CB, each Skill Point an ally in the Zone spends may trigger a
      "Top Loot Box": 45%-99% Imaginary Elation DMG split evenly among all enemies.
    - Each Top Loot Box also gives one random bonus:
      - "Big Flipping Sword": True DMG equal to 20% of this DMG to the highest-HP enemy;
      - "Kaboom Eggsplosion": +2 Skill Points;
      - "Funky Munch Bean": +3 Punchline.
    - The trigger chance starts at 100%, and each trigger cuts the next chance to 20% of the current one.
  - *Talent (I Carry, We Win):*
    - **Hidden MMR:** she can Ult once "Hidden MMR" reaches 60, and it can overflow 240 past its max. She gains
      Hidden MMR equal to the Punchline gained.
    - Each MMR point gives CRIT Rate +0.2%-0.44%; once CRIT Rate reaches 100%, each further point gives CRIT DMG
      +0.4%-0.88% instead.
    - **In Godmode:** she is immune to crowd control, cannot Ult, and has an enhanced Basic and Elation Skill.
      She leaves Godmode after 3 enhanced Basics, which clears Hidden MMR.
    - **While she holds CB:** Basic and Skill deal 20%-44% Imaginary Elation DMG to the targets hit, and the
      enhanced Basic's ability DMG becomes Elation DMG at the same multiplier.
- **Sparxie**
  - *Elation Skill (Signal Overflow: The Great Encore!):* Deals 25%-55% Fire Elation DMG to all enemies plus 20
    hits of 12.5%-27.5% to random enemies. Gains 2 "Thrill", which can stand in for Skill Points (spending it
    counts as spending SP).
  - *Talent (Sleight of Sparx Hand), while she holds CB:*
    - Her enhanced Basic deals 20%-44% Fire Elation DMG to the target and 10%-22% to adjacent enemies, plus 1 hit
      of 10%-22% per "Engagement Farming".
    - Her Ult deals 24%-52.8% Fire Elation DMG to all enemies.
  - *Skill (Engagement Farming):* Raises the "Bloom! Winner Takes All" multiplier. Grants a random gift:
    "Straight Fire" (2 Punchline + 2 Skill Points) or "Unreal Banger" (1 Punchline). Using it does not count as
    using a Skill.
  - *Ultimate (Party's Wildin' and Camera's Rollin'):* Gains 2 Punchline and deals Fire DMG equal to
    (0.6 × Elation + 30%-54%) ATK to all enemies.
  - *Innate Trace (Faces of Elation ★ Hat Trick):*
    - When Elation ascends, her Elation Skill multiplier rises by (50%/120%) of the original.
    - Allies ignore (15%/20%) DEF.
    - Each 10 Party Trick held makes "Straight Fire" give 1 more Bliss, up to (8/12).
  - *A4 (Dazzling! Persona Kaleidoscope):* With 1/2/(3+) Elation characters, her Ult also gives 2/4/8 Punchline
    and 1/1/4 Thrill.
  - *E1 (#GoingViral #WhoIsShe):* When an Aha Instant ends, gains 5 Punchline. Each Punchline held gives all
    allies All-Type RES PEN +1.5%, up to 15%.
  - *E4 (#LockedIn #FaceCard):* Her Ult gives 5 more Punchline and +36% Elation for 3 turns.
- **Aventurine • Waveflair**
  - *Skill (Kill Shot, the Sands Boil):* Deals Quantum DMG equal to 120%-264% ATK to all enemies. Gains 4
    Punchline and 4 Fervor.
  - *Ultimate (Grand Slam, Crest That High Tide):* Deals Quantum DMG equal to 240%-432% ATK to all enemies. Gains 6
    Punchline and 8 Fervor, plus SPD +12%-33.6% for 4 turns.
  - *Elation Skill (Cheers! To Summer's Blaze):* Deals 30%-66% Quantum Elation DMG to all enemies plus 10 hits of
    9%-19.8% to random enemies.
  - *Enhanced Elation Skill (All In! To Summer's Blaze):* The same hits, then consumes all Fervor: each Fervor
    adds 1 hit of 10.5%-23.1% to a random enemy.
  - *Talent (Ante Up, the Abyss Answers):*
    - His CB lasts 1 more turn.
    - After a teammate attacks, he gains 1 Fervor and 1 Punchline (Fervor cap 30).
    - At 10 Fervor he uses "Cheers!" with a fixed 20 Punchline, and his next Elation Skill in an Instant becomes
      "All In!".
    - While he holds CB, his Skill adds 20%-44% and his Ult 36%-79.2% Quantum Elation DMG to all enemies.
  - *Technique (Make Waves in Still Waters):* After entering combat by attacking, deals Quantum DMG equal to 100%
    ATK to all enemies, plus 2 Fervor and 20 CB.
  - *A4 (Revel in Raging Tides):*
    - With another Elation character on the team, while he is on the field all allies get Elation +20% and he gets
      a further +80%.
    - If he is the only Elation character:
      - his Elation Skill DMG counts as a Follow-up ATK;
      - after each teammate attack he gains 2 CB and 1 Punchline;
      - Aha gains +25 SPD until the Instant ends.
  - *Innate Trace (Faces of Elation ★ Three-Card Monte):* If Aha is his only Elation teammate, the "only Elation
    character" part of A4 also applies, and it is stronger:
    - all allies get SPD +(15%/25%);
    - after each teammate attack he gains a further (1/2) Fervor and (1/2) Bliss.
- **Trailblazer (Elation)**
  - *Skill (Let the Storm Rage On):* Deals Lightning DMG equal to 30%-66% ATK to all enemies and gains 20 CB.
  - *Elation Skill (I Said "Elation," Did I Stutter?):* Deals 8 hits of 10%-22% Lightning Elation DMG to random
    enemies, then 30%-66% split evenly among all enemies.
  - *Ultimate (May the Trailblaze Fly You Starward):*
    - Gains 5 Punchline.
    - One ally gets CRIT DMG +30%-54% for 3 turns and has crowd-control debuffs removed.
    - If that ally has an Elation Skill: they gain 10 CB and use it at once with a fixed 20 Punchline.
    - Otherwise they advance 50%.
  - *Talent (That Smile Hits Different):*
    - After attacking, regenerates a fixed 10 Energy and gains 3 Punchline.
    - While holding CB, the Skill adds 15%-33% Lightning Elation DMG to all enemies. This uses the highest CB
      held by any ally.
  - *Innate Trace (Faces of Elation ★ Plot Armor):*
    - When Elation ascends, the Ult's CRIT DMG boost rises by a further (20%/30%) and applies to all allies.
    - Before the Ult triggers Aha's Elation Skill, the Trailblazer uses their own Elation Skill once, at
      +(200%/300%) multiplier, using the highest Party Trick held by any ally.
    - Aha's following Elation Skill then deals True DMG equal to 20% of that Trailblazer hit instead, split
      evenly among all enemies.
  - *A6 (Aha, Sic 'Em!):* After an ally uses an Elation Skill, the Trailblazer's next Skill gives 2 more CB.
  - *E1 (Believe In the Light):* After a Skill, the next Ult grants allies 2 more CB, stacking up to 3 times.

---

## 5. Light cones and relic sets that affect Elation DMG or Punchline

| Item | Effect (S1~S5) |
|---|---|
| **Mushy Shroomy's Adventures** (4★) | Wearer's Elation +12~20%. When the wearer uses an Elation Skill, all enemies take +6~10% Elation DMG for 2 turns. |
| **Welcome to the Cosmic City** (5★) | Wearer's SPD +18~30%. The wearer's Elation DMG ignores 20~36% DEF. When the wearer uses their Ult on themselves, gains 20~40 Punchline; this triggers once, and resets after 3 Basic ATKs. |
| **Dazzled by a Flowery World** (5★) | CRIT DMG +48~80%. While on the field, the Skill Point cap rises by 1 per Elation character (max +3). Each SP the wearer spends makes their Elation DMG ignore 5~9% DEF (max 4 stacks). Spending 4+ SP in one turn gives "Stream Promo": all allies' Elation +20~36%. Effects of the same type do not stack. |
| **Upon the First Echo of "Aha"** (5★) | Base SPD +12~20. Using a Skill on another ally gains 10~18 Punchline (at most once per turn), and all allies then ignore 16~24% DEF for the rest of the battle. Does not stack. |
| **Ever-Glorious Magical Girl** (relic set) | 2-pc: CRIT DMG +16%. 4-pc: the wearer's and their memosprite's Elation DMG ignores 10% DEF, plus 1% more for every 5 Punchline allies have gained (max +10%). |

---

## 6. Chinese names (the record video is in Chinese)

| English | 简体中文 |
|---|---|
| Elation DMG | 欢愉伤害 |
| Punchline | 笑点 |
| Bliss | 爽点 |
| Certified Banger | 好活当赏 |
| Party Trick | 绝活共赏 |
| Total DMG (the on-screen counter) | 总伤害 |
| Corruption Level (Voracity Corrosion) | 污染等级 |
| Enemy affixes seen in the record run | 至臻友情 Peak Friendship, 不动如山 Mountainous Poise, 坚不可摧 Indestructible |
