# Keyed RNG and clear rates (2026-12-17)

Enemy, delay, Gaze and phase-entry draws now come from streams keyed by game event
(phase, clock, occurrence; player choice tokens), not by running counters. `reseed(salt)`
swaps all future draws while keeping the present. 53 tests pass (1 archived skip).

## Cold search (only the 8 runtime files)

| Width | Budget | Result |
|---:|---|---|
| 12 | 120 s | INCOMPLETE, 199,427 states, 46 seeds, best 1.09M HP left |
| 48 | 300 s | MODEL_CLEAR seed 13, 155,445 states, 75.7 s + 0.035 s replay, victory 293.14 AV |

## Clear rates, held-out worlds, sheet speeds

| Measure | Clears | 95% CI | Meaning |
|---|---:|---|---|
| Fixed seed-13 command list, open loop | 0/200 | 0–1.9% | Exact route probability. |
| Adaptive replanning player (width 48, 10 s/plan) | 1/40 | 0.4–12.9% | Never sees future draws. Lower bound on the model's best win rate. 49 s/world. |
| Voting player: every legal action scored on 4 shared imagined futures, width-12 rollouts, 4,000 states each | 0/40 | 0–8.8% | 435 s/world, 15.5 min wall on 20 cores. Same median progress (39.6M left) as the single-future player; 7 worlds under 3M left vs 3 before; closest 0.13M. |
| Clairvoyant search, same worlds | 5/40 | 5.5–26.1% | Sees the world's future. Reference ceiling for this planner, not a win rate. |

Adaptive misses: 27 reached phase 3, 12 stalled in phase 2, no deaths. Near misses left 7,066 and 0.89M HP.
