# King Pom-Pom replay checkpoints

[Recording](https://www.bilibili.com/zh-Hans/video/BV1ThsT6aE5P/). Playback positions are approximate. Rows distinguish filmed actions from unresolved automatic triggers. The player showed 360p. A cropped or obscured number cannot establish a hit target or a crit.

| Time | Evidence or action |
|---|---|
| 0:08–0:11 | Aha transition, then battle starts. 4,050 and 8,153 are visible, total 12,203. The Fox display already appears to read 129% before the first field counters. The order of all technique button presses cannot be read from this cut. |
| 0:12–0:15 | Two fields at 0/16. Master Fox cut-in, then charge near 35%. |
| 0:15–0:26 | Technique Instant and pink automatic attack. E1 attribution is inferred. No extra Pearl Ult input. |
| 0:27–0:30 | Yao Guang takes single-target hit, Steam Wash, Evanescia Ult 1. |
| 0:35–0:49 | Pearl Ult on Yao Guang, Yao Guang Basic, Fox sequence, Fire field falls, Pommy attacks. |
| 0:49–1:10 | Yao Guang Ult, 40 Instant, Quantum field falls, Aha Ult, Pommy and Steam Wash end. |
| 1:12–1:25 | Evanescia Ults 2 and 3, Pommy break, Ruinous Embers. |
| 1:27–1:38 | Fox sequence, Evanescia Ult 4 (11,115,260 displayed), Aha Ult finishes bar. No second Fox confirmed here. |
| 1:49–2:02 | Boss actions, playable Aha Skill on Evanescia, Evanescia natural Skill. Pool 103 at Aha Skill. Adds at 4/16 before Evanescia Skill. |
| 2:04–2:31 | Yao Guang Ult, Pearl Ult on Evanescia, 40 Instant, Evanescia extra Skill, fields fall. |
| 2:33–2:46 | Pommy, Evanescia Ult 1, Pommy actions around 2:41 and 2:45. Individual automatic counts unresolved. |
| 2:47–2:51 | Evanescia Ult 2, Steam Wash ends. Last add kill attribution unresolved. |
| 2:52–2:53 | Pommy on screen, one add remaining. Pool 199 then 209. 371,275 displayed at about 2:53. No confirmed intervening Fox. |
| 2:54–2:59 | Evanescia Ult 3, displayed total 1,767,749 near 2:58, Pommy. |
| 3:01–3:22 | Evanescia natural Skill, Pommy break, Evanescia Ult 4, result 4,000. |

## Resource tests

Run python route_probes.py from this extracted folder. The code reads the two 4.7 data tables and also regenerates the partial audit. The scripts evaluate resource affordability only. They do not calculate kills or use the displayed damage as input. No row is a verified combat replay.

The scenario key in route-probes.csv gives entry rule, Aha transfer, Pearl turn-start transfer on Yao Guang's turn, refill target and whether to drain pending Fox actions at candidate windows. Explicit uses only the identified CB grants. Guide tests the additional 20 base implied by interpreting the [17173 opener](https://news.17173.com/content/05132026/182252762.shtml) as 280 Energy before ERR. The guide does not show an independent Energy event. Do not promote it to a confirmed mechanic. The expiry branch transfers half of 15 remaining. The 240 and 480 refill targets are separate hypotheses. Party Trick starts at zero on first ascension. CB column is gross before unmodeled expiration, excluding the removed temporary Pearl bonus. No crit, add kill or bounce is assumed to refund Energy. No additional transfer from subsequent Pearl turn starts is counted. Phase two assumes 10 base on the opening AoE.

The only branch that pays for all casts requires three extra Fox sequences. None is established as an extra action by the footage. Its last extra Fox occurs between the second and third phase-two Ults, where the recording shows Pommy. Treat the branch as a counterexample to using Energy affordability as a success criterion. Without these extra attacks, the 480-refill branch lacks 94.341648 Energy at the third phase-two Ult.

## Damage constraints

The opening hit pair sums exactly to 12,203. The first Steam Wash effect computes as floor(19,357,998 × 0.10) = 1,935,799. At a hypothesized 1.2× second-phase HP, floor(19,357,998 × 1.2 × 0.10) = 2,322,959. That agrees with the reported total but cannot independently distinguish a changed coefficient from a larger HP base. The [stage listing](https://www.hsrarchive.cc/endgame/as/3023/?encounter=30234) gives nominal HP and Toughness. For a lone boss all nine Evanescia bounces have a forced target. At level 10 the direct ATK coefficient is 1.6 + 9 × 1.2 = 12.4 before the boost and all damage modifiers. The separate Elation component is excluded. ult-checks.csv enumerates conditional coefficients, not hit observations. Its stance column is a hypothesis only.
