"""Phase 2, computed from the build alone (builds.py + game data), with nothing calibrated on the video.

Every Phase-2 Evanescia Ult, Master Fox follow-up, and Skill hit is predicted from first principles and compared
with the video's floating damage numbers and top-right total damage counter:
    python phase2_check.py        prints the table
    python phase2_check.py --md   also writes PHASE2_CHECK.md

Key Phase-2 mechanics verified against 4.7 game data (TurnBasedGameData):
  1. CB / Party Trick does not expire during Faces of Elation (confirmed by HUD 999+ through 3:17 and Ult 4).
  2. MonsterAllDamageReduce (AllDamageReduce 0.1, the unbroken x0.9 Toughness multiplier) is removed on Phase-1
     Weakness Break (1:23) and is NOT re-applied on the Phase-2 boss when Phase 1 ends while still broken (1:36).
     Unbroken Phase-2 boss therefore takes x0.50 (Steadfast Safeguard) * x1.00 (no MonsterAllDamageReduce), while
     Daybreak Squadron adds still take x0.90.
  3. Daybreak Squadron adds take Disheartened (+30% DMG taken, own-element RES -60%) once their Forcefield breaks.
  4. Phase-2 Ult 3's final counter step (+225,473) is the 7th bounce on the boss (165,175) + Yao Guang's Great Boon
     (60,298, visible on screen in frames/phase2/crops/2m56s_ult3_sheet.png).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import builds as B
import damage_sim as S
import phase1_check as P

SC = S.SCENARIOS["verified"]
AOE, BOUNCE = P.AOE, P.BOUNCE
BOOST = P.BOOST
GREAT_BOON_P2_UNBROKEN = 60_298  # Yao Guang's Great Boon on Phase-2 unbroken boss (visible at 2:58)


def per_coef(label, target, *, go_banana=True, skill_ruin=False, antibac_stacks=0):
    """Regular and Elation damage per 1.0 coefficient for this Phase-2 action and target, from the build alone."""
    st = S.ults(SC)[label][1]
    cd, el = P.eva_cd_el(label, st)
    ign = st["def_ignore"]
    if target == "boss":
        res = 1 + 0.20 + st["res_pen"]                      # 0% Physical RES, +40% RES PEN
        red = (0.5 if st["safeguard"] else 1.0) * (1.0 - 0.22 * antibac_stacks)
        breach = 1.0 if st["breach"] else 0.0
        tough = 1.0                                         # MonsterAllDamageReduce absent in Phase 2
        extra_vuln = 0.0
    elif target == "phys add":
        res = 1 - (0.80 - 0.60 - (0.20 + st["res_pen"]))    # 80% base - 60% Disheartened - 40% PEN = -20% -> 1.20
        red, breach, tough, extra_vuln = 1.0, 0.0, 0.9, 0.30
    elif target == "nonphys add":
        res = 1 + 0.20 + st["res_pen"]                      # 0% Physical RES, +40% RES PEN -> 1.40
        red, breach, tough, extra_vuln = 1.0, 0.0, 0.9, 0.30
    else:
        raise ValueError(f"Unknown target {target!r}")
    common = (1 + cd) * res * red * tough
    dmg_boost = (1 + B.GO_BANANA_DMG) if go_banana else 1.0
    reg_vuln = 1 + st["vuln_all"] + breach + extra_vuln + (0.25 if skill_ruin else 0.0)
    ela_vuln = 1 + st["vuln_all"] + st["vuln_el"] + breach + extra_vuln
    reg = B.eva_atk() * common * P.defm(ign) * reg_vuln * dmg_boost
    ela = (S.E80 * common * P.defm(ign + 0.20) * ela_vuln
           * (1 + el) * S.punchline(max(st["cb"], S.CB_FLOOR)) * 1.15)
    return reg, ela


def rows():
    """Yield (time, action, target, hit_name, computed, video) for every verified Phase-2 measurement."""
    # 2:34 Phase 2 Ult 1 (non-Physical add, Disheartened)
    r_na, e_na = per_coef("Phase 2 Ult 1", "nonphys add")
    yield "2:34", "Phase 2 Ult 1", "nonphys add", "1 bounce, Elation part", 0.28 * e_na, 307_625
    yield "2:34", "Phase 2 Ult 1", "nonphys add", "1 bounce (regular + Elation)", 1.2 * r_na + 0.28 * e_na, 345_182

    # 2:40 Phase 2 Master Fox (same AoE hitting Physical add, non-Physical add, and Boss with 2 Lasting Antibac)
    r_fp, e_fp = per_coef("Phase 2 Ult 1", "phys add", go_banana=False)
    r_fn, e_fn = per_coef("Phase 2 Ult 1", "nonphys add", go_banana=False)
    r_fb, e_fb = per_coef("Phase 2 Ult 1", "boss", go_banana=False, antibac_stacks=2)
    yield "2:40", "Master Fox", "phys add", "AoE, regular (100% ATK)", r_fp, 17_884
    yield "2:40", "Master Fox", "phys add", "AoE, Elation (25%)", 0.25 * e_fp, 235_427
    yield "2:40", "Master Fox", "nonphys add", "AoE, regular (100% ATK)", r_fn, 20_864
    yield "2:40", "Master Fox", "nonphys add", "AoE, Elation (25%)", 0.25 * e_fn, 274_665
    yield "2:40", "Master Fox", "boss (2 Antibac)", "AoE, regular (100% ATK)", r_fb, 5_365
    yield "2:40", "Master Fox", "boss (2 Antibac)", "AoE, Elation (25%)", 0.25 * e_fb, 73_692

    # 2:47 Phase 2 Ult 2 (Steam Wash ends -> 0 Antibac)
    r_p2, e_p2 = per_coef("Phase 2 Ult 2", "phys add")
    r_b2, e_b2 = per_coef("Phase 2 Ult 2", "boss")
    yield "2:47", "Phase 2 Ult 2", "phys add", "1 bounce (counter step)", 1.2 * r_p2 + 0.28 * e_p2, 296_375
    yield "2:47", "Phase 2 Ult 2", "boss", "1 bounce + Great Boon (last step)", 1.2 * r_b2 + 0.28 * e_b2 + GREAT_BOON_P2_UNBROKEN, 225_211

    # 2:54 Phase 2 Ult 3 (2 targets: Boss + Physical add; 7 bounces: 1 add + 6 boss + Great Boon)
    r_p3, e_p3 = per_coef("Phase 2 Ult 3", "phys add")
    r_b3, e_b3 = per_coef("Phase 2 Ult 3", "boss")
    b_aoe = AOE[0] * r_b3 + AOE[1] * e_b3
    b_bnc = BOUNCE[0] * r_b3 + BOUNCE[1] * e_b3
    a_aoe = AOE[0] * r_p3 + AOE[1] * e_p3
    a_bnc = BOUNCE[0] * r_p3 + BOUNCE[1] * e_p3
    yield "2:54", "Phase 2 Ult 3", "boss", "1 bounce, regular part", 1.2 * r_b3, 17_248
    yield "2:54", "Phase 2 Ult 3", "boss", "1 bounce, Elation part", 0.28 * e_b3, 147_927
    yield "2:54", "Phase 2 Ult 3", "boss", "1 bounce (regular + Elation)", b_bnc, 165_175
    yield "2:54", "Phase 2 Ult 3", "phys add", "1 bounce, Elation part", 0.28 * e_p3, 264_651
    yield "2:54", "Phase 2 Ult 3", "boss + phys add", "Frame 1 (2 AoEs + 1 add + 2 boss bounces)", b_aoe + a_aoe + a_bnc + 2 * b_bnc, 1_046_751
    yield "2:54", "Phase 2 Ult 3", "boss", "Frame 5 step (7th bounce + Great Boon)", b_bnc + GREAT_BOON_P2_UNBROKEN, 225_473
    yield "2:54", "Phase 2 Ult 3", "boss + phys add", "Full Ult 3 total (7 bounces + Great Boon)", b_aoe + a_aoe + a_bnc + 6 * b_bnc + GREAT_BOON_P2_UNBROKEN, 1_767_749

    # 3:02 Phase 2 Skill (boss unbroken, Ruinous Embers +25% Skill vuln, Go Banana +50%)
    r_sk, e_sk = per_coef("Phase 2 Ult 3", "boss", skill_ruin=True)
    yield "3:02", "Phase 2 Skill", "boss", "1st hit (20% of 300% ATK)", 0.6 * r_sk, 10_130
    yield "3:02", "Phase 2 Skill", "boss", "Full Skill + 2x Great Boon", 3.0 * r_sk + 0.16 * e_sk + 2 * GREAT_BOON_P2_UNBROKEN, 256_182

    # 3:09 Phase 2 Ult 4 (broken boss, Safeguard Breach +100%, x2.5 Party Trick, lone boss 9 bounces)
    r_b4, e_b4 = per_coef("Phase 2 Ult 4", "boss")
    aoe4 = BOOST * (AOE[0] * r_b4 + AOE[1] * e_b4)
    bnc4 = BOOST * (BOUNCE[0] * r_b4 + BOUNCE[1] * e_b4)
    yield "3:09", "Phase 2 Ult 4", "boss (broken)", "1 bounce, Elation part (x2.5)", BOOST * 0.28 * e_b4, 1_162_529
    yield "3:09", "Phase 2 Ult 4", "boss (broken)", "Partial (AoE + 6 bounces, 16% bar)", aoe4 + 6 * bnc4, 9_046_235
    yield "3:09", "Phase 2 Ult 4", "boss (broken)", "Kill total (AoE + 9 bounces)", aoe4 + 9 * bnc4, 12_973_435


def table():
    out = ["| Time | Action | Target | Hit | Computed | Video | Video ÷ computed |",
           "|---|---|---|---|---:|---:|---:|"]
    for t, label, target, name, pred, video in rows():
        out.append(f"| {t} | {label} | {target} | {name} | {pred:,.0f} | {video:,} | {video / pred:.4f} |")
    return out


if __name__ == "__main__":
    print("\n".join(table()))
    if "--md" in sys.argv:
        Path(__file__).with_name("PHASE2_CHECK.md").write_text("\n".join([
            "# Phase 2: Evanescia's Ults, Master Fox, and Skill computed from the build alone", "",
            "Generated by `python phase2_check.py --md`. Nothing is calibrated on the video: the inputs are "
            "`builds.py`, `transcript.py` (CB kept during Faces of Elation), and 4.7 game data (including "
            "`MonsterAllDamageReduce` lost on broken phase transition). **Video** = floating numbers and top-right counter.", "",
            *table(), ""]), encoding="utf-8")
