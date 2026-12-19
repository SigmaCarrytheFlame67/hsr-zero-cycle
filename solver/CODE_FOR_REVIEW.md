# Code for review: builds.py, phase1_check.py, work.py

Verbatim copies of the three files that produce the phase-1 numbers, for an AI that can't open the repo. `damage_sim.py` supplies only: `E80 = 7535.107`, `CB_FLOOR = 480`, `punchline(cb) = 1 + 5*cb/(cb+240)`, and `ults()`, the per-Ult state below.

## Per-Ult state from damage_sim.ults()

```
Phase 1 Ult 1 {'broken': False, 'safeguard': True, 'breach': False, 'vuln_all': 0.43, 'vuln_el': 0.45, 'res_pen': 0, 'elation': 0, 'def_ignore': 0.0, 'cb': 413.11, 'effects': ['fox', 'mushy_aha', 'mushy_pearl', 'mushy_yg', 'ruinous', 'sig', 'woe']}
Phase 1 Ult 2 {'broken': False, 'safeguard': True, 'breach': False, 'vuln_all': 0.43, 'vuln_el': 0.45, 'res_pen': 0.2, 'elation': 0, 'def_ignore': 0.24, 'cb': 617.36, 'effects': ['fox', 'mushy_aha', 'mushy_pearl', 'mushy_yg', 'ruinous', 'sig', 'woe', 'yg_respen']}
Phase 1 Ult 3 {'broken': False, 'safeguard': True, 'breach': False, 'vuln_all': 0.43, 'vuln_el': 0.45, 'res_pen': 0.2, 'elation': 0, 'def_ignore': 0.24, 'cb': 638.4, 'effects': ['fox', 'mushy_aha', 'mushy_pearl', 'mushy_yg', 'ruinous', 'sig', 'woe', 'yg_respen']}
Phase 1 Ult 4 {'broken': True, 'safeguard': False, 'breach': True, 'vuln_all': 0.43, 'vuln_el': 0.45, 'res_pen': 0.2, 'elation': 0, 'def_ignore': 0.24, 'cb': 1105.03, 'effects': ['fox', 'mushy_aha', 'mushy_pearl', 'mushy_yg', 'ruinous', 'sig', 'woe', 'yg_respen']}
```

## builds.py

