"""Light Cone effects backed by starrailres.

Rank data is available for the catalog. Conditional passive coverage varies.
Some effects are implemented in their owner's kit.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache

import roster


@dataclass(frozen=True)
class LightConeEffect:
    cone_id: str
    name: str
    superimposition: int
    # Combat-only conditional bonuses (do NOT double-count flat pre-battle stats already on panel)
    dmg_bonus: float = 0.0
    skill_dmg: float = 0.0
    ult_dmg: float = 0.0
    basic_dmg: float = 0.0
    elation_bonus: float = 0.0
    cr_bonus: float = 0.0
    cd_bonus: float = 0.0
    def_ignore: float = 0.0
    vuln: float = 0.0
    res_pen: float = 0.0
    # Teamwide combat buffs
    team_dmg: float = 0.0
    team_cd: float = 0.0
    team_cr: float = 0.0
    team_elation: float = 0.0
    team_def_ignore: float = 0.0
    team_vuln: float = 0.0
    team_spd_pct: float = 0.0
    # Action advance triggers (0.0..1.0)
    start_aa_self: float = 0.0
    ult_aa_team: float = 0.0
    ult_aa_self: float = 0.0
    basic_aa_self: float = 0.0
    # Energy & SP triggers
    start_energy: float = 0.0
    turn_energy: float = 0.0
    ult_energy: float = 0.0
    skill_energy: float = 0.0
    attack_energy: float = 0.0
    hit_energy: float = 0.0
    team_start_energy: float = 0.0
    start_sp: int = 0
    ult_sp: int = 0
    # Special Elation / Punchline triggers
    ult_punchline: int = 0
    skill_punchline: int = 0
    # Flag to indicate cone has a parsed combat effect
    has_effect: bool = True


@cache
def _raw_lc_tables() -> tuple[dict, dict]:
    lcs = json.loads((roster.DATA / "light_cones.json").read_text(encoding="utf-8"))
    ranks = json.loads((roster.DATA / "light_cone_ranks.json").read_text(encoding="utf-8"))
    return lcs, ranks


def _render_desc(desc: str, params: list[float]) -> str:
    s = re.sub(r"<[^>]+>", "", desc or "").replace("\n", " ")
    for idx, val in enumerate(params, 1):
        s = s.replace(f"#{idx}[i]%", f"{val * 100:.2f}%")
        s = s.replace(f"#{idx}[f1]%", f"{val * 100:.2f}%")
        s = s.replace(f"#{idx}[f2]%", f"{val * 100:.2f}%")
        s = s.replace(f"#{idx}[i]", f"{val:g}")
        s = s.replace(f"#{idx}[f1]", f"{val:g}")
    return s


def _pcts(sentence: str) -> list[float]:
    return [float(m) / 100.0 for m in re.findall(r"(\d+(?:\.\d+)?)%", sentence)]


def _nums(sentence: str) -> list[float]:
    return [float(m) for m in re.findall(r"(?<![.\d])(\d+(?:\.\d+)?)(?!%)", sentence)]


def _lerp(s1: float, s5: float, sup: int) -> float:
    return s1 + (s5 - s1) * (sup - 1) / 4.0


@cache
def get_lc_effect(cone_id: str, superimposition: int = 1) -> LightConeEffect:
    sup = max(1, min(5, int(superimposition)))
    lcs, ranks = _raw_lc_tables()
    cid = str(cone_id)
    lc = lcs.get(cid)
    if not lc:
        return LightConeEffect(cone_id=cid, name="Unknown", superimposition=sup, has_effect=False)
    name = lc["name"]
    rk = ranks.get(cid, {})
    p_tiers = rk.get("params") or [[]]
    params = p_tiers[min(sup - 1, len(p_tiers) - 1)] if p_tiers else []
    desc = _render_desc(rk.get("desc", ""), params)

    # ── Exact hand-verified overrides for key signature / utility / 4.7 cones ──
    # Note: cones whose mechanics are already handled verbatim by dedicated branches
    # in UniversalSim (Cosmic City, When She Decided to See, Mushy, Until the Flowers
    # Bloom Again, Summer Rides the Surf, Rise and Sing, Upon the First Echo of "Aha",
    # Swordplay) return neutral fields for the parts already handled there so nothing
    # is ever double-counted!
    if name in (
        "Welcome to the Cosmic City",
        "Dazzled by a Flowery World",
        "When She Decided to See",
        "Mushy Shroomy's Adventures",
        "Colors for Tomorrow",  # Equip46, 23055 OnBeforeSkillUse in PearlEngine
        "Until the Flowers Bloom Again",
        "Summer Rides the Surf",
        "Rise and Sing",
        'Upon the First Echo of "Aha"',
        "Swordplay",
        "Though Worlds Apart",  # Redoubt and healing in DanHengPT
        "Concert for Two",  # Live shield count in DanHengPT
    ):
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, has_effect=True)

    if name == "Never Forget Her Flame":
        # The Dahlia Sig (23050): +32%..72% Break DMG for Dance Partners + +1 SP on Weakness implant (handled in UniversalSim)
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, has_effect=True)
    if name == "Dance! Dance! Dance!":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, ult_aa_team=_lerp(0.16, 0.24, sup))
    if name == "A Star That Lights the Night":
        # Himeko • Nova Sig (23060): 32%..48% DEF ignore + +6 E on Assist Skill + up to 3x 20%..40% Assist/Ult DMG
        v_ign = _lerp(0.32, 0.48, sup)
        v_dmg = _lerp(0.20, 0.40, sup) * 3.0
        return LightConeEffect(
            cone_id=cid, name=name, superimposition=sup,
            skill_dmg=v_dmg, ult_dmg=v_dmg, def_ignore=v_ign, skill_energy=6.0,
        )
    if name == "Meshing Cogs":
        e = _lerp(4.0, 8.0, sup)
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, attack_energy=e, hit_energy=e)
    if name == "Memories of the Past":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, attack_energy=_lerp(4.0, 8.0, sup))
    if name == "Passkey":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, skill_energy=_lerp(8.0, 12.0, sup))
    if name == "Multiplication":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, basic_aa_self=_lerp(0.12, 0.20, sup))
    if name == "But the Battle Isn't Over":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, team_dmg=_lerp(0.30, 0.50, sup), ult_sp=1)
    if name == "Past Self in Mirror":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, team_dmg=_lerp(0.24, 0.40, sup), team_start_energy=_lerp(10.0, 20.0, sup), ult_sp=1)
    if name == "Earthly Escapade":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, team_cr=_lerp(0.10, 0.14, sup), team_cd=_lerp(0.28, 0.56, sup))
    if name == "A Grounded Ascent":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, skill_energy=_lerp(6.0, 8.0, sup), team_dmg=_lerp(0.30, 0.54, sup))
    if name == "If Time Were a Flower":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, start_energy=21.0, team_cd=_lerp(0.48, 0.96, sup))
    if name == "Resolution Shines As Pearls of Sweat":
        # 12%..16% DEF shred -> modeled as team_def_ignore
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, team_def_ignore=_lerp(0.12, 0.16, sup))
    if name == "Before the Tutorial Mission Starts":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, attack_energy=_lerp(4.0, 8.0, sup))
    if name == "Quid Pro Quo":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, turn_energy=_lerp(8.0, 16.0, sup) * 0.5)
    if name == "Shared Feeling":
        return LightConeEffect(cone_id=cid, name=name, superimposition=sup, skill_energy=_lerp(2.0, 4.0, sup))

    # ── General data-driven sentence parser covering all remaining 150+ cones ──
    dmg_b = skill_d = ult_d = basic_d = el_b = cr_b = cd_b = def_i = vuln = res_p = 0.0
    t_dmg = t_cd = t_cr = t_el = t_ign = t_vuln = t_spd = 0.0
    start_aa = ult_aa_team = ult_aa_self = basic_aa = 0.0
    start_e = turn_e = ult_e = skill_e = atk_e = hit_e = t_start_e = 0.0
    start_sp = ult_sp = ult_pl = skill_pl = 0

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", desc) if s.strip()]
    for idx_s, sent in enumerate(sentences):
        low = sent.lower()
        # Skip pure static stat sentence #1 (already included in pre-battle panel stats!)
        if idx_s == 0 and any(
            k in low for k in (
                "increases the wearer's atk by",
                "increases the wearer's max hp by",
                "increases the wearer's def by",
                "increases the wearer's crit rate by",
                "increases the wearer's crit dmg by",
                "increases the wearer's spd by",
                "increases the wearer's energy regeneration rate by",
                "increases the wearer's break effect by",
                "increases the wearer's effect hit rate by",
                "increases the wearer's outgoing healing by",
            )
        ) and not any(k in low for k in ("when ", "after ", "if ", "while ")):
            continue

        ps = _pcts(sent)
        ns = _nums(sent)
        is_team = ("all allies" in low or "all ally" in low or "allies'" in low or "the team" in low)
        # Detect stack cap multiplier (e.g. "stack up to 3 time(s)")
        m_stack = re.search(r"stack(?:ing|s)? up to (\d+)", low)
        stacks = min(4, int(m_stack.group(1))) if m_stack else 1

        # Action Advance
        if "action" in low and "advance" in low and ps:
            v = min(0.50, ps[0])
            if "entering combat" in low or "start of the battle" in low or "battle starts" in low:
                start_aa = max(start_aa, v)
            elif "ultimate" in low:
                if is_team:
                    ult_aa_team = max(ult_aa_team, v)
                else:
                    ult_aa_self = max(ult_aa_self, v)
            elif "basic atk" in low:
                basic_aa = max(basic_aa, v)

        # Energy regeneration
        if "energy" in low and ("regenerat" in low or "restor" in low or "recov" in low) and ns:
            e = min(30.0, ns[0])
            if "start of" in low or "entering" in low:
                if is_team:
                    t_start_e = max(t_start_e, e)
                else:
                    start_e = max(start_e, e)
            elif "ultimate" in low:
                ult_e = max(ult_e, e)
            elif "skill" in low:
                skill_e = max(skill_e, e)
            elif "attack" in low or "hits" in low:
                atk_e = max(atk_e, e)
            elif "hit" in low:
                hit_e = max(hit_e, e)

        # SP recovery
        if "skill point" in low and ("recov" in low or "regenerat" in low):
            if "ultimate" in low:
                ult_sp = max(ult_sp, 1)
            elif "start" in low or "entering" in low:
                start_sp = max(start_sp, 1)

        # Punchline
        if "punchline" in low and ns:
            pl = min(20, int(round(ns[0])))
            if "ultimate" in low:
                ult_pl = max(ult_pl, pl)
            elif "skill" in low:
                skill_pl = max(skill_pl, pl)

        # DEF ignore / DEF shred
        if ("ignore" in low and "def" in low) or ("def" in low and "decreas" in low):
            if ps:
                v = min(0.36, ps[0] * (stacks if stacks <= 3 else 1))
                if is_team or "decreas" in low:
                    t_ign = max(t_ign, v)
                else:
                    def_i = max(def_i, v)

        # Vulnerability / DMG taken
        if "dmg taken" in low or "damage taken" in low or "receive" in low and "more dmg" in low:
            if ps:
                v = min(0.35, ps[0] * (stacks if stacks <= 3 else 1))
                t_vuln = max(t_vuln, v)

        # RES PEN
        if "res pen" in low and ps:
            res_p = max(res_p, min(0.30, ps[0]))

        # Elation DMG / stat
        if "elation" in low and ps:
            v = min(0.60, ps[0] * (stacks if stacks <= 3 else 1))
            if is_team:
                t_el = max(t_el, v)
            else:
                el_b = max(el_b, v)

        # CRIT DMG / CRIT Rate
        if "crit dmg" in low and ps:
            v = min(0.80, ps[0] * (stacks if stacks <= 3 else 1))
            if is_team:
                t_cd = max(t_cd, v)
            else:
                cd_b = max(cd_b, v)
        if "crit rate" in low and ps:
            v = min(0.30, ps[0])
            if is_team:
                t_cr = max(t_cr, v)
            else:
                cr_b = max(cr_b, v)

        # General / Skill / Ult / Basic DMG%
        if "dmg" in low and ("increas" in low or "deals" in low) and ps and "crit dmg" not in low and "dmg taken" not in low:
            v = min(0.80, ps[0] * (stacks if stacks <= 3 else 1))
            if "ultimate" in low:
                ult_d = max(ult_d, v)
            elif "skill" in low:
                skill_d = max(skill_d, v)
            elif "basic atk" in low:
                basic_d = max(basic_d, v)
            elif is_team:
                t_dmg = max(t_dmg, v)
            else:
                dmg_b = max(dmg_b, v)

    return LightConeEffect(
        cone_id=cid,
        name=name,
        superimposition=sup,
        dmg_bonus=round(dmg_b, 4),
        skill_dmg=round(skill_d, 4),
        ult_dmg=round(ult_d, 4),
        basic_dmg=round(basic_d, 4),
        elation_bonus=round(el_b, 4),
        cr_bonus=round(cr_b, 4),
        cd_bonus=round(cd_b, 4),
        def_ignore=round(def_i, 4),
        vuln=round(vuln, 4),
        res_pen=round(res_p, 4),
        team_dmg=round(t_dmg, 4),
        team_cd=round(t_cd, 4),
        team_cr=round(t_cr, 4),
        team_elation=round(t_el, 4),
        team_def_ignore=round(t_ign, 4),
        team_vuln=round(t_vuln, 4),
        team_spd_pct=round(t_spd, 4),
        start_aa_self=round(start_aa, 4),
        ult_aa_team=round(ult_aa_team, 4),
        ult_aa_self=round(ult_aa_self, 4),
        basic_aa_self=round(basic_aa, 4),
        start_energy=round(start_e, 2),
        turn_energy=round(turn_e, 2),
        ult_energy=round(ult_e, 2),
        skill_energy=round(skill_e, 2),
        attack_energy=round(atk_e, 2),
        hit_energy=round(hit_e, 2),
        team_start_energy=round(t_start_e, 2),
        start_sp=start_sp,
        ult_sp=ult_sp,
        ult_punchline=ult_pl,
        skill_punchline=skill_pl,
        has_effect=True,
    )


if __name__ == "__main__":
    lcs = roster.all_light_cones()
    active = 0
    for lc in lcs:
        eff = get_lc_effect(lc["id"], 1)
        if any(
            getattr(eff, f)
            for f in (
                "dmg_bonus", "skill_dmg", "ult_dmg", "basic_dmg", "elation_bonus",
                "cr_bonus", "cd_bonus", "def_ignore", "vuln", "res_pen",
                "team_dmg", "team_cd", "team_cr", "team_elation", "team_def_ignore",
                "team_vuln", "start_aa_self", "ult_aa_team", "ult_aa_self", "basic_aa_self",
                "start_energy", "turn_energy", "ult_energy", "skill_energy", "attack_energy",
                "hit_energy", "team_start_energy", "start_sp", "ult_sp", "ult_punchline", "skill_punchline",
            )
        ) or lc["name"] in roster.FULL_KIT_CONES:
            active += 1
    print(f"Parsed {len(lcs)}/172 Light Cones ({active} with active combat triggers/buffs; rest are pure stat sticks already on panel).")
    for cid in ("23060", "21018", "20012", "23003", "23034", "23038"):
        print(" ", get_lc_effect(cid, 5))
