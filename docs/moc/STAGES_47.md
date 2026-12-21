# Memory of Chaos 4.7 · Floor 12

The beta searches both waves of one side at a time. Each wave must finish **before 150 AV**. Changing waves resets the clock and keeps the party’s resources. Changing a boss’s HP bar does not reset the clock. Results are predictions from an experimental model. A successful replay checks the simulated inputs, and an in-game recording can confirm or contradict the model.

| Group | Side | Stage ID | First wave | Boss HP by bar |
| --- | --- | --- | --- | --- |
| 1036 · Survival of the Fittest | 1 | 30126121 | Rocking Rebel + Decaying Shadow | Hoolay · 6,241,196 × 2 |
| 1036 · Survival of the Fittest | 2 | 30126122 | Moonlit Pegasus + Noontide Gryphon | Yabuli · 5,106,433 + 10,212,866 |
| 1037 · Echo of Darkness | 1 | 30127121 | Rocking Rebel + Dark Sun Gryphon | Swarm Nightmare · 19,832,163 |
| 1037 · Echo of Darkness | 2 | 30127122 | Furiae Praetor + God-Devourer Offspring | Lance of Fury · 15,502,607 × 2 |

The [schedule] puts group 1036 at Nov 2–Dec 14, 2026 and 1037 at Dec 14, 2026–Jan 25, 2027. [Maze rows 5512 and 5612][maze] select the [stages][stage]. Both sides use level 95. HP here is rounded for display and excludes summons and barriers.

## Try a search

Each example starts from battle entry with no rotation supplied. The final column replays the resulting **unchanged inputs** on seeds 1001–2000. The number of fresh clears describes one fixed plan in the simulation. It does not establish an in-game success rate or a minimum investment.

### Evanescia

Use [the preset builds](../../solver/engine/pompom/src/data.json) in the order Evanescia E1S1, Yao Guang E1S5, Aeon ★ Aha E2S5 and Pearl E0S5. The last three carry the same non-signature cone. Their panel speeds in order are 111, 177, 138 and 166. Select seed 1 and width 10.

| Stage key | First / second wave AV | Fresh clears |
| --- | --- | ---: |
| `hoolay` | 60.241 / 64.236 | 349/1,000 |
| `yabuli` | 60.241 / 128.580 | 91/1,000 |
| `swarm-nightmare` | 60.241 / 72.464 | 396/1,000 |
| `lance-of-fury` | 72.464 / 115.626 | 12/1,000 |

The Yabuli example uses the following request.

```json
{"op":"search","stage":"yabuli","team":"evanescia","seed":1,"width":10,"verify":1000,"first":1001}
```

### Himeko Nova

Use Himeko Nova, Welt, Remembrance Trailblazer and Tingyun in that order. Choose the [card gear and S5 cones](../../solver/engine/hoolay/defaults.json), max traces, width 24 and the default combat settings.

| Stage key | Eidolons in team order | Search seed | First / second wave AV | Fresh clears |
| --- | --- | ---: | --- | ---: |
| `hoolay` | 0 / 4 / 6 / 6 | 71 | 147.688 / 149.847 | 5/1,000 |
| `swarm-nightmare` | 2 / 4 / 6 / 6 | 5 | 147.688 / 149.847 | 182/1,000 |
| `lance-of-fury` | 4 / 4 / 6 / 6 | 43 | 147.688 / 149.847 | 105/1,000 |
| `yabuli` | 6 / 6 / 6 / 6 | 1 | 147.688 / 150.000, incomplete | 0/1,000 |

The Hoolay sequence missed on its first 100 fresh rolls and succeeded five times in the next 900. Increase the trial count when testing rare routes. The Yabuli attempt reached the second bar with 6,967,808 HP and 6,637,738 barrier left. This team has limited Elation damage. An incomplete search leaves open other builds, seeds and inputs.

An example [engine request](../../solver/engine/CONTRACT.md) for Swarm Nightmare follows.

