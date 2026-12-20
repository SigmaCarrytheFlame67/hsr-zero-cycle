# Remembrance and Mortenax Blade in 4.7

The `solver/kits/memory.py` module registers seven form IDs. Each form accepts E0 through E6. The coefficients come from the installed [StarRailRes data](https://github.com/Mar-7th/StarRailRes/tree/03907e798b46f9eb109a1f882055cdf49ce3d374/index_new/en) and `skill_data`. The loader selects maximum trace levels and then applies the character's own level increases at E3 and E5, including child skill IDs. Minor stat traces belong to the character panel.

The checks here use level 80 characters and the shared King Pom-Pom battle engine. A successful run establishes a result for that model. The timing and interaction limits below still matter when interpreting a build's investment threshold.

## Using the commands

| Character | Normal turn | Other decisions |
| --- | --- | --- |
| Castorice 1407 | Pick a Basic target, a Skill center for Blast, or the area Skill when Netherwing is present | Ultimate at 100% Newbud. Pick Breath repeatedly or Claw to end the dragon's turn |
| Hyacine 1409 | Basic or Skill | Ultimate starts After Rain. Little Ica attacks automatically |
| Evernight 1413 | Basic or free Skill | Ultimate starts Darkest Riddle. Evey acts automatically |
| Cyrene 1415 | Basic or Skill until the first Ultimate, then Enhanced Basic | Ultimate target `-1` attacks with Minuet, or select a teammate for an Ode |
| Trailblazer 8007 and 8008 | Basic, automatically enhanced with Epic and Mem present, or summon and recharge Mem with Skill | At full Charge, pick the recipient of Mem's Support |
| Mortenax Blade 1507 | Basic, or free Skill during Infinite Fury while above 1 HP | The first Ultimate opens the Zone. Further Ultimates in the Zone deal area damage |

Targets `0…3` are characters. Codes `10…13` refer to the corresponding owner's memosprite. A selectable summon command leaves the character's own turn untouched. Cyrene's immediate Ode choice is part of her Ultimate command. The special resource bars display Newbud as a percentage and Recollection as points.

## Memosprites

Each has its own HP fraction, target eligibility, shield pool and, when SPD is positive, action gauge. Damage packets carry their attack type and a separate memosprite flag. A Joint ATK fires two attack notifications but uses one action. Targeted support kits can supply separate stat changes on the memosprite. A hit or kill attributed to a memosprite gives Energy to its owner. Team Energy grants count each owner once. The [KQM memosprite reference](https://hsr.keqingmains.com/misc/memosprite-mechanics/), release [servant configuration](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarServantConfig.json) and [servant skill table](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarServantSkillConfig.json) describe the underlying rules.

| Companion | Initial SPD | Max HP | Targeting |
| --- | ---: | --- | --- |
| Mem | 130 | 80% of owner's Max HP plus 640 | Eligible for ally and enemy selection |
| Netherwing | 165 | 34,000 at maximum world level | Backup. Direct allied targeting remains possible, enemy targeting excludes it |
| Little Ica | 0 | 50% of Hyacine's Max HP | Active target with its own HP costs, no regular turn |
| Evey | 160 | 50% of Evernight's Max HP | Aggro weight 500 from 125 base and +300% |
| Demiurge | 0 | Cyrene's Max HP, mirrored current HP ratio | Out of bounds, no independent target selection |

### Castorice

The release script computes the Newbud threshold as `5.3125 × 80² = 34,000` at high Equilibrium. Without the technique summon she receives 30% on entry. With the technique she summons at 50% HP, then sacrifices 40% of the party's current HP. Ally HP loss converts to Newbud or to Netherwing's HP. Healing, including overhealing, has a separate 4,080 limit per recipient per action. The model applies the HP-dependent SPD increase, stacking damage buff, summon damage aura, Territory RES reduction and three-turn limit.

A Breath uses ten equal hit packets. Its multiplier ramps across the dragon's lifetime while the damage buff counts only this turn's breaths. Repeated Breath commands and their ending Claw or Wings share one attack. Wings heals the team before retirement, so it cannot recharge the next Newbud bar. Backup redirects the portion of a lethal hit or HP cost beyond 1 HP at five times the excess. The separate once-per-battle Mooncocoon effect tracks endangered characters until HP increases, a shield appears, or their grace period expires.

E1 checks target HP at damage time. E2 places Castorice before Netherwing, pays for two breaths and reserves Newbud on the next enhanced Skill. E4 increases incoming healing. E6 adds Quantum RES PEN, cross-weakness Toughness damage and three Wings bounces. Cyrene's Ode stores additional Newbud, snapshots overflow and enemy count on summoning and adds the resulting multiplier to each Wings bounce.

[BWIKI](https://wiki.biligame.com/sr/%E9%81%90%E8%9D%B6) · [Character script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Castorice_00_Ability.json) · [Memosprite script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Servant/Servant_CastoriceServant_00_Ability.json) · [Mooncocoon script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_Castorice_00_Ability.json) · [KQM mechanics](https://hsr.keqingmains.com/castorice/) · [Newbud and overhealing](https://www.prydwen.gg/star-rail/characters/castorice)

### Hyacine

Skill and Ultimate cleanse one modeled control effect per ally, summon Little Ica if absent and apply separate ally and Ica healing coefficients. First summon gives 45 base Energy, a later resummon gives 15. Healing feeds Ica's damage tally and refreshes up to three damage stacks. Ally losses are grouped by recipient until the next reaction window. Ica pays 4% of its own Max HP once for the group. During After Rain, this recovery also heals the party and each Hyacine action queues Rainclouds. Rainclouds snapshots the tally, deals Wind damage and grants 5 base Energy.

The traces grant guaranteed base CRIT, conditional healing, Effect RES and the SPD conversion above 200. After Rain increases party Max HP. E1 adds 50% and post-attack healing. E2 applies haste on HP loss, including to independently scheduled memosprites. E4 adds CRIT DMG from excess SPD. E6 keeps 88% of the tally and supplies 20% RES PEN with Ica present. Each Demiurge ability refreshes two Ode to Sky stacks. Targeting Hyacine also restores Energy.

[BWIKI](https://wiki.biligame.com/sr/%E9%A3%8E%E5%A0%87) · [Character script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Hyacine_00_Ability.json) · [Memosprite script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Servant/Servant_HyacineServant_00_Ability.json) · [Mechanics reference](https://www.prydwen.gg/star-rail/characters/hyacine)

### Evernight

Evernight begins with Evey, 70 base Energy and one Memoria before Eidolon effects. The two actors pay their own trace HP costs. HP loss and ally memosprite use generate Memoria, with the latter also granting Energy. The Skill boosts allied memosprite CRIT DMG according to Evernight's CRIT DMG and the party's Remembrance count. Evey prioritizes the last Basic target and uses a six-packet regular attack. At 16 or more Memoria it advances immediately, spends the stacks on Dew, recovers a Skill Point and disappears. Its lethal HP cost can start the next cycle of Memoria. Darkest Riddle charges accumulate and the state ends at Evernight's next turn start after charges run out.

E1 applies a final multiplier based on enemy count. E2 adds Memoria to each gain, CRIT DMG and extra Riddle charges. E4 boosts memosprite Weakness Break Efficiency. E6 adds team RES PEN and refunds a fraction of spent Memoria. Ode to Time increases Dew damage, Memoria gain on Skill and Ultimate, and the share of Evernight's CRIT DMG.

[BWIKI](https://wiki.biligame.com/sr/%E9%95%BF%E5%A4%9C%E6%9C%88) · [Character script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evernight_00_Ability.json) · [Memosprite script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Servant/Servant_EvernightServant_00_Ability.json) · [KQM guide](https://hsr.keqingmains.com/evernight/)

### Cyrene

Each other character has a single Future that refreshes after Cyrene acts. Other allied memosprites can contribute on each independent action. Recollection starts with the team-composition trace, caps at 27, and unlocks the first Ultimate at 24. Every cast spends 12, so two immediate casts are possible. The first grants the party its Ultimates, cleanses control, summons Demiurge, makes the True DMG Zone permanent and replaces Cyrene's Basic. The 180 SPD threshold grants team damage and up to 60 excess SPD contributes Ice RES PEN.

Demiurge gains one Story on summon and one per Ultimate. At three Story it queues an automatic Minuet with Ode to Ego. The base bounce count tracks distinct contributing characters and memosprites. E1's extra 12 bounces and six-point refund occur on the Story proc. E2 raises starting Recollection and increases the True DMG multiplier for distinct Ode recipients. E4 scales the bounce coefficient with previous Minuets. E6 advances allies on first Ultimate, applies a DEF reduction on first Ego, then advances allies on later Ego activations.

The supported special targets are Castorice, Hyacine, Evernight, Remembrance Trailblazer, Cerydra, Dan Heng • Permansor Terrae and Tribbie. Other eligible teammates receive the two-turn general damage buff. Special targets outside the implemented roster have no fabricated fallback Ode. Ode to Genesis triggers an additional Minuet from the Trailblazer's enhanced Basic. The Earth and Sky passives refresh when Demiurge uses a memosprite ability, even if a different teammate was selected.

[BWIKI](https://wiki.biligame.com/sr/%E6%98%94%E6%B6%9F) · [Character script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Cyrene_00_Ability.json) · [Memosprite script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Servant/Servant_CyreneServant_00_Ability.json) · [KQM guide](https://hsr.keqingmains.com/cyrene/) · [Ultimate activation and Story](https://www.prydwen.gg/star-rail/characters/cyrene)

### Remembrance Trailblazer

Both presentation IDs use their own character skill and trace records and the shared `18007xx` Mem skills. The initial advance is 30%. The dimension delays all enemies by 50% and deals Ice damage. First summon supplies 90% Charge. Repeated Skill use heals Mem and grants 10%. Every 10 Energy actually restored across the party gives 1% Charge. Remainders carry over. Mem's regular attack bounces four times, hits all enemies and grants 5% Charge. At full Charge, Support advances the selected character or companion, except when Mem targets itself. The buff adds True DMG, scaling with the recipient's Energy capacity. Mem also supplies party CRIT DMG.

Ultimate summons Mem, grants 40% Charge, uses Mem's attack and adds Epic up to two stacks. The enhanced Basic spends one Epic, grants a Skill Point, restores 30 base Energy and performs a Joint ATK. E1 shares Support with the linked actor and adds CRIT Rate. E2 restores Energy on another memosprite's action once per Trailblazer turn. E4 accounts for special gauges with zero normal Energy. E6 forces an Ultimate crit.

[BWIKI](https://wiki.biligame.com/sr/%E5%BC%80%E6%8B%93%E8%80%85%E2%80%A2%E8%AE%B0%E5%BF%86) · [Caelus script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_PlayerBoy_30_Ability.json) · [Memosprite script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Servant/Servant_PlayerBoyServant_30_Ability.json) · [Stelle script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_PlayerGirl_30_Ability.json) · [Shared attack and Energy values](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarSkillConfig.json) · [E4 interactions](https://www.prydwen.gg/star-rail/characters/trailblazer-remembrance)

### Mortenax Blade

Entry and Zone exit enforce a 75% Energy floor. Overflow up to 80 returns after casting. The technique starts combat with a Fire stance hit, Taunt and damage reduction. Basic also applies Taunt. The first Ultimate applies Balefire Bind, pays 20% Max HP and schedules Infinite Fury's 70 SPD countdown. While active, ally attacks or attacks received by Blade give Charge and apply Bind. At the threshold, Blade spends Charge and queues a free area Skill with four bounces. At E0 it restores 25 base Energy plus the Skill's 30. The Zone also supplies damage bonuses depending on whether the team contains another Nihility character. Lethal damage ends the Zone and restores half Blade's Max HP.

E1 gives RES reduction and delays the countdown after extra Skills. E2 lowers the threshold to seven and applies the follow-up damage bonus to Ultimates and follow-ups. E4 increases party damage during the Zone. E6 adds one Charge on HP loss per turn and scales the offensive Ultimate to 150% of its original coefficient.

[BWIKI](https://wiki.biligame.com/sr/%E5%8D%83%E5%86%B6%E2%80%A2%E5%88%83) · [Character script](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_MortenaxBlade_00_Ability.json) · [4.7 Gachabase record](https://hsr.gachabase.net/characters/1507/mortenax-blade/release/4.7.0/17128178?lang=en) · [Follow-up Energy](https://www.prydwen.gg/star-rail/characters/blade-mortenax)

## Validation and limits

Run `python -B -m unittest test_memory` from `solver`. The suite includes the legal action loop for all seven IDs at each Eidolon, along with direct tests of resource thresholds, coefficients, command boundaries, targeting, recovery, cloning and cross-kit effects. The test panels are artificial and the builds are not recommendations.

* The simulator groups multi-target effects at action boundaries. It resolves immediate advances with its shared queue. Equal-AV ordering, pending control or counterattacks, phase changes mid-chain and simultaneous lethal effects can differ from the game.
* Shared offensive panels include the owner's visible base and build stats. Memosprites use the owner's ERR and DEF. Separate support adjustments apply where an ally kit supplies a memosprite modifier. Other temporary single-target bonuses, equipment procs, target selection in older kits, and independent buff expiration can still differ. The HP model preserves the companion's percentage under Max HP changes. Scheduled companion speed uses its listed initial SPD plus implemented companion haste.
* Healing, HP loss and linked stats use floating-point values. Thresholds near integer rounding, E6 Memoria refund rounding, rare gear interactions and enemy status immunity require live comparison. The current control system represents cleansable control as a timer. It cannot distinguish all debuffs and control types.
* True DMG rides on supported packets without triggering a second attack. Special gauges, copied skills and trigger tags depend on each contributing kit dispatching the corresponding combat event. Mortenax E2's follow-up classification is available to other effects via `fua_ults`. Effects that consult only the original attack tag can miss the additional classification.
* Skill values and rules were checked against the linked 4.7 data and guides. These checks do not establish frame-perfect parity with a live client or mathematical optimality of a rotation.
