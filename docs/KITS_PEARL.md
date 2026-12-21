# Pearl · 1503 · E0–E6

Pearl uses the shared combat queue, CB ledger, damage calculation and healing events. The slot dispatches to [PearlEngine](../solver/kits/pearl.py). It must stay out of the general kit registry to avoid duplicate grants.

## Reproducing the kit

Use [BWIKI's Pearl page](https://wiki.biligame.com/sr/%E7%9C%9F%E7%8F%A0) and [Prydwen's guide](https://www.prydwen.gg/star-rail/characters/pearl) for in-game descriptions, level tables and examples. The following 4.7 release files determine the branches where wording alone would be ambiguous.

* [Character config](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Avatar/Avatar_Pearl_00_Config.json) defines the target filters and maps numeric dynamic keys to skill, trace and rank parameters. [Pearl's ability script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Pearl_00_Ability.json) supplies the damage, healing, charges, revive and extra-turn callbacks.
* [Skill data](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarSkillConfig.json), [rank entries](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarRankConfig.json) and [trace nodes](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarSkillTreeConfig.json) determine the level and Energy of each action. Runtime reads the local tables through [skill_data.py](../solver/skill_data.py).
* [Target aliases](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/GlobalConfig/TargetAliasConfig.json) distinguish the whole light team, including targetable memosprites, from selectors that remove servants. [StageAbility_Elation](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json) defines the ordinary two-turn CB layer. [AddElationEchoPoint](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalTaskListTemplate/GlobalTaskListTemplate.json) uses that layer as the reference for Pearl's separately named temporary grant.
* [Equip46](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip46.json) contains both the signature ability 23055 and the Dreamlit Actor four-piece trigger 51331. [EquipmentSkillConfig](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/EquipmentSkillConfig.json) specifies all five superimpositions.

## Player choices and timing

| Action | Resource changes | Effect |
| --- | --- | --- |
| Technique enabled | +20 CB | Two Deep Learning charges if the starting character is someone other than Pearl. A Pearl opener gets the CB alone. Disabling her Technique removes both grants. The encounter's separate entry bonuses still apply. |
| Basic | +1 SP, 20 base Energy | Select any live enemy. One Ice packet scales with DEF and removes 10 Toughness on weakness. |
| Enhanced Basic | +1 SP, 30 base Energy | Replaces Basic while charged. One DEF-based Ice packet hits each enemy for 30 Toughness on weakness. Heal and cleanse the team. Consume one charge and remove the link after its last attack. |
| Skill | −1 SP, 30 base Energy, +15 CB | Available even while charged. Dispel one debuff per ally, heal everyone and heal the lowest HP percentage again. This preserves charges. |
| Ultimate | Spend 180 Energy, return 5 base Energy, +20 CB | Choose another living character. Refresh to three charges. Advance by 10%, 15% or 30% at one, two or at least three Elation characters. At four, the same ally gets a separate extra turn. |
| Elation Skill | 5 base Energy | A separate next-attack effect for each current ally. Refreshing replaces the previous effect. Each surviving attack target gets one extra packet of the attacker's element using that attacker's stats. |

The regular action gauge remains at zero while a normal command is pending. An advance during that prompt cannot carry into the next gauge. Pearl's extra turn can interrupt such a prompt and returns to it afterward. No Ultimates are available within the extra turn. Aesthetic Firewall grants **90 fixed Energy** once on the linked Elation character's next Ultimate. Retargeting clears the old refund, while spending the last Enhanced Basic charge leaves an unspent refund intact.

### Certified Banger and Repellency

Pearl's own CB persists. Its cap rises from 50 to 75 during ascension and returns to 50 on expiry. Each ordinary ally turn credits 5 CB, up to 50 attempted points since the beginning of Pearl's turn. The reset precedes her own 5. Independent memosprite turns count. Inserted extra turns do not.

Each CB pays for 200 damage blocked across the team. At or below half HP an ally first receives 30% damage reduction, even at zero CB. Repellency then offsets 60% of incoming damage up to the shared pool. Fractional losses remain on the ledger and can feed Evanescia. While any CB remains, all allies gain 50 percentage points of Effect RES. Neither Skill nor Enhanced Basic creates a conventional HP shield.

The extra turn grants 30 CB and 60 Punchline at its start. It snapshots the retention fraction then. Unascended grants expire in full. Ascension keeps 10%, or 20% with E2 Aeon ★ Aha. Actual credited CB after Evanescia's transfer determines the removable amount. Positive-gain listeners fire once. Retained CB keeps a timed layer without retriggering Energy or MMR. Other gains during the action remain. A newly granted layer on a currently open normal turn skips that turn's decrement.

### Stats, attacks and Eidolons

At 2,400 DEF Pearl receives 32% Elation. Each full 100 more adds 3 percentage points, up to 36 increments. Outgoing Healing increases by 20% of her combat Elation. Skill heals for 12% DEF plus 240. Enhanced Basic heals for 8% DEF plus 160. Both sort living allies by HP percentage **after** the first party heal for the second application. Memosprites participate in the heal, Repellency and attack effect separately.

With an Elation archetype, Enhanced Basic can deal 15% extra Ice Elation using Pearl's own CB and stats if she holds CB. The after-attack effect separately uses the archetype's stats, including crit and CB, for a 60% Ice Elation packet. Pearl remains the attacker. The non-Elation version skips both of those packets. Neither the archetype packet nor Elation Skill's next-attack effect requires positive CB.

| Rank | Additional behavior |
| --- | --- |
| E1 | Team Elation increases by 10%, 20% or 60% at two, three or four Elation characters. Two shared lethal-hit saves restore 50% Max HP with the target as healer. The revive selector excludes memosprites. Pearl's priority −70 follows [Infinite Fury's −80](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_MortenaxBlade_00_Ability.json) and precedes [Mooncocoon's −69](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_Castorice_00_Ability.json). |
| E2 | +15% team Merrymaking. Advance all other Elation characters as well as the selected ally, once each. The extra turn starts with 60 CB and 120 Punchline. |
| E3 | Ultimate level 12, Basic level 7 and Elation Skill level 11. The ordinary Basic becomes 99% DEF and the archetype packet reaches 66%. Rank 150303 lists 150301 only for Basic. The separate 150308 and 150310 rows stay at level 6. |
| E4 | Double the four Elation Skill multipliers for the current skill level. |
| E5 | Skill and Talent at level 12. Healing becomes 13.2% DEF plus 264 and low-HP reduction becomes 33%. Elation Skill reaches level 12, giving 22%, 33%, 44% or 88% after E4. |
| E6 | +20% team All-Type RES PEN while learning, including the last charged attack. Both versions of Enhanced Basic add a 240% Ice Elation packet using the archetype's stats. |

### Gear

**Colors for Tomorrow** activates immediately before Pearl's allied Elation Skill. It heals all allies for 10%–20% DEF, returns 10 fixed Energy and applies 22%–44% vulnerability to each existing enemy for three of that enemy's turns. Reapplication refreshes the duration. A new boss phase clears it. The 48%–96% DEF passive enters generated relic panels through [relic_builds.py](../solver/relic_builds.py). A manually supplied DEF panel already includes permanent bonuses. The simulator therefore applies no second DEF increase to that panel.

**Dreamlit Actor** checks the **wearer's** Certified Banger before a Skill or Ultimate on one other ally. [Pearl's Ultimate](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Avatar/Avatar_Pearl_00_Config.json#L116-L124), [Aha's Skill](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Avatar/Avatar_Nihilux_10_Config.json#L86-L94) and [Robin • Summeretto's Ultimate](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Avatar/Avatar_RobinS_00_Config.json#L54-L62) qualify. Pearl's team heal does not. The selected ally gains 16% Elation for three turns. With 10 or more CB on the wearer, all current allies also gain 12% CRIT DMG for three turns. For example, Pearl at 9 CB grants only Elation. The 20 CB from that Ultimate arrives after the check. See the [trigger and stacking rules](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip46.json#L220-L490) and the [four-piece parameters](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/RelicSetSkillConfig.json#L1863-L1884).

The [shared Rust timers](../solver/engine/common/src/dreamlit.rs) and [Python model](../solver/kits/dreamlit.py) track each effect by wearer and recipient. Reapplying the same effect refreshes that wearer's grant. Different wearers' grants coexist. A present memosprite has its own CRIT DMG timer and loses the buff when it leaves play.

A grant during the recipient's already-open normal turn survives that turn, and inserted turns consume no duration. The final stack carries through queued actions before the next advancement of the clock. The interpretation uses the absence of `LifeStepImmediately` in Equip46, as in [Sparkle's Ultimate](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Sparkle_00_Ability.json). [Bronya's Ultimate](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Bronya_00_Ability.json) explicitly sets it. See also [KQM on action order](https://hsr.keqingmains.com/misc/speed-guide/).

## Verification and limits

From `solver`, run `python -B -m unittest test_dreamlit test_pearl test_evanescia_golden test_action_advance`. The [Pearl tests](../solver/test_pearl.py) isolate all seven ranks, S1–S5, mixed and full Elation teams, a memosprite, interrupted turns, party sustain, per-target expiry and clone independence. These fixtures use controlled panels. The recorded-route tests use their original expectations.

The simulator handles represented crowd control through its shared cleanse hook. It has no general ordered inventory of all debuffs. Exact HP-percentage ties choose the earliest character slot before memosprites. Memosprite offensive stats use the shared summoner model. The DEF trace reads live DEF since the engine has no separate converted-DEF bucket. The simulation resolves damage redirects before Repellency and ordinary shields after it. Revives resolve in hit order. Simultaneous lethal hits, overlapping revival skills, and shield interactions outside the supported encounter need live validation.
