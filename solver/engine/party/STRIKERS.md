# Acheron and Ashveil

Both kits can occupy any of the four party slots on King Pom-Pom or the [four Floor 12 sides](MOC.md). The preset panels come from the same 40-roll planner as the other party members. The simulator loads coefficients, major traces, rank parameters and S1–S5 values from the project’s pinned 4.7 data.

| Character | ID | Default | Light Cone | Sets | SPD |
| --- | --- | --- | --- | --- | --- |
| Acheron | 1308 | E2S1 | Along the Passing Shore | Scholar and Izumo | 140 |
| Ashveil | 1504 | E1S1 | The Finale of a Lie | Eagle and Salsotto | 145 |

## Reproduce a search

[Five search requests](examples/strikers.jsonl) are ready to run, one JSON object per line. Each leaves the rotation and incoming hits open. The table shows what the Rust beam search found on the specified planning seed. Every trial uses the default panel unless a rank is shown. No account passives were requested.

| Encounter | Ordered party | Seed / width | AV spent | Same inputs on next 100 seeds |
| --- | --- | --- | --- | --- |
| Lance of Fury | Ashveil, Archer, Rin, Sparkle | 1 / 12 | 61.245 + 104.513 | 0 |
| Lance of Fury | Archer E2, Rin E2, Sparkle E2, Acheron E1 | 3 / 20 | 104.513 + 137.817 | 0 |
| King Pom-Pom | Archer, Rin, Ashveil, Huohuo | 1 / 15 | 475.209 | 0 |
| King Pom-Pom | Archer, Rin, Acheron, Huohuo | 2 / 15 | 718.681 | 0 |
| Lance of Fury | Acheron, Ashveil, Tribbie, Sparkle, all E6 | 2 / 10 | 37.143 + 108.304 | 2 |

Each Lance of Fury wave has its own 150 AV clock. The two Pom-Pom runs use 500 and 800 AV budgets. The table shows clears in the model. A fixed sequence may fail as soon as an earlier crit changes a kill, a debuff lands differently, or an Ultimate prompt opens at another time. A zero in the last column gives no lower bound on how often a player could adapt and win.

## Acheron controls

The `energy` entry for Acheron holds Slashed Dream, with a cap of nine. The catalog identifies the resource in `resource`. Ordinary Energy gains, kill rewards and drains bypass that gauge. Breaking Pom-Pom explicitly fills it. If the break occurs inside the Ultimate, the refill resolves after the damage. `resources[slot]` includes Crimson Knot by enemy ID, overflow reserve and Thunder Core.

With the default `all_targets: false`, each Ultimate candidate picks the first enemy. Subsequent Rainblades favor higher Crimson Knot counts, then the boss and then debuff count, using the seeded RNG for ties. Set `all_targets: true` to explore all ordered triples when multiple enemies are available. Five enemies produce 125 choices per prompt. Both search modes use the same beam limits. A target that dies early falls back to the same selection rule. Read `rainblades` on the resolved Ultimate for the actual targets, expressed as ordinary negative enemy codes.

For a recorded path, a triple of zero-based enemy IDs a, b, c is encoded as `-1000 - 100*a - 10*b - c` when all are below ten. A late MoC summon can have a larger ID. In that case the engine uses `-1000000 - 1024*a - 32*b - c`. Preserve the original `all_targets` setting for replay.

## Ashveil controls

The kit records the Bait target, Charges, current and cumulative Gluttony, a pending Rancor and the E4 buff duration. A Skill into the current Bait refunds SP. Hitting Bait as an ally grants Ashveil fixed Energy even without a Charge. Rancor requires a Charge. Banquet checks Gluttony between groups of ten hits and can retarget after a kill.

## Cone timing and limits

- [Along the Passing Shore, Ability23024](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/EquipmemtAbility.json#L10671-L10836) applies a one-turn Mirage Fizzle mark and tracks the targets reached by this attack. At S1 the wearer gets 24% damage against its own mark and an additional 24% on Ultimate damage. The lock ends with the attack, while the mark lasts until the target’s turn ends.
- [The Finale of a Lie, Ability23056](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip41.json#L208-L607) grants Umbra Devourer on entry and refreshes before every fourth follow-up attack. At S1 this grants 40% wearer ATK and 20% enemy vulnerability for three turns. The model counts one attack per completed Rancor or Banquet and keeps the strongest active team vulnerability across duplicate wearers.
- The ordering between the first mark and its own hit, duplicate Umbra effects, first-turn duration rules and transfer of carried Crimson Knot on a new MoC wave are model assumptions. The MoC host puts the carried Dream count on one enemy selected from the new wave. A new HP bar within the same wave keeps existing live targets.
- Pom-Pom follows the Python reference for Ashveil’s enabled entry technique. MoC resolves his entry attack only when he is the designated starter. For a conservative setup, explicitly disable any additional attacking techniques in `use_tech`.

## Developer checks

Build the parity example per [README](README.md), then run `python party_parity.py --runner wasm --strikers --count 0`. This checks three quartets across 24 orders and seven Eidolon levels, alternating between both Rainblade modes. It also searches the five examples from scratch, replays all five in Rust, and compares both Pom-Pom paths against [the Python kits](../../kits/strikers.py) down to individual damage packets. Use `--runner both` to include a native build. The MoC host has Rust replay tests only. Agreement with Python establishes implementation parity and leaves game behavior to be checked against footage.
