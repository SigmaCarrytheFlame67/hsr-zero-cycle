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

Use Himeko Nova, Welt, Remembrance Trailblazer and Tingyun in that order. Choose the [card gear and S5 cones](../../solver/engine/hoolay/defaults.json), max traces, width 24 and the default combat settings. Each row searches from entry without a saved rotation. The final column replays the resulting **unchanged inputs** on seeds 1001–1100. These counts measure a fixed plan under different simulated rolls. They do not establish an in-game success rate or a minimum investment.

| Stage key | Eidolons in team order | Search seed | First / second wave AV | Fresh clears |
| --- | --- | ---: | --- | ---: |
| `hoolay` | 0 / 4 / 6 / 6 | 16 | 147.688 / 149.847 | 0/100 |
| `swarm-nightmare` | 2 / 4 / 6 / 6 | 15 | 147.688 / 149.847 | 28/100 |
| `lance-of-fury` | 4 / 4 / 6 / 6 | 5 | 147.688 / 149.847 | 32/100 |
| `yabuli` | 6 / 6 / 6 / 6 | 1 | 147.688 / 150.000, incomplete | 0/100 |

The Hoolay sequence worked on its planning seed. Its failure on all 100 fresh rolls is a reason to test more seeds. Yabuli reached the second bar with 6,936,524 HP and 3,581,174 barrier left. This team has limited Elation damage. An incomplete search leaves open other builds, seeds and inputs.

An example [engine request](../../solver/engine/CONTRACT.md) for Swarm Nightmare follows.

```json
{
  "op": "search", "stage": "swarm-nightmare", "team": "nova-moc",
  "seed": 15, "width": 24, "gear": "card", "max_traces": true,
  "units": [{"eidolon": 2}, {"eidolon": 4}, {"eidolon": 6}, {"eidolon": 6}],
  "nemesis": 0, "verify": 100, "first": 1001
}
```

- For Swarm, choose `nemesis` from 0 to 3. The default 0 selects Himeko. Omit the key on all other stages.
- For `replay` or `verify`, copy the returned `path`, keep the stage and build settings and change `op`. Only Hoolay has saved plans and a showcase. See [party settings and search limits](RUST_HOOLAY.md).
- In the event log, `enemy_hp` is first-wave HP or the active boss bar. `hp` includes living adds. `barrier` is the current shield. `remaining` includes future bars and expected barriers, so shield damage counts as progress. `barrier_damage` is the net decrease between logged events. Turn on `trace` for individual hits and Energy changes.

## How the model works

The data comes from the pinned public [4.7 release](https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25). Each stat uses the [template][templates], [variant][variants], [level group 3][levels] and [elite group][elite]. HP scales by 375.4385 and then 6.5 for group 1036, 7.1 for Swarm or 7.4 for Lance. Speed scales by 1.32. Displayed Toughness is internal stance divided by three. DEF rounds to 1,150. The [skill rows][skills] give attack ratios and Energy on hit. The estimate for kills is 10 Energy for normal enemies, 15 for elites and 20 for bosses. Try `elite_energy: 10` to check sensitivity.

[Turbulence][turbulence] uses [event][events] 30149 for group 1036 (+5 Punchline per Ultimate) and 30150 for 1037 (+50% Basic ATK DMG). Their extra Aha turn and stored True DMG respectively fall at the next cycle, beyond the strict deadline. The shared engine schedules the natural Aha turn at 125 AV. Buff expiration, attack grouping, summon order, targeting and ties between interrupts are reconstructed. Where an unsupported branch would alter turn order, the stage can stop that candidate. These stops can reduce the number of routes found.

### Hoolay

See [stage evidence and assumptions](../MOC_DATA.md) and the [Rust implementation](../../solver/engine/hoolay/src/hoolay.rs). This side has its own Rebel and Shadow opening and summons Wolftroopers. Later attacks, including some Moon Rage, Fear and Bleed branches, stop at the first unsupported event. The default search avoids Moon Rage.

### Swarm Nightmare

