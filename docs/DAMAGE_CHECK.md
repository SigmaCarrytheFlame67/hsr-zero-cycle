# Evanescia's Ults: my computed damage vs the video

**Video** is the top-right 总伤害 (total damage) counter, read frame by frame.
**Mine** is `damage_sim.py`, under the game's documented rules.
**Bounce** is the size of one bounce hit, read as the step between two counter readings.
**Total** is the whole Ult on the counter.

Ult 3 (1:18) is what the sim is calibrated on: Evanescia's base damage is taken from it. So that row matches by
construction and proves nothing.

| Time | Ult | One bounce: mine | One bounce: video | Ult total: mine | Ult total: video | Match? |
|---|---|---:|---:|---:|---:|---|
| 0:30 | Phase 1 Ult 1 | 91,941 | – | 953,288 | 67,490 | ✗ the boss was immune; the counter only shows damage to the adds |
| 1:12 | Phase 1 Ult 2 | 116,912 | 116,366 | 1,207,267 | 1,529,816 | bounce ✓ (0.5% off); total ✗ (about 322k extra on screen, unexplained) |
| 1:18 | Phase 1 Ult 3 | 117,650 | 117,650 | 1,214,549 | 1,214,548 | ✓ by construction (calibration point) |
| 1:31 | Phase 1 Ult 4 | 1,104,613 | 1,104,164 | 11,119,667 | 11,115,260 | ✓ (0.04% off) |
| 2:34 | Phase 2 Ult 1 | 208,576 | 345,182 | 2,179,975 | 3,490,771 | ✗ |
| 2:47 | Phase 2 Ult 2 | 104,288 | – | 1,089,987 | 2,358,210 | ✗ |
| 2:54 | Phase 2 Ult 3 | 108,331 | 165,175 | 1,129,841 | 1,767,749 | ✗ |
| 3:09 | Phase 2 Ult 4 | 1,083,825 | – | 10,939,110 | 12,973,435 | ✗ |

Only one Ult is a real match: phase-1 Ult 4 (1:31). Phase-1 Ult 2's bounce also matches. Every phase-2 Ult comes out
too low.
