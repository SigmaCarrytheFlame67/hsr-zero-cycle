# Help test the HSR 0-cycle solver

**A 15-second clip showing one disputed input is useful.** A failed attempt is useful too. Share a timestamp in an [issue](https://github.com/SigmaCarrytheFlame67/hsr-zero-cycle/issues/new) or use the [first mismatch template](../CONTRIBUTING.md#report-the-first-mismatch). Hide your UID and account details. The simulator runs locally. You can contribute without installing it.

## Record one interaction

| Question | What to try | What to keep on screen |
| --- | --- | --- |
| Can an advance during the current turn count toward the next one? | Give Evanescia 4pc Eagle. Wait for her normal action prompt. Ult with Pearl on Evanescia, take the extra Skill, then use Evanescia's Ult before the original Skill. Compare with pressing her Ult **after** the original Skill. | Action order with AV enabled, active character, skill buttons, next Evanescia AV and her in-combat SPD. Keep other advances and SPD changes out of both tests. |
| Can the same Emanator be selected twice? | In a four-Elation team, use Pearl's extra turn on Aha just before Aha's regular turn. Target Evanescia with both Aha Skills. | Targets available on both prompts, Wishpower, SP before and after each follow-up, and whether both attacks execute. |
| Which attack gets Aha's CRIT DMG buff? | Repeat [Yao Guang's extra Basic at 0:40](https://www.bilibili.com/video/BV1ThsT6aE5P/?t=40) while crossing 40 Punchline from Pearl's temporary gain. | Before and after Punchline, CRIT DMG or buff icon, each damage number and the target. |
| When does Certified Banger expire? | Use two regular Evanescia turns with a Pearl extra turn between them. Compare queuing the Ultimate during the second Skill with waiting for the next actor's prompt. | Held stacks before the Skill, during the queued Ultimate and at the next prompt. Include the Eidolon. |
| Which enemy kill pays Energy? | Kill a single Daybreak with a bounce or follow-up. Repeat with an enemy that refills its HP bar first. | Attacker and victim, Energy before and after, remaining enemies and Pommy charge. |
| Is there time for an Ult when Hoolay enters Moon Rage? | On his second bar, record enemy attacks five and six. Queue a damaging Ult during the sixth, then try one after the Moon Rage icon appears. See [the rejected route](moc/SEARCH.md#why-route-9-was-rejected). | Turn list, Bloodlust, Irate before and after the Ult, Toughness and next Hoolay action. |
| Does the first wolf kill pay 10 Energy? | Try [route 186, commands 22–26](moc/card-186.txt). Let the wolf hit Himeko. Record the kill on Welt's call to Nova. A run where the wolf lives helps isolate the reward. | Himeko's Energy before the wolf, before and after the Assist, her ERR, and which attack kills the wolf. The route predicts 141 without the kill and 150 with it. |
| Can Welt interrupt Himeko's own Assist? | Test [commands 7–9](moc/card-1.txt). Press Himeko's Assist, queue Welt's Ult before the Assist deals damage, then use Himeko's Ult after it lands. | Both Ult buttons, attack order and Decimation stacks. The model predicts 3 → 5 → 7 → 9. |
| Can Welt insert an Ult before Starblazer resumes? | End wave one partway through Himeko's Ult, then try Welt's Ult on entry. See [route 28](moc/SEARCH.md#two-quick-tests-for-players). | Remaining beams, input timing, free Skill and whether Welt's debuff appears before the resumed attack. |
| Can Hoolay break as his first bar reaches zero? | Finish his first bar with a multi-hit attack that still has enough Toughness damage left to break. Compare with a kill far from break. | [Between bars](moc/REPLAY.md#the-second-bar), keep the Weakness Break text, Toughness, debuffs and first damage number after the transition visible. |
| Does Mem get credit for Energy above the cap? | Compare an ally gaining 10 base Energy near full versus at least 20 Energy short. Avoid any simultaneous charge source. | The ally's precise Energy, ERR, Mem's charge before and after, and whether Mem was already full. |
| Is the equipment from the same attempt? | Capture the raw stats and pieces immediately before or after a recorded run. [Tingyun in this Hoolay clear](moc/README.md#the-end-card-puts-tingyun-ahead-of-trailblazer) is a useful example. | HP, SPD, DEF, hands, set effects and any speed buffs. The end card and combat HUD can disagree enough to swap turns. |

Please include the patch, mode, difficulty, buff, team order, Eidolons, Light Cones, relevant sets and any off-team passives. Use displayed stats when the decimals are unknown. Do not infer a precise input time from the start of an animation.

## Take a coding task

| Scope | Example change | A useful test |
| --- | --- | --- |
| One character | Check a skill's actual hit splits, target selection or an E4/E6 exception in [the kit list](../CHARACTER_TODO.txt). | A minimal reproduction at the Eidolon before and after the change. Verify the attack count as well as packet damage. |
| One boss | Document a move sequence or stage-specific enemy override. [Encounter checklist](../CONTRIBUTING.md#model-a-boss-or-stage) | Reproduce the opening at two different target rolls. Explain the first change to Energy, turn order or damage. |
| Search speed | Profile planning after [the shared replay change](SEARCH_CHECKS.md#where-the-time-goes). Check the cost of cloning kits and expanding Ultimate choices. | Compare every success, failure, target and seed with independent replay. Include elapsed time, CPU, sample size and cache state. |
| Reliability | Find a timing rule that changes the outcome. [Current model](ACTION_PRIORITY.md) | Save the failing seed and shortened inputs. A failed branch must stay failed if an invalid input would otherwise be skipped. |

Keep record potential and reliability separate. **One legal 0 AV replay is enough to retain a candidate.** Publish the example seed, any forced hits, the fresh sample size and its successes. A small sample with zero successes cannot rule out a rare clear. Simulated frequency is conditional on the model and input policy.

[Contribution guide](../CONTRIBUTING.md) · [Website controls](../solver/README.md) · [Original recording inputs](ORIGINAL_ROTATION.txt)
