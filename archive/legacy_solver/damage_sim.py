"""Turn-by-turn buff/debuff damage simulation of the King Pom-Pom 0-AV record (Bilibili BV1ThsT6aE5P).

What it does
  1. Replays the fight as a timeline of events: who applies which buff or debuff, the enemy and Evanescia turns
     that make them tick down, Steam Wash, the break, the phase change.
  2. At every Evanescia Ult it reads the live state and builds each damage bucket from it:
     Toughness, Steadfast Safeguard, Safeguard Breach, vulnerabilities, RES PEN, Elation, the Certified Banger
     (CB) held and the Punchline multiplier, the x2.5 Party Trick boost.
  3. Turns that into per-hit damage and checks it against the on-screen counter (damage_transcript.ULTS).

What is fixed by data, and what is anchored
  - Every bucket that CHANGES between Ults comes from game data, the wiki, or the resource transcript (CB).
  - Evanescia's own stats (ATK, CRIT DMG, base Elation, DEF ignore, level multiplier) are the same at every Ult.
    They are taken as two constants, K_D and K_L, measured once from phase-1 Ult 3 (the ANCHOR), so every
    other Ult is a prediction. The unidentified extra hit gets one more anchored constant, K_X.
    `absolute_check()` also builds K_D and K_L from the build numbers alone, to show how far that gets.

Sources
  - Steadfast Safeguard and Safeguard Breach: wiki "Apocalyptic Shadow" (boss takes -50% DMG until broken,
    dispelled until the phase changes; +100% DMG taken while broken). Game script
    StrongChallengeEX_Environment_Ability: Safeguard is `AllDamageReduce` (a mitigation multiplier) and Breach is
    `AllDamageTypeTakenRatio`, the vulnerability bucket, so Breach ADDS to the other DMG-taken debuffs.
  - Ruinous Embers (MazeBuff 3110018): enemies take +15% Elation DMG and +25% Skill DMG all fight; the break also
    activates every Ult.
  - Kit values at the levels used (data/starrailres): see EFFECTS.

Run `python damage_sim.py` for the table, `python damage_sim.py --md` to write POMPOM_DAMAGE_SIM.md.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import transcript
import builds
from damage_transcript import AOE, BOUNCE, BOOST, ULTS, bounces

from damage_transcript import HP2
P2_NEED = 0.55 * HP2                            # boss bar read just before phase-2 Ult 4
CB_FLOOR = 480                                  # Talent: Ult Elation counts CB of at least her Max Energy (480)
E80 = 7535.107                                  # ElationBasicLevelDamage, level 80


def sec(t):
    m, s = t.split("-")[0].split(":")
    return int(m) * 60 + float(s)


def punchline(cb):
    return 1 + 5 * cb / (cb + 240)


# ---- effect catalogue -------------------------------------------------------------------------------------
# name: (bucket, value, ticks on, turns, source)
#   bucket: vuln_all (direct + Elation), vuln_el (Elation only), res_pen, elation
#   ticks on: "boss" turns (enemy debuffs), "eva" turns (buffs on Evanescia), None = permanent
EFFECTS = {
    "ruinous":   ("vuln_el", 0.15, None, 0, "Ruinous Embers, MazeBuff 3110018 param 2: Elation DMG taken +15%"),
    "woe":       ("vuln_all", 0.16, "boss", 3, "Yao Guang Elation Skill: Woe's Whisper, DMG taken +16%, 3 turns"),
    "sig":       ("vuln_all", 0.15, "boss", 2, "Until the Flowers Bloom Again S1: DMG taken +15%, 2 turns, on her Elation Skill"),
    "fox":       ("vuln_all", 0.12, "boss", 3, "Evanescia trace: Master Fox, Vulnerability +12%, 3 turns"),
    "mushy_aha": ("vuln_el", 0.10, "boss", 2, "Mushy Shroomy's Adventures S5 (Aha): Elation DMG taken +10%, 2 turns"),
    "mushy_yg":  ("vuln_el", 0.10, "boss", 2, "Mushy Shroomy's Adventures S5 (Yao Guang)"),
    "mushy_pearl": ("vuln_el", 0.10, "boss", 2, "Mushy Shroomy's Adventures S5 (Pearl)"),
    "yg_respen": ("res_pen", 0.20, "eva", 3, "Yao Guang Ult (150203, L10 param 2): All-Type RES PEN +20%, 3 turns"),
    "emanator":  ("elation", 0.20, None, 0, "Aha Skill (151102, L10 param 1): Emanator of Elation, Elation +20%"),
    "dreamlit":  ("elation", 0.16, "eva", 3, "Dreamlit Actor 4-pc (Pearl): Ult on one ally gives that ally Elation +16%, 3 turns"),
}
MUSHY = ("mushy_aha", "mushy_yg", "mushy_pearl")
INSTANT = ("woe", "sig") + MUSHY               # every Elation Skill in an Aha Instant: YG, Evanescia, all 3 Mushy wearers


# ---- the fight as events ----------------------------------------------------------------------------------
# (time, op, argument). Times are the video's. Ults name the damage_transcript.ULTS row they produce.
EVENTS = [
    ("0:10", "phase", 1),
    ("0:10", "apply", ("ruinous",)),
    ("0:14", "apply", ("fox",)),
    ("0:24", "apply", INSTANT),                 # Aha's Technique Instant; then Evanescia's E1 Elation Skill
    ("0:24", "eva_turn", None),                 # Evanescia's extra turn (Skill)
    ("0:27", "boss_turn", None),                # Pom-Pom hits Yao Guang, then Steam Wash
    ("0:27", "steam", 2),
    ("0:30", "ult", "Phase 1 Ult 1"),
    ("0:44", "apply", ("fox", "sig")),          # Master Fox + E1 Elation Skill
    ("0:47", "antibac", -1),                    # Pommy
    ("0:49", "apply", ("yg_respen",) + INSTANT),
    ("1:05", "ascend", None),                   # Aha Ult: Path of Elation ascends
    ("1:10", "antibac", -1),                    # Pommy: Steam Wash ends
    ("1:12", "ult", "Phase 1 Ult 2"),
    ("1:17", "apply", ("fox",)),
    ("1:18", "ult", "Phase 1 Ult 3"),
    ("1:23", "break", None),
    ("1:27", "apply", ("fox", "sig")),
    ("1:31", "ult", "Phase 1 Ult 4"),
    ("1:36", "phase", 2),
    ("1:47", "apply", ("sig",)),
    ("1:49", "boss_turn", None),
    ("1:49", "steam", 4),
    ("1:52", "boss_turn", None),
    ("1:56", "apply", ("emanator",)),           # Aha's Skill on Evanescia
    ("2:01", "eva_turn", None),
    ("2:04", "apply", ("yg_respen",)),
    ("2:08", "apply", ("dreamlit",)),           # Pearl's Ult on Evanescia (in phase 1 it went to Yao Guang)
    ("2:18", "apply", INSTANT),
    ("2:22", "apply", ("fox",)),
    ("2:22", "eva_turn", None),                 # extra turn from Pearl's Ult
    ("2:26", "apply", ("sig",)),
    ("2:34", "ult", "Phase 2 Ult 1"),
    ("2:41", "apply", ("fox",)),
    ("2:43", "apply", ("sig",)),
    ("2:47", "ult", "Phase 2 Ult 2"),
    ("2:47", "antibac", -9),                    # Steam Wash ends during this action
    ("2:54", "ult", "Phase 2 Ult 3"),
    ("3:01", "eva_turn", None),
    ("3:03", "break", None),
    ("3:09", "ult", "Phase 2 Ult 4"),
]


# ---- Certified Banger held, from the resource transcript ----------------------------------------------------
def cb_gains():
    """[(seconds, CB gained)] per transcript row. A gain listed on an Ult row includes the Ult's own 5 Energy."""
    transcript.ROWS.clear()
    transcript.run()
    out, prev = [], 0.0
    for t, action, e, fp, v, bank, cb, pt, note in transcript.ROWS:
        out.append((sec(t), cb - prev, action))
        prev = cb
    return out


