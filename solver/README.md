# Simulator controls

Use the [public optimizer](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/) or run the Python website from [the same source](../README.md) on `main`. To help with a character, encounter or discrepancy, see [the contributor guide](../contributors.md).

On the public site, **Try seed 21** resets the Evanescia team and starts a fresh search at the known example seed. **Reset preset** restores the original start at seed 1. Open **Search settings** for beam width and seed counts. Switch from **First 0 AV clear** to **Beam** for automatic SPD and **Preview six pieces**. The first calculation downloads the runtime. Closing the tab ends that search. [Open the public Hoolay page](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/moc.html).

## Run the example

From the repository root, run `python solver/web_ui.py --port 8790` with Python 3.12. Windows users can use `py -3.12` instead of `python`. The browser opens [the local page](http://127.0.0.1:8790/). Add `--no-browser` to open it manually. The running terminal hosts the website. Ctrl+C stops the server.

1. Press **Reset Evanescia 0 AV preset**. This sets King Pom-Pom IV, Go Banana, the four fixed panels, techniques, and the initial search settings.
2. Press **Run search** or Enter. The simulator searches for the inputs. The linked video log is a separate reference.
3. Look for **0 AV used · 2000 remaining** and a **VICTORY** line in the replay. A win at 1965.2 remaining spent 34.8 AV.
4. Choose **Hit #1 → Yao Guang** to rerun the same sample with the opening hit forced. Switch back to **Any** to see the unforced result.

| Slot | Character | Investment | Panel SPD | Light Cone |
| --- | --- | --- | ---: | --- |
| 1 | Evanescia | E1S1 | 111 | Until the Flowers Bloom Again |
| 2 | Yao Guang | E1S5 | 177 | Mushy Shroomy’s Adventures |
| 3 | Aeon ★ Aha | E2S5 | 138 | Mushy Shroomy’s Adventures |
| 4 | Pearl | E0S5 | 166 | Mushy Shroomy’s Adventures |

The demonstration uses the fixed panels from the reference build. The solver can choose a different sequence. **Original rotation** opens the timestamped inputs from the recording. **Video combat log** has the longer event list.

## Choose the fight

| Control | What it does |
| --- | --- |
| **Boss Encounter** | Selects a modeled encounter and its rules. The initial example is Apocalyptic Shadow, King Pom-Pom IV. |
| **AS Buff** | Locks a stage modifier. **Auto** tries the available choices. Go Banana affects Skills, Ultimates and Punchline. Magic Time depends on the number of Elation teammates. Empire of Wealth affects the first slot. |
| **Team Preset** | Loads a team, gear, stats and stage buff. Check entry and search settings if you have changed them. |
| **Reset Evanescia 0 AV preset** | Restores the demonstration and its search controls. Run the search again to replace an old result. |
| **Original rotation** | Opens the [short, timestamped video rotation](../docs/ORIGINAL_ROTATION.txt). |
| **Video combat log** | Opens the annotated King Pom-Pom recording log. It distinguishes observed events, queue indications and inferred events. |
| **MoC · Hoolay replay** | Opens a separate [two-wave search](../docs/moc/SEARCH.md) and [showcase replay](../docs/moc/REPLAY.md) with a fixed team. It leaves the Pom-Pom search settings alone. |

### Replay the Hoolay showcase

Open [the replay](http://127.0.0.1:8790/moc). Start with **Unforced clear**, then select **Try printed gloves**. The gear change swaps Trailblazer's and Tingyun's second turns. **Missed Ult** shows an Energy shortfall instead. **Showcase hypothesis** fixes some targets and tests a disputed phase change.

Click **Search printed gear** to find a different rotation for the end card. **Finish Assists and avoid Moon Rage** searches without interrupting a pending Assist or restart. It drops branches that enter Moon Rage. Playback still applies enemy mechanics. The opening Ult window before the free Skill remains available. To test a saved plan, choose **Replay route 186, 1, 16, 181 or 28** under Rotation and change **Seed**. Route 1 wins on seed 1284 and misses the first Trailblazer Ult on seed 2. Route 186 wins on seed 1326. Picking a saved route loads its planning seed and printed gear. You can then change them before replaying. Choose **Find a rotation** to plan again on any seed.

| Control | What it does |
| --- | --- |
| **Seed** | Repeats the simulated rolls under the same model and settings. The number has no relationship to an in-game account. |
| **Rotation** | Selects the recorded inputs, a fresh search or a saved plan. Search and saved plans always roll targets and use the normal phase reset. |
| **Search** | Tries new moves from the selected gear and seed, then replays the best line. A failed search can miss a valid rotation. |
| **Tingyun’s gloves** | Compares the end card against a legal piece inferred from combat. The exact combat equipment is unknown. |
| **Energy per elite kill** | Choose 15 base Energy (inferred) or 10 (alternate). The replay compares the same inputs under both settings. [Route 186 on seed 1326](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/moc.html?mode=plan186&seed=1326&elite=10) clears in both simulations. |
| **Targeting** | Rolls all targets, fixes enemy targets and wolf types, or also fixes both sets of Aha bounces. CRITs and other outcomes still roll. |
| **Phase change** | Resets Toughness normally or tests whether late hits can break Hoolay and keep the broken damage multiplier on his second bar. |
| **Replay** | Recomputes the inputs up to victory, timeout or the first unavailable action. Copy the page URL to share the settings with another local installation. |
| **Target rolls and summons** | Shows the chosen targets, wolf types and Aha bounces. |
| **Show automatic actions and enemies** | Adds the attacks that occur between button presses. A numbered row is a player input. Expand an action to see damage, Energy gained and remaining enemy HP, Toughness and AV. |

### Off-team passives

Check a box if you own the character outside the selected team. Characters in the party supply their own passive automatically. Enabling their box has no additional effect.

| Control | What it changes |
| --- | --- |
| **Castorice · Mooncocoon** | Enables the emergency rescue when an ally would fall. Healing or gaining a shield before expiry can save them. |
| **Silver Wolf LV.999 · Firewall** | The first qualifying enemy control effect of the wave triggers protection against subsequent control. The initiating effect still lands. |
| **Aeon ★ Aha · Instant SPD** | Changes the base SPD used for the Instant. Select 94 without the signature or 106 to 114 for S1 to S5. Off-team Aha does not grant the active kit. |

## Set each of the four slots

| Control | What to enter |
| --- | --- |
| **Enter** | Choose the one character who initiates combat. This radio button is separate from the Enter key that starts the search. |
| **Tech** | Enable the character's pre-combat Technique. Where multiple special dimensions conflict, the solver can try alternatives. |
| **Filter character** and **Character** | Narrow the list, then select a character form. A character marked **Unavailable** has no selectable kit. **Modeled** indicates simulation code exists. Coverage and validation differ by unit. |
| **Eidolon** | Choose E0 through E6. Level and traces are assumed maxed for that investment. |
| **Filter light cone**, **Light Cone** and **Superimp** | Select a cone and S1–S5. Use a matching Path for its passive. A trailing star after the Path marks dedicated passive logic. Check conditional effects before relying on them. |
| **Cavern Relic Set** and **Planar Ornament Set** | Select a four-piece cavern set and a two-piece planar. Check [coverage notes](../docs/CONTRIBUTING.md) when testing a conditional effect. |
| **SPD** | Enter pre-fight speed, including hidden decimals if known. Two characters both showing 167 in game can act in a different order. |
| **CR%**, **CD%**, **ATK**, **HP**, **DEF** | Use pre-combat panel values. Type 70.356 for 70.356% CRIT Rate. |
| **DMG%**, **ERR%** | Enter the applicable elemental damage bonus and total Energy Regeneration Rate. Base ERR is 100. A 19.4394% bonus alone means 119.4394. |

### Fixed and Auto SPD

**Fixed Panel SPD** keeps your entered panel. There is no inferred roll count for those units. **Auto** generates legal equipment for all four characters. **Custom** lets you choose Auto per slot. Select **Beam** or **Beam + Exhaustive proof** to enable speed search.

Open **Auto SPD and main stats** on an Auto slot to set a starting speed target or lock Feet, Body, Sphere and Rope mains. Auto uses the input panel as a preference. The resulting stats are recalculated together from actual pieces. A requested speed can move to the closest reachable value. The search can test alternatives around this starting point.

| Control | How it affects equipment |
| --- | --- |
| **Useful rolls per unit** | Caps the sum of listed useful substat rolls, including SPD. Counted stats depend on the build. Incidental lines remain on the pieces and contribute to the panel. |
| **Initial lines** | A +15 five-star relic starting with four lines has nine total rolls. A three-line start has eight. At +3 it unlocks the fourth line. |
| **SPD rolls** | Allows any legal mixture of 2.0, 2.3 and 2.6, or fixes every SPD roll at the selected value. |
| **Other useful rolls** | Sets the tier of non-SPD budgeted rolls. |
| **Preview six pieces** | Shows the starting allocation without running combat. Expand a character to inspect every main, substat, tier and roll count. Actual result tabs show their own equipment. |

**SPD boots add 25.032 SPD and cannot have a SPD substat.** With four starting lines, the other five pieces can hold six SPD rolls each. With three starting lines the cap is five each.

| Initial lines | SPD boots | Non-SPD boots | Total rolls across all stats |
| --- | ---: | ---: | ---: |
| Four | 30 SPD rolls | 36 SPD rolls | 54 |
| Three | 25 SPD rolls | 30 SPD rolls | 48 |

These are physical ceilings. Your useful-roll budget and other desired stats can leave fewer slots. The solver constructs possible pieces. It does not know your inventory or predict how long farming will take.

## Choose a search

| Control | What it means |
| --- | --- |
| **First 0 AV clear** | Searches the fixed build until the first legal win before time advances. It replays that planning seed, then checks a separate sample. |
| **Beam** | Searches for a zero-time candidate first, then explores other rotations and optional SPD changes. It ranks observed 0 AV wins first. Slower candidates are compared by consistency. The verification sample can include planning seeds. |
| **Beam + Exhaustive proof** | Tries to prove a best result on the chosen build for specific seeds. Each proof applies only to its modeled decisions, build, stage and seed. |
| **Beam Width** | How many candidate states survive a pruning step. A wider beam can find more options and costs more time. |
| **First seed** and **Seeds to search** | Define the planning range in First 0 AV mode. With 1 and 32, verification starts at seed 33 even if the first attempt wins. |
| **Verify Seeds** | Number of rolls used to check a route. More rolls improve the estimate and take longer. |
| **Verification timing** | **Exact inputs** repeats every recorded pass. **Match windows** keeps actions and targets while matching the type of Ultimate prompt. The two settings test different execution policies. |
| **Top Clears** | Number of result tabs to display in Beam modes. **Custom** accepts a specific count. The filter may retain a larger backup pool. |
| **Proof Seeds** | Number of individual RNG streams to examine, starting at seed 1. |
| **Proof Time/Seed** | Time budget in seconds for each proof. A timeout can leave a better route unexplored. |

**Run search** starts the job. **Pause** stops at a checkpoint. **Resume** continues it. **Stop** ends further search and keeps available candidates where possible. The filter has a separate Stop button. Live results can change during final verification.

### Testing record attempts

In **First 0 AV clear**, both planning and verification can use up to 10,000 seeds. Start small. Increase **Seeds to search** to look for a route. Increase **Verify Seeds** to measure how often the discovered inputs work on new rolls. These can take much longer than the default settings.

For an independent one-in-1,000 event, zero wins in 500 tries is about 61% likely. It takes 2,995 tries for a 95% chance of seeing it at least once. The formula is `1 − (1 − p)ⁿ`. This illustrates sampling noise. It does not establish the true odds of any particular route. A search can also miss possible actions because of pruning. Keep the planning replay even if verification has zero wins.

## Read the result

- **Best remaining AV** shows the best replay or the demonstrated planning clear. The larger the remaining AV, the faster the clear.
- **Clear rate** counts successful trials in the stated sample. Read the separate **at 0 AV** count to see how often the fastest outcome occurred.
- **Median remaining AV** includes unsuccessful trials. A route can have a 0 AV example and no median clear.
- **Stage buff**, **Panel SPD** and the expandable equipment details belong to the selected rotation.
- **Opening hit and 0 AV replays** compares opening targets and successful clears. In First 0 AV mode, base odds come from the planning opener. Choose one of the first 100 fresh winners to watch its timeline, or return to the planning seed. The move list stays compact. **Prompt 2** means to let the earlier matching window pass.
- **Ranked buttons** switch between rotations. Rank numbers refer to the displayed order, including after a filter. The replay header identifies the seed.
- The default replay shows actions in the order they resolve, including follow-ups, boss moves and breaks. **Inputs only** shows what to press and when. A queued Ultimate can resolve after an automatic action.
- **Debug** shows all decisions, skipped Ultimate prompts, queue events and rolls. **DIVERGENCE** marks the first input the simulator could not reproduce on that roll. A planning win with zero fresh wins is a rare or unconfirmed candidate.
- **RNG Hit Filter** forces the specified single-target hits. This is a conditional experiment. A clear that ends before a later pinned hit cannot demonstrate that later target. Beam can search for more compatible routes. First 0 AV rechecks its original route.
- **PROVEN** is an optimum for the stated model and seed. **NONE** requires exhausting that scope. **INCOMPLETE** means some possibilities remain. A missed beam search cannot rule out a clear.

If results look wrong, check the current preset, mode, entry character and hit filter. Share the first mismatch using [the report template](../docs/CONTRIBUTING.md#report-the-first-mismatch).
