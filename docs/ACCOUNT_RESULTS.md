# Account build: SW999 E2 + Welcome to the Cosmic City S1; YG, Pearl, Aha E0 + Mushy Shroomy's Adventures S5

Build: solver/account.json from make_account.py (HoS relics and substats; cones and eidolons swapped).
Combat SPD (with +12 event): 204.8 / 192.82 / 172.5 / 158.56. Assumptions: catalog.ASSUMED.

| Run | Result |
|---|---|
| Blind search, width 48 | MODEL_CLEAR on seed 1: 3,623 states, 13.9 s, victory 190.1 AV (phases at 113.4, 145.4) |
| E2 at most one extra turn per MMR gain | MODEL_CLEAR, 190.1 AV (same route) |
| E2 threshold 150 instead of 120 | MODEL_CLEAR, 199.4 AV |
| Floored speeds 204/192/172/158 | MODEL_CLEAR, 190.4 AV |
| Same cones, SW at E0 | INCOMPLETE: 561,973 states in 600 s, seeds 1-4, best 46.4M left. Budget miss, not a proof. |
| Fixed seed-1 route, open loop | 12/200 clear, 95% CI 3.5-10.2% |
| Adaptive voting player (re-plans after each surprise), worlds 1001-1040 | **36/40 clear, 95% CI 77-96%**. 4 misses all in phase 3 (1.4M, 3.2M, 6.5M, 26.9M left). 19 min wall on 20 cores. |