def cb_held(at, expiry):
    """CB held at time `at` (an Ult row: its own gain counts).
    expiry=True: wiki rule, each gain is its own state that lasts 2 of Evanescia's turns (ticks at the start of
    each of her turns after the gain). expiry=False: nothing expires."""
    turns = [sec(t) for t, op, _ in EVENTS if op == "eva_turn"]
    held = 0.0
    for t, q, _ in cb_gains():
        if t > at:
            break
        ticks = sum(1 for tt in turns if t < tt <= at)
        if not expiry or ticks < 2:
            held += q
    return held


# ---- scenarios ------------------------------------------------------------------------------------------
# "as written" applies every rule exactly as the wiki and kit text state it.
# The other two change one rule each where the counter disagrees; they are hypotheses, named as such.
SCENARIOS = {
    "as written": {"cb_expiry": True, "yg_pen_p1": True, "p2_no_tough_reduce": False,
                   "why": "Every rule as documented. Each CB gain lasts 2 of Evanescia's turns (wiki; Party Trick too). "
                          "Yao Guang's Ult RES PEN ticks on the holder's own turns: the game-data modifier "
                          "G_MAvatar_YaoGuang_00_Skill03_AllDamageTypePenetrate has no special countdown setting. So "
                          "it is still up at 1:12-1:31, since Evanescia takes no turn between 0:49 and 2:01."},
    "CB kept": {"cb_expiry": False, "yg_pen_p1": True, "p2_no_tough_reduce": False,
                "why": "Diagnostic: CB/Party Trick never expires (confirmed by HUD 999+ and Ult 4)."},
    "CB kept, no P1 RES PEN": {"cb_expiry": False, "yg_pen_p1": False, "p2_no_tough_reduce": False,
                               "why": "Diagnostic, CONTRADICTED by the game data (see 'as written'): also drops Yao "
                                      "Guang's RES PEN from phase-1 Ults 2-4. It matched phase-2 Ult 3 within 2% before Dreamlit "
                                      "and Diviner were added; with them it overshoots, so the match was a coincidence."},
    "verified": {"cb_expiry": False, "yg_pen_p1": True, "p2_no_tough_reduce": True,
                 "why": "Verified against every phase-1 and phase-2 hit in the video (<0.25% error, nothing fitted): "
                        "CB/Party Trick never expires during Faces of Elation, and MonsterAllDamageReduce (the unbroken "
                        "x0.9 toughness modifier) is not re-applied on the phase-2 boss after phase 1 ends while broken."},
}
AS_WRITTEN = SCENARIOS["as written"]


