# When should the player change the rotation?

The [Waveflair preset](https://sigmacarrytheflame67.github.io/hsr-zero-cycle/?team=waveflair) illustrates a choice that is possible during battle. Watch the first Soulmend Shears, choose the matching rotation, and follow its commands. The plans use the same investment and buff. A later CRIT or bounce cannot retroactively change the choice.

## Reproduce the comparison

Run **Plan by first hit → Try 32 searches** on the standard Waveflair setup with a 300 AV limit. The original search uses seeds 1–8 for planning, 9–136 for ranking and 137–636 for verification. The next 10,000 seeds remain available for the existing diagnostic.

| Step | Seeds | Information used |
| --- | --- | --- |
| Discover candidate paths | 10,637–10,668 | 32 independent searches, plus the original plan |
| Pick fixed and conditional paths | 10,669–11,180 | 512 natural trials per distinct path |
| Compare displayed results | 11,181–13,180 | Identical 2,000 fresh seeds for all three strategies |
| Independent regression check | 50,001–60,000 | The original choices frozen for another 10,000 trials |

The command-free Rust replay stops at the first decision, including any optional pass. Its target determines the group. The worker chooses the path with the most training wins in each group. A tie keeps the best fixed route whenever possible. The fixed route also applies when the opener is unknown. The same four builds and unforced target draws are used on every path.

| First hit | Route | Fixed wins | Conditional wins | Trials |
| --- | --- | ---: | ---: | ---: |
| Waveflair | C | 364 | 436 | 491 |
| Summeretto | D | 0 | 479 | 525 |
| The Dahlia | A | 390 | 466 | 508 |
| Aha | E | 327 | 431 | 476 |
| Total | | 1,081 | 1,812 | 2,000 |

On 11,181 the first hit lands on Aha. Route B stops at player input 19 with Waveflair at 125.370/130 Energy. Route E clears. On 11,238 the first hit lands on Waveflair and Route B clears while Route C fails. The difference across the 2,000 seeds is 805 gained wins and 74 lost wins.

## Independent sample

The following counts use the same 10,000 seeds per team. All routes were chosen before this comparison. Evanescia has a strict 0 AV objective. Other examples use the default 300 AV budget.

| Team | Original | Best fixed in training | Select by first hit |
| --- | ---: | ---: | ---: |
| Waveflair | 4,488 | 5,536 | 9,124 |
| Silver Wolf LV.999 | 3,946 | 5,729 | 5,729 |
| Himeko Nova and March 7th | 314 | 314 | 279 |
| Evanescia | 116 | 116 | 116 |
| Archer custom starter | 0 | 0 | 0 |

The method can overfit a small training sample, as in Himeko’s case. A zero count for a rare path is compatible with a valid planning clear. No part of the comparison establishes a guaranteed in-game success rate. The [worker regression test](../browser/check-branches.cjs) checks the empty-prefix observation on every lineup, verifies both directions of the Waveflair example and repeats the independent sample.
