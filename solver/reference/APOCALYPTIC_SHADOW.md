# Apocalyptic Shadow mode rules (HSR)

An offline copy of the mode rules that affect damage and turn order, so later work can read it here instead of
fetching the wiki. The rules are from the Honkai: Star Rail Fandom wiki page "Apocalyptic Shadow" (CC-BY-SA), with
game-data cross-references added. The wiki's navigation, rewards, unlock steps, Nameless Honor missions and other-language
tables are left out.

## Basics

- Two-phase versions of bosses and Echo of War enemies. Each node uses its own team. Difficulties 1/2/3/4 have
  enemies at Level 60/70/80/90.
- Each node takes one of three "Finality's Axiom" buffs. The King Pom-Pom node in 4.7 offers (user, 2026-12-18):
  - **Teaching and Learning Go Banana in Peel Demon City's Collapse** (MazeBuff 3111096): all allies' Skill DMG and
    Ult DMG dealt +50%; gain 10 Punchline whenever an Ult is used. The game script gives the +50% as attacker DMG
    Boost on BPSkill and Ultra attack types only. **This is the one the record run uses.**
  - **Punchline obtained Magic Time:** at battle start, all allies' Elation +10%/20%/30%/60% for 1/2/3/4 Elation
    characters in the team.
  - **Empire of Wealth:** when the character in slot 1 uses an Elation Skill, merrymake 20% and gain 10 Punchline.
- **Scoring:** Action Value is counted directly, up to 2,000 per node.
  - Up to 1,000 points per boss phase come from the percentage of HP depleted.
  - If the boss dies, the unused AV is converted to points, for a maximum of 4,000 per node.
  - Star targets are 4,000 / 5,200 / 6,600 points over both nodes. Starward Mode is 1.5 times that, plus a third
    node.

## Steadfast Safeguard (坚防守备) and Safeguard Breach

| Rule | Effect | Game data |
|---|---|---|
| **Steadfast Safeguard** | Every Boss Mirage has it: **all DMG taken −50%**. | `MCommon_SuperArmor_IF` → `AllDamageReduce`, the DMG Mitigation multiplier: × (1 − 0.5) |
| Dispelled by Weakness Break | It stays off **until the boss changes phase**; the new phase has it again. | |
| **Safeguard Breach** | While the boss is Weakness Broken: **+100% DMG taken**. | `MCommon_SuperArmorBreak_IF` → `AllDamageTypeTakenRatio`, the Vulnerability bucket: it **adds** to the other DMG-taken debuffs |
| Break delay | The boss's Action Value is set to 150, and enemies sharing its HP are delayed too. | |

The script files are DimbreathBot `Config/ConfigAbility/BattleEvent/StrongChallengeEX_Environment_Ability.json`
(copied to `solver/data/dimbreath/ability/`, which git ignores). The values arrive as parameters; 50% and 100% are
from the wiki.

**What this does to damage:** from unbroken to broken the boss takes (1/0.9) × (1/0.5) × (1 + v + 1)/(1 + v) more,
where v is the other vulnerability on that hit. It is not a fixed ×2.22. In the King Pom-Pom record it predicts
phase-1 Ult 3 → Ult 4 (direct hits, v = 0.43) as ×3.7762; the counter shows ×3.7770 (`solver/damage_sim.py`).

## Ruinous Embers (末法余烬)

- **When it fires:** breaking an enemy that has Steadfast Safeguard gives the team a boon. It varies by node:
  - dispel Crowd Control;
  - activate every Ult;
  - recover Skill Points;
  - act immediately;
  - restore HP;
  - in some Elation versions, give Aha an extra turn at a fixed Punchline count.
- **Damage-type buffs:** most versions also make enemies take more of certain damage types, all fight long.
- **King Pom-Pom node, 4.7 (MazeBuff 3110018):** on the break, dispel CC and activate every Ult. Enemies take
  **+25% Skill DMG** and **+15% Elation DMG**, unconditionally.
  - Game script (MStrongChallengeEX_Environment_StageAbility_BOSS_018): it is put on every enemy when it enters
    battle, and adds to the vulnerability (DMG taken) bucket. The +25% only counts hits whose attack type is BPSkill
    (Skill), not Ultimate, Basic or follow-up hits. The +15% counts ElationDamage hits.

## Boss Traits

- Each boss has 2–4 traits:
  1. Steadfast Safeguard.
  2. Changes from the boss's earlier version.
  3. A further strengthening, from Difficulty 3.
  4. A further strengthening, from Difficulty 4.
- The "Challenge Strategy" tab replaces Enemy Info, and on-screen notices guide the fight. In the King Pom-Pom fight these
  are the "Flash Charge 33% / 66% / complete" messages.