```json
{
  "op": "search", "stage": "swarm-nightmare", "team": "nova-moc",
  "seed": 5, "width": 24, "gear": "card", "max_traces": true,
  "units": [{"eidolon": 2}, {"eidolon": 4}, {"eidolon": 6}, {"eidolon": 6}],
  "nemesis": 0, "verify": 1000, "first": 1001
}
```

- For Swarm, choose `nemesis` from 0 to 3. The default 0 selects Evanescia or Himeko. Omit the key on all other stages.
- For `replay` or `verify`, copy the returned `path`, keep the stage and build settings and change `op`. Only Himeko’s Hoolay side has saved plans and a showcase. See [party settings and search limits](RUST_HOOLAY.md).
- In the event log, `enemy_hp` is first-wave HP or the active boss bar. For Nova, `hp` also includes living adds. `barrier` is the current shield. `remaining` includes future bars and expected barriers, so shield damage counts as progress. `barrier_damage` is the net decrease between logged events. Turn on `trace` for individual hits and Energy changes.

## How the model works

The data comes from the pinned public [4.7 release](https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25). Each stat uses the [template][templates], [variant][variants], [level group 3][levels] and [elite group][elite]. HP scales by 375.4385 and then 6.5 for group 1036, 7.1 for Swarm or 7.4 for Lance. Speed scales by 1.32. Displayed Toughness is internal stance divided by three. DEF rounds to 1,150. The [skill rows][skills] give attack ratios and Energy on hit. The estimate for kills is 10 Energy for normal enemies, 15 for elites and 20 for bosses. Try `elite_energy: 10` to check sensitivity.

[Turbulence][turbulence] uses [event][events] 30149 for group 1036 (+5 Punchline per Ultimate) and 30150 for 1037 (+50% Basic ATK DMG). Their extra Aha turn and stored True DMG respectively fall at the next cycle, beyond the strict deadline.

The [neutral Aha event][elation-trigger] starts when Punchline becomes positive and [pauses at zero][elation-pause]. For Nova’s team in 1036 its 80 SPD clock takes 125 AV **from gaining Punchline**. In 1037 there is no Punchline income from the stage, so the clock stays idle for this party. The Elation team uses its own speed-based Instant clock. [StageAbility_Elation][elation-entry] grants each Elation unit 20 Certified Banger on the first wave only. The opening fixed Instant comes from the team’s techniques.

Buff expiration, attack grouping, summon order, targeting and ties between interrupts are reconstructed. Where an unsupported branch would alter turn order, the stage can stop that candidate. These stops can reduce the number of routes found.