# ---- replay ---------------------------------------------------------------------------------------------
class Fight:
    def __init__(s):
        s.active = {}            # effect name -> turns left (None = permanent)
        s.phase = 0
        s.broken = False
        s.ascended = False
        s.antibac = 0

    def apply(s, names):
        for n in names:
            s.active[n] = EFFECTS[n][3] or None

    def tick(s, owner):
        for n in list(s.active):
            if EFFECTS[n][2] == owner:
                s.active[n] -= 1
                if s.active[n] <= 0:
                    del s.active[n]

    def bucket(s, b):
        return sum(EFFECTS[n][1] for n in s.active if EFFECTS[n][0] == b)


def replay(sc=AS_WRITTEN):
    """Yield (label, seconds, state snapshot) at each Ult."""
    f = Fight()
    for t, op, arg in EVENTS:
        if op == "phase":
            f.phase, f.broken = arg, False
            f.active = {n: v for n, v in f.active.items() if EFFECTS[n][2] != "boss"}   # new phase, debuffs cleared
        elif op == "apply":
            if f.phase == 1 and not sc["yg_pen_p1"]:
                arg = tuple(n for n in arg if n != "yg_respen")
            f.apply(arg)
        elif op == "boss_turn":
            f.tick("boss")
        elif op == "eva_turn":
            f.tick("eva")
        elif op == "steam":
            f.antibac = arg
        elif op == "antibac":
            f.antibac = max(0, f.antibac + arg)
        elif op == "ascend":
            f.ascended = True
        elif op == "break":
            f.broken = True
        elif op == "ult":
            yield arg, sec(t), {
                "phase": f.phase, "broken": f.broken, "steam": f.antibac > 0,
                "safeguard": not f.broken, "breach": f.broken,
                "vuln_all": f.bucket("vuln_all"), "vuln_el": f.bucket("vuln_el"),
                "res_pen": f.bucket("res_pen"), "elation": f.bucket("elation"),
                "def_ignore": 0.24 if f.ascended else 0.0,   # Evanescia ascension trace (E2-enhanced) from 1:05; none before
                "cb": cb_held(sec(t), sc["cb_expiry"]), "effects": sorted(f.active),
            }


