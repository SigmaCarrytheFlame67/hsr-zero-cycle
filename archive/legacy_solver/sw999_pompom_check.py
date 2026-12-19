"""Damage verification for the user's SW999 / Yao Guang / Sparxie / Pearl King Pom-Pom run
(Recording 2026-12-18 180350.mp4, 4.7 Apocalyptic Shadow Node 1, Difficulty IV, Lv. 90).

Nothing is calibrated on the video: every hit is computed from the before-battle panel stats,
Aha's Big Help Lv. 3 (+300 ATK, +240 DEF, +600 HP, +12 SPD, +30% CRIT DMG), Empire of Wealth,
Ruinous Embers, and 4.7 game data.

    python sw999_pompom_check.py
"""

from __future__ import annotations

import math

E80 = 7535.107

BIG_HELP_ATK = 300
BIG_HELP_DEF = 240
BIG_HELP_SPD = 12
BIG_HELP_CD = 0.30

# Before-battle panel stats
BUILDS = {
    "SW999": {"eidolon": 2, "spd": 181, "cr": 0.661, "cd": 2.195},
    "Yao Guang": {"eidolon": 1, "spd": 201, "cr": 0.710, "cd": 0.798},
    "Sparxie": {"eidolon": 0, "spd": 140, "cr": 0.805, "cd": 1.641, "atk": 2055},
    "Pearl": {"eidolon": 0, "spd": 178, "cr": 0.108, "cd": 0.558, "def": 1531},
}


def def_mult(ignore: float, enemy_lv: int = 90, atk_lv: int = 80) -> float:
    a = 200 + 10 * atk_lv
    d = 200 + 10 * enemy_lv
    return a / (a + d * max(0.0, 1.0 - ignore))


def punchline_mult(points: float) -> float:
    return 1.0 + 5.0 * points / (points + 240.0)


def elation_dmg(
    coef: float,
    *,
    cd: float,
    elation: float,
    points: float,
    def_ign: float,
    res: float = 0.0,
    res_pen: float = 0.0,
    vuln: float = 0.0,
    red: float = 0.0,
    broken: bool = False,
    merry: float = 0.0,
    original: float = 1.0,
    crit: bool = True,
) -> float:
    mult = E80 * coef * original
    if crit:
        mult *= 1.0 + cd
    mult *= 1.0 + elation
    mult *= punchline_mult(points)
    mult *= 1.0 + merry
    mult *= def_mult(def_ign)
    mult *= 1.0 - (res - res_pen)
    mult *= 1.0 + vuln
    mult *= 1.0 - red
    mult *= 1.0 if broken else 0.9
    return mult


def sw_cd(mmr: int, *, punchline: int = 10, converging: bool = True) -> float:
    cr0 = BUILDS["SW999"]["cr"] + 0.10  # Great Fortune +10% CR
    used = min(mmr, max(0, math.ceil((1.0 - cr0) / 0.004 - 1e-9)))
    extra_cd = 0.008 * (mmr - used)
    sparxie_a6 = min(0.80, 0.08 * punchline)
    return (
        BUILDS["SW999"]["cd"]
        + BIG_HELP_CD
        + 0.30  # Great Fortune
        + 0.32  # Punklorde 2-pc
        + sparxie_a6
        + (0.12 if converging else 0.0)
        + extra_cd
    )


