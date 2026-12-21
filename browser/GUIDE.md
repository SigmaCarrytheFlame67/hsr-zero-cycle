# Using the HSR 0-Cycle Optimizer

[Open the beta](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/) · [Report a mismatch](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/issues/new) · [Help build the simulator](../contributors.md)

The page starts a search when you open it. **Inputs** shows the buttons to press in order. **All events** also shows passes, attacks and automatic triggers. Click a row for its combat state.

## First experiment

1. Open [King Pom-Pom IV](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/). Keep the Evanescia team and **Strict 0 AV**. The search receives the four builds, encounter and simulated rolls. It has no list of player inputs.
2. The reference result is a simulated win on seed 21, with 18 player inputs and 2,000 AV remaining. The search tested seeds in order from 1. The same decisions clear 13 times on seeds 33–532.
3. Open **RNG & replay**. All 13 wins in this sample began with a hit on Yao Guang. Of the 500 natural openings, 137 hit her. That gives 13/137 among those runs. Each character has 25% modeled initial targeting probability here.
4. Choose Yao Guang and **Test hit**. With the first target forced across all 500 trials, the route clears 33 times. Other rolls still vary. These two measurements use different samples. Neither proves that no other opening can ever work.
5. Click a winning seed to inspect its replay. Try a losing seed to see where an input became unavailable. **Back to plan** restores the planning seed.

## Find the first failed input

Under **RNG & replay**, **Analyze 500 trials** checks the original sample. Each failed replay appears once at its first mismatch. A row names the next player input and gives an example seed. In the default 500 trials, 221 failed at input 4. Seed 35 had 170.886 of Yao Guang’s required 180 Energy. Another 142 found an extra Ultimate prompt before input 3. Click the seed to see the exact replay.

**Test next 10,000** starts after the original sample. The default plan clears 113 of seeds 533–10,532 using its exact prompts. The second count includes 34 additional wins. Each kept the original 18 player buttons and targets while skipping an unavailable pass. On seed 558, Evanescia already has to act before input 15. Open the adjusted replay to see its actual timeline. Click a seed under **Exact replays** to inspect a win from the additional block.

The second test only adjusts passes after a command is unavailable. It can wait through an extra legal prompt or drop a missing pass. It never substitutes another skill, Ultimate or target. Both counts include an earlier kill that makes remaining commands unnecessary. This measures one policy on the same rolls. The headline keeps the original exact replay rate. Use more seeds to study rare runs and expect the sample rates to move.

## Compare two plans

1. Open the [Auto sets example](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?example=sets). Expand **RNG & replay** and choose **Save as plan A**. The first winner uses seed 14.
2. Choose **Repeatable 0 AV** in **Search goal** and **Run search**. The seed 17 result becomes B. The optimizer sees the setup and starts again from battle entry. Saving A contributes no commands to the next search.
3. In **Compare two plans**, review the first different player input. A targets Fire Daybreak with Yao Guang’s Basic at #3. B targets Physical Daybreak. Expand the other differences to see #8, where the two routes queue Evanescia’s Ultimate on opposite sides of E1. These rows align by input number. An extra button can shift all later rows.
4. Click **Compare 500 seeds**. **Expand to 10,000** keeps the same first 500 and checks the result again. For this example A wins 66 times and B wins 232 times on seeds 60,661–70,660. Only A wins 57 times, only B wins 223 times and both win 9 times.
5. Pick **View A** or **View B** on the same row. On seed 61046, A finishes at 0 AV. B cannot pass before Yao Guang’s Basic at #15. **Back to both plans** restores the comparison.

You can also change a set, speed, Light Cone, eidolon or team between searches. When you open a successful alternative in **Compare investment**, the original winning result is A unless you already saved a plan. **Panel changes** compares displayed equipment and stats. Compare like-for-like stage settings when isolating one effect. The test holds both exact input streams fixed. Starting on the same seeds does not guarantee identical enemies, aggro or later random rolls. Each result is a simulation.

The tab keeps one saved plan per encounter. **Use current as A** replaces it. **Clear saved plan** drops that reference. Refreshing the page clears saved plans. The main result’s JSON download includes both setups and the tested winning seeds after comparison. **Share** links the active setup.