[Stage code](../../solver/engine/stages/src/swarm.rs) · [Boss decisions][swarm-ai] · [Boss abilities][swarm] · [Sting abilities][stings] · [Enemy reference](https://hsr.fortoffans.com/monsters/3024030)

- The first wave models Rebel’s sweeps, Aha interruption and Dark Sun Gryphon’s Archers. An Archer death takes 12% of the Gryphon’s max HP. Later party Corrosion from Carol of Heat Death is unsupported.
- Gene Duplication summons four Juvenile Stings with initial gauge ratios 0.75, 1, 1.25 and 1.5. The boss gains 50% SPD. Event 20029 selects Nemesis. The chosen ally advances, gains 200% Break Effect and can crit the Stings. Their Wingflaps target Nemesis. Mortal Instinct starts at one and reaching five advances the boss.
- Each Sting death causes Wind damage and stacks 10% vulnerability for three turns. The last death ends Gene Duplication, Breaks the boss, delays it and adds 50% vulnerability. Corrosion stores up to 1% max HP per attack and 15% overall. The heal consumes up to 10%. Explosion scaling, the order of simultaneous deaths, Wind Shear duration and the Corrosion cap per attack need video checks.

### Lance of Fury

[Stage code](../../solver/engine/stages/src/lance.rs) · [Praetor][praetor] · [Offspring][offspring] · [Giver][giver] · [Nikador][nikador] · [Spears][spears] · [Enemy reference](https://hsr.fortoffans.com/monsters/4014020)

- War Armor starts at six stacks on the Praetor, three on Warriors and seven on Nikador. The model removes one stack per attack on each affected target. Cracking it removes the 10% reduction, delays the enemy, causes HP loss and restores Energy. Devour caps restorable HP at 50% and steals up to 1,000 base ATK. Six attacks, a Break or a kill free the victim. The rescuer can gain half the stolen ATK.
- Attack Nikador. The Giver is a linked actor with a shared bar. It follows alternating turns and assigns one spear to each avatar. Each takes +100% damage from its owner. Its destruction costs Nikador 13.5% max HP. Second-bar spears have 20% more HP. The model tracks Glory and Titanic Corpus.
- The timing of the link, the HP cap, ownership of summon hits and armor accounting need checking. A second Reverberation and later Imprisonment sequences stop the branch.

### Yabuli

[Stage code](../../solver/engine/stages/src/yabuli.rs) · [Phase config][bars] · [Boss abilities][yabuli] · [Seed Germs][germs] · [Enemy reference](https://hsr.fortoffans.com/monsters/5034010)

- The opening tracks Aquila and Oronyx marks, target locks and Meteoric Eagles. Overlapping marks that require Entanglement stop the branch.
- The second bar has **twice** the first bar’s HP. `PhaseMaxHPRatio` points through hash 1300048128 to `PassiveSkill01[5]` on skill 503401005. On each bar, crossing 70% queues a barrier after the attack. Until then a 30% HP floor applies. The barrier has 65% of that bar’s max HP, locks Toughness and reduces non-Elation damage by 75%. Shattering it removes up to 35% max HP, leaving at least 1 HP. Bar two adds 50% SPD during the barrier and a full-gauge delay on shatter.
- The ceremony uses event 20041 to summon Seed Germs on its own 100 SPD clock and on the phase change. Attacks on the boss advance them by 8% during the first bar. A Germ death removes 2% of the boss’s max HP from the barrier or exposed HP. Event 20062 runs at 66 or 40 SPD. Its first full tick falls after 150 AV.
- Outstanding checks include shield overflow, Mem’s True DMG against absorbed hits, Germ targeting, the Eye of Voracity sequence and enemy Effect Hit Rate against party Effect RES. Three Decay stacks would trigger Phantom Illusion and stop the simulation.

## Check a change

Run from the repository root. [The generator](../../tools/stages_data.py) checks all three additional stage IDs, 16 variants including summons, the Germ override, Yabuli’s second-bar binding and generated constants. Use `--offline path/to/TurnBasedGameData` with a checkout at the pinned revision. Add `--names path/to/TextMapEN.json` to verify English names. Use `--write` to update generated constants only after reviewing a source change. Hoolay has a [separate data check](../MOC_DATA.md).

```sh
python tools/stages_data.py
cargo test --release --manifest-path solver/engine/stages/Cargo.toml
rustup target add wasm32-unknown-unknown
node tools/wasm_tests.cjs --check-harness solver/engine/stages/Cargo.toml
```

[Mechanic tests](../../solver/engine/stages/src/tests.rs) cover transitions, linked actors, delays, target choice, shield rules and deaths. [Replay tests](../../solver/engine/stages/tests/replay.rs) run all four searches from entry, compare event logs and check seeded verification against individual replays. To report a mismatch, include the stage key, request, path, first differing event and a clip showing the action queue and resource bars.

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
[praetor]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Claymore_00_Ability.json
[offspring]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Eater_00_Ability.json
[giver]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Hearse_00_Ability.json
[nikador]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_Nikadory_00_Ability.json
[spears]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W4_HearsePart_00_Ability.json
[yabuli]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Fallen_00_Ability.json
[bars]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Monster/Monster_W5_Fallen_00_Config.json
[germs]: https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Monster/Monster_W5_Witch_00_Ability.json