```python
"""Builds for 小风-QAQ's 0-AV King Pom-Pom clear (BV1ThsT6aE5P).

Before-battle panel stats as the user gave them (2026-12-18). They match the video's end screens.
Every trace and level is maxed (level 80). Stats the user didn't give are left out on purpose:
the sims must not depend on them.

ERR isn't a panel stat here. transcript.py works Evanescia's ERR out from game data
(ERR rope + her signature cone).
"""

BUILDS = {
    "Evanescia": {
        "eidolon": 1, "cone": "Until the Flowers Bloom Again", "superimposition": 1,
        "relics": "Eagle of Twilight Line", "planar": "Punklorde Stage Zero",
        "spd": 111, "crit_rate": 0.703, "crit_dmg": 2.771, "atk": 3206,
    },
    "Yao Guang": {
        "eidolon": 1, "cone": "Mushy Shroomy's Adventures", "superimposition": 5,
        "relics": "Diviner of Distant Reach", "planar": "Sprightly Vonwacq",
        "spd": 177, "crit_rate": 0.842, "crit_dmg": 0.927,
    },
    "Aha": {
        "eidolon": 2, "cone": "Mushy Shroomy's Adventures", "superimposition": 5,
        "relics": "Eagle of Twilight Line", "planar": "Sprightly Vonwacq",
        "spd": 138, "crit_rate": 0.788, "crit_dmg": 1.812,
    },
    "Pearl": {
        "eidolon": 0, "cone": "Mushy Shroomy's Adventures", "superimposition": 5,
        "relics": "Dreamlit Actor", "planar": "Broken Keel",
        "spd": 166, "crit_rate": 0.05, "crit_dmg": 0.772, "def": 3071,
    },
}

EVA, YG, AHA, PEARL = (BUILDS[k] for k in ("Evanescia", "Yao Guang", "Aha", "Pearl"))

# ---- in-combat values that follow from the builds ----------------------------------------------------------
# Game-data sources are in POMPOM_DAMAGE.md section 2. Each constant names the effect it stands for.
PUNKLORDE_CD = 0.32      # Punklorde 2-pc: CRIT DMG 20%/32% at 40%/80% Elation. Read as tiers (32% in total),
                         # not 20% + 32%. The set's ability script (Ability53251) isn't downloaded to confirm.
AHA_PUNCHLINE_CD = 0.40  # Aha: team CRIT DMG +40% once Punchline reaches 40
KEEL_CD = 0.10           # Broken Keel (Pearl): all allies CRIT DMG +10%. Needs Effect RES >= 30%: the user says
                         # Pearl has it (trace 10% + set 10% + at least 10% from substats).
DREAMLIT_CD = 0.12       # Dreamlit Actor (Pearl): all allies CRIT DMG +12% on her Ult on an ally (from 0:35)
DREAMLIT_EL = 0.16       # Dreamlit Actor (Pearl): the ally her Ult targets gets Elation +16% for 3 turns.
                         # Phase 1 target: Yao Guang (0:35). It ticks on her turns, and after her 0:40 extra turn
                         # she takes none, so it stays up all fight. Phase 2 target: Evanescia (damage_sim "dreamlit").
DIVINER_EL = 0.10        # Diviner of Distant Reach (Yao Guang): all allies Elation +10% (on her first Elation Skill)
# Apocalyptic Shadow buff chosen in the record run: "Teaching and Learning Go Banana in Peel" (MazeBuff 3111096,
# StrongChallengeEX_Talent_StageAbility_096). It is NOT Magic Time (+60% Elation), which the model used before.
GO_BANANA_DMG = 0.50     # Attacker DMG Boost on BPSkill and Ultra attack types (Elation-type hits don't qualify,
                         # and Elation DMG ignores DMG Boost anyway)
GO_BANANA_PUNCHLINE = 10 # Punchline gained whenever any ally uses an Ult
MUSHY_EL = 0.20          # Mushy Shroomy's Adventures S5: wearer's Elation +20%


def eva_crit_dmg():
    """Evanescia's CRIT DMG in combat, for the Ults from 0:35 on."""
    return EVA["crit_dmg"] + PUNKLORDE_CD + AHA_PUNCHLINE_CD + KEEL_CD + DREAMLIT_CD


def yg_elation():
    """Yao Guang's Elation in combat from 0:35 on: trace 10%, SPD trace 30% + 1% per SPD over 120, Mushy,
    Diviner, and Dreamlit from Pearl's phase-1 Ult."""
    return 0.10 + 0.30 + (min(200, YG["spd"]) - 120) * 0.01 + MUSHY_EL + DIVINER_EL + DREAMLIT_EL


def eva_elation():
    """Evanescia's Elation before Aha's Emanator: traces 18%, Punklorde 8%, 20% of her CRIT DMG,
    Yao Guang's zone (20% of Yao Guang's Elation), Diviner."""
    return 0.18 + 0.08 + 0.20 * eva_crit_dmg() + 0.20 * yg_elation() + DIVINER_EL
```

## phase1_check.py

