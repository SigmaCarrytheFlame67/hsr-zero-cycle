# King Pom-Pom: Google AI Overview notes (UNVERIFIED)

Source: a Google "AI Overview" answer the user pasted on 2026-12-18. It is **not** a wiki page or game data.
Its Steam Wash numbers describe the **regular** *Alloy Mechatron: King Pom-Pom* fight, not the 4.7 Apocalyptic Shadow
stage 420564 used by the record run. Game data wins wherever they disagree. Kept so later work doesn't re-search it.

## Conflicts with game data (use the data)

| Claim in the overview | Stage 420564 game data |
|---|---|
| Lasting Antibac: 2 stacks; −30% DMG taken per stack in phase 1, −45% in phase 2, multiplicative | 2 stacks at −44% in phase 1; 4 stacks at −22% in phase 2 (MonsterSkillConfig 501402403). POMPOM_FINDINGS.md already traces 30%/45% to the regular fight. |

The exit hit (10% of Max HP when the last stack goes) agrees with the data and the video: 1,935,799 and 2,322,959.

## Claims that don't conflict (unverified, not used by `damage_sim.py`)

- **Steam Wash:** the boss deals +30% DMG.
- **Phase 2 entry:** the boss immediately uses High-Temp Sterilization Mode, which gives it Lasting Antibac.
- **Phase-2 moves:**
  - *Potent Foam Soap:* AoE 150% ATK Quantum. Gives the team 2 Punchline and "Work Is Bliss!" for 1 turn.
  - *Duty Prep in Progress...:* the boss enters Raring to Go and Weakness Protected.
  - *Saturation Cleaning!:* AoE 500% ATK Quantum. Gives the team 8 Punchline.
- **Work Is Bliss! (on allies):**
  - A Basic ATK triggers "Shiny": True DMG of 2% of the target's Max HP, plus 5 Punchline.
  - A Skill triggers "Pristine": +1 Skill Point, once per application.
- **Enemy Alloy Pommy:**
  - Toughness 90. Weak to Fire, Lightning and Imaginary (0% RES). 20% RES to Physical, Ice, Wind and Quantum.
  - Level 90: 65,993 HP, 663 ATK, 1,100 DEF, 211.2 SPD.
  - On death it gives the attacker's team 5 Punchline.

## What this means for the damage simulation

- **None of the compared Ults changes.** Phase-1 Ults 2–4 and phase-2 Ult 3 land after Steam Wash ends. At phase-2
  Ult 1 the repeated bounce is on an add, not the boss.
- **The Pommy stats don't answer the add question.** The phase-2 Ult 1 bounces (345,182 each, repeated) hit
  **Daybreak Squadron** adds. A bounce that size would kill an enemy Pommy in one hit, so it can't keep taking
  identical bounces. The Daybreak Squadron adds' DEF and RES are still unknown.
- **Not covered:** the overview stops before Yao Guang (whose turns tick her Ult's RES PEN; Great Boon text), Mushy
  stacking, and Party Trick expiry. Those still decide `damage_sim.py`'s phase-2 scenarios.

## Second AI answer (2026-12-18): Yao Guang, Mushy, Party Trick

| Claim | Check |
|---|---|
| Yao Guang's Ult RES PEN (3 turns) ticks on each recipient's own turns, not on Yao Guang's. | **Agrees with game data:** `G_MAvatar_YaoGuang_00_Skill03_AllDamageTypePenetrate` has no special countdown setting. |
| Great Boon, level 10: while Yao Guang holds CB, after an ally attacks, 1 hit of 20% Elation DMG of that ally's Type on 1 random target hit. +1 hit if the attack spent Skill Points (the answer cites Icy Veins for up to 3 total). Uses Yao Guang's Elation if the attacker's is lower. Does not count as an attack. | Matches the reference text and the 0.2 in `character_skills.json` (150204). It is the extra hit in every Evanescia Ult. |
| Mushy Shroomy's Adventures' debuff stacks across wearers (no "does not stack" clause). | Agrees with the counter: phase-1 extra hit ×3.40426 predicted, ×3.40431 measured. |
| Party Trick is CB while ascended, and each gain still lasts 2 turns on its own timer. | Not checked in game data. Matches the wiki's CB rule. |
