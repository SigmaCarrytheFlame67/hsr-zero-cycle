# Contributing to the HSR 0-cycle solver

New here? [Try a search and pick a first contribution](contributors.md). This guide covers implementation details for kits, encounters and tests.

The goal is to answer a player's question. **With this team and investment, which builds and actions can clear the stage, and which rolls have to go our way?**

You can help with a single timestamp, a test case, a character kit, or an encounter. A failed run with known builds can tell us as much as a clear.

**Use the [simulator branch](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/tree/pompom-0av) for this guide.** `main` contains a separate implementation with a different history. For the website controls, see the [simulator guide](solver/README.md).

## Pick a starting point

See [the specific clips and tests we need](docs/HELP_WANTED.md). The [project overview](README.md) includes the fixed-speed example and both replay commands.

| I want to… | A useful first contribution |
| --- | --- |
| Check a video | Find the first action where the replay disagrees with the game. Include a timestamp and what changed. |
| Test a mechanic | Hold everything else fixed and compare two cases, such as E0 vs E1 or one hit on Yao Guang vs another teammate. |
| [Model a character](#model-a-character) | Implement one interaction with a test, or take a character from entry through E6. |
| [Model a boss or stage](#model-a-boss-or-stage) | Map the first wave, including the first forced action, the target rule and one phase trigger. |
| Improve the search | Supply a legal route the search misses. Include the build, settings, seed and input log. |
| Check relics | Find a generated piece that cannot exist, or a displayed stat that cannot be rebuilt from its rolls. |

Browse [open issues](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/issues) and the [character backlog](CHARACTER_TODO.txt). For a large addition, opening an issue with the character or stage name helps prevent duplicate work. A small fix can go straight to a pull request.

## Report the first mismatch

[Open an issue](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/issues/new) or paste this into a comment. Fill in what you know. A clip and a timestamp are enough to start. Crop account identifiers and personal information from screenshots.

```text
Patch, mode, stage, difficulty, side, wave or phase:
Stage buff and relevant account-wide effects:
Team in slot order, Eidolons and Light Cones with superimpositions:
Relic sets, main stats, pre-combat SPD and ERR:
Techniques and who entered combat:
Video link and timestamp or screenshots:
Last action where the game and sim agree:
First difference — what the game did:
What the simulator did:
Energy, SP, buffs, target and Toughness just before it:
If available — commit, seed, search settings, hit filter and input log:
What is still uncertain:
```

**Example.** Pearl grants Yao Guang an extra turn. Punchline crosses 40 as that turn begins. The current model lets Yao use Basic before Aha's queued CRIT DMG buff resolves. A clip showing the buff icon and damage immediately before and after the Basic would help distinguish the two orders. See the [event log](docs/BV1ThsT6aE5P.tsv) and [priority notes](docs/ACTION_PRIORITY.md).

Keep observations distinct from inferences. A damage total may fit more than one combination of bounces and CRITs. A simulator seed reproduces the simulator's random draws. It cannot identify a recording's hidden game seed.

## Set up a local copy

Use Python 3.12 and Git. The core simulator and its tests use the Python standard library. The optional video tools have [separate setup instructions](skills/hsr-combat-log/SKILL.md).

1. [Fork the repository](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/fork). Clear **Copy the main branch only** if GitHub offers it. The commands below also work when your fork contains only `main`.
2. Replace `YOUR-USERNAME` and choose a short branch name for your change.

```bash
git clone https://github.com/YOUR-USERNAME/hsr-zero-cycle.git
cd hsr-zero-cycle
git remote add upstream https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle.git
git fetch upstream pompom-0av
git switch -c fix/extra-turn-order FETCH_HEAD
python solver/web_ui.py --port 8790
```

On Windows, `py -3.12` can replace `python`. Open the URL printed by the server. Use a different port if 8790 is already running. Restart the server after changing Python code. The browser keeps its own copy of the page until you reload it.

## Model a character

### 1. Identify the exact form and version

Check [the registry](solver/kits/__init__.py), [the character catalog](solver/roster.py) and the release data before starting. Use the avatar ID for the intended form. Some characters have enhanced kits, separate memosprite skill IDs or alternative Trailblazer IDs.

Collect the Basic, Skill, Ultimate, Talent, Technique, major traces and E1–E6 effects. Include target rules, base Energy, fixed Energy, SP, Toughness, hit splits, durations, follow-ups and special resources. Link the source and game version for values and identify any timing you inferred from footage.

- [StarRailRes](solver/data/starrailres/MANIFEST.json) supplies indexed character, equipment and trace data.
- [Release scripts](https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25) can clarify hidden conditions and trigger order. Some fields are obfuscated. A script alone may leave dispatch order unresolved.
- [The HSR wiki](https://honkai-star-rail.fandom.com/wiki/Honkai:_Star_Rail_Wiki), [BWIKI](https://wiki.biligame.com/sr/) and [KQM's memosprite guide](https://hsr.keqingmains.com/misc/memosprite-mechanics/) help distinguish shared mechanics from character-specific exceptions.

### 2. Implement a kit

Use [`Kit`](solver/kits/base.py) and [the engine hooks](solver/kits/engine.py). Read [Pela or Sparkle](solver/kits/support.py) for a support, [Archer or Seele](solver/kits/strikers.py) for repeated actions and extra turns, or [the Remembrance kits](solver/kits/memory.py) for summons.

| Where | What belongs there |
| --- | --- |
| `setup`, `entry`, `after_entry` | Reset per-battle state. Check the Technique toggle, starter and applicable dimension. |
| `actions`, `ult_ready`, `ult_targets` | List legal inputs for the current resources and targets. Include the cases that should be unavailable. |
| `act`, `ult`, `elation` | Pay resources, apply effects and resolve attacks. Separate a cost from a refund. |
| `stats` | Return applicable modifiers. Reading stats must leave the battle unchanged. |
| `event`, `resolve` | Respond to turn boundaries, attacks, debuffs, kills and queued abilities. |
| `summon_turn`, `choices`, `choose_action` | Schedule independent actors and expose their playable choices where applicable. |

Use `self.p()`, `self.params()`, `self.trace()` and `self.rank()` for release values. [The data adapter](solver/skill_data.py) handles skill-level upgrades at the relevant Eidolons. Check E3 and E5 individually. E6 can change targeting, resource caps or the action itself.

Use `self.hit()` for damage packets and `self.finish()` at the real attack boundary. Five hits may count as one attack. Use the shared Energy, SP, healing, shield, delay and debuff helpers so teammates receive the same events. Keep mutable state on the correct battle branch. Store stable target codes across clones instead of holding pointers to enemy objects.

When adding a module, export its `KITS` map and add the IDs to `GROUPS` in [`solver/kits/__init__.py`](solver/kits/__init__.py). These entries make a kit selectable. A partial implementation can stay in a draft PR until its supported behavior is clear.

### 3. Check the kit in isolation and in a team

Start with [`make_sim`](solver/kits/testing.py) and an existing test such as [the support tests](solver/test_support.py). It isolates the unit from the scripted opening. Add a separate test using `UniversalSim` for entry timing or a real rotation.

- Check E0 and both sides of each behavior-changing Eidolon. Exercise E0 through E6 with legal inputs.
- Check exactly enough and just too little Energy or SP. Test energy overflow, kill credit and duration expiry when relevant.
- Confirm an effect fires once per intended hit, attack or turn. Include a case where it must stay inactive.
- For summons, check who is targetable, who owns the damage, how HP and Energy are shared, and what happens on dismissal.
- Exercise `settle → legal_actions → step`. Clone a battle, act on one branch and check that the sibling's counters and RNG stay unchanged.
- Record what remains uncertain in a short kit note. [Example](docs/KITS_MEMORY.md)

## Model a boss or stage

A stage contribution can start with a sourced encounter sheet. You can contribute that without implementing the whole fight.

### 1. Map the encounter

Copy this table into an issue or a file under `docs/`. Identify the patch, mode, stage ID, side, level and difficulty. Link a source for each row, including the relevant variant of a boss.

| Item | What to record |
| --- | --- |
| Clock and victory | Starting AV, exact cutoff, wave resets, phase transitions, defeat condition, chosen stage buff and helper actions |
| Enemies | IDs, spawn order and positions, HP, ATK, SPD, Toughness, weaknesses, RES, effect resistance, immunity and damage reduction |
| Script | Opening actions, normal sequence, conditional branches, forced inserts and cooldowns |
| Targets and RNG | Single, blast, AoE or bounce, target pool, taunt weights, forced targets, per-hit retargeting and crit eligibility |
| Resources | Energy on hit and defeat, who gets the credit, stage charges, shared resources and refunds |
| Transitions | Break, recovery, HP gates, summons, refills, death, wave carryover and queued actions that survive or disappear |

For each observed move, a compact log works well.

```text
video time | elapsed AV | wave/phase | actor | action | target(s) | HP/Toughness before → after | resource changes | source/confidence
```

Record the fixed part of the script separately from random targets. Compare multiple runs when possible. A fixed base SPD can still produce a different action time after slows, delays, breaks or a phase reset. **0 AV in Apocalyptic Shadow and a 0-cycle MoC clear have different deadlines.** Specify the actual stage clock.

### 2. Implement and test one transition at a time

The King Pom-Pom implementation is split across [encounter scheduling](solver/universal_sim.py), [boss and helper mechanics](solver/pommy.py), [Rangers](solver/rangers.py) and [action queues](solver/action_priority.py). See [the stage data checks](tools/stage_check.py) and [the boss tests](solver/test_pommy.py).

Keep encounter constants, enemy scripts and win conditions separate from reusable character logic. Implement the opening first, then one enemy turn, one break and one transition. Test the boundary immediately before, exactly at and just after a trigger. Cover a different target or missed hit as well as the successful case. Wire the encounter into the catalog, simulator selection and replay path together.

Use the simulation's RNG for rolls. A forced target is useful for testing one branch. Label its probability as conditional. A conditional success rate cannot be quoted as the chance of the same clear in an unforced run.

### 3. Validate against an independent run

1. Use the actual build, stage settings and observed inputs to check the replay. Compare the earliest mismatching event before investigating the final damage total.
2. For a blind solver test, provide the team, investment, builds and enemy script. Keep the winning inputs out of the search. Save its result and elapsed time before revealing the video rotation.
3. Test a second set of seeds or a different recording. Report any hints, pinned targets, unknown rolls, rounding and unresolved packet order.

A missed beam search leaves the result unresolved. Claims of impossibility require complete coverage of the stated choices and RNG assumptions. Avoid tuning multipliers to reproduce a single screenshot.

## Run checks and open a pull request

From the repository root, run the checks relevant to your change. The first command runs the core regression suite.

```bash
python -m unittest discover -s solver
python solver/test_clone.py
python tools/replay_showcase.py --out ../hsr-replay-check
python solver/zero_search.py --preset 1 --seed-start 1 --seeds 32 --width 48 --verify 100
```

The showcase replay uses recorded inputs. The last command searches for a rotation independently, then checks fresh seeds. The two checks answer different questions.

```bash
git status --short
git add -p
git commit -m "Preserve a pending turn across an inserted action"
git push -u origin HEAD
```

Use `git add path/to/new_file.py` for new files. Keep local caches, account exports, credentials, recordings and full game dumps out of commits. Credit the creator of any linked recording.

Open a pull request against **`SigmaCarrytheFlame67/hsr-zero-cycle` → `pompom-0av`**. Only the owner can update `main`. Include what changed, a source or reproduction, the tests you ran, and anything still uncertain. A small change with an example someone else can reproduce is welcome.
