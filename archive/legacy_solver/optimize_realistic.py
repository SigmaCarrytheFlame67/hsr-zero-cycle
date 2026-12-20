"""Realistic-speed + Eagle/Vonwacq set optimizer for SW999 / YG / Sparxie / Pearl vs King Pom-Pom IV.

Strict legal speed caps (panel SPD, before +12 Aha's Big Help):
  - SW999 (Base 110 + 9 trace + 18% S1 + 25 boots = 163.8): [155, 190] (current: 181)
  - Yao Guang (Diviner: 159.2 base -> [160, 201]; Eagle: 153.2 base -> [155, 195]; current: 201)
  - Sparxie (Base 107 + 25 boots = 132.0): [132, 165] (current: 140)
  - Pearl (Eagle+Vonwacq, Base 99 + 9 + 25 = 133.0): [150, 180] (current: 178)
"""

from __future__ import annotations

import itertools
import math
import time

from pompom_sw999 import DEFAULT_PANEL_SPD, NAMES, PE, SP, SW, YG, Policy, PomPomSim


def eval_mc(spd: tuple[float, float, float, float], policy: Policy, seeds: int = 30, max_av: float = 210.0) -> dict:
    rems = []
    p1s = []
    for k in range(1, seeds + 1):
        r = PomPomSim(spd, policy, seed=k, max_av=max_av).run()
        rems.append(r["remaining_av"] if r["cleared"] else -1.0)
        if r["p1_clear_av"] is not None:
            p1s.append(2000.0 - r["p1_clear_av"])
    rems.sort(reverse=True)
    k10 = max(1, math.ceil(0.10 * seeds))
    av10 = rems[k10 - 1]
    rate10 = sum(1 for x in rems if x >= av10 - 1e-6) / seeds
    return dict(
        spd=spd,
        policy=policy,
        av_best=rems[0],
        av10=av10,
        av25=rems[max(0, math.ceil(0.25 * seeds) - 1)],
        av50=rems[seeds // 2],
        rate10=rate10,
        p1_med=sorted(p1s)[len(p1s) // 2] if p1s else None,
    )


def set_tag(p: Policy) -> str:
    parts = []
    parts.append("SW:Von" if p.sw_vonwacq else "SW:Punk")
    parts.append("YG:Eag" if p.yg_eagle else "YG:Div")
    sp_c = "Eag" if p.sp_eagle else "Mag"
    sp_p = "Von" if p.sp_vonwacq else "Cnv"
    parts.append(f"SP:{sp_c}+{sp_p}")
    return " ".join(parts)


def main():
    t0 = time.time()
    print("=== PHASE A: EAGLE / VONWACQ SET SWEEP AT YOUR EXACT CURRENT SPEEDS (181, 201/195, 140, 178) ===", flush=True)
    results = []
    for buff in ("banana", "empire", "magic"):
        for sp_eag, sp_von, yg_eag, sw_von in itertools.product((False, True), repeat=4):
            # If YG switches from Diviner (6% SPD) to Eagle, subtract 6 SPD realistically (201 -> 195)
            spd = (181.0, 195.0 if yg_eag else 201.0, 140.0, 178.0)
            for pe_tgt, tech, pre_sw in (
                ("sp_unbroken", YG, True),
                ("sp_unbroken", SW, False),
                ("sw", YG, True),
            ):
                pol = Policy(
                    as_buff=buff,
                    tech_archetype=tech,
                    pearl_ult_target=pe_tgt,
                    pearl_ult_before_sw_ult=pre_sw,
                    sp_eagle=sp_eag,
                    sp_vonwacq=sp_von,
                    yg_eagle=yg_eag,
                    sw_vonwacq=sw_von,
                )
                r = eval_mc(spd, pol, seeds=20)
                results.append(r)

    results.sort(key=lambda r: (round(r["av10"], 2), round(r["av25"], 2), round(r["av50"], 2)), reverse=True)
    print("\nTop 12 Set + Buff Combos at YOUR EXACT CURRENT SPEEDS (zero extra SPD substats!):", flush=True)
    for r in results[:12]:
        p = r["policy"]
        print(
            f"  [{p.as_buff:6s}] {set_tag(p):28s} tgt={p.pearl_ult_target:11s} pre={int(p.pearl_ult_before_sw_ult)} "
            f"SPD={r['spd']} | 10%={r['av10']:6.1f} 25%={r['av25']:6.1f} 50%={r['av50']:6.1f} best={r['av_best']:6.1f}",
            flush=True,
        )

    print("\n=== PHASE B: REALISTIC SPEED TUNING FOR TOP SET COMBOS (SW<=190, YG<=201/195, SP<=165, PE<=180) ===", flush=True)
    # Deduplicate top (buff, sets, policy) combos
    seen = set()
    top_pols = []
    for r in results:
        p = r["policy"]
        key = (p.as_buff, p.sp_eagle, p.sp_vonwacq, p.yg_eagle, p.sw_vonwacq)
        if key not in seen:
            seen.add(key)
            top_pols.append(p)
        if len(top_pols) >= 8:
            break

    # Also ensure best Empire of Wealth is included
    for r in results:
        p = r["policy"]
        if p.as_buff == "empire":
            key = (p.as_buff, p.sp_eagle, p.sp_vonwacq, p.yg_eagle, p.sw_vonwacq)
            if key not in seen:
                seen.add(key)
                top_pols.append(p)
            break

    final_winners = []
    for pol in top_pols:
        yg_cap = 195.0 if pol.yg_eagle else 201.0
        bounds = ((155.0, 190.0), (155.0, yg_cap), (132.0, 165.0), (150.0, 180.0))
        starts = [
            (181.0, yg_cap, 140.0, 178.0),
            (181.0, 177.0, 160.0, 178.0),
            (188.0, 179.0, 164.0, 180.0),
            (188.0, yg_cap, 164.0, 180.0),
            (170.0, 179.0, 164.0, 180.0),
        ]
        best = max((eval_mc(s, pol, seeds=20) for s in starts), key=lambda r: (round(r["av10"], 2), round(r["av25"], 2), round(r["av50"], 2)))
        cur = list(best["spd"])
        for step in (8.0, 3.0, 1.0):
            improved = True
            while improved:
                improved = False
                for i in range(4):
                    lo, hi = bounds[i]
                    for d in (step, -step):
                        nv = round(cur[i] + d, 1)
                        if nv < lo or nv > hi:
                            continue
                        cand = list(cur)
                        cand[i] = nv
                        r = eval_mc(tuple(cand), pol, seeds=25)
                        kr = (round(r["av10"], 2), round(r["av25"], 2), round(r["av50"], 2), -sum(cand))
                        kb = (round(best["av10"], 2), round(best["av25"], 2), round(best["av50"], 2), -sum(best["spd"]))
                        if kr > kb:
                            best = r
                            cur = cand
                            improved = True
        # 200-seed verification!
        v200 = eval_mc(best["spd"], pol, seeds=200)
        final_winners.append(v200)
        print(
            f"  [{pol.as_buff:6s}] {set_tag(pol):28s} SPD={v200['spd']} | "
            f">=10% AV={v200['av10']:6.1f} (rate={v200['rate10']*100:5.1f}%) "
            f"25%={v200['av25']:6.1f} 50%={v200['av50']:6.1f} best={v200['av_best']:6.1f}",
            flush=True,
        )

    print(f"\nFinished in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
