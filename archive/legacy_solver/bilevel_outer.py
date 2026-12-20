"""Full bilevel run: outer pattern search over realistic panel speeds, inner cold-start beam search.

Inner: beam search (no rotation rules) on several planning seeds; keep the plan with the best
       >=10% Remaining AV when replayed open-loop on scoring seeds.
Outer: coordinate/pattern search over (SW, YG, SP, PE) panel SPD inside legal bounds, per set/buff combo.
Final: winner re-verified on 300 fresh seeds.

    python bilevel_outer.py
"""

from __future__ import annotations

import math
import sys
import time

from bilevel_pompom import beam_search, verify_path_mc
from pompom_sw999 import SW, YG, Policy

PLAN_SEEDS = (5, 11, 23)
SCORE_SEEDS = 60
WIDTH = 24
MAX_AV = 170.0

# Legal panel SPD bounds (before +12 event SPD)
BOUNDS = {
    False: ((165.0, 190.0), (165.0, 201.0), (132.0, 165.0), (160.0, 180.0)),  # YG on Diviner
    True: ((165.0, 190.0), (160.0, 195.0), (132.0, 165.0), (160.0, 180.0)),   # YG on Eagle
}

cache: dict = {}
t0 = time.time()


def log(msg: str):
    print(f"[{time.time() - t0:6.0f}s] {msg}", flush=True)


def evaluate(spd, pol: Policy):
    key = (spd, pol.as_buff, pol.tech_archetype, pol.sp_eagle, pol.sp_vonwacq, pol.yg_eagle)
    if key in cache:
        return cache[key]
    best = (-1.0, 0.0, -1.0, None)
    for ps in PLAN_SEEDS:
        found = beam_search(spd, pol, seed=ps, width=WIDTH, max_av=MAX_AV)
        if not found:
            continue
        _, path = found
        av10, rate, med, _ = verify_path_mc(spd, pol, path, seeds=SCORE_SEEDS, max_av=MAX_AV)
        if (av10, med) > (best[0], best[2]):
            best = (av10, rate, med, path)
    cache[key] = best
    return best


def pattern_search(pol: Policy, start):
    lo_hi = BOUNDS[pol.yg_eagle]
    cur = tuple(min(max(start[i], lo_hi[i][0]), lo_hi[i][1]) for i in range(4))
    best = evaluate(cur, pol)
    log(f"  start {cur}: >=10% AV {best[0]:.1f} (median {best[2]:.1f})")
    for step in (8.0, 3.0, 1.0):
        improved = True
        while improved:
            improved = False
            for i in range(4):
                for d in (step, -step):
                    v = cur[i] + d
                    if not lo_hi[i][0] <= v <= lo_hi[i][1]:
                        continue
                    cand = tuple(v if j == i else cur[j] for j in range(4))
                    r = evaluate(cand, pol)
                    if (round(r[0], 1), round(r[2], 1)) > (round(best[0], 1), round(best[2], 1)):
                        best, cur, improved = r, cand, True
                        log(f"  improved -> {cur}: >=10% AV {best[0]:.1f} (median {best[2]:.1f})")
    return cur, best


def main():
    combos = [
        Policy(as_buff="banana", tech_archetype=SW, sp_eagle=True, sp_vonwacq=True),
        Policy(as_buff="empire", tech_archetype=SW, sp_eagle=True, sp_vonwacq=True),
        Policy(as_buff="banana", tech_archetype=SW),  # Sparxie keeps Magical Girl + Converging Stars
        Policy(as_buff="magic", tech_archetype=SW, sp_eagle=True, sp_vonwacq=True),
    ]
    if len(sys.argv) > 1:
        combos = combos[: int(sys.argv[1])]
    results = []
    for pol in combos:
        tag = f"{pol.as_buff} | Sparxie {'Eagle+Vonwacq' if pol.sp_eagle else 'MagicalGirl+Stars'}"
        log(f"=== {tag} ===")
        spd, best = pattern_search(pol, (181.0, 201.0, 150.0, 178.0))
        results.append((best, spd, pol, tag))
        log(f"  best for {tag}: SPD {spd} -> >=10% AV {best[0]:.1f}, median {best[2]:.1f}")

    results.sort(key=lambda r: (r[0][0], r[0][2]), reverse=True)
    (av10, _, _, path), spd, pol, tag = results[0]
    log(f"=== FINAL VERIFICATION on 300 seeds: {tag}, SPD {spd} ===")
    f10, rate, med, top = verify_path_mc(spd, pol, path, seeds=300, max_av=MAX_AV)
    n = 300
    z = 1.96
    den = 1 + z * z / n
    ctr = (rate + z * z / (2 * n)) / den
    half = z * math.sqrt((rate * (1 - rate) + z * z / (4 * n)) / n) / den
    log(f"  >=10% AV {f10:.1f} (rate {rate*100:.1f}%, 95% CI {100*(ctr-half):.1f}-{100*(ctr+half):.1f}%), "
        f"median {med:.1f}, best {top:.1f}, {len(path)} decisions")
    for i, (k, u, arg) in enumerate(path, 1):
        names = ("SW999", "YG", "Sparxie", "Pearl")
        if k == "ult":
            s = f"Ult {names[u]}" + (f" -> {names[arg]}" if u == 3 else "")
        elif k == "wait":
            s = "Hold Ults"
        elif k == "farm":
            s = f"Sparxie: {arg} Engagement Farming clicks, then Bloom"
        else:
            s = f"{names[u]} {k}"
        print(f"    {i:2d}. {s}")


if __name__ == "__main__":
    main()
