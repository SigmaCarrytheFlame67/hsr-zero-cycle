# Player actions for the 300 AV King model

> **Historical experiment.** After a tie-order correction, the seed-17 regression test returned `INCOMPLETE`. Earlier successful traces and timing figures are preserved for comparison. See [the results index](results/README.md).

`party_actions.py` models the four E0 characters at level 80 with max traces, the listed S5/S1/S1/S1 cones and **Supreme Joy**. It generates actions from current resources. It has no action list, replay clock, HP thresholds from a video or damage measurements. The scheduler in `encounter.py` owns time and turn order. Enemy HP and phase changes live in `king.py`. See [HITS.md](HITS.md) for the per-hit model.

## Decisions

Each action is an actor index, a move name and a target. Indices 0 through 3 denote Silver Wolf Lv.999, Yao Guang, Pearl and Aeon Aha. The move is `basic`, `skill`, `eba` or `ult`. A target is an enemy slot for single-target attacks or an ally slot for Pearl's ultimate and Aha's skill. The remaining moves use −1. The host filters incapacitated units and controls waiting, queued actions, dice and interruptions.

At every decision the host can inspect `choices(s)`. It should call `perform(s, action)` only on a legal result. Call `start(s, i, extra)` and `end(s, i, extra)` once per ordinary or Pearl-granted turn. An ultimate can interrupt outside extra turns. Extra turns preserve the normal gauge and do not age the ordinary-turn timers. If all targets disappear during an enhanced attack, `resume(s)` continues the unfinished packets when enemies return. It can also deliver a deferred SP-triggered box.

The host supplies HP, defense, speed, ERR and target data. State fields added by the action model are numbers, flags and tuples so that a shallow copy isolates action effects. The random stream and event log are the host's responsibility.

## Resource model

* Entry starts with 3 SP, Yao Guang and Pearl at half energy, and Yao Guang's S1 adding 15 fixed energy. Her free technique applies her zone, gains 3 Punchline and regenerates 30 base energy. Pearl starts Deep Learning with two charges and 20 Certified Banger. The host chooses her initial archetype. SW's optional technique uses a 99-point attack and a guaranteed 3-Punchline bean (MazeSkill_Insert chooses Item03). Aha's opening technique grants a fixed 20-point Instant.
* [Yao Guang](https://hsr-build.com/characters/yao-guang) and [Pearl](https://hsr-build.com/characters/pearl) each need 180 energy. Action and hit energy scale with ERR. Fixed refunds bypass ERR. A Yao Guang basic or skill and a Pearl enhanced basic or skill each return 30 base. Each of their ults returns 5 base and each participating Elation Skill returns 5 base. Pearl's S1 adds 10 fixed energy per Instant. Her archetype's next ult after entry or after her ult restores 90 fixed energy once. The input ERR for Yao Guang includes her active cone's 12 percentage points.
* [Supreme Joy](https://www.hsrarchive.cc/endgame/aa/11/) adds 30 Punchline on each character's first ult. Attack credit goes to the encounter once per qualifying attack. Embedded boxes, extra damage and individual bounces do not grant separate credits. Independent SP-triggered boxes do.
* [Aeon Aha](https://www.prydwen.gg/star-rail/characters/aha) generates Wishpower from basic, skill, Elation Skill, designated ally turn starts, the first teammate heal after each ult and reaching 40 Punchline once per natural Instant interval. The model caps Wishpower at 10. Spending 8 advances the Instant by 20% and ascends the party for three natural Aha turns. Aha's S1 gives 10 Punchline on an eligible skill with one intervening turn. The skill costs 1 SP and its follow-up restores 1 SP.
* Fixed Instants preserve the regular Punchline pool. A natural Instant spends the pool and refreshes Aha's threshold trigger. Participants gain independent Certified Banger layers at the end, lasting two of their turns or three for Yao Guang. Pearl has a persistent pool, capped at 50 or 75. Each point can absorb up to 200 incoming damage. While ascended, 10% of consumed Punchline returns, SW gains 20% of her new Banger as MMR, Yao Guang's ult grants 12 fixed energy and 10 extra Punchline, and Pearl's extra turn retains 3 Banger and 6 Punchline. Fractional gains round down.
* [Silver Wolf](https://www.prydwen.gg/star-rail/characters/silver-wolf-lv-999) gains MMR from Punchline, her regular Elation Skill, the 20/40-point trace thresholds and entering Godmode. At 60 MMR she may ult, advancing herself by 100%. The model caps stored MMR at 300 or 420 during ascension. Completing three enhanced basics clears her MMR. Only a completed attack counts against those three uses.

## Random boxes and remaining uncertainties

The [release ability data](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Avatar/Avatar_SilverWolf999_00_Ability.json) include the `RollItemIndex` tasks and bounce loop. An eligible 1-SP spend starts with a guaranteed box. Each success multiplies the next chance by 0.2. A miss preserves the probability. SW's enhanced Elation Skill resets it. The three boxes inside each enhanced basic are guaranteed independently of this counter.

The modeled item weights start at 1 each. Apply the following multipliers, normalize, draw and carry 1% of the winning adjusted weight forward. The other two weights reset to 1.

| Item | Weight multiplier | Result |
| --- | --- | --- |
| Sword | 1 | 20% of the box's raw damage as True DMG to the highest-HP enemy |
| Bomb | 10 at 0–1 SP, 1 at 2–3, 0.1 at 4, 0.001 at 5 | Restore 2 SP up to 5 |
| Bean | 10 below 60 MMR, 1 below 120, 0.1 below cap, 0.001 at cap | Gain 3 Punchline |

The multipliers are transcribed from the release data. The initial weights, persistence between actions and exact order of simultaneous effects are model interpretations. The EBA loop uses 33, 33 and 34 bounces before the respective boxes and a separate final hit. A carry preserves remaining packets, extends SW's natural-turn buffs once and models each resumed segment as one new attack. This interpretation follows Skill11Succession being a chain action and the [stage script](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEventAbility_ChallengePeakBattle.json) listening for attacks by Elation characters. The release scripts and [character data](https://github.com/Mar-7th/StarRailRes/blob/03907e798b46f9eb109a1f882055cdf49ce3d374/index_new/en/character_skills.json) do not establish an exact server RNG sequence.

Debuff timers use one boss clock for all targets. Each [Dreamlit wearer](https://github.com/DimbreathBot/TurnBasedGameData/blob/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/Equip/Equip46.json) has separate timers for both effects under ReplaceByCaster. Those timers, Yao Guang’s RES PEN and Aha’s CRIT DMG age on each recipient’s ordinary turns. Yao Guang’s cone follows her own turns. Pearl's attack enhancement is a single pending proc per ally. For multi-target attacks the model approximates Great Boon's recipient with a current random target, or the primary slot for a blast. Repellency uses fractional pool points. These choices, the order of refunds and attack hooks, and timing around phase transitions can affect results. A successful model path still needs in-game verification.

Run `python -m unittest -v test_party_actions` for isolated action, resource, status, clone and continuation tests.