## Recover a stopped replay

1. On the [default plan](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/), open **RNG & replay**, type **558** in **Replay seed** and choose **Replay seed**. A pass before input 15 is unavailable.
2. Click **Continue here**. The first 14 buttons and 12 passes are locked. The solver searches from that exact battle state. On this seed, it finds a new 0 AV ending. Click **Jump to new ending** to see where to continue. Any pass already taken is marked at the divider.
3. Use **Back to miss** and **Replan up to 3 inputs earlier** to permit a change to one of the last three buttons. The solver first tries keeping everything before the most recent button. It stops at the first recovery. Earlier alternatives are available on ordinary misses. Changing a crit, bounce or incoming hit keeps that particular intervention locked.
4. **Back to plan** leaves the original search, configuration and trial results intact. **Share** copies the original setup. Download the result JSON to save the new ending, its seed, the previous plan and the locked decision count.

A recovery is specific to the simulated future of a single seed. For natural rolls the two fixed plans are also compared on the same separate block of 500 seeds. For example, [Waveflair](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=waveflair) can recover seed 33 at 112.648 AV after six inputs. On seeds 50,637–51,136 the original cleared 228 times and the new path cleared 13 times. Use **Plan by first hit** to test a choice based only on an observable opening. A search can miss a legal recovery.

## Change one enemy hit

Open **RNG & replay → Test every hit** on a winning King Pom-Pom search. Each row changes just one incoming single-target attack. Open a row to see each possible target, the original aggro odds, and the first missed input or winning AV. Choose **Miss** or **Win** to replay the change. **Adjusted** shows a second replay if changing only the passes keeps the same buttons and still wins. Choose **Back to plan** to return to that hit. **Share** copies the setup. Download the JSON to save your specific test.

On the default seed 21, only Yao Guang taking the opener preserves the exact clear. Hitting Evanescia adds a prompt before input 3. Hitting Aha or Pearl leaves Yao Guang at 170.886 of 180 Energy at input 4.

Try [Dan Heng PT and Archer](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=party&example=souldragon). In the 299.304 AV run on seed 4, Archer needs the first hit and Dan Heng needs the second. A different second target leaves Dan Heng at 133.150 of 135 Energy. At hit 3, Rin and Dan Heng keep the exact clear. The other two targets work if the player adjusts passes. Either of the last two hits can go to any ally when tested separately.

The simulation consumes the original random draw before changing a target. Later reactions, kills and prompts can change how many rolls occur. The percentage on a row sums the original target chances that worked for this single change. It is specific to that seed and path. Combining these percentages does not give the run’s odds. Use fresh trials to measure how often the whole plan works.

## Change one crit or bounce

On a winning **Evanescia** plan in any of the five encounters, open **RNG & replay → Test damage rolls**. The simulator replays the original seed and flips each uncertain crit separately. For a bounce it tries each other enemy in the target pool at that moment. Guaranteed crits and single-target bounces have no alternative. The count is per changed outcome. It gives more tests to a bounce with more targets. Use the fresh seed trials for a clear rate.

Expand an action, then click **Win** or **Miss**. The banner links to the changed event and, where available, the first defeat that changed in the two aligned timelines. **View changed roll** opens the damage details. **Back to plan** returns to the comparison. The compact **Inputs** view stays available throughout.

In the default Pom-Pom seed 21 run, 7 of 48 crit flips and 22 of 98 alternate bounce targets stopped the exact clear. To see why a non-crit can matter, open **P1 · Aha Elation Skill**, event 33, and change hit 2 on Physical Daybreak to a crit. The modeled hit goes from 34,714 to 129,573 damage. Physical Daybreak dies on hit 2 of the subsequent Aha Ultimate instead of hit 9. The bounce sequence changes. By phase 2 the pass just before input 15 is unavailable. Individual results describe this seed and the exact prompts. Multiple simultaneous changes can interact.

## Plan by first hit

