# Can the seed 21 clear be repeated?

**The simulator found a 0 AV candidate on seed 21.** [18 button presses](replay/blind-inputs.txt) · [Build, 34 decisions including passes, and full log](replay/blind.json) · [Original showcase](ORIGINAL_ROTATION.txt)

This route diverges from the video. Its second phase uses Pearl's Ultimate on Aha, who selects Evanescia on both the extra and regular turns. After Evanescia's regular Skill, hold through the first Pommy request and the intervening E1 request. Queue her Ultimate at the **second** Pommy prompt. Firing on the first prompt loses the example.

**Watch the cue on the selected seed.** When a strict replay keeps exactly the same number of passes, the same input can land in a different window. On fresh seed 48, Master Fox fires before the first Pommy prompt. Let both Pommy attacks resolve, press Evanescia's Ultimate, then use it again immediately. On 21 and 66, press between attacks as above. The website's Inputs only view distinguishes these cases. Match windows follows the selected timing policy instead of counting all passes.

## Test one roll at a time

The original planning range was 1–32. We found the route on 21 without supplying a rotation. Repeating literally on seeds 33–532 yielded 13/500. We used seeds 533–3,532 to diagnose repeated prompts, then evaluated both policies on a separate 10,000 seeds, 3,533–13,532. The policies share those seeds. None of the measured percentages are a guarantee about the game.

| Opening experiment | [Exact inputs](replay/validation.json) | [Match windows](replay/validation-window.json) |
| --- | ---: | ---: |
| Natural targets | 125 / 10,000 | 131 / 10,000 |
| Force Evanescia | 0 / 10,000 | 0 / 10,000 |
| Force Yao Guang | 469 / 10,000 | 520 / 10,000 |
| Force Aha | 0 / 10,000 | 0 / 10,000 |
| Force Pearl | 0 / 10,000 | 0 / 10,000 |

Each forced row reruns the same seed range with the first target overridden after its random draw. The success rate is conditional on that intervention. In the natural sample, Yao Guang received 2,513 opening hits. All 125 strict wins and all 131 window-matched wins were among those hits. We did not test enough to conclude that the small difference between the two policies persists in other samples.

**Why Yao Guang needs the hit here.** All four units have 100 aggro with these builds. Her modeled chance is 100 / 400 = 25%. Her Energy after the extra Basic would be 170.885610975. She needs 180 for the next input. The hit adds 10 × 1.244394015 = 12.44394015 before the cap. This is necessary for this opening and insufficient by itself. Other teams, builds and inputs can have different requirements. If Evanescia gets hit, an additional Ultimate window appears before Yao Guang's Basic, so a literal replay fails earlier. Passing that prompt still leaves Yao Guang short. See [the regression](../solver/test_verify_batch.py).

**Why the double Skill looks plausible.** The 4.7 [skill selector](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigCharacter/Avatar/Avatar_Nihilux_10_Config.json#L86-L112) targets an ally, excluding Aha and memosprites. The [Skill effect](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json#L505-L594) removes the existing mark, applies one to the selected target, then requests the follow-up while an enemy is alive. It does not check for a different prior target. On seed 21, both prompts have 5 SP. Wishpower changes from 9 before the first Skill to 10 before the second. A [recording of the second prompt](HELP_WANTED.md) could confirm that the client permits this.

## How to reproduce

```bash
python tools/check_candidate.py docs/replay/blind.json --verify 500
python tools/route_audit.py docs/replay/blind.json --first 3533 --trials 10000
python tools/route_audit.py docs/replay/blind.json --first 3533 --trials 10000 --window
python tools/stage_check.py
```

[Diagnostic sample with strict passes](replay/opening-audit.json) · [Diagnostic sample with matching windows](replay/window-audit.json)

A strict replay ends at the first unavailable action, target or pass. The window policy keeps the same actions and targets and can vary the number of declined Ultimate prompts. It distinguishes repeated chances to press the same Ultimate in the same context. An early KO counts even when later inputs become unnecessary.

## Where the time goes

First 0 AV tries independent seeds in parallel. Results are read in seed, buff and dimension order, so the fastest worker cannot displace an earlier clear. For the default team at width 48, one six-worker CLI run spent 12.78 seconds planning compared with 26.42 in the [saved serial run](replay/blind.json). All 21 trial action counts and all 34 decisions matched. These are individual measurements on one machine, excluding the cost of testing fresh seeds. A slower machine or rarer winning seed can take substantially longer.

```bash
python solver/zero_search.py --seeds 32 --width 48 --out trial.json
```

For one fixed team, buff, setup and seed, [batch verification](../solver/verify_batch.py) runs identical opening moves once. At the first choice that differs, the simulation clones all mutable state including the random generator. Distinct seeds and builds always start separately. The raw records include the AV result, wipe, first four target rolls and total number of single-target hits.

On one machine, 60 candidate routes × 20 unforced seeds took 22.48 seconds separately and 3.23 seconds together on one process. With Yao Guang pinned and 10 seeds they took 6.09 and 1.25 seconds. All 1,800 per-seed records agreed. These are verification times. The full cold search for 25 displayed rotations at width 48 with 300 verification seeds took 111.6 seconds in one run. The first 0 AV mode is quicker because it stops finding new candidates after the first win.

The search keeps demonstrated rare wins. A limited beam can miss solutions. The separate [exhaustive checker](../solver/exhaustive.py) replays an incumbent before using its AV as a bound and reports incomplete when it hits a limit with potentially better branches left. A proof is specific to the build, modeled action space, stage and seed.
