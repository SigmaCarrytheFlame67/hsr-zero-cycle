# Contributing to the HSR 0-Cycle Optimizer

Can this team clear before the clock runs out? What speed does each character need, when should you press Ult, and which enemy hits can go to someone else?

We’re building a solver for those questions. The goal is to cover **Memory of Chaos, Apocalyptic Shadow, and Anomaly Arbitration every patch**. We’re starting with 4.7. A short clip, a calculation, or a test for one interaction can move a fight forward.

[Try the optimizer](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/) · [Open an issue](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/issues/new) · [Pick a test](docs/HELP_WANTED.md) · [Read the implementation guide](docs/CONTRIBUTING.md)

## Try it first

1. [Open the beta](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/). The search starts at seed 1 and reaches the Evanescia win on seed 21 without a recorded path.
2. Use **Inputs** to follow the rotation or **All events** to inspect automatic actions. Click an event to see its resources. **RNG & replay** shows the fresh verification results.
3. Select **Yao Guang** under **First enemy hit** in the results and click **Test hit**. Compare the same inputs with the opening target fixed. **Natural RNG** removes the pin.
4. If the simulation disagrees with a clip, download the JSON from the rotation toolbar. Share the earliest action that diverges, the patch and a link with a timestamp.

In the [4.7 reference build](docs/SEARCH_CHECKS.md), the route clears **13/500** fresh seeds with natural targeting and **33/500** when Yao Guang takes the opening hit. The second count measures what happens *given* that hit. The difference is worth investigating even if you never write code.

## What needs help

We don’t have access to the game’s combat backend. Public data gives us skill values and some trigger conditions. We infer the order of simultaneous events from recordings and controlled tests. Please tell us what you observed, how you tested it, and which parts are still a guess.

| Mode | What you can try today | A useful next contribution |
| --- | --- | --- |
| Memory of Chaos | [Both sides of both 4.7 floor 12 rotations](docs/moc/STAGES_47.md) with one party and two waves per side | Capture the sixth enemy attack and the first legal Ult window around Moon Rage. See [why an earlier route failed](docs/moc/SEARCH.md#why-route-9-was-rejected). |
| Apocalyptic Shadow | [King Pom-Pom IV](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/) with selectable buffs, fixed speeds and automatic relic builds | Check whether Pearl’s extra turn lets Aha select Evanescia twice in succession. Record both target menus and the SP cost. |
| Anomaly Arbitration | [An experimental Asat Pramad model](archive/asat/FULL.md) is available in the archive. The public site doesn’t offer this fight yet. | Map one phase with the AV of each move, its legal targets, the stage buff, and what changes at the HP gate. |

Each mode needs its own clock, scoring rule and wave transitions. The King Pom-Pom example spends **0 AV**. For the Hoolay example, each wave must finish **before 150 AV**.

## Working on the beta

The [Rust workspace](solver/engine) powers the main page. The [browser guide](browser/README.md) covers local builds, native tests and Wasm checks. The [Python simulator](solver/) is the reference for differential tests and still runs in Advanced. Reproduce an error with one small input, then add a test for the mechanic you change. If the reference is wrong too, document the evidence and update both engines.

- **Character kits** can start with a single passive, trigger or rank upgrade. Include the source coefficient and test the state immediately before and after the trigger.
- **Encounters** need enemy data, timings, phase changes, targeting and a replayable test. The [stage notes](docs/moc/STAGES_47.md) distinguish data from inferred timings.
- **Optimization** needs a blind search, independent replay and a disjoint evaluation sample. Try a changed investment or RNG branch as a second test.

## Your first contribution

**Players and theorycrafters** — Can you resolve [Yao Guang’s Basic at 0:40](https://www.bilibili.com/video/BV1ThsT6aE5P/?t=40)? Pearl grants her an extra turn. Temporary Punchline reaches the threshold for Aha’s CRIT DMG boost. Does that Basic already benefit? A short clip showing the buff icon, the damage and the next action would help test [the current interpretation](docs/ACTION_PRIORITY.md).

**Character developers** — Pick one effect from the [character list](docs/CHARACTER_TODO.txt). Trace when it becomes available, when it resolves, who owns the damage or Energy, and when it expires. Add a case where it triggers and one where it should stay inactive. If an Eidolon changes it, test both sides of the unlock. See [how to add a kit](docs/CONTRIBUTING.md#model-a-character).

**Encounter developers** — Start with a wave or a phase. Keep the scripted move order separate from target rolls. Check what a break, delay, kill or summon does to the next action. Two clips with the same opener and different targets are especially useful. See [the encounter checklist](docs/CONTRIBUTING.md#model-a-boss-or-stage).

**Relic and damage contributors** — Bring a reproducible build from Fribbels or another calculator. Match decimal SPD, active buffs, enemy DEF, resistance and Toughness. Compare a single hit with a known CRIT outcome first. For a bounce attack, include the target of each hit if visible. Expected damage across enemies can hide the exact kill that paid for an Ult.

## Reporting a mismatch

[Open a GitHub issue](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/issues/new). A timestamp and the first disagreement are enough to get started. Hide your UID and account details. Failed attempts are welcome.

```text
Patch, stage, side, wave, selected buff
Team order, Eidolons, Light Cones, SPD, ERR and relevant sets
Video and timestamp, or simulator settings, seed and pinned hits
Last action that matched
What happened next in the game
What the simulator did instead
What you could see just before it (Energy, SP, buffs, Toughness or AV)
```

## Local setup

Use Python 3.12 and Git. The core simulator uses the standard library. [Fork the repository](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/fork) and replace `YOUR-USERNAME` below.

```bash
git clone https://github.com/YOUR-USERNAME/hsr-zero-cycle.git
cd hsr-zero-cycle
git remote add upstream https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle.git
git fetch upstream main
git switch -c fix/extra-turn-order FETCH_HEAD
python solver/web_ui.py --port 8790
```

Open [the local optimizer](http://127.0.0.1:8790/) and try the [fixed-speed example](solver/README.md). On Windows, you can use `py -3.12` in place of `python`.

Working on the public website? The [browser build guide](browser/README.md) explains how to preview your changes with the same WebAssembly runtime visitors use.

## Pull requests

1. Check [open issues](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/issues). If you plan to model a full kit or stage, a comment helps others avoid duplicating your work.
2. Keep the change focused. Link the game version, data source or recording. Include the smallest example that failed before the change.
3. Run `python -m unittest discover -s solver`. For a quick timing check, run `python -m unittest discover -s solver -p "test_action_advance.py"`.
4. Push your branch to your fork. Open a pull request against **`SigmaCarrytheFlame67/hsr-zero-cycle` → `main`**. The owner reviews and merges updates to the live solver.

For search changes, keep the reference rotation out of planning. Save the winning inputs and seed, then replay them on fresh rolls. A one-in-a-thousand route still matters. Report its evidence and frequency separately. A failed beam search leaves other possibilities open.