def checks():
    # Base Elation before YG Zone and Diviner
    yg_spd = BUILDS["Yao Guang"]["spd"] + BIG_HELP_SPD
    yg_el_base = 0.10 + 0.30 + min(200, math.floor(yg_spd - 120)) * 0.01  # 1.33

    sw_spd = BUILDS["SW999"]["spd"] + BIG_HELP_SPD
    sw_el_base = 0.10 + 0.08 + 0.50 + min(100, math.floor(sw_spd - 160)) * 0.02  # 1.34

    sp_atk = BUILDS["Sparxie"]["atk"] + BIG_HELP_ATK
    sp_el_base = 0.28 + 0.20 + min(0.80, math.floor((sp_atk - 2000) / 100) * 0.05)  # 0.63

    # Full Elation with Diviner (+10%) and YG Zone (+20% of YG's Elation; applies to YG herself)
    yg_el_full = (yg_el_base + 0.10) * 1.20  # 1.716
    sw_el_full = sw_el_base + 0.10 + 0.20 * (yg_el_base + 0.10)  # 1.726
    sp_el_full = sp_el_base + 0.10 + 0.20 * (yg_el_base + 0.10)  # 1.016

    sw_cd_t1 = sw_cd(7, punchline=7, converging=False)
    sw_ign_t1 = 0.10 + (7 // 5) * 0.01 + 0.20 + 0.20  # 0.51

    yg_cd_t2 = BUILDS["Yao Guang"]["cd"] + BIG_HELP_CD + 0.60 + 0.30 + 0.80  # 2.798
    sp_cd_t3 = BUILDS["Sparxie"]["cd"] + BIG_HELP_CD + 0.30 + 0.80  # 3.041

    box_p1b = elation_dmg(
        0.90,
        cd=sw_cd(100),
        elation=sw_el_full,
        points=175,
        def_ign=0.60,
        res_pen=0.20,
        vuln=1.71,
        red=0.0,
        broken=True,
        original=1.15,
    )
    box_p2u = elation_dmg(
        0.90,
        cd=sw_cd(101),
        elation=sw_el_full,
        points=332,
        def_ign=0.60,
        res_pen=0.20,
        vuln=0.71,
        red=0.50,
        broken=True,  # Phase 2 unbroken boss uses 1.0x toughness (same as OPEN_ISSUES_FOR_NEON Issue 2)
        original=1.15,
    )
    demo_p2b = elation_dmg(
        0.90,
        cd=sw_cd(100),  # 90 MMR + 10 from Empire of Wealth pre-hit
        elation=sw_el_full,
        points=40,
        def_ign=0.60,
        res_pen=0.20,
        vuln=1.71,
        red=0.0,
        broken=True,
        merry=0.20,  # Empire of Wealth
    )

    return [
        ("0:19.5", "SW999 Tech Box (Boss, non-crit)", elation_dmg(0.30, cd=sw_cd_t1, elation=sw_el_base, points=99, def_ign=sw_ign_t1, vuln=0.15, red=0.50, crit=False), 4375),
        ("0:19.5", "SW999 Tech Box (Blazeweaver, non-crit)", elation_dmg(0.30, cd=sw_cd_t1, elation=sw_el_base, points=99, def_ign=sw_ign_t1, vuln=0.15, red=0.75, crit=False), 2187),
        ("0:19.5", "SW999 Tech Box (Cinderborne, CRIT)", elation_dmg(0.30, cd=sw_cd_t1, elation=sw_el_base, points=99, def_ign=sw_ign_t1, vuln=0.15, red=0.75, crit=True), 10230),
        ("0:37.5", "Yao Guang Instant AoE (Blazeweaver, CRIT)", elation_dmg(1.00, cd=yg_cd_t2, elation=yg_el_full, points=40, def_ign=0.20, res_pen=0.20, vuln=0.41, red=0.75), 26983),
        ("0:37.5", "Yao Guang Instant Bounce (Blazeweaver, CRIT)", elation_dmg(0.20, cd=yg_cd_t2, elation=yg_el_full, points=40, def_ign=0.20, res_pen=0.20, vuln=0.41, red=0.75), 5397),
        ("0:40.2", "Sparxie Instant Bounce (Cinderborne, CRIT)", elation_dmg(0.25, cd=sp_cd_t3, elation=sp_el_full, points=40, def_ign=0.33, res_pen=0.20, vuln=0.51, red=0.75), 6176),
        ("0:40.2", "Sparxie Instant Bounce (Cinderborne, non-crit)", elation_dmg(0.25, cd=sp_cd_t3, elation=sp_el_full, points=40, def_ign=0.33, res_pen=0.20, vuln=0.51, red=0.75, crit=False), 1528),
        ("2:13.5", "SW999 EBA Top Loot Box (P1 Broken Boss)", box_p1b, 799290),
        ("2:13.5", "SW999 Big Flipping Sword (P1 Broken Boss)", 0.20 * box_p1b, 159858),
        ("4:28.0", "SW999 EBA Top Loot Box (P2 Unbroken Boss, 1.0x)", box_p2u, 318954),
        ("5:52.0", "SW999 Honkai-DMG Demo hit (P2 Broken Boss)", demo_p2b, 459972),
        ("5:52.0", "SW999 Honkai-DMG Demo 6-hit total", 6 * demo_p2b, 2759832),
    ]


if __name__ == "__main__":
    print("| Time | Hit | Computed | Video | Video / Computed |")
    print("|---|---|---:|---:|---:|")
    for t, label, calc, vid in checks():
        print(f"| {t} | {label} | {calc:,.1f} | {vid:,} | {vid / calc:.5f} |")