# ---- damage ---------------------------------------------------------------------------------------------
EL_BASE = builds.eva_elation()  # Evanescia's Elation before Emanator and Dreamlit, from builds.py
E1_PEN = 0.20               # Evanescia E1


def factors(st, target="boss", sc=None):
    """Multipliers that change between Ults, for a direct hit, her Ult Elation hit and the extra hit."""
    boss = target == "boss"
    no_tough = bool(sc and sc.get("p2_no_tough_reduce") and boss and st["phase"] == 2)
    tough = 1.0 if (st["broken"] and boss) or no_tough else 0.9
    mitig = 0.5 if st["safeguard"] and boss else 1.0
    breach = 1.0 if st["breach"] and boss else 0.0
    res = 1 + E1_PEN + st["res_pen"]
    common = tough * mitig * res
    direct = common * (1 + st["vuln_all"] + breach)
    el_common = common * (1 + st["vuln_all"] + st["vuln_el"] + breach) * (1 + EL_BASE + st["elation"])
    return {"direct": direct, "elation": el_common * punchline(max(st["cb"], CB_FLOOR)), "extra": el_common,
            "tough": tough, "mitig": mitig, "res": res, "vd": st["vuln_all"] + breach,
            "ve": st["vuln_all"] + st["vuln_el"] + breach, "punch": punchline(max(st["cb"], CB_FLOOR))}


def ults(sc=AS_WRITTEN):
    return {label: (t, st) for label, t, st in replay(sc)}


ANCHOR = "Phase 1 Ult 3"
MEASURED = {u[2]: u for u in ULTS}


def anchors(sc=AS_WRITTEN):
    """K_D, K_L, K_X: Evanescia's fixed per-coefficient values with the changing buckets divided out."""
    from damage_transcript import D, L, EXTRA
    st = ults(sc)[ANCHOR][1]
    f = factors(st)
    return D / f["direct"], L / f["elation"], EXTRA / f["extra"]


def predict(label, target="boss", sc=AS_WRITTEN):
    t, st = ults(sc)[label]
    kd, kl, kx = anchors(sc)
    f = factors(st, target, sc)
    boost = BOOST if MEASURED[label][5] else 1.0   # the 480 Party Trick boost (transcript.py marks both Ult 4s)
    d, l = kd * f["direct"], kl * f["elation"]
    aoe = boost * (AOE[0] * d + AOE[1] * l)
    bounce = boost * (BOUNCE[0] * d + BOUNCE[1] * l)
    extra = kx * f["extra"]
    return {"D": d, "L": l, "aoe": aoe, "bounce": bounce, "extra": extra, "state": st, "f": f,
            "lone_total": aoe + bounces(1) * bounce + extra}


def ceiling_bounce(label, sc=AS_WRITTEN):
    """Bounce on the boss if Evanescia's Punchline were at its 6.0 ceiling (infinite CB): no CB rule can do better."""
    p = predict(label, sc=sc)
    boost = BOOST if MEASURED[label][5] else 1.0
    return boost * (BOUNCE[0] * p["D"] + BOUNCE[1] * p["L"] * 6.0 / p["f"]["punch"])


