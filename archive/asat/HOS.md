# Silver Wolf Lv.999 opening benchmark

This small Python 3.12+ benchmark searches the opening of [HoS's 4.7 normal AA King clear](https://www.youtube.com/watch?v=I097o7uXkRw&t=44s). It stops at Silver Wolf's first enhanced basic. The selected objective is a tactical proxy for the filmed burst. Later damage, SP, Wishpower, toughness, survival, summons and phase changes can favor a different opening.

Run in the directory containing these scripts. All inputs are local and the standard library suffices.

```console
python hos.py
python hos.py --target SW --pearl-e 0
python hos.py --pearl-e 2 --aha-e 1
python hos.py --no-threshold
python hos.py --speed 179.7 211.74 172.84 172.62
python hos_tune.py --full
python hos_gear.py
python -m unittest -v test_hos
```

## Objective and policy search

The first SW turn must be an enhanced basic after the purple add spawns at 10,000 / (115 × 1.32) ≈ 65.88 AV and by a configurable deadline of 72 AV. Require at least 120 modeled Hidden MMR, Yao Guang's RES PEN, Aha's ascension and the Emanator designation on SW. By default an ally must spend SP between the paired ultimates and SW's attack to trigger the guaranteed first box. `--no-box` relaxes that gate. No damage value or item type is assigned to the box.

The search commits to an opening before any enemy rolls. Aha opens with a basic or one of three skill targets. Yao Guang uses basic or skill and queues her ult. Pearl can hold her ult through this window or queue it immediately on Aha or Yao Guang. The extra action can use any of that character's modeled moves. This gives 4 × 2 × (1 + 4 + 2) = 56 opening policies. Targeting SW with this early Pearl ult would spend SW's first action before the add. The benchmark excludes late Pearl ults and separate SW and Aeon ult timings.

After the two boss attacks the suffix search can react to the now resolved delays. It can hold the paired ults or fire SW then Aeon at an ally turn start after spawn. Aha can change her skill target. Pearl can spend SP to trigger the box instead of using an enhanced basic. While waiting, a YG basic or Pearl enhanced basic dominates their skill for the tracked resources. This simplification ignores healing differences. A successful action advance is resolved behind the current ally's action. Exact priority ties are excluded. A branch assumes access to precise queue order, including sub-AV differences that may be difficult to read in play.

The score maximizes covered branches, then minimizes mean AV on the successful branches. `search(Build(), target=None)` returns all ranked policies. Use `solve(build, rolls, plan)` to inspect a single timeline and `search(..., merge=False)` to disable equivalent-delay grouping.

## What the numbers measure

The opening Ensemble and Farce hit all four. Mocked Gaze hits one. Each attacked target takes 5% or 10% delay. The nine binary rolls give 512 cases per Gaze target. Counting all 2,048 cases equally assumes independent fair rolls and uniform targeting. Use `--target SW` to condition on the target instead. These counts exclude every other source of randomness.

| Strategy or build | Successful branches out of 2,048 |
| --- | ---: |
| Film opening through Aha's bonus skill on Pearl, adaptive later actions | 180 |
| Change that bonus skill to SW | 204 |
| Reoptimize with SW −6.0 SPD | 640 |
| Reoptimize with SW +2.0 SPD | 144 |
| Reoptimize with SW +2.3 SPD | 48 |
| Pearl E2 with other characters at E0, same speeds | 0 |
| Pearl E2 with Aha E1, hold Pearl's ult | 144 |

On the baseline speeds all successes require Gaze to hit SW. Marking SW in advance lets Pearl spend SP after the spawn on some branches where SW would beat Aha's next natural action. On the filmed branch this loses one Wishpower from Pearl's turn start. That trade can matter in the second rotation. With Pearl E2, the immediate team pull makes SW act too early. Holding Pearl through this window with Aha E0 leaves too little modeled Wishpower before the paired ults. Other timings or a different objective could make E2 useful.

The larger edit to 179.7 SW SPD illustrates why trying several rolls at once matters. With 20% delay her natural turn moves from 64.620 to 66.778 AV. The latter leaves room for Aha at 66.620. This adds branches even when Gaze misses SW. Of 512 delay combinations per Gaze target, the winning prefix covers 384 on SW, 96 on YG, 80 on Pearl and 80 on Aha. The lower SPD costs SW Elation and changes later turn order. This is an opening experiment only.

`hos_tune.py` tests adding and subtracting a single 2.0, 2.3 or 2.6 SPD roll on each of the four characters, plus the baseline. It emits CSV to standard output. It compares the filmed and best baseline prefixes by default. Use `--full` for all 56 at every edit. Recompute full combat speeds after any other gear change. A roll removal presumes that particular roll exists. The sweep leaves offensive stats and sets fixed.

## Search a six-piece build

`python hos_gear.py` checks eight hypothetical loadouts in [sw_relics.json](sw_relics.json). Set `--relics` to your own pool of Ever-Glorious Magical Girl and Punklorde Stage Zero pieces. It keeps the other three profiles fixed. The two sets are fixed here because the opening search only uses SPD. No damage or set bonus is scored. The SPD base is 110 + 9 from traces + 12 from the event.

| Loadout | Combat SPD | Openings | CRIT DMG on pieces |
|---|---:|---:|---:|
| All six A pieces | 179.432 | 640/2048 | 84.888% |
| B head, B hands and B sphere, A elsewhere | 185.732 | 204/2048 | 67.392% |

Switching those three pieces trades 2 + 2 + 2.3 SPD for 17.496 percentage points of CRIT DMG. Both sets have SPD boots. Nine high SPD substat rolls on the slower build give 23.4 SPD. The loss in Silver Wolf's SPD-based Elation bonus, Instant clock drift and later turn losses have to be considered before changing a real team. No comparison of full clears follows from this table. The [release delay logic](https://raw.githubusercontent.com/DimbreathBot/TurnBasedGameData/957e082a26122ad5a9f41d7b7746a363c7fcef25/Config/ConfigAbility/BattleEventAbility_ChallengePeakBattle.json) puts the 50% chance inside the loop over attacked targets.

## Calibration and limits

* Use combat SPD in SW, YG, Pearl, playable Aha order. Defaults already include the flat event buff. Aha has a 70% opening advance and the [Instant clock](https://hohzuki-tries.com/hsr-aha-speed-formula/) starts at base 106 plus descending combat speeds weighted by 20%, 10%, 5% and 2.5%. Aha and the Instant have distinct gauges. [Stage rules](https://www.hsrarchive.cc/endgame/aa/11/) provide +30 Punchlines per character's first ult. The opening order is calibrated to the video. The speed domain requires Aha then Ensemble then YG before the boss, the natural Instant between boss and purple add, and no second regular YG action in the window. The first Ensemble is modeled at 220.44 SPD and Asat at 184.8 [per Action Lab](https://hsr.cduyzh.top/).
* [Yao Guang](https://hsr-build.com/characters/yao-guang) and [Pearl](https://hsr-build.com/characters/pearl) start at 90/180. Both use ERR ropes. YG has 5% planar ERR and [signature S1](https://hsr.gachabase.net/lightcones/23054/when-she-decided-to-see/release) with its 12% ERR active, including on her opening technique, and 15 fixed energy. Pearl uses no extra planar ERR. Her technique designates YG, whose ult returns 90 fixed energy. [Colors for Tomorrow S1](https://hsr.gachabase.net/lightcones/23055/colors-for-tomorrow/release?lang=en) provides 10 fixed energy per Instant and healing. Incoming add and boss credits are adjustable assumptions of 5 and 10 base energy per attacked character per action. No kills are credited. Disabling a cone removes only these modeled effects and holds speed constant.
* [Aeon Aha](https://hsr-build.com/characters/aeon-aha) requires eight Wishpower. Count one for a basic, skill or Elation Skill, one per designated ally turn start, one first teammate heal and one upon reaching 40 Punchlines. The threshold resets after the natural Instant. Try `--no-heal` or `--no-threshold` to test sensitivity. [SW](https://www.prydwen.gg/star-rail/characters/silver-wolf-lv-999) needs 60 MMR to ult. Count persistent Punchlines, normal Elation Skill gains, the 20/40 thresholds, and 20 on entering Godmode. Ignore the opening random loot, Pearl's temporary extra-turn bonuses, post-ascension extras and SP from boxes. The displayed resources are conditional estimates at this decision window. They are unsuitable for seeding later rotations without a fuller model.
* Pearl E1 changes damage and survival only here. E2 additionally advances all three teammates. YG E1 changes the bonus Instant from 20 to 40. Aeon E1 adds five starting Wishpower. The benchmark excludes their damage multipliers. It fixes SW at E0. Unmodeled eidolons, enemy patterns and out-of-domain orders require a broader simulator.
