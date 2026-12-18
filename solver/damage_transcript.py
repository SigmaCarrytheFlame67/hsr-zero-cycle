"""Damage transcript of the King Pom-Pom 0-AV record (Bilibili BV1ThsT6aE5P).

Two kinds of numbers, never mixed:

MEASURED: read frame by frame (30 fps) from the on-screen total-damage counter (总伤害). The counter resets
  for each action and adds every hit as it lands, so the steps between frames are exact per-hit values.

PREDICTED: the game-data structure, applied to anchors.
  - From game data:
    - Ult coefficients: AoE 1.6 ATK + 0.24 Elation, bounce 1.2 ATK + 0.28 Elation.
    - Bounce count: 5, plus 4 with one enemy, 2 with two, 1 with three or more.
    - The x2.5 Party Trick boost.
    - Steam Wash exit: True DMG of 10% Max HP.
    - Phase-2 HP: x1.2.
  - MEASURED ANCHORS, labelled:
    - D and L, the damage per 1.0 of ATK coefficient and per 1.0 of Elation coefficient, solved from
      phase-1 Ult 3;
    - K_STATE = 3.75, phase-1 Ult 4 / Ult 3 once x2.5 is removed. Breaking alone accounts for 1/0.9 = 1.11
      of it. The rest is a change of buff/debuff state that the transcript does not model yet;
    - EXTRA, the unidentified extra hit at the end of each Ult.

Run `python damage_transcript.py --md` to rewrite POMPOM_DAMAGE_TRANSCRIPT.md.
"""
from pathlib import Path

HP1 = 19_357_998                       # StageConfig 420564 / MonsterConfig 501402404
HP2 = HP1 * 1.2                        # phase 2; the 2:47 Steam Wash reading below confirms it
AOE, BOUNCE = (1.6, 0.24), (1.2, 0.28)  # (ATK coefficient, Elation coefficient), Ult L10 / Talent L10
BOOST = 2.5                            # Pages to Petals at Aha E2: +150% per 480 Party Trick


def bounces(enemies):
    return 5 + {1: 4, 2: 2}.get(enemies, 1)


# ---- measured anchors -------------------------------------------------------------------------
def solve(aoe, bounce, k=1.0):
    """Per-unit direct D and Elation L from one AoE hit and one bounce hit of the same Ult."""
    det = AOE[0] * BOUNCE[1] - BOUNCE[0] * AOE[1]
    return ((aoe * BOUNCE[1] - bounce * AOE[1]) / det / k,
            (AOE[0] * bounce - BOUNCE[0] * aoe) / det / k)

D, L = solve(108_233, 117_650.33)                          # phase-1 Ult 3, the anchor
D4, L4 = solve(1_016_205, 1_104_164, BOOST)                # phase-1 Ult 4
K_STATE = L4 / L                                           # 3.7506 with x2.5 already removed, labelled measured
EXTRA = 47_463                                             # phase-1 Ult 3's last extra hit


# ---- everything read off the counter ------------------------------------------------------------
# (cast, landing, label, enemies, broken, boosted, counter frames, measured bounce, measured extra, notes)
ULTS = [
    ("0:30", "0:33.8", "Phase 1 Ult 1", 3, False, False, [67_490],
     None, None, "Boss shows 免疫 (immune): two adds in their forcefields, 2 Lasting Antibac stacks"),
    ("1:12", "1:16.0", "Phase 1 Ult 2", 1, False, False, [978_193, 1_094_559, 1_365_987, 1_529_816],
     116_366, 47_463, "Last step 163,829 = bounce + extra; the first frame holds ~328k more than AoE + 7 bounces"),
    ("1:18", "1:21", "Phase 1 Ult 3", 1, False, False,
     [461_184, 578_834, 814_134, 931_785, 1_049_435, 1_214_548],
     117_650, 47_463, "AoE 108,233; 9 bounces; ANCHOR"),
    ("1:31", "1:33", "Phase 1 Ult 4", 1, True, True,
     [4_328_697, 5_432_861, 6_537_025, 7_641_189, 8_745_353, 11_115_260],
     1_104_164, 161_579, "AoE 1,016,205; 9 bounces; reproduced by construction (K_STATE)"),
    ("2:34", "2:38.0", "Phase 2 Ult 1", 3, False, False, [2_329_367, 2_674_549, 3_019_731, 3_490_771],
     345_182, 125_858, "Last step = bounce + extra; adds alive"),
    ("2:47", "2:51.6", "Phase 2 Ult 2", 3, False, False, [1_836_624, 2_132_999, 2_358_210],
     None, None, "Steps 296,375 and 225,211; Steam Wash ends this action; adds alive"),
    ("2:54", "2:58.2", "Phase 2 Ult 3", 1, False, False, [1_046_751, 1_211_926, 1_377_101, 1_542_276, 1_767_749],
     165_175, 60_298, "Last step = bounce + extra"),
    ("3:09", "3:17", "Phase 2 Ult 4", 1, True, True, [9_046_235, 12_973_435],
     None, None, "Counter 9,046,235 (bar 16%) -> 12,973,435 at the kill ~3:17; bar read 55% before the Ult"),
]
OTHER = [
    ("1:05-1:10", "Phase-1 Steam Wash exit, True DMG", 1_935_799, f"10% Max HP = {int(HP1 * 0.1):,} (data)"),
    ("1:11", "Alloy Pommy, 10 ticks", 301_877, "30,187.7 per tick"),
    ("1:17.4", "Master Fox + its E1 Elation Skill", 146_583, ""),
    ("2:47", "Phase-2 Steam Wash exit, True DMG", 2_322_959, f"10% Max HP = {int(HP2 * 0.1):,} (data, x1.2)"),
    ("3:00.3", "Alloy Pommy, 10 ticks", 371_275, "37,127.5 per tick (x1.2299 phase 1)"),
]