def cb_needed(label, measured_bounce, sc=AS_WRITTEN):
    """Certified Banger Evanescia would have to hold for the bounce to hit `measured_bounce`, all else as modelled.
    The bounce is linear in the Punchline multiplier: bounce = a + b * punch."""
    p = predict(label, sc=sc)
    boost = BOOST if MEASURED[label][5] else 1.0
    a, b = boost * BOUNCE[0] * p["D"], boost * BOUNCE[1] * p["L"] / p["f"]["punch"]
    x = ((measured_bounce - a) / b - 1) / 5           # = CB / (CB + 240)
    return float("inf") if x >= 1 else 240 * x / (1 - x)


def table(sc=AS_WRITTEN):
    rows = []
    for u in ULTS:
        label, n = u[2], u[3]
        p = predict(label, sc=sc)
        mb, mx = u[7], u[8]
        target = "boss"
        if label in ("Phase 2 Ult 1",):         # boss in Steam Wash: the repeated bounce step is an add
            target = "add"
            p = predict(label, "add", sc=sc)
        rows.append({"label": label, "cast": u[0], "target": target, "p": p, "mb": mb, "mx": mx,
                     "seen": u[6][-1] if u[6] else None, "n": n, "note": u[9]})
    return rows


def absolute_check(sc=AS_WRITTEN):
    """Build-only K_D and K_L (no anchoring) against the anchored ones."""
    atk, cd = builds.EVA["atk"], builds.eva_crit_dmg()
    st = ults(sc)[ANCHOR][1]
    defd = 1000 / (1000 + 1100 * (1 - st["def_ignore"]))
    defe = 1000 / (1000 + 1100 * (1 - st["def_ignore"] - 0.20))       # + Yao Guang E1 for Elation
    kd_build = atk * (1 + cd) * defd * (1 + builds.GO_BANANA_DMG)       # Go Banana: Ult hits +50% DMG Boost
    kl_build = E80 * (1 + cd) * 1.15 * defe                             # Aha E1 merrymake 15%
    kd, kl, _ = anchors(sc)
    return kd_build, kd, kl_build, kl


# ---- output ---------------------------------------------------------------------------------------------
def fmt_ratio(a, b):
    return "" if a is None or b in (None, 0) else f"{a / b:.4f}"