1. Open [Waveflair on King Pom-Pom](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=waveflair). Keep **Natural RNG**.
2. Expand **Plan by first hit** and select **Try 32 searches**. The solver keeps the winning builds and stage buff. Each new search starts without any player commands. The original rotation also competes for selection.
3. Compare **Original rotation**, **Best fixed in training** and **Choose after the first hit**. The third strategy uses only the target of the first Soulmend Shears before the first input. If no target is visible at that point, it uses the best fixed route. Subsequent inputs and passes are fixed.
4. Pick **Gained** or **Lost** to open an example. Switch between the two plans on that seed. A stopped replay identifies the visible player input, including a missed pass where relevant. **Back to plan** restores the original run. Download the result JSON to keep all selected paths.

For Waveflair, 32 searches found a first-hit strategy that cleared 1,812 of 2,000 fresh trials within **300 AV**. The best fixed route cleared 1,081 of those trials. The [independent check](../docs/OPENING_ROUTES.md) also covers teams where adapting did worse. All counts are simulation results.

## Choose the fight

| Control | Effect |
| --- | --- |
| Apocalyptic Shadow | King Pom-Pom IV. Select the [Evanescia](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/), [Silver Wolf LV.999](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=silver-wolf), [Himeko Nova](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=nova) or [Waveflair](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=waveflair) lineup. |
| Memory of Chaos | Both 4.7 rotations, floor 12 only. Select a side. Each of its two waves must end before 150 AV. The wave change resets the clock. A boss HP bar change keeps the same clock. |
| Encounter or team preset | Choosing a new team loads its builds and starts a search. Returning to an encounter restores the latest result in this tab. Reset restores the selected team preset. |
| Stage buff | Go Banana, Magic Time, Empire of Wealth, or compare all three. The winning buff appears on the result. |
| Nemesis target | Chooses the ally marked in the Swarm Nightmare fight. |
| Showcase relics or alternate hands | Loads a complete MoC equipment variant. Check the four E/S labels and SPD before comparing runs. |
| Run search | Searches again with your edits. An old result is marked when your setup changes. |
| Stop search | Terminates the worker. It leaves the last finished result available. |

### Build a team from 17 characters

Open [Build a team](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=party) or select it under **Team preset**. It starts with Archer, Rin, Tribbie and Sparkle. Open any slot, pick a character and choose **Apply build**. Choosing a current teammate swaps their positions and builds. Initiator and forced-hit settings refer to positions. Check them again after reordering.

Choose **Load a sample lineup** for a new starting point. The [SPD boots example](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=party&example=boots) uses **Build relics**, 40 useful rolls per character, four starting lines and targets of 161, 161, 132 and 175 SPD. Check **Generated builds** for the actual speeds and individual roll tiers. The samples only choose characters, builds and search settings. The worker still starts at battle entry.

Try [Ashveil on Lance of Fury](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=lance-of-fury&team=party&example=ashveil) or [Acheron on Lance of Fury](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=lance-of-fury&team=party&example=acheron). With the sample builds and search budgets, each found a zero cycle that repeated just **once in 2,000 fresh trials**. Expand an input to see Slashed Dream, Crimson Knot, Bait, Charges and Gluttony where applicable. The three Rainblade targets appear in play order. **Explore all Rainblade targets** considers up to 125 combinations against five enemies. This can take much longer. Read the [kit notes](../solver/engine/party/STRIKERS.md) for the targeting rules and remaining assumptions.

Try [Dan Heng • Permansor Terrae against Hoolay](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay&team=party&example=souldragon) or [against Pom-Pom](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=party&example=souldragon). The E1 lineup includes Archer, Rin and Sparkle. Check [Souldragon and Bondmate assumptions](../solver/engine/party/SOULDRAGON.md) before using the result in-game. The fixed input sequences are sensitive to incoming hits and early kills.

Welt and Gilgamesh both have Dimension techniques. Open **Search settings** and use **Active Dimension** to choose one. Auto takes the first enabled Dimension in slot order. Swapping characters moves their technique and relic switches with them.

