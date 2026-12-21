# Dan Heng • Permansor Terrae

Choose **1414** in any party slot. The default is E1S1 with Though Worlds Apart, Self-Enshrouded Recluse, Lushaka and 160 SPD. The 40-roll planner uses an ATK body, ATK sphere and Energy Regeneration Rate rope.

## Try the searches

[Six JSON requests](examples/souldragon.jsonl) use Archer, Rin Tohsaka, Sparkle and Dan Heng PT in that order. Each starts with no rotation or forced hits. The first two use the same E1 team and a 300 AV budget. The second search moves the bond to Rin late in the fight. The third supplies a freshly built E0 panel for a four-star cone and allows 400 AV.

| Encounter | Investment | Seed / width | Modeled AV | Souldragon turns |
| --- | --- | --- | --- | --- |
| Pom-Pom | Defaults | 30 / 12 | 292.658 | 14 |
| Pom-Pom | Defaults | 4 / 8 | 299.304 | 11 |
| Pom-Pom | Dan Heng E0 with Concert for Two S5 | 8 / 10 | 335.398 | 14 |
| Hoolay | Defaults | 1 / 10 | 133.581 + 116.071 | 7 |
| Lance of Fury | All E2 | 3 / 10 | 61.245 + 105.180 | 5 |
| Swarm Nightmare | All E2 | 1 / 10 | 61.245 + 132.001 | 7 |

MoC gives each wave its own 150 AV limit. Yabuli uses the same party code, but the sample teams did not clear both waves in the tested searches. None of the six fixed input sequences cleared on the next 100 seeds. These are favorable model results. A player can adapt after a different incoming hit or early kill, while the exact replay check keeps every command and hold unchanged.

## Follow the rotation

- With the technique enabled, `tech_starter` selects the initial Bondmate. The free Skill shields the party. A later Skill may choose any living party member, including Dan Heng himself.
- Souldragon has its own 165 SPD clock. A Bondmate attack advances it 15% and grants Dan Heng six base Energy. Changing Bondmate preserves progress. Ultimate adds two enhanced turns. E2 adds another two and advances the dragon to zero gauge. The summon waits for the current action and inserts to finish.
- Replay rows show Souldragon as an automatic actor. The `target` field identifies the Bondmate. `party_shield` lists remaining shields by slot. Player commands also include `resources[slot]` with bond, remaining enhancements, [speed, gauge] in `dragon`, recipient durations, and the shield and Redoubt values.
- The four Physical packets belong to the dragon’s follow-up. The Bondmate deals additional elemental damage to all enemies and a further hit to the highest-HP target. Tribbie E1 tracks character and summon totals separately. The summon cannot feed its own clock through a self-bond.
- Binding a different ally changes the ATK share and E4 protection. E1 restores SP and gives the current Bondmate penetration on Ultimate. E6 adds vulnerability, DEF ignore and a Bondmate attack. Levels and coefficients also change at E3 and E5.

## Equipment and evidence

The [kit notes](../../../docs/KITS_SUPPORT.md) link to the pinned [Skill](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_DanHengPT_00_Ability.json#L519-L1851) and [Souldragon packets](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_DanHengPT_00_Ability.json#L3245-L3780). See also the [ability and trace descriptions](https://www.icy-veins.com/honkai-star-rail/dan-heng-permansor-terrae-profile).

- [Though Worlds Apart, 23051](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip36.json#L584-L854) grants Redoubt before Ultimate damage. At S1, this gives 24% DMG for three turns and an additional 12% to the ally who owns Souldragon. It also heals everyone for 10% of Dan Heng’s ATK and repeats that heal on the lowest current HP ally. The [equipment guide](https://www.icy-veins.com/honkai-star-rail/dan-heng-permansor-terrae-guide-best-builds) identifies the Bondmate as the summon owner.
- [Concert for Two, 21043](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/EquipmemtAbility.json#L17934-L18314) counts currently shielded allies. Its damage bonus updates when shields expire or break.
- [Recluse, 128](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip36.json#L1066-L1390) and [Knight, 103](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/RelicAbility.json#L125-L174) boost outgoing shields, including their three-Skill stack cap. [Sacerdos, 121](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/RelicAbility.json#L3186-L3426) checks the single ally targeted by the Skill, including the [automatic entry cast](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_DanHengPT_00_Ability.json#L5099-L5129).

**Model assumptions.** A new MoC wave resets Souldragon’s gauge but preserves unused enhancements. A new HP bar in the same wave keeps its gauge. Natural equal-time actions use ally order, then Souldragon, then enemies. Redoubt samples ownership at cast. Ties for lowest shield or highest enemy HP use the first eligible target. These timing and selection details need independent footage. The clock supports non-targetable summons only. Memosprites need separate HP, enemy target selection and their own input prompts.

## Reproduce the checks

After the [parity build](README.md), run `python party_parity.py --runner wasm --souldragon --count 0`. This compares 504 seeded Pom-Pom paths against Python across three quartets, every order, all Eidolons and varied gear. It also searches the examples again, checks their Rust replays, and compares the three Pom-Pom paths against Python packet by packet. The MoC checks establish replay consistency only.
