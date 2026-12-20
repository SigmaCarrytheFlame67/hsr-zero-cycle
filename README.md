# HSR 0-Cycle Optimizer

**[Open the optimizer](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/)** · [Website controls](solver/README.md) · [Contribute](contributors.md) · [Clips and tests we need](docs/HELP_WANTED.md)

Pick a team, Light Cones and relics. The optimizer searches for a rotation from scratch, shows the winning inputs and replays them on fresh rolls. You can also search for speed builds with six legal relic pieces. The public site runs on your device without an account.

## Try a clear

| 4.7 encounter | What to try |
| --- | --- |
| [Apocalyptic Shadow · King Pom-Pom IV](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/) | Leave the fixed-speed Evanescia, Yao Guang, Aeon ★ Aha and Pearl preset selected. **Run search** starts at seed 1. **Try seed 21** jumps to a known winning seed. A 0 AV clear leaves all 2,000 AV. |
| [Memory of Chaos 12 · Hoolay](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/moc.html?mode=plan186) | Replay route 186 with Himeko • Nova, Welt, Remembrance Trailblazer and Tingyun. Each wave has its own 150 AV budget. This model covers the first side and one team. |

**Inputs only** shows the buttons to press. The default log also shows automatic actions. **Debug** adds the queue and random rolls. [Original rotation](docs/ORIGINAL_ROTATION.txt) follows [小风-QAQ’s recording](https://www.bilibili.com/video/BV1ThsT6aE5P/). The search can find a different route.

A simulated clear is a candidate to try in game. Some target choices, Light Cone triggers and simultaneous effects still need verification. A failed beam search can miss a win. See [character coverage](docs/CHARACTER_TODO.txt) and [why the opening hit matters](docs/SEARCH_CHECKS.md).

## Run the public site locally

Use Python 3.12. The first build downloads the browser runtime and icons.

```sh
git clone https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle.git
cd hsr-zero-cycle
python -B browser/build.py
python -m http.server 8912 --bind 127.0.0.1 --directory browser/dist
```

Open [the local preview](http://127.0.0.1:8912/). On Windows, you can use `py -3.12` in place of `python`. For the native Python UI, run `python solver/web_ui.py --port 8790` and open [port 8790](http://127.0.0.1:8790/).

GitHub Pages publishes the tested build of `main`. [Sources and licenses](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/credits.html) links to the deployed commit. Submit changes against `main`.

## Find your way around

| Folder | Contents |
| --- | --- |
| [solver/](solver/) | Python combat engine, [character kits](solver/kits/API.md), encounters, relic search and tests |
| [solver/pompom_rs/](solver/pompom_rs/) | Standalone Rust search for Silver Wolf, Yao Guang, Sparxie and Pearl against King Pom-Pom. The browser runs the Python engine through Pyodide. |
| [browser/](browser/) | [Website build and deployment](browser/README.md), Web Worker and browser checks |
| [docs/](docs/) | [Implementation guide](docs/CONTRIBUTING.md), [action priority](docs/ACTION_PRIORITY.md), [replays](docs/replay/) and [Hoolay experiments](docs/moc/SEARCH.md) |
| [tools/](tools/) | Data checks, command-line replays and video analysis |
| [skills/](skills/) | [Optional combat log workflow](skills/hsr-combat-log/SKILL.md) |
| [archive/](archive/) | [Original standalone planner](archive/asat/), [Asat Pramad research](archive/asat/FULL.md) and [older encounter results](archive/asat/results/) |

## Reproduce a result

```sh
python -m unittest discover -s solver
python solver/zero_search.py --preset 1 --width 48 --seeds 32 --verify 500 --out ../search.json
python tools/check_candidate.py docs/replay/blind.json --verify 500
python tools/replay_showcase.py --out ../video-check
```

Compare the [search output](docs/replay/blind.json), [18 button presses](docs/replay/blind-inputs.txt) and [damage checks](docs/replay/checks.csv). The showcase replay uses one assignment of hidden rolls compatible with the recording. The independent search receives no recorded inputs.

For Hoolay, run `python tools/moc_solve.py --seed 186 --finish-assists --avoid-rage --compare`. You can [try the same route with two elite Energy rewards](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/moc.html?mode=plan186&seed=1326&elite=10). Compare the [showcase](docs/moc/README.md) with `python tools/moc_run.py --inputs` and check the equipment with `python tools/moc_gear.py`. See [the five routes](docs/moc/SEARCH.md), [stage data](docs/MOC_DATA.md) and [differences from the recording](docs/moc/REPLAY.md).