You can change Light Cones within the supported selection for each Path. The [Silver Wolf, Himeko with March and Waveflair teams](../solver/engine/teams/CONES.md) share 35 Light Cones with different choices per slot. The Evanescia team lets each member choose their signature or Mushy Shroomy's Adventures. In **Fixed SPD**, changing gear preserves the manual panel. In **Build relics**, the planner recomputes all six pieces. The [roster notes](../solver/engine/party/README.md) list incomplete equipment and ability models.

Long scripted repeats can be very rare. The default Archer opener needs Tribbie to take the first hit to queue her Ultimate. Use **Analyze** in **RNG & replay** to inspect failed trials. If you add a sustain or swap a damage dealer, a longer AV limit can help you see both phases.

### Try both sides of Floor 12

The same 17-character builder works on any side. Try [Lance of Fury with Gilgamesh and Saber](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=lance-of-fury&team=party). Check the displayed ranks. The custom Yabuli starter uses E6 Archer and E6 Rin and succeeds rarely. The ordinary Yabuli preset uses the Evanescia team.

Start on [Hoolay](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay) or [Swarm Nightmare](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=swarm-nightmare). Click **Run 12-2** below the result to search the other side of the same rotation. **View 12-1** switches back. Each side keeps its latest run in the tab.

| 4.7 rotation | 12-1 default | 12-2 default |
| --- | --- | --- |
| Survival of the Fittest | Hoolay · Himeko Nova, Welt, Remembrance Trailblazer, Tingyun | Yabuli · Evanescia, Yao Guang, Aha, Pearl |
| Echo of Darkness | Swarm Nightmare · Evanescia, Yao Guang, Aha, Pearl | Lance of Fury · Himeko Nova, Welt, Remembrance Trailblazer, Tingyun |

All five presets work against all [four encounters](../docs/moc/STAGES_47.md). **Floor 12 · 0 cycles** appears after both teams clear both waves with eight distinct characters. Each side has its own seed and verification count. We do not have a measured joint probability. Check that you have enough copies of the selected cones and relics to equip both parties.

Open **Compare Floor 12 teams** to try more combinations. **Keep this team** holds the current result and searches the compatible starters on the opposite side. **Compare all presets** starts over with six preset lineups on each side, including each side’s default custom party. It does not enumerate all possible quartets. Each new search plans on seeds 1–32. It ranks routes on seeds 33–160, then evaluates the selected route on seeds 161–2,160.

**Open pair** loads both sides. Check each lineup’s ranks, Light Cones and active passives. Switching to the other side keeps the pair. Two teams can pass the character check even if you only own one copy of a cone used on both sides. Search ranks pairs by the product of their two screening rates. Ties use the sum of those rates, fewer total eidolons and the slowest wave. Fresh counts are reported separately for each route. A successful floor means both sides have modeled clears, even if a rare route has zero fresh wins.

Try [Silver Wolf with Sparxie](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=yabuli&team=silver-wolf) against Yabuli and [Waveflair](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay&team=waveflair) against Hoolay for a second pairing. The [new preset notes](../solver/engine/teams/MOC.md) include investments and partial results. Himeko Nova with March 7th and Himeko Nova with Welt share Himeko and Tingyun, so they cannot form a pair.

[The Evanescia team](../solver/engine/pompom/MOC.md) deals full Elation damage to Yabuli’s barrier. Ordinary damage is reduced there. The Himeko Nova team can fall short of the second bar. The shield, enemy AI and several action priorities remain experimental. Share copies both setups when there’s a valid pair. On a shared link, press the other side’s Run button to search it too.

### Test a rare E0 clear

Open [Hoolay with an ATK rope](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay&example=e0). Silver Wolf LV.999, Yao Guang, Sparxie and Pearl are all E0 with four different four-star Light Cones at S5. Each has 35 useful rolls. This example covers 12-1 only.

1. Under **RNG & replay**, click **Save as plan A**.
2. Edit Sparxie. Under **Main stats**, set **Rope** to **Energy Regen**. Select **Apply build** and run the search again. The [Energy Regen setup](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay&example=e0-err) also works as a standalone example. Keep the original tab open for the comparison.
3. In **Compare two plans**, choose **Compare 500 seeds** and **Expand to 10,000**. On seeds 62,145–72,144, A won 8 times and B won 22 times. They shared no winning seed.
4. Open **View A** or **View B** for the same seed. Seed 63,340 worked only with A. Seed 62,203 worked only with B.

