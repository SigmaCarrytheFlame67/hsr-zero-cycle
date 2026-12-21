# HSR 0-Cycle Optimizer

**[Open the optimizer](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/)** · [Website controls](browser/GUIDE.md) · [Contribute](contributors.md) · [Clips and tests we need](docs/HELP_WANTED.md)

Choose a team and edit its investment. The optimizer searches for a rotation from scratch, shows the inputs and tests them on fresh rolls. The default site runs the combat engine and relic planner locally in **Rust compiled to WebAssembly**. No login or game client is required.

## Try the 4.7 beta

Open the [Evanescia preset](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/). It starts at seed 1, finds a 0 AV plan on seed 21 and replays the same decisions on 500 fresh seeds. Expand **RNG & replay**. Choose **Test every hit** to see who needs to take the opener or [**Test damage rolls**](browser/GUIDE.md#change-one-crit-or-bounce) to change a crit or bounce and replay the result. To try real roll limits, switch **Fixed SPD** to **Tune SPD** and click **Run search**. **Generated builds** shows all 24 pieces.

| Encounter | Playable examples |
| --- | --- |
| Apocalyptic Shadow · King Pom-Pom IV | [Evanescia](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/), [Silver Wolf LV.999](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=silver-wolf), [Himeko Nova](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=nova), [Waveflair](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=waveflair). Evanescia defaults to strict 0 AV. The others search within 300 AV. |
| Memory of Chaos · Floor 12 · Survival of the Fittest | [Hoolay](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay) and [Yabuli](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=yabuli) |
| Memory of Chaos · Floor 12 · Echo of Darkness | [Swarm Nightmare](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=swarm-nightmare) and [Lance of Fury](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=lance-of-fury) |

**One roster, both rotations.** Open [Hoolay + Yabuli](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay&example=fourstar) or [Swarm Nightmare + Lance of Fury](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=swarm-nightmare&example=fourstar). The browser generates 48 relics, then searches both sides from scratch. The same eight characters keep their builds when they swap sides. See [Light Cones, eidolons and 40,000 test replays](solver/engine/teams/MOC.md#one-roster-for-both-rotations).

**Try a rare E0 clear.** [Hoolay with four different four-star cones](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay&example=e0) uses 35 useful rolls per character. [Change Sparxie’s rope](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay&example=e0-err) and see why [searching again matters](browser/GUIDE.md#test-a-rare-e0-clear).

[Build your own team](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=party) for King Pom-Pom or [Floor 12](solver/engine/party/MOC.md). Pick four of Archer, Rin Tohsaka, Tribbie, Sparkle, Dan Heng • Imbibitor Lunae, Pela, Huohuo, Tingyun, Ruan Mei, Welt, Cerydra, Seele, Gilgamesh, Saber, Acheron, Ashveil and [Dan Heng • Permansor Terrae](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=party&example=souldragon). The [17-character roster](solver/engine/party/) supports all 2,380 quartets in any order. Try [building four sets with SPD boots](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=party&example=boots) or [Gilgamesh and Saber on Lance of Fury](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=lance-of-fury&team=party). A long winning route can fail on every fresh trial. Expand **RNG & replay** to see the first missed input.

[Try Waveflair on Pom-Pom](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=waveflair). Choose **Plan by first hit → Try 32 searches**. The solver compares one fixed rotation with choosing a rotation when you see who gets hit. [See the controlled comparison](docs/OPENING_ROUTES.md), including a team where adapting lost more runs than it saved.

[Let the solver pick relic sets and a rotation](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?example=sets). The generated starting builds miss 0 AV on seeds 1–32. The search changes Yao Guang to Eagle, reaches 177 SPD and finds 0 AV on seed 14. Expand **Generated builds** and choose **Keep these sets** to try speed tuning on the result. [See the replay counts](docs/RELICS_WASM.md#team-search-example).

[Compare two rotations on the same seeds](browser/GUIDE.md#compare-two-plans). Under **RNG & replay**, save the first winner as A. Change the search goal to **Repeatable 0 AV** and run again. Check the first different input, then use **View A** and **View B** to replay a seed where only one plan wins.

Open **Compare investment → Test sets** on the default result to compare Pearl’s ten [relic combinations](docs/RELICS_WASM.md#character-set-lists) at the same roll budget. Open a row to see the pieces and replay that search.

[Try AV breakpoints on Yabuli](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=yabuli&example=pace). The solver compares legal builds around a turn cutoff. Click **Preview six pieces** to see what it starts with, then open **Generated builds** to see which one won. [How speed tuning works](docs/RELICS_WASM.md).

On Floor 12, open **Compare Floor 12 teams** to search the preset pairs or keep your team and find a compatible partner. **Open pair** loads both sides. For a quick second-side search, click **Run 12-2** below the first result. One side defaults to Himeko Nova, Welt, Remembrance Trailblazer and Tingyun. The other uses [Evanescia, Yao Guang, Aha and Pearl](solver/engine/pompom/MOC.md). You can also try [Silver Wolf, Himeko with March, or Waveflair](solver/engine/teams/MOC.md) on any side. Switch the team preset to compare them. The floor check requires eight distinct characters and both waves under 150 AV on each side. The two sides use independent searches. [Stage assumptions](docs/moc/STAGES_47.md) include barriers and enemy AI still under investigation.

**Inputs** gives the buttons to press. **All events** adds automatic actions. Select a step for stats. The [original rotation](docs/ORIGINAL_ROTATION.txt) follows [小风-QAQ’s recording](https://www.bilibili.com/video/BV1ThsT6aE5P/). The independent search can find a different route.

These results are candidates to test in game. Action priorities, targeting and some kit effects are inferred. A limited beam can miss a win. The [Advanced page](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/advanced.html) retains the wider Python roster, reference controls and exhaustive experiments. See [coverage](docs/CHARACTER_TODO.txt) and [the opening hit study](docs/SEARCH_CHECKS.md).

## Run the public site locally

Use stable Rust with rustup and Python 3.12. The first build downloads Rust dependencies, the Advanced runtime and character icons.

```sh
git clone https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle.git
cd hsr-zero-cycle
rustup target add wasm32-unknown-unknown
python -B browser/build.py
python -m http.server 8912 --bind 127.0.0.1 --directory browser/dist
```

Open [the local preview](http://127.0.0.1:8912/). On Windows, you can use `py -3.12` in place of `python`. For the native Python UI, run `python solver/web_ui.py --port 8790` and open [port 8790](http://127.0.0.1:8790/).

GitHub Pages publishes the tested build of `main`. [Sources and licenses](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/credits.html) links to the deployed commit. Submit changes against `main`.

## Find your way around

| Folder | Contents |
| --- | --- |
| [solver/engine/](solver/engine/) | Rust/Wasm workspace for simulation, search, verification and relic generation |
| [solver/](solver/) | Python reference engine, [character kits](solver/kits/API.md), encounters, relic search and tests |
| [solver/pompom_rs/](solver/pompom_rs/) | Standalone Rust search for Silver Wolf, Yao Guang, Sparxie and Pearl against King Pom-Pom. The beta uses the newer workspace above. |
| [browser/](browser/) | [Website build and deployment](browser/README.md), Web Worker and browser checks |
| [docs/](docs/) | [Implementation guide](docs/CONTRIBUTING.md), [action priority](docs/ACTION_PRIORITY.md), [replays](docs/replay/) and [Hoolay experiments](docs/moc/SEARCH.md) |
| [tools/](tools/) | Data checks, command-line replays and video analysis |
| [skills/](skills/) | [Optional combat log workflow](skills/hsr-combat-log/SKILL.md) |
| [archive/](archive/) | [Original standalone planner](archive/asat/), [Asat Pramad research](archive/asat/FULL.md) and [older encounter results](archive/asat/results/) |

## Reproduce a result

After building the site, run the following checks with Node.js 24 and Python 3.12. The first command exercises the exact Wasm artifact. The final commands reproduce the Python reference studies.

```sh
node browser/check-beta.cjs
cargo test --manifest-path solver/engine/Cargo.toml --workspace --release --locked
python -m unittest discover -s solver
python solver/zero_search.py --preset 1 --width 48 --seeds 32 --verify 500 --out ../search.json
python tools/check_candidate.py docs/replay/blind.json --verify 500
python tools/replay_showcase.py --out ../video-check
```

Compare the [search output](docs/replay/blind.json), [18 button presses](docs/replay/blind-inputs.txt) and [damage checks](docs/replay/checks.csv). The showcase replay uses one assignment of hidden rolls compatible with the recording. The independent search receives no recorded inputs.

For Hoolay, run `python tools/moc_solve.py --seed 186 --finish-assists --avoid-rage --compare`. You can [try the same route with two elite Energy rewards](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/moc.html?mode=plan186&seed=1326&elite=10). Compare the [showcase](docs/moc/README.md) with `python tools/moc_run.py --inputs` and check the equipment with `python tools/moc_gear.py`. See [the five routes](docs/moc/SEARCH.md), [stage data](docs/MOC_DATA.md) and [differences from the recording](docs/moc/REPLAY.md).
