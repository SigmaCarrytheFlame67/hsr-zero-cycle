# King Pom-Pom (4.7 Apocalyptic Shadow, node 4): stage sheet

Source: an info-card screenshot the user shared on 2026-12-18 ("Ripple of Cyrleaks"). It's a leak-site card, so
each line below says whether it agrees with the game data in this repo.

## Boss: Alloy Mechatron: King Pom-Pom (P1, level 90, "HP 217%")

| Item | Sheet | Repo data / video | Agrees? |
|---|---|---|---|
| Weaknesses | Physical, Fire, Quantum, Imaginary | same (MonsterConfig 501402404) | yes |
| Toughness | 440 / 770 (phase 1 / phase 2) | not checked | – |
| HP | 16,718,316 + 20,061,979 | 19,357,998 + 23,229,598. The video's Steam Wash exit hits are 1,935,799 and 2,322,959, exactly 10% of these. | **no**: the video supports the repo values |
| RES | 60% to three types (Ice, Lightning, Wind); **0% Physical** | same | yes |

## Daybreak Squadron summons

| Item | Sheet |
|---|---|
| Phase 1 | Fire + Physical, summoned at battle start |
| Phase 2 | Fire + Physical + Quantum + Imaginary, summoned at the phase change |
| Toughness | 160 each |
| HP | 2,298,763 or 2,716,719 (each also shows a second figure: +1,379,258 or +1,630,032) |
| Protection | 75% DMG reduction, and immune to their own Type |

- The repo's phase-1 notes name the phase-1 adds Fire and **Quantum**; the sheet says Fire and **Physical**.
  Not yet checked against the video.

## Ripple's findings (mechanics)

1. **Boss DMG reduction:**
   - At the start of battle and at the phase change, the boss gains 88% DMG reduction.
   - Each Pommy Enhanced Basic removes 1/2 of it in phase 1, or 1/4 in phase 2, and deals 100 Toughness damage.
   - That's the repo's Lasting Antibac: 44% × 2 stacks in phase 1, 22% × 4 in phase 2 (MonsterSkillConfig
     501402403).
2. **Pommy:**
   - Alloy Pommy uses an Enhanced Basic for every 80 Punchline gained.
   - Defeating a summon grants one extra use.
3. **Summons:**
   - While summons are protected, the boss is immune to every Type they represent and has "Weakness Protected".
   - Once a summon has taken 16 attacks, its DMG reduction and immunity are removed, along with the boss's
     immunity to its Type. **Elation DMG counts as 2 attacks.**
   - Once every summon has lost its protection, the boss loses "Weakness Protected".