The first search picked seed 14 and finished at 142.857 and 148.356 AV. The second picked seed 11 and finished at 142.857 and 149.260 AV. A separate [worker test](check-four-star.cjs) kept the original inputs after changing the rope. That combination won only twice in the same 10,000 replays. The new plan matters here. A opens with Yao Guang Skill, Pearl Enhanced Basic and Silver Wolf Skill. B opens with Yao Guang Basic, Pearl Skill and Yao Guang Ultimate.

We then fixed both plans and tested a separate 100,000 seeds from 400,001 to 500,000. Each cell below counts wins on the same seed numbers. Read across a row to see what happens when you change the inputs and keep the gear.

| Sparxie’s rope | Follow A | Follow B |
|---|---:|---:|
| ATK | 90 | 1 |
| Energy Regen | 10 | 215 |

The most common first failure on A was insufficient Energy for Sparxie’s Ultimate at input 12, with 4,216 failures in this group. A sample stopped at 150/160. On B, 7,452 trials stopped at Yao Guang’s Ultimate at input 3, with a sample at 177.108/180. These counts include the first failure on each seed only. They estimate strict playback in this model and do not measure what an adapting player can do.

### Clear both rotations with one roster

Open [Hoolay + Yabuli](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=hoolay&example=fourstar) or [Swarm Nightmare + Lance of Fury](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=swarm-nightmare&example=fourstar). From any Floor 12 result, **Compare Floor 12 teams → Try four-star cones** replaces both sides with the example. Give the two searches a few seconds. **View 12-2** switches to the second team's steps and relics. The **Try** button with the other two boss names searches the next rotation with the same eight builds.

Each character gets 35 useful rolls. Waveflair E2 and Silver Wolf LV.999 E2 use two copies of Today’s Good Luck at S3 and S4 respectively. Yao Guang E1 and Pearl E1 each need an S5 Mushy Shroomy’s Adventures. All four remaining characters are E0. These are generated relics and assumed cone ranks. Check your inventory before trying a route.