The [party adapter](../../solver/engine/hoolay/src/bridge.rs) gives Evanescia’s party the same stage data, stable enemy slots, incoming attacks and event clocks. The party handles HP, Energy, shields, interrupt priority and its Aha clock. The board can call back into the party while resolving attacks. Branches share no mutable party state. [Break statuses](../../solver/engine/hoolay/src/bridge/breaks.rs) use [level-80 base damage][avatarbreak], [gauge constants][gauges], the [damage reference](https://wikiwiki.jp/star-rail/%E3%83%80%E3%83%A1%E3%83%BC%E3%82%B8%E8%A8%88%E7%AE%97%E5%BC%8F#break_adddot) and [KQM’s turn order guide](https://hsr.keqingmains.com/misc/speed-guide/). Debuffs snapshot their original mitigation, then recheck the live barrier and Toughness. Exact snapshots at buff expiration remain uncertain.

The Nova reference uses its original order for free entry actions and timed events. For the Elation party, the initial zero-AV wolf or Germ summon resolves on wave entry, before queued player attacks. A new Yabuli bar lets the boss act before a tied summon event. These timing choices can change the targets for a bounce. Frame-by-frame evidence at those transitions would be valuable.

### Hoolay

See [stage evidence and assumptions](../MOC_DATA.md) and the [Rust implementation](../../solver/engine/hoolay/src/hoolay.rs). The Nova search avoids Moon Rage by default. Set `avoid_rage` to `false` to test those branches.

- [Rebel’s opening][rebel-ai] is shared with Swarm. After the first sweep and charge, Time to Rock! grants 20 Energy per target if the charge survives. [An Instant during Performance Rehearsal][rebel] cancels it, awards 10 Punchline and gives Rebel +40% damage taken for two turns. Breaking Rebel also cancels the charge without the bonus. The next sweep leads into Get Hyped! An earlier Instant enables the version that hits other enemies, can inflict Revelry and grants another 10 Punchline.
- The [Elation opening](../../solver/engine/stages/src/party_hoolay.rs) models [Shadow’s Fleeting Veil][shadow]. It reduces ordinary attacks by 10%. Imprisonment has a 20% base chance before Effect Hit Rate and Effect RES. It delays an ally by 50% and reduces SPD by 10%. [Aha clears control on Elation allies][elation-cc]. The original Nova reference leaves Shadow’s reduction and Imprisonment out.
- The sixth enemy attack triggers Moon Rage. Hoolay advances and starts at three Irate. [Rage ends early][rage-end] when the last living enemy loses its mark to Break or death. The previously delayed wolf summon stays on its clock. At [eight Irate][irate], Hoolay’s extra attack can apply [Terror Grip][fear]. Hit Hoolay with the affected character before its second regular turn. Hitting a wolf leaves the status active.
- [Enraged Sableclaw][sable] can inflict [Bleed][bleed] on the blast targets. Its two regular-turn ticks use the lesser of 30% target max HP and five times the caster’s ATK before mitigation. The model stops if Bleed would need a summon’s independent turn clock or a Rage interrupt would split a pair of Hoolay actions.

#### When a turn is lost

[Terror Grip and Terrified][fear-status] are separate effects. The marker lasts through the first normal turn unless that ally hits Hoolay. It ignores extra turns. At the second normal start, [the listener][fear-listener] consumes the marker and applies Terrified without a second Effect RES roll. Control immunity prevents that conversion. The initial marker cannot be cleansed. Terrified can.

The simulator checks control after start-of-turn effects, including Bleed and [Huohuo's dispel][huohuo-cleanse]. A character still Terrified at that point loses the turn. The log records an automatic skip, the gauge resets to 10,000 and ordinary turn counters tick. No Basic, Skill or SP payment occurs. Control blocks the character’s interrupts until their next normal turn starts or a cleanse removes it. [Silver Wolf][firewall-fear] protects against subsequent control once the skip resolves. The original skip still stands. Aha clears control on Elation allies during an Instant.

Decaying Shadow's [Imprisonment][shadow-confine] instead expires at [the end of the first turn-start phase][confine-phase]. That ally can act on the delayed turn. A cleanse removes the SPD penalty and the restriction on Ultimates. The 5,000 gauge delay already applied stays.

Control also gates [Hunt March’s E2 follow-up][march-control], [Tribbie’s Ultimate listener][tribbie-control] and [The Dahlia’s partner follow-up][dahlia-control]. A blocked trigger leaves its charge available for a later eligible action.

These timings are reconstructed from scripts. In particular, the order of a same-turn cleanse and the Firewall insert needs footage. The tests use [accelerated enemy clocks](../../solver/engine/stages/tests/support/terror.rs) to exercise Skill05 across party types. This fixture tests control behavior without asserting that a clear reaches those clocks.

### Imprisonment during Performance Rehearsal

An Instant that occurs while the charging Rebel is Imprisoned arms the interruption. It grants no immediate Punchline or vulnerability. [The Aha listener and abort callback][rebel-block] retain the trigger when control blocks the action. [A subsequent Weakness Break][rebel-break] grants 10 Punchline and 40% vulnerability for two turns, once per charge. Later packets of the breaking attack see the vulnerability. The ordinary Break branch gives neither bonus.

[Welt’s one-turn Imprisonment][rebel-welt] drops [both control flags][rebel-confine] at `ModifierPhase1End`. When the last flag expires, [Rebel requests the blocked action again][rebel-block]. The model resolves [Skill042][rebel-retry] in the [pre-action window][pre-action]. That pays the bonus once, [sets AI flag 2][rebel-restore] and leaves the scheduled turn available for Sweep the Right! The sweep hits the first three allies for 10 base Energy each. Time to Rock! never fires in this branch.

The charge removed [OneMorePerTurn][rebel-ai]. Restoring it after `OnPhase1` misses the [extra action grant][rebel-double], so [Get Hyped!][rebel-decisions] waits for the next turn. Skill042’s vulnerability lacks `LifeStepImmediately`. We count its two turns from the next turn start, consistent with [status duration checks][turn-duration]. This ordering is inferred from the scripts. A recording showing the sweep, Punchline and vulnerability on the recovery turn would help confirm it.

To reproduce on Hoolay, use the party catalog defaults for Welt, Archer, Sparkle and Tingyun in that order with seed 1 and width 1. The simulator queues the interruption at 125 AV, resolves it before the sweep at 137.418 AV and reaches the 150 AV deadline.

The five historical Nova plans still replay at their original seeds. In 50,000 additional trials the corrected Rebel interruption changes one former win. Route 181 on seed 10427 clears wave one before the 19th input, so the next Skill cannot be played as recorded. [The parity test](../../tools/hoolay_parity.py) checks that event and the four remaining successes on this route. It also searches all five seeds again without plans. Use width 9 for seed 181 and width 10 for the other four. Seed 181’s new path places Tingyun’s last Ultimate one Wait later.

### Swarm Nightmare

[Stage code](../../solver/engine/stages/src/swarm.rs) · [Boss decisions][swarm-ai] · [Boss abilities][swarm] · [Sting abilities][stings] · [Enemy reference](https://hsr.fortoffans.com/monsters/3024030)

- The first wave models Rebel’s sweeps, Aha interruption and Dark Sun Gryphon’s Archers. An Archer death takes 12% of the Gryphon’s max HP. Rebel’s SPD buff can move the third Gryphon action to about 148.263 AV.
- [Blacklight Emission][dark-apply] and [the Archer’s insert][dark-arrow] attach the same [Corrosion controller][dark-rally]. It stores 50% of actual HP lost, including later hits while attached. Each [distinct target struck][dark-heal] restores 20% of the remaining amount. A full recovery grants [50% DMG for one attack][dark-boost]. Check [the battle tutorial][dark-tutorial] for the multi-target rule.
- [Carol of Heat Death][dark-carol] deals [450% ATK][dark-skill] in four Wind hits split 55/15/15/15. The first hit also adds [100% of that character’s outstanding Corrosion][dark-config] before defense. The simulator aggregates those hits into one attack and grants 10 base Energy per target. Carol removes both Corrosion modifiers before the Archer attacks. Its arrow can start fresh Corrosion. A summoned ally at Carol still stops the run because its reserve is unknown.
- The flat damage is inferred from the same `AttackData` fields on [Novaflare Blade’s two Enhanced Basic hits][blade-split]. Each has `HitSplitRatio = 0.5` and separately multiplies `DamageValue` by 0.5. The [rank parameter][blade-config] is [1.5][blade-rank]. Applying both halves to the flat term would give 75% of the HP tally across two hits, contradicting [E1’s 150% total][blade-e1]. A recording showing Carol against different Corrosion amounts would help verify this interpretation and any passives that trigger between hits.
- Party Corrosion uses the four character HP bars. It follows their HP thresholds across waves, independently of the boss’s own Corrosion. Healing and the one-attack bonus use attack boundaries. Timing of simultaneous healing, max HP changes and the exact wave boundary still need video checks.
- Gene Duplication summons four Juvenile Stings with initial gauge ratios 0.75, 1, 1.25 and 1.5. The boss gains 50% SPD. Event 20029 selects [Nemesis][nemesis]. The chosen ally and their memosprite advance and gain 200% Break Effect. During duplication the [CRIT restriction][crit] applies to the Stings only. Only Nemesis and their memosprite can crit them. Their Wingflaps target Nemesis. Mortal Instinct starts at one and reaching five advances the boss.
- Each Sting death causes Wind damage and stacks 10% vulnerability for three turns. The last death ends Gene Duplication, Breaks the boss, delays it and adds 50% vulnerability. Corrosion stores up to 1% max HP per attack and 15% overall. The heal consumes up to 10%. Explosion scaling, the order of simultaneous deaths, Wind Shear duration and the Corrosion cap per attack need video checks.

### Lance of Fury

[Stage code](../../solver/engine/stages/src/lance.rs) · [Praetor][praetor] · [Offspring][offspring] · [Giver][giver] · [Nikador][nikador] · [Spears][spears] · [Enemy reference](https://hsr.fortoffans.com/monsters/4014020)

- War Armor starts at six stacks on the Praetor, three on Warriors and seven on Nikador. The model removes one stack per attack on each affected target. Cracking it removes the 10% reduction, delays the enemy, causes HP loss and restores Energy. Devour caps restorable HP at 50% and steals up to 1,000 base ATK. Six attacks, a Break or a kill free the victim. The rescuer can gain half the stolen ATK.
- Attack Nikador. The Giver is a linked actor with a shared bar. It follows alternating turns and assigns one spear to each avatar. Each takes +100% damage from its owner. Its destruction costs Nikador 13.5% max HP. Second-bar spears have 20% more HP. The model tracks Glory and Titanic Corpus. On the Elation path, the owner’s healing limit starts at half and recovers as the corresponding spear loses HP. Pearl can dispel DEF Reduction, Reverberation or Praetor vulnerability. She cannot dispel Conquered.
- The timing of the link, the HP cap, ownership of summon hits and armor accounting need checking. A second Reverberation and later Imprisonment sequences stop the branch.

### Yabuli

[Stage code](../../solver/engine/stages/src/yabuli.rs) · [Phase config][bars] · [Boss abilities][yabuli] · [Seed Germs][germs] · [Enemy reference](https://hsr.fortoffans.com/monsters/5034010)

- The opening tracks Aquila and Oronyx marks, target locks and Meteoric Eagles. Overlapping marks that require Entanglement stop the branch.
- The second bar has **twice** the first bar’s HP. `PhaseMaxHPRatio` points through hash 1300048128 to `PassiveSkill01[5]` on skill 503401005. On each bar, crossing 70% queues a barrier after the attack. Until then a 30% HP floor applies. The barrier has 65% of that bar’s max HP, locks Toughness and reduces non-Elation damage by 75%. Shattering it removes up to 35% max HP, leaving at least 1 HP. Bar two adds 50% SPD during the barrier and a full-gauge delay on shatter.
- The ceremony uses event 20041 to summon Seed Germs on its own 100 SPD clock and on the phase change. Attacks on the boss advance them by 8% during the first bar. A Germ death removes 2% of the boss’s max HP from the barrier or exposed HP. Event 20062 runs at 66 or 40 SPD. Its first full tick falls after 150 AV.
- [Blood-Brain Barrier][barrier] is a separate `SingleBlock`. [Mem’s support][mem] checks for a positive `Result_FinalDamageBase`. [Aha’s listener][aha] reads the same field. Following [HoYoLAB observations](https://www.hoyolab.com/article/47114674) and [player tests](https://www.reddit.com/r/HonkaiStarRail/comments/1xle3k7/doesnt_true_damage_bypass_the_shield/), a hit absorbed by the barrier gives no new True DMG credit. Attacks against the Germs still count. A True DMG packet accumulated elsewhere hits the shield at full value. This interaction relies on observations of the game’s damage accounting.
- If no Germs remain when the boss [chooses its attack at flag 3][nogerms], [OneMore][onemore] distinguishes the first action from the second. Howl is followed by Mark of Predation on one avatar. The example at 128.580 AV targets Aeon ★ Aha, changing who gets hit Energy and which inputs stay available on a new roll.
- On the Elation path, Germ hits apply a separate −10% base SPD per stack for three turns. Essence Devour lowers the healing cap by 10% per layer, up to five. Marks, Fallen God’s Decay and Essence Devour lack the removable flag in [the status table][statuses]. The Nova reference retains its simpler timing for these effects.
- Outstanding checks include whether the last shield hit spills over to HP, Germ targeting, the Eye of Voracity sequence, healing cap timing and exact interruption priorities. Three Decay stacks would trigger Phantom Illusion and stop the simulation.

## Check a change

Run from the repository root. [The generator](../../tools/stages_data.py) checks all three additional stage IDs, 16 variants including summons, the Germ override, Yabuli’s second-bar binding and generated constants. Use `--offline path/to/TurnBasedGameData` with a checkout at the pinned revision. Add `--names path/to/TextMapEN.json` to verify English names. Use `--write` to update generated constants only after reviewing a source change. Hoolay has a [separate data check](../MOC_DATA.md).

```sh
python tools/stages_data.py
cargo test --release --manifest-path solver/engine/stages/Cargo.toml
rustup target add wasm32-unknown-unknown
node tools/wasm_tests.cjs --check-harness solver/engine/stages/Cargo.toml
node tools/wasm_tests.cjs solver/engine/hoolay/Cargo.toml
node tools/wasm_tests.cjs solver/engine/pompom/Cargo.toml
python tools/hoolay_parity.py --wasm browser/dist/engine.wasm
```

[Mechanic tests](../../solver/engine/stages/src/tests.rs) cover transitions, linked actors, delays, target choice, shield rules and deaths. [Replay tests](../../solver/engine/stages/tests/replay.rs) run all four searches from entry, compare event logs and check seeded verification against individual replays. [Party callback tests](../../solver/engine/stages/tests/bridge.rs) check actor labels, aggro, charge, incoming Energy, spawn timing, healing caps and Break. [Elation replay tests](../../solver/engine/pompom/tests/moc.rs) exercise the combined party and encounter. To report a mismatch, include the stage key, request, path, first differing event and a clip showing the action queue and resource bars.

[schedule]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/ScheduleDataChallengeMaze.json
[maze]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/ChallengeMazeConfig.json
[stage]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/StageConfig.json
[elite]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/EliteGroup.json
[levels]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/HardLevelGroup.json
[variants]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterConfig.json
[templates]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterTemplateConfig.json
[skills]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterSkillConfig.json
[events]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/BattleEventConfig.json
[turbulence]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEventAbility_2.json
[swarm]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W3_Sam_01_Ability.json
[swarm-ai]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAI/Monster_W3_Sam_01_AI.json
[stings]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_SW_Minion01_00_Ability.json
[dark-apply]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Griffin_01_Ability.json#L315-L396
[dark-arrow]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Griffin_01_Ability.json#L2462-L2513
[dark-rally]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_AML_Minion02_01_Ability.json#L1101-L1339
[dark-heal]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_AML_Minion02_01_Ability.json#L2290-L2558
[dark-boost]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_AML_Minion02_01_Ability.json#L2623-L2755
[dark-carol]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Griffin_01_Ability.json#L1931-L2246
[dark-config]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Monster/Monster_W4_Griffin_01_Config.json#L185-L198
[dark-skill]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterSkillConfig.json#L87966-L88005
[blade-split]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Advanced/Avatar_Advanced_Ren_00_Ability.json#L605-L905
[blade-config]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Avatar/Advanced/Avatar_Advanced_Ren_00_Config.json#L587-L593
[blade-rank]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarRankConfig.json#L4252-L4276
[blade-e1]: https://www.prydwen.gg/star-rail/characters/blade
[dark-tutorial]: https://hsr.gachabase.net/tutorials/battle/2234/corrosion/release/4.3.0/15245519?lang=en
[praetor]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Claymore_00_Ability.json
[offspring]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Eater_00_Ability.json
[giver]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Hearse_00_Ability.json
[nikador]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Nikadory_00_Ability.json
[spears]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_HearsePart_00_Ability.json
[yabuli]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Fallen_00_Ability.json
[bars]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Monster/Monster_W5_Fallen_00_Config.json
[germs]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Witch_00_Ability.json

[elation-entry]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L1819-L1863
[elation-cc]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L461-L470
[shadow]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_XP_Elite02_01_Ability.json
[rebel]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Claymore_02_Ability.json
[rebel-block]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Claymore_02_Ability.json#L3540-L3743
[rebel-break]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Claymore_02_Ability.json#L3416-L3537
[rebel-welt]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Advanced/Avatar_Advanced_Welt_00_Ability.json#L1306-L1331
[rebel-confine]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalModifier/GlobalModifier_Common_Specific.json#L3334-L3349
[rebel-retry]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Claymore_02_Ability.json#L2394-L2502
[rebel-restore]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Claymore_02_Ability.json#L3303-L3384
[rebel-double]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalModifier/GlobalModifier_Common_Specific.json#L682-L750
[rebel-decisions]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAI/Monster_W4_Claymore_02_AI.json#L154-L345
[pre-action]: https://wiki.biligame.com/sr/%E6%88%98%E6%96%97%E6%9C%BA%E5%88%B6#%E6%88%98%E6%96%97%E5%9B%9E%E5%90%88
[turn-duration]: https://game.xiaomi.com/viewpoint/1414251050_1686053246422_253
[barrier]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Fallen_00_Ability.json#L6810-L7465
[mem]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Servant/Servant_PlayerBoyServant_30_Ability.json#L2701-L2780
[aha]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json#L12100-L12190
[statuses]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterStatusConfig.json
[avatarbreak]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/AvatarBreakDamage.json
[gauges]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/GlobalConfig/GameCoreConstValue.json
[elation-trigger]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L1671-L1816
[elation-pause]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L1933-L2104
[rebel-ai]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAI/Monster_W4_Claymore_02_AI.json#L346-L567
[rage-end]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_Lycan_00_Ability.json#L2123-L2168
[sable]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_Lycan_00_Ability.json#L2749-L2844
[bleed]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalModifier/GlobalModifier_Common_Specific.json#L2151-L2410
[irate]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_LycanKing_00_Ability.json#L6450-L6535
[march-control]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Mar_7th_10_Ability.json#L5725-L5819
[tribbie-control]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Tribbie_00_Ability.json#L1474-L1655
[dahlia-control]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Constance_00_Ability.json#L3000-L3092
[fear-status]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/MonsterStatusConfig.json#L4350-L4391
[fear-listener]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_LycanMecha_00_Ability.json#L4685-L4937
[huohuo-cleanse]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Huohuo_00_Ability.json#L2524-L2610
[firewall-fear]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/GlobalSkill/Avatar_GlobalSkill_SilverWolf999_00_Ability.json#L160-L258
[shadow-confine]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_XP_Elite02_01_Ability.json#L1128-L1195
[confine-phase]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalModifier/GlobalModifier_Common_Specific.json#L3334-L3434
[fear]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W2_LycanMecha_00_Ability.json#L4350-L4937
[nemesis]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W3_Sam_01_Ability.json#L3342-L3413
[crit]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W3_Sam_01_Ability.json#L6811-L6930
[nogerms]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAI/Monster_W5_Fallen_00_AI.json#L244-L390
[onemore]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigGlobalModifier/GlobalModifier_Common_Specific.json#L682-L788
