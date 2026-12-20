# How long can the search take?

Run `python benchmark.py --nodes 25000 --seconds 10`. A sample run on 64-bit CPython 3.12.10 on an i7-13650HX used a single Python process. Timings are wall-clock examples, not speed guarantees.

| Case | Seconds | Result |
|---|---:|---|
| Serval, eight builds | 0.010 | All eight solved |
| HoS first enhanced basic, 56 prefixes × 2,048 cases | 0.140 | 204 successes on the best prefix |
| HoS first enhanced basic, eight builds | 1.384 | 640 successes on the best build |
| Two synthetic characters, eight builds, 150 AV | 1.286 | 11,999 expanded decisions and exact model optimum |
| Four synthetic characters, one build, 150 AV, first win | 3.285 | 25,000 decisions, incomplete |
| Same four, 300 AV, first win | 0.0044 | 26 decisions, one winning path |
| Same four, 300 AV, best probability | 2.530 | 25,000 decisions, winning path but optimum unresolved |

The four-character case doubles the synthetic roles with slightly different speeds, uses fixed pre-relic stats, sets HP to 32,000 and repeats the boss hit every 50 AV. The longer deadline makes a first clear easier to find. Proving a negative can require checking every reachable alternative. These timings do not estimate the cost of fully simulating Asat.

Changing the order of the outcomes visited during feasibility search took the successful 300 AV case from 23,861 states in 3.50 seconds to 26 states in 4.4 ms. The selected branch has probability about 1.91 × 10⁻⁹. Many other branches may also succeed. Never use the inverse of that branch probability as an expected reset count. Only the sum over the successful continuations of a fixed policy can answer that question.

## Where the time goes

- Four units have 24 slots. Three independent choices for each give 3²⁴ = 282,429,536,481 builds. Even an optimistic 1 ms per build would take roughly 8.95 years on one worker. Five shared pieces per slot with unique assignment give (5 × 4 × 3 × 2)⁶ = 2,985,984,000,000 allocations.
- Naively 20 decisions with three choices each give 3²⁰ ≈ 3.49 billion sequences per build. Enemy targets, hit delays and crits multiply that count. Many sequences are illegal or lead to equivalent states. These are illustrative products, not measured state counts.
- The opening benchmark groups equivalent delays, caches identical SPD profiles and restricts the legal prefixes and timing windows. The general engine merges equal successor states, collapses equal-hit single-target crit counts and memoizes resolved states. Its exact probability search can stop considering an action when its best remaining outcome cannot beat an already proven option.

## Two search objectives

For a win, return 1. For a loss, return 0. For an unresolved subtree, return [0, 1]. At a random outcome use the probability-weighted sum of both endpoints. At a player decision maximize the two endpoints separately. The order matters. The current choice cannot depend on a roll that has yet to happen. Later choices may react to it.

`--first` with no minimum seeks a possible winning branch and visits favorable outcomes early. This deliberately makes no claim about consistency. With a positive `--min-rate` it stops at the first qualifying build after searching its probability tree. Without `--first` the optimizer attempts to maximize adaptive clear probability. A guaranteed build can finish the whole optimization early. Time and node limits are cooperative. `--seconds` spans the gear search, while `--nodes` resets per build.

## Scaling beyond the prototype

For a large inventory, apply necessary AV, energy and optimistic damage bounds before solving the fight. Group profiles by the exact turn-order conditions they satisfy. A slower unit may unlock an entirely different opening. Avoid generic rules that discard low speed. Search useful prefixes and rerank their continuations first. Approximate search or seeded sampling can rank large pools, with a separate validation sample for the finalists. Only rigorous bounds or exhaustive coverage justify NONE. These additional screening and sampling passes would be future work.
