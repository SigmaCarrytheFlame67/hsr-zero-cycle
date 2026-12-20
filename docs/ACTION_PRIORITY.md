# Reconstructing action order

The [0:40 Yao Guang Basic](https://www.bilibili.com/video/BV1ThsT6aE5P/?t=40) is a useful example. Pearl's Ultimate has already given Yao Guang control when the temporary Punchline is added. That gain requests Aha's CRIT DMG boost. The current model finishes the active Basic and resolves the queued boost at the next boundary.

For this hit, Yao Guang has 45 Certified Banger. The model predicts roughly **6,386** displayed damage (one 6,082 hit and four Great Boon packets near 76). Granting the boost early predicts about **7,220** instead. The display supports the former order. It does not prove how every possible tie resolves. The [packet check](../tools/yao_audit.py) sums unrounded damage before comparing the UI.

## Evidence

All data links below refer to the same [release snapshot](https://github.com/DimbreathBot/TurnBasedGameData/tree/957e082a26122ad5a9f41d7b7746a363c7fcef25). It gives us configuration values and event callbacks. The native game dispatcher and some condition implementations remain unknown.

| Question | Evidence | Rule used in the simulator |
| --- | --- | --- |
| Which effects have priority? | [PriorityConfig](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/GlobalConfig/PriorityConfig.json#L29-L95) | Compare values within the same queue. Pending monster state changes (62) precede the self buff (85), then self attacks (95). Preserve request order for equal keys as a working assumption. |
| Can a queued effect interrupt the extra Basic? | [Pearl's extra-turn start](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Pearl_00_Ability.json#L8635-L8882) and [finish](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Pearl_00_Ability.json#L8927-L8979) | The +60 temporary Punchline and +30 Certified Banger occur inside the extra turn. Allow the current input to finish. |
| What requests the buff? | [Aha's Punchline listener](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json#L11852-L12038) and [buff effect](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Nihilux_10_Ability.json#L1565-L1670) | Positive Punchline gain reaching at least 40 requests the boost. Separate the request from its actual application. |
| Can Aha receive Evanescia's shared stacks? | [Transfer rule](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L4513-L4611), [participant table](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/ExcelOutput/ElationSkill.json), [Aha on BWIKI](https://wiki.biligame.com/sr/星神★阿哈) | Yes. Aha's participant number is 0, below Evanescia's 146. A separate last-cast rule places Aha at the end of the Instant. |
| How do an Instant and Fox interact? | [Stage Elation callback](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEvent/StageAbility_Elation.json#L2421-L2579), [Fox trigger](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_Evanescia_00_Ability.json#L6708-L6810) | Resolve one Instant as a group with its own Elation Skill order. Fox becoming ready does not permit an extra player action mid-group. |

The default priority 0 in `TurnInsertAction` and 85 in `TurnInsertAbility` cannot settle the first example by numeric comparison. The queues have different jobs. The [queue implementation](../solver/action_priority.py) records committed actions, end callbacks and eligible Ultimates separately. An Ultimate pressed early enough can precede a pending end callback. It cannot pass an already committed action. This is our reconstruction. Ties between newly ready actions, buffs and phase changes still need controlled recordings.

## The rejected seed 1 example

The old seed 1 log targeted Physical Daybreak with Yao Guang and Pearl with Aha. In the [recording](ORIGINAL_ROTATION.txt) those attacks target King Pom-Pom and Evanescia respectively. The old simulation also gave Evanescia a second regular action by saving advances while her first regular action was still waiting for input.

The [speed guide](https://hsr.keqingmains.com/misc/speed-guide/) explains gauge and AV. [Eagle timing observations](https://www.reddit.com/r/HonkaiStarRail/comments/1g4x2rp/) support testing the moment an action is committed. We currently use these rules.

1. A regular action prompt is at zero remaining gauge. Suspending it for an extra turn leaves that gauge at zero.
2. When the regular action is committed, reset the gauge to 10,000. An advance now reduces the next turn's remaining distance, clamped at zero.
3. In seed 1, Pearl's 30% and two Eagle procs occurred too early. One later Eagle proc left **7,500** gauge. The proposed follow-up turn was unavailable at 0 AV.
4. In the video, the [regular Skill at 2:01](https://www.bilibili.com/video/BV1ThsT6aE5P/?t=121) comes first. Pearl and three later Eagle procs give 30% + 3 × 25% = 105%. This allows the regular Skill at 3:01.

The exact Pearl interruption is a [requested A/B test](HELP_WANTED.md). The [negative regression](../solver/test_action_advance.py) preserves the discarded route. The [new search example](replay/blind.json) instead uses Pearl on Aha. It still needs a player to confirm consecutive Skills on Evanescia.

## Reproduce

The [10,000-seed audit](SEARCH_CHECKS.md) explains both the double Skill and the second Pommy input window. The [stage check](../tools/stage_check.py) verifies the target selector and mark replacement against the same release snapshot.

Run from the repository root with Python 3.12. The first two commands use the pinned public data. Pass `--offline PATH` to either with a previously downloaded snapshot.

```bash
python tools/inspect_priority.py
python tools/stage_check.py
python tools/yao_audit.py
python tools/replay_showcase.py --out ../video-check
python -m unittest discover -s solver -p "test_action_advance.py"
```

[Displayed damage](replay/checks.csv) · [Per-action ledger](replay/actions.csv) · [Individual packets](replay/packets.csv) · [Video decisions](replay/decisions.csv)

The reference replay uses one compatible combination of hidden stats, hits and crits. A display alone rarely identifies a unique combination. In particular, the final carry and exact rounding are open questions. Keep this experiment separate from the blind search and its independent sample.