The example searches 16 seeds per side and ranks on another 128. It checks each selected sequence on 2,000 more seeds. The [larger replay check](../solver/engine/teams/MOC.md#one-roster-for-both-rotations) shows how often those same buttons worked on another 10,000 seeds per fight.

## Builds and relics

For Himeko Nova with Welt, **Roll Imprisonment on Shadow attacks** uses the common Decaying Shadow script on Hoolay. Leave it off to reproduce the archived model. Silver Wolf’s protection begins after the first successful control. The original delay still applies. Castorice can rescue the team once across both waves. Aha’s off-team speed setting changes the neutral clock only when the stage supplies Punchline. See [account passive examples](../solver/engine/hoolay/GLOBALS.md).

**Compare all presets** and **Keep this team** carry over the active result’s off-team switches and elite Energy value to new searches. Characters in a team always supply their own modeled passives. Open **Setup & model notes** to check the switches used for a result.

Click a character to edit eidolons, the equipped Light Cone where available, its rank and exact SPD. Each preset starts with the listed equipment. Himeko Nova with Welt uses one of two equipment sets and supports a max-traces toggle. The other teams use max traces and offer four-piece and planar choices plus editable panel stats. Enter percentages in points, such as 70 for 70% CRIT Rate. Use decimal SPD where possible.

For a featured squad, expand **Additional stats** for Effect RES, Effect Hit Rate, Healing and Break Effect. Blank fields keep the preset assumptions. Fixed panels assume Broken Keel activates if Effect RES is omitted. Enter 29.99 to test a wearer just below the threshold or 30 for one who meets it. Generated builds always use their actual Effect RES.

| Build mode | How gear is handled |
| --- | --- |
| Fixed SPD | Manual out-of-combat stats. Keep them consistent with the character, cone, relics and traces you intend to test. A what-if panel can exceed what real pieces provide. |
| Build relics | Generate the nearest equippable six-piece build to the SPD target. Other numbers are preferences. |
| Auto sets | Rebuild at the same speed targets. Try the equipped sets, single-character switches, and up to eight combined changes. |
| Tune SPD | Test the baseline builds and neighboring ±0.1 SPD targets for each enabled slot. Duplicate builds are skipped. |
| Wide tuning | Also probe ±0.3 and ±2.3 SPD and pairs of opposing changes. This is a bounded search. |
| AV breakpoints | Set a turn number for each teammate and an AV cutoff. Compare the lowest eligible speed with alternatives that use fewer SPD rolls. |

### Search for sets and a rotation

Open [Auto sets on King Pom-Pom](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?example=sets). This starts with the same characters and investment as the fixed example. It rebuilds all four sets of six pieces. Open **Generated builds** and look for Yao Guang’s change from Diviner to Eagle. Expand her row for a breakdown of the 26 rolls that get her to 177 SPD.

- **Preview starting sets** shows the first candidate. The winning sets can differ.
- **Keep these sets** copies just the selected set IDs into your team and runs **Build relics** again. Choose **Tune SPD** or **Wide tuning** for a second search around those sets.
- Choose **Repeatable 0 AV** to rank all successful plans. The example checks 39 team builds on each of 32 seeds. It ranks successes on the next 128 seeds, then tests the best on 500 more.
- For quicker tests, turn off characters under **Relic options → Generate for**. Their original manual panels stay fixed. Use **Compare investment → Test sets** to see a row for each of one character’s options.

### Try a speed breakpoint

Open [Yabuli with AV breakpoints](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?stage=yabuli&example=pace). Choose **Preview six pieces** to see where the second turn lands. At constant speed, Evanescia acts twice in 149.925 AV at 133.4 SPD, while 133.3 takes 150.038 AV. The preview offers ATK boots with 11 SPD rolls. The search can also test SPD boots at 134.032 with zero SPD rolls.

* **Before AV** is a strict cutoff. A turn exactly at 150 misses the wave. Choose **Turns** separately for each character. Uncheck a character in **Relic options** to leave their build alone.
* **Eagle Ults** counts full 25% advances before the turn, only on builds with Eagle. Select **Also try Eagle** to compare set combinations. An Ultimate too close to the next turn can waste part of its advance.
* **SPD ±** is a flat speed estimate. **Include Vonwacq on entry** counts the opening 40% advance for a wearer reaching 120 SPD. Turn it off to estimate the next wave without that opening.
* **Also test one speed below each cutoff** includes a slower neighbor. A buff, delay or advance can change the actual order. The next search still simulates the timing from battle entry.

Check **Generated builds** for the winning pieces. This example cleared both waves using four SPD boots with zero speed substats and won 633 of 2,000 fresh trials. A zero-AV Pom-Pom run relies on special actions and advances, so use the original preset for that benchmark.

**Useful rolls per unit** is the budget for stats valued by that character. The rest are filler. **Starting lines** controls upgrade capacity. **Relic options** lets you lock roll tiers, leave selected slots on manual panels and try Eagle. Edit a character to lock body, feet, sphere and rope mains. **Preview six pieces** shows the nearest builds before tuning. **Generated builds** in the results shows the exact pieces used in the displayed replay.

A four-line piece has at most six rolls on any one substat. A three-line piece has at most five. SPD boots cannot also roll SPD as a substat. The [relic planner](../docs/RELICS_WASM.md) rebuilds the stats after each change. It does not check account ownership or claim every attainable combination was tried.

## Compare investment

Open **Compare investment** under the result. Each row is a new search with the original planning range, stage settings and Light Cones. Use **Open** to load a row, inspect the rotation or share its setup. **Back to comparison** restores the original result. You can stop a comparison and keep the rows that finished.

- **Test sets** compares one character’s selected relic and planar pair with their [shortlist](../solver/engine/preferred_sets.json). Even the current pair gets six newly generated pieces. Start from **Fixed SPD** to keep all three teammates fixed. Otherwise, teammates marked for tuning also rebuild once at their requested SPD. Main stat locks, the roll cap and the Light Cones stay in place. The comparison turns off extra Eagle substitutions.
- **Try fewer eidolons** leaves the selected equipment mode unchanged. It counts eidolons across the four slots. The count says nothing about the number of pulls spent. Large grids try single-rank changes first, then lower totals. **Test next** continues the grid.
- **Test roll budgets** rebuilds the selected characters at a shared useful-roll cap. A fixed panel switches to **Tune SPD** for this experiment. The first batch steps down by five and includes zero. The remaining batches test the gaps. A lower cap can lead to a better turn order.
- A miss is limited to the tested beam, seeds and settings. Results include planning wins with zero exact repeats. Even testing every rank or budget only covers the current build strategy.

For example, select **Pearl → Test sets** on the default Evanescia result. That tests ten pairs. Only Dreamlit Actor with Broken Keel finds 0 AV in the first 32 seeds. Open that row to inspect Pearl’s 165.972 SPD build. The seed 21 route repeats on 13/500 fresh seeds. A blank result for another set means this search missed a clear.

Try the default Evanescia setup. The 35-roll row clears at 0 AV on seed 27. The generated speeds are 111, 176.992, 138 and 165.972. That route repeats on 0/500 seeds 33–532 and 7/10,000 seeds 533–10,532. Use **Test next 10,000** and replay seed 1348. The original fixed panels have no successful lower eidolon total in the 11 alternatives on seeds 1–32.

## Search settings

- **Strict 0 AV** ends at the first replayable win before the clock moves. **First 0-cycle clear** does the same for MoC's two wave deadlines.
- **Lowest AV** compares winning paths within the chosen budget. **Most repeatable** ranks winning paths by wins on a common 128-seed sample, then by AV. The final evaluation starts after all reserved planning and ranking seeds. A zero count on the final sample can occur for rare wins.
- **First seed** starts the simulated RNG sequence. **Planning seeds** sets how many consecutive seeds may be explored. **Beam width** limits simultaneous paths. Higher limits cost time and can uncover a new route. They do not guarantee an optimum.
- **Fresh trials** replays the selected path on up to 10,000 new seeds. A run stops at an illegal input. The verifier never inserts a more convenient action. Earlier victory also counts.
- **First enemy hit** pins the first single target before planning. With a pin, the rate is conditional. **Initiator**, **Techniques**, **Active Dimension** and **Global passives** set battle entry. A character already in the lineup supplies their own global effect. Only one Dimension can be active.
- **Explore more target combinations** widens the choice of Himeko targeting masks or Sparxie clicks. **Base Energy per elite defeat**, **Use remaining assists**, **Max traces** and **Avoid Moon Rage** expose assumptions specific to the MoC model. Turning off avoidance can reach attack branches that still need modeling.

## Follow and share

**Queue Ultimate** means press during the indicated input window. The action resolves later. An instruction to **hold** counts earlier offered Ultimate windows to pass. Check **All events** to locate the exact prompt. For Evanescia, expanding a resolving Ultimate shows held and effective Certified Banger, the enhancement and any overflow refund.

Open a queued Ultimate and follow the link to its resolution. In the Evanescia preset, expand **damage entries** to see each target, CRIT result, HP lost and the factors behind that hit. The first Ultimate in the default clear has six bounces. Four land on immune targets. A blocked hit is listed separately because it never rolled for a CRIT. The same event shows Energy transactions, **Action values** and **Enemy state** where available. A queued action or extra turn can take priority over the shortest displayed AV.

**Copy** copies the visible rotation. **Share** copies a link to the setup, which runs a new search. The download button saves a JSON report with the setup, seed, decisions, events and evaluation. Include it with the earliest disagreement and a timestamp when filing a bug. The game backend is private. This simulator can be internally consistent and still predict an incorrect in-game event.

[Advanced](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/advanced.html) retains the [broader Python roster, exhaustive experiments and legacy controls](../solver/README.md). The [recorded Pom-Pom inputs](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/original.html) and [Hoolay playback](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/moc.html?mode=plan186) are separate from the beta's blind searches.