```python
"""Phase 1, computed from the build alone (builds.py + game data), with nothing calibrated on the video.

Each of Evanescia's phase-1 Ults is predicted hit by hit and compared with the video's damage counter.
    python phase1_check.py        prints the table
    python phase1_check.py --md   also writes PHASE1_CHECK.md

Per hit: base x (1 + CRIT DMG) x DEF x RES x (1 + DMG taken) x DMG reduction x Toughness x bonus
  regular hit: base = ATK x coefficient, bonus = 1 + 50% (Go Banana: Ult hits). ATK is the 3206 panel, which
               already includes her ATK% orb and ATK% boots (user), so relics add no DMG%.
  Elation hit: base = 7535.107 x coefficient, bonus = (1 + Elation) x Punchline x 1.15 (Aha E1 merrymake);
               Elation DMG takes no DMG Boost
Every hit crits: in-combat CRIT Rate is 100.3%.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import builds as B
import damage_sim as S

AOE, BOUNCE = (1.6, 0.24), (1.2, 0.28)     # Ult coefficients: (regular ATK %, Elation %)
BOOST = 2.5                                # 480 Party Trick (Aha E2): x2.5 on the next Ult


def defm(ignore):
    """Level-80 attacker against a level-90 enemy (DEF 1100)."""
    return 1000 / (1000 + 1100 * (1 - ignore))


def per_coef(label, target):
    """Regular and Elation damage per 1.0 coefficient for this Ult and target, from the build."""
    st = S.ults()[label][1]
    first = label == "Phase 1 Ult 1"                       # before Pearl's Ult at 0:35: no Dreamlit yet
    cd = B.eva_crit_dmg() - (B.DREAMLIT_CD if first else 0)
    el = B.eva_elation() - (0.2 * B.DREAMLIT_CD + 0.2 * B.DREAMLIT_EL if first else 0) + st["elation"]
    ign = st["def_ignore"]                                  # 24% from the ascension at 1:05, 0% before
    res = 1 + 0.20 + st["res_pen"]                          # 0% Physical RES on boss and Fire add; E1 20% + Yao Guang Ult
    if target == "fire add":                                # Blazeweaver: 75% DMG reduction (skill 501402414), no Safeguard
        red, breach, tough = 0.25, 0.0, 0.9
    else:
        red = 0.5 if st["safeguard"] else 1.0               # Steadfast Safeguard
        breach = 1.0 if st["breach"] else 0.0               # Safeguard Breach
        tough = 1.0 if st["broken"] else 0.9
    common = (1 + cd) * res * red * tough
    reg = B.EVA["atk"] * common * defm(ign) * (1 + st["vuln_all"] + breach) * (1 + B.GO_BANANA_DMG)
    ela = (S.E80 * common * defm(ign + 0.20) * (1 + st["vuln_all"] + st["vuln_el"] + breach)
           * (1 + el) * S.punchline(max(st["cb"], S.CB_FLOOR)) * 1.15)
    return reg, ela


# (time, Ult, target, boosted, [(hit name, (regular coef, Elation coef), video value)])
VIDEO = [
    ("0:30", "Phase 1 Ult 1", "fire add", False, [
        ("AoE, regular part", (1.6, 0), 6_952),
        ("AoE, Elation part", (0, 0.24), 25_535),
        ("1 bounce, regular part", (1.2, 0), 5_212),
        ("1 bounce, Elation part", (0, 0.28), 29_791)]),
    ("1:12", "Phase 1 Ult 2", "boss", False, [("1 bounce (regular + Elation)", BOUNCE, 116_366)]),
    ("1:18", "Phase 1 Ult 3", "boss", False, [("AoE (regular + Elation)", AOE, 108_233),
                                              ("1 bounce (regular + Elation)", BOUNCE, 117_650)]),
    ("1:31", "Phase 1 Ult 4", "boss", True, [("AoE (regular + Elation)", AOE, 1_016_205),
                                             ("1 bounce (regular + Elation)", BOUNCE, 1_104_164)]),
]


def rows():
    for t, label, target, boosted, hits in VIDEO:
        reg, ela = per_coef(label, target)
        k = BOOST if boosted else 1.0
        for name, (cr, ce), video in hits:
            yield t, label, target, name, k * (cr * reg + ce * ela), video


def table():
    out = ["| Time | Ult | Target | Hit | Computed | Video | Video ÷ computed |",
           "|---|---|---|---|---:|---:|---:|"]
    for t, label, target, name, pred, video in rows():
        out.append(f"| {t} | {label} | {target} | {name} | {pred:,.0f} | {video:,} | {video / pred:.3f} |")
    return out


if __name__ == "__main__":
    print("\n".join(table()))
    if "--md" in sys.argv:
        Path(__file__).with_name("PHASE1_CHECK.md").write_text("\n".join([
            "# Phase 1: Evanescia's Ults computed from the build alone", "",
            "Generated by `python phase1_check.py --md`. Nothing is calibrated on the video: the inputs are "
            "`builds.py` (your before-battle stats) and game data. **Video** = the damage numbers on screen.", "",
            *table(), ""]), encoding="utf-8")
```

## work.py

