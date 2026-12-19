# Cold benchmark after the tie fix (2026-12-17)

Folder holds only the 8 runtime files (checksums match the handoff). Python 3.15.0, Windows.
Build: showcase.json, sheet speeds 185/211/172/172, E0, SW technique on, Castorice off, Supreme Joy.
Tests: 48 run, all pass (1 archived seed-17 test skipped), including 13 new tie tests.

## Runs

| Run | Width | Budget | Seeds tried | States | Search s | Result |
|---|---:|---|---|---:|---:|---|
| Handoff command | 12 | 120 s, 200k states | 1–66 | 200,000 | 53.7 | INCOMPLETE (state limit). Every branch hits 300 AV still in phase 2 or 3. No deaths, no event-cap hits. Best seed 1: 5.62M HP proxy left. |
| Wider beam | 48 | 300 s, 5M states | 1–4 | 47,593 | 12.95 (+0.027 replay) | **MODEL_CLEAR**, seed 4 |

`fresh.local.json`, `wide48.local.json`, `wide48-audit.local.json`, `seeds40-w48.local.json` hold full details.

## The seed-4 clear

Phase 2 at 119.700 AV, phase 3 at 173.813, victory at **290.998**. Pearl starts on YG.
Ults SW/YG/Pearl/Aha = 3/3/5/4, 9 SW EBAs, 6 scheduled Instants. Gaze targets: SW, then Pearl.

- Same commands replay to a clear at speeds `mid` (290.55), `fitted` (290.36) and +0.3 each (290.73).
- Strict-replay audit (same commands, other draws fixed): 1/16 Gaze target pairs keep the clear. Removing one hit's energy breaks it in 10 of 16 cases; YG ult at 142.18 and 236.94, Pearl ult at 173.81 and 212.21 are the thresholds. Blocked replay does not rule out a different recovery line.

## Independent per-seed searches (width 48, 60 s cap each, seeds 1–40)

8/40 found a model clear (seeds 4, 7, 11, 16, 24, 26, 34, 35), 2.4–3.2 s each. Several misses are close (seed 23: 0.20M left, 18: 0.24M, 27: 0.66M).
This is **not a win rate**: each search sees its seed's future draws. It says a width-48 beam finds a seeded line in about 1 of 5 seeds.