def predict(enemies, broken, boosted):
    """Predicted (AoE, bounce, extra, lone-boss total) for one Ult from the anchors."""
    k = (BOOST if boosted else 1.0) * (K_STATE if broken else 1.0)
    aoe = k * (AOE[0] * D + AOE[1] * L)
    b = k * (BOUNCE[0] * D + BOUNCE[1] * L)
    extra = EXTRA * (K_STATE if broken else 1.0)
    return aoe, b, extra, aoe + bounces(enemies) * b + extra


def table():
    rows = []
    for cast, land, label, n, broken, boosted, frames, mb, mx, note in ULTS:
        aoe, b, extra, total = predict(1, broken, boosted)
        seen = frames[-1] if frames else None
        rows.append((cast, label, "broken" if broken else "unbroken", "x2.5" if boosted else "",
                     round(b), mb, None if mb is None else mb / b, None if mx is None else mx / extra,
                     round(total), seen, None if seen is None or n > 1 else seen / total, note))
    return rows


def hp_ledger():
    p1_before = 0.63 * HP1                       # HP bar read just before phase-1 Ult 4
    p2_before = 0.55 * HP2                       # HP bar read just before phase-2 Ult 4
    p2_pred = predict(1, True, True)[3]
    return [
        ("Phase 1 HP", HP1, ""),
        ("Before phase-1 Ult 4 (bar 63%)", p1_before, ""),
        ("After phase-1 Ult 4 (measured 11,115,260)", p1_before - 11_115_260,
         f"{(p1_before - 11_115_260) / HP1:.1%} left; the video shows about 5%, and Aha's Ult finishes it"),
        ("Phase 2 HP (x1.2)", HP2, ""),
        ("Before phase-2 Ult 4 (bar 55%)", p2_before, ""),
        ("Phase-2 Ult 4 needed", p2_before,
         f"anchored prediction {p2_pred:,.0f}: {'kills' if p2_pred >= p2_before else 'does NOT kill'}"),
    ]


def markdown():
    out = ["# King Pom-Pom 0-AV clear: damage transcript", "",
           "Generated by `python damage_transcript.py --md`. MEASURED = read from the video's damage counter "
           "frame by frame. PREDICTED = game-data structure applied to the labelled measured anchors.", "",
           f"Anchors (measured, from phase-1 Ult 3): D = {D:,.0f} per 1.0 ATK coefficient, "
           f"L = {L:,.0f} per 1.0 Elation coefficient, extra hit = {EXTRA:,}. "
           f"K_STATE = {K_STATE:.4f}: phase-1 Ult 4 / Ult 3 with x2.5 removed (D x{D4 / D:.3f}, L x{L4 / L:.4f}). "
           "Breaking explains only 1/0.9 = 1.111 of it.", "",
           "Ratio columns: measured ÷ predicted, where the prediction changes only Toughness and the x2.5 boost from the anchor. "
           "A ratio other than 1 is a buff/debuff difference the model does not have yet.", "",
           "## Evanescia's Ults", "",
           "| Cast | Ult | Toughness | Boost | Predicted bounce | Measured bounce | Bounce ratio | Extra-hit ratio | Predicted total (lone boss) | Measured total | Total ratio | Counter steps and notes |",
           "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    f3 = lambda x: "" if x is None else f"{x:.3f}"
    fn = lambda x: "" if x is None else f"{x:,}"
    frames = {u[2]: u[6] for u in ULTS}
    for cast, label, tough, boost, b, mb, br, xr, total, seen, ratio, note in table():
        steps = " → ".join(f"{f:,}" for f in frames[label])
        out.append(f"| {cast} | {label} | {tough} | {boost} | {b:,} | {fn(mb)} | {f3(br)} | {f3(xr)} | {total:,} | "
                   f"{fn(seen)} | {f3(ratio)} | {steps}{'; ' if steps else ''}{note} |")
    out += ["", "## Other measured damage", "", "| Time | Event | Counter | Check |", "|---|---|---:|---|"]
    out += [f"| {t} | {e} | {v:,} | {c} |" for t, e, v, c in OTHER]
    out += ["", "## Boss HP", "", "| Point | HP | Note |", "|---|---:|---|"]
    out += [f"| {p} | {hp:,.0f} | {n} |" for p, hp, n in hp_ledger()]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    import sys
    text = markdown()
    if "--md" in sys.argv:
        Path(__file__).with_name("POMPOM_DAMAGE_TRANSCRIPT.md").write_text(text, encoding="utf-8")
    print(text)