```python
import sys
import builds as B, damage_sim as S, phase1_check as P
def factors(label, target):
    st=S.ults()[label][1]; first=label=="Phase 1 Ult 1"
    cd=B.eva_crit_dmg()-(B.DREAMLIT_CD if first else 0)
    el=B.eva_elation()-(0.2*B.DREAMLIT_CD+0.2*B.DREAMLIT_EL if first else 0)
    ign=st["def_ignore"]; pen=0.20+st["res_pen"]
    if target=="fire add": red,br,tough=0.25,0.0,0.9
    else:
        red=0.5 if st["safeguard"] else 1.0; br=1.0 if st["breach"] else 0.0; tough=1.0 if st["broken"] else 0.9
    return dict(cd=cd,el=el,ign=ign,defd=P.defm(ign),defe=P.defm(ign+0.2),res=1+pen,vuln=1+st["vuln_all"]+br,
        vuln_e=1+st["vuln_all"]+st["vuln_el"]+br,red=red,tough=tough,cb=max(st["cb"],S.CB_FLOOR),punch=S.punchline(max(st["cb"],S.CB_FLOOR)))
out=[]
for t,label,target,boosted,hits in P.VIDEO:
    f=factors(label,target); k=P.BOOST if boosted else 1.0
    common=(1+f["cd"])*f["res"]*f["red"]*f["tough"]
    reg=B.EVA["atk"]*common*f["defd"]*f["vuln"]*1.5
    ela=S.E80*common*f["defe"]*f["vuln_e"]*(1+f["el"])*f["punch"]*1.15
    out.append(f"### {t} {label} on {target}"+(" (x2.5 Party Trick boost)" if boosted else ""))
    out.append("")
    out.append("| Factor | Regular hit | Elation hit |\n|---|---:|---:|")
    out.append(f"| Base | ATK {B.EVA['atk']} | 7535.107 (lvl-80 Elation base) |")
    out.append(f"| x (1 + CRIT DMG) | 1 + {f['cd']:.3f} = {1+f['cd']:.3f} | {1+f['cd']:.3f} |")
    out.append(f"| x DEF | 1000/(1000+1100x(1-{f['ign']:.2f})) = {f['defd']:.4f} | ignore {f['ign']+0.2:.2f} (+YG E1 20%) = {f['defe']:.4f} |")
    out.append(f"| x RES | 1 + {f['res']-1:.2f} PEN = {f['res']:.2f} | {f['res']:.2f} |")
    out.append(f"| x (1 + DMG taken) | {f['vuln']:.2f} | {f['vuln_e']:.2f} (adds Mushy 3x10% + Ruinous 15%) |")
    out.append(f"| x DMG reduction | {f['red']} | {f['red']} |")
    out.append(f"| x Toughness | {f['tough']} | {f['tough']} |")
    out.append(f"| x Go Banana | 1.50 | not applied (Elation takes no DMG Boost) |")
    out.append(f"| x (1 + Elation) | - | 1 + {f['el']:.4f} = {1+f['el']:.4f} |")
    out.append(f"| x Punchline | - | 1+5x{f['cb']:.1f}/({f['cb']:.1f}+240) = {f['punch']:.4f} |")
    out.append(f"| x Aha E1 merrymake | - | 1.15 |")
    out.append(f"| **= per 1.0 coefficient** | **{reg:,.1f}** | **{ela:,.1f}** |")
    out.append("")
    out.append("| Hit | Coefficient (reg / Elation) | Computed | Video | Video ÷ computed |\n|---|---|---:|---:|---:|")
    for name,(cr,ce),v in hits:
        p=k*(cr*reg+ce*ela)
        out.append(f"| {name} | {cr} / {ce} | {'(' if boosted else ''}{cr}x{reg:,.1f} + {ce}x{ela:,.1f}{') x2.5' if boosted else ''} = {p:,.0f} | {v:,} | {v/p:.3f} |")
    out.append("")
s="\n".join(out); print(s)
open("PHASE1_WORK.md","w",encoding="utf-8").write("# Phase 1 damage, with the work shown\n\nGenerated by `python work.py`. Inputs: builds.py + game data; nothing fitted to the video.\n\n"+s)
```