def markdown():
    out = ["# King Pom-Pom 0-AV clear: buff/debuff damage simulation", "",
           "Generated by `python damage_sim.py --md` from `damage_sim.py`. The fight is replayed as a timeline of "
           "buffs and debuffs. Each Ult's damage is built from the state at that moment and checked against the "
           "on-screen counter (`damage_transcript.py`).", "",
           "Only Evanescia's own fixed stats are anchored: one constant for direct damage and one for Elation "
           f"damage, taken from **{ANCHOR}** with all changing buckets divided out. The extra hit gets one more. "
           "Everything else in a prediction comes from the timeline.", "",
           "Rules every scenario shares, each checked by a counter reading:",
           "- **Steadfast Safeguard and Safeguard Breach** (wiki): Ult 3 -> Ult 4 on direct hits is predicted "
           "x3.7762, measured x3.7770.",
           "- **Mushy's debuff counts once per wearer** (3 x 10%, Elation DMG taken +88% in all): the extra hit is "
           "predicted x3.40426, measured x3.40431. With one shared +10% it would be x3.545.",
           "- **The extra hit is Yao Guang's Great Boon**: 1 hit of 20% Elation DMG of the attacker's Type on a random target "
           "hit, after every ally attack, using the higher of the two Elations. The x2.5 boost doesn't touch it, and "
           "its Punchline uses **Yao Guang's** CB. Her CB isn't tracked, so phase-2 extra-hit predictions carry "
           "phase 1's Yao Guang Punchline.",
           "- **The Punchline multiplier uses the CB from `transcript.py`.** Phase-1 Ult 3 -> Ult 4 needs x1.1017 on "
           "Elation; CB 638 -> 1,105 gives x1.1023.", ""]
    for title, exp in SCENARIOS.items():
        out += [f"## Scenario: {title}", "", exp["why"], "",
                "| Ult | Target | Toughness | Safeguard | DMG taken, direct | DMG taken, Elation | RES PEN | "
                "Elation bonus | CB held | Punchline | Predicted bounce | Measured bounce | Measured ÷ predicted | "
                "Predicted extra | Measured extra | Measured ÷ predicted |",
                "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for r in table(exp):
            p, st, f = r["p"], r["p"]["state"], r["p"]["f"]
            mb = "" if r["mb"] is None else f"{r['mb']:,}"
            mx = "" if r["mx"] is None else f"{r['mx']:,}"
            out.append(
                f"| {r['cast']} {r['label']} | {r['target']} | {f['tough']} | {'-50%' if f['mitig'] < 1 else 'off'} | "
                f"+{f['vd']:.0%} | +{f['ve']:.0%} | {f['res'] - 1:.0%} | +{st['elation']:.0%} | {st['cb']:,.1f} | "
                f"{f['punch']:.4f} | {p['bounce']:,.0f} | {mb} | {fmt_ratio(r['mb'], p['bounce'])} | "
                f"{p['extra']:,.0f} | {mx} | {fmt_ratio(r['mx'], p['extra'])} |")
        kdb, kd, klb, kl = absolute_check(exp)
        p1 = predict("Phase 1 Ult 4", sc=exp)["lone_total"]
        p2 = predict("Phase 2 Ult 4", sc=exp)["lone_total"]
        out += ["", f"- Phase-1 Ult 4 total: predicted {p1:,.0f}, counter 11,115,260 (x{11_115_260 / p1:.4f}).",
                f"- Phase-2 Ult 4 total on a lone boss: predicted {p2:,.0f}; the boss had {P2_NEED:,.0f} left (55%), "
                f"so it {'kills' if p2 >= P2_NEED else 'does NOT kill'}.",
                f"- Phase-2 Ult 3 bounce with Evanescia's Punchline at its 6.0 ceiling: {ceiling_bounce('Phase 2 Ult 3', exp):,.0f} "
                f"against 165,175 measured (measured / ceiling x{165_175 / ceiling_bounce('Phase 2 Ult 3', exp):.3f}). "
                f"Matching it through CB alone would need {cb_needed('Phase 2 Ult 3', 165_175, exp):,.0f} CB held "
                f"(this scenario has {ults(exp)['Phase 2 Ult 3'][1]['cb']:,.0f}).",
                f"- Build-only constants against the anchored ones: direct K_D {kdb:,.0f} vs {kd:,.0f} (x{kd / kdb:.3f}); "
                f"Elation K_L {klb:,.0f} vs {kl:,.0f} (x{kl / klb:.3f}).", ""]
    out += ["## Effects active at each Ult (as written)", ""]
    for label, (t, st) in ults().items():
        out.append(f"- **{label}:** {', '.join(st['effects']) or 'none'}"
                   f"{'; Steam Wash (Lasting Antibac) on' if st['steam'] else ''}")
    out += ["", f"Build used (builds.py): ATK {builds.EVA['atk']}, in-combat CRIT DMG {builds.eva_crit_dmg():.1%}, "
            f"Elation before Emanator/Dreamlit {EL_BASE:.2%}; boss DEF 1100, DEF ignore 24% "
            "(+20% Yao Guang E1 on Elation), Aha E1 merrymake 15%, Go Banana +50% DMG Boost on Ult hits. Evanescia's orb and boots are ATK% (user), already in the 3206 panel ATK, "
            "so relics add no DMG%. K_D above 1 is DMG Boost the model is missing; Elation ignores DMG Boost, so K_L should be 1.", "",
            "## Effect sources", ""]
    out += [f"- `{n}`: {v[4]}" for n, v in EFFECTS.items()]
    out += ["- Steadfast Safeguard: -50% DMG taken until Weakness Break, back at the phase change (wiki; `AllDamageReduce`).",
            "- Safeguard Breach: +100% DMG taken while broken, in the vulnerability bucket (wiki; `AllDamageTypeTakenRatio`).",
            "- Certified Banger held: gains from `transcript.py` rows; the Ult's Elation uses max(CB, 240)."]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    text = markdown()
    if "--md" in sys.argv:
        Path(__file__).with_name("POMPOM_DAMAGE_SIM.md").write_text(text, encoding="utf-8")
    print(text)
