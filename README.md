# HSR 0-cycle solver

Can a team clear an encounter before the clock moves? This branch searches for legal combat inputs, replays the winning sequence and tests it on other random rolls. It also generates six-piece relic builds for speed tuning.

**[Open the optimizer](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/)** · [Website controls](solver/README.md) · [Start contributing](contributors.md) · [Open questions and clips we need](docs/HELP_WANTED.md)

Choose **Try seed 21** for the fixed-speed Evanescia example or **Run search** to start at seed 1. The browser runs the solver on your device. [Hoolay route 186](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/moc.html?mode=plan186) opens a separate two-wave replay. Both models are experimental.

See [the browser build](browser/README.md) to run the public version locally or test changes to the web interface.

## Run the fixed-speed example locally

Use Python 3.12. The local website and simulator use the standard library.

```bash
git clone --branch pompom-0av https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle.git
cd hsr-zero-cycle
python solver/web_ui.py --port 8790
```

On Windows, use `py -3.12` in place of `python`. Open [the local site](http://127.0.0.1:8790/) and press **Run search**. Leave the terminal running while using the site.

The example uses Evanescia, Yao Guang, Aeon ★ Aha and Pearl against **4.7 Apocalyptic Shadow, King Pom-Pom IV** with Go Banana. In this mode, 0 AV means all 2,000 AV remain. A Memory of Chaos zero-cycle uses a different time budget.

- **Inputs only** shows button presses. The default log includes automatic actions. **Debug** includes the queue and rolls.
- **Original rotation** shows [the recorded inputs](docs/ORIGINAL_ROTATION.txt) for [小风-QAQ's video](https://www.bilibili.com/video/BV1ThsT6aE5P/). The search can discover a different solution.
- A rare win counts. The example seed and the fresh verification sample answer different questions. Pinned targets change the experiment. An unsuccessful beam search leaves open the possibility of other clears.

## Check a result

For 4.7 Memory of Chaos 12, [search the printed Hoolay gear locally](http://127.0.0.1:8790/moc?mode=settle&gear=card&seed=186) or run `python tools/moc_solve.py --seed 186 --finish-assists --avoid-rage`. See [five routes found without supplying the video inputs](docs/moc/SEARCH.md). Route 186 repeated on 16 of 10,000 fresh seeds. This experimental solver covers one team and the first side. Each wave has a strict 150 AV clock.

To compare the [showcase](docs/moc/README.md), choose **Showcase inputs** or run `python tools/moc_run.py --inputs`. Changing one piece swaps two turns. See [how the simulation differs from the video](docs/moc/REPLAY.md). Run `python tools/moc_gear.py` to compare the 24 equipment pieces against the combat HUD. The [stage data](docs/MOC_DATA.md) and equipment can be tested independently.

The [opening hit experiment](docs/SEARCH_CHECKS.md) tests the same candidate on 10,000 more seeds under two input policies. It explains Yao Guang's Energy threshold, Aha's two Skills and the second Pommy prompt.

```bash
python -m unittest discover -s solver
python solver/zero_search.py --preset 1 --width 48 --seeds 32 --verify 500 --out ../search.json
python tools/check_candidate.py docs/replay/blind.json --verify 500
python tools/replay_showcase.py --out ../video-check
```

The search reads a team and a stage. Its [example result](docs/replay/blind.json) records the settings, decisions, seed and verification sample. See the [18 button presses](docs/replay/blind-inputs.txt) from that example. The [reference replay](tools/replay_showcase.py) uses known video inputs and one compatible assignment of hidden rolls. See [the displayed damage checks](docs/replay/checks.csv), [action priority](docs/ACTION_PRIORITY.md) and [Pommy's damage](docs/POMMY_PACKETS.md). The hidden rolls are not uniquely identified.

## Scope

The main team builder targets King Pom-Pom IV. The Hoolay page uses Himeko • Nova, Welt, Remembrance Trailblazer and Tingyun. The [4.7 catalog](solver/data/starrailres/MANIFEST.json) contains more entries than have dedicated combat logic. Read [character coverage](CHARACTER_TODO.txt) before interpreting a run. Some Light Cone triggers, enemy decisions and simultaneous effects still need in-game checks. A simulator win is a candidate to test in the client.

The Python code in [solver](solver/) is the active implementation. [Tools](tools/) contain release-data checks and video analysis. [The optional video workflow](skills/hsr-combat-log/SKILL.md) has separate dependencies. [The Rust prototype](solver/pompom_rs/), [older experiments](archive/) and [account examples](account/) have separate assumptions. The repository's [main branch](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/tree/main) contains a different solver. Target `pompom-0av` for pull requests about this site.
