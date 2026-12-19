"""Universal King Pom-Pom Difficulty IV simulator + cold-start Bilevel Search.

Supports ANY 4 characters (all 99 in starrailres), ANY light cone (all 172),
and ANY cavern (34) + planar (30) relic set, with:
- Exact full-kit mechanics for 4.7 Elation units (SW999, Yao Guang, Sparxie, Pearl, Evanescia, Aeon Aha)
- Data-driven Lv 80 multipliers, scopes, elements, paths, and flat gear stats for all other units/cones/sets
- Encounter registry (currently `as_pompom_iv`, extensible to future bosses)
- Real-time progress callback for streaming UI updates.
"""

from __future__ import annotations

import copy
import math
import time
from dataclasses import dataclass, field
from random import Random
from typing import Callable

import light_cones
import roster

E80 = 7535.107
BIG_ATK, BIG_DEF, BIG_HP, BIG_SPD, BIG_CD = 300.0, 240.0, 600.0, 12.0, 0.30

BOSS_HP = {1: 19_357_998.0, 2: 23_229_598.0}
BOSS_TOUGH = {1: 440.0, 2: 770.0}
ANTIBAC_STACKS = {1: 2, 2: 4}
ANTIBAC_DR = {1: 0.44, 2: 0.22}
POMMY_TRUE = {1: 292_835.0, 2: 174_221.0}
BOSS_SPD = 175.4

ADD_SPECS = {
    1: [("Physical", 2_350_000.0), ("Fire", 2_350_000.0)],
    2: [
        ("Physical", 2_350_000.0),
        ("Fire", 2_350_000.0),
        ("Quantum", 2_050_000.0),
        ("Imaginary", 2_050_000.0),
    ],
}


def def_mult(ignore: float, enemy_lv: int = 90, atk_lv: int = 80) -> float:
    return 1000.0 / (1000.0 + (200.0 + 10.0 * enemy_lv) * max(0.0, 1.0 - ignore))


def punchline_mult(p: float) -> float:
    return 1.0 + 5.0 * p / (p + 240.0)


@dataclass
class UnitSpec:
    slot: int
    char_id: str
    name: str
    element: str
    path: str
    eidolon: int
    max_energy: float
    cone_id: str
    cone_name: str
    superimposition: int
    cavern_id: str
    cavern_name: str
    planar_id: str
    planar_name: str
    panel_spd: float
    cr: float        # fraction e.g. 0.661
    cd: float        # fraction e.g. 2.195
    atk: float
    defense: float
    hp: float
    dmg_bonus: float  # fraction e.g. 0.389
    full_kit: bool
    skill_profile: dict
    hp_scaling: bool = False
    trace_elation: float = 0.0
    cone_elation: float = 0.0
    cone_cd: float = 0.0
    err: float = 1.0
    auto_spd: bool = False
    spd_min: float = 100.0
    spd_max: float = 190.0
    no_boots_spd: float = 100.0
    base_atk: float = 1000.0
    base_hp: float = 2000.0
    base_def: float = 900.0
    orig_atk: float = 1800.0
    orig_hp: float = 3500.0
    orig_def: float = 1200.0
    assumed_spd_boots: bool = False
    spent_non_spd_rolls: float = 20.0

    def est_total_subs(self) -> int:
        spd_above_base = max(0.0, self.panel_spd - self.no_boots_spd)
        if spd_above_base > 16.0:
            spd_subs = max(0.0, spd_above_base - 25.0)
        else:
            spd_subs = spd_above_base
        return int(round(self.spent_non_spd_rolls + spd_subs / 2.3))

    def with_spd(self, new_spd: float) -> UnitSpec:
        """Return a copy with new_spd and realistic SPD-boots vs ATK%/HP%/DEF% boots trade-off."""
        cp = copy.deepcopy(self)
        cp.panel_spd = round(new_spd, 1)
        # If new_spd requires SPD boots (+25) when original stats were on main-stat boots,
        # subtract one main-stat boot (43.2% base ATK/HP or 54% base DEF).
        needs_spd_boots = new_spd > (self.no_boots_spd + 16.0)
        if needs_spd_boots and not self.assumed_spd_boots:
            if self.hp_scaling:
                cp.hp = max(1500.0, self.orig_hp - 0.432 * self.base_hp)
            elif self.char_id == "1503" or self.path == "Preservation":
                cp.defense = max(700.0, self.orig_def - 0.54 * self.base_def)
            else:
                cp.atk = max(900.0, self.orig_atk - 0.432 * self.base_atk)
        elif (not needs_spd_boots) and self.assumed_spd_boots:
            if self.hp_scaling:
                cp.hp = self.orig_hp + 0.432 * self.base_hp
            elif self.char_id == "1503" or self.path == "Preservation":
                cp.defense = self.orig_def + 0.54 * self.base_def
            else:
                cp.atk = self.orig_atk + 0.432 * self.base_atk
        else:
            cp.atk, cp.hp, cp.defense = self.orig_atk, self.orig_hp, self.orig_def
        return cp

    @classmethod
    def from_ui(cls, slot: int, raw: dict, max_subs: float = 40.0) -> UnitSpec:
        c = roster.character_by_id(raw["char_id"])
        lc = roster.light_cone_by_id(raw["cone_id"])
        cavs, plns = roster.all_relic_sets()
        cav = next((x for x in cavs if x["id"] == str(raw["cavern_id"])), cavs[0])
        pln = next((x for x in plns if x["id"] == str(raw["planar_id"])), plns[0])

        sup = max(1, min(5, int(raw.get("superimposition", 1))))
        eid = max(0, min(6, int(raw.get("eidolon", 0))))
        cr = float(raw.get("cr", c["default_panel"]["cr"] * 100.0))
        if cr > 1.5:
            cr /= 100.0
        cd = float(raw.get("cd", c["default_panel"]["cd"] * 100.0))
        if cd > 10.0:
            cd /= 100.0
        atk = float(raw.get("atk", c["default_panel"]["atk"]))
        defense = float(raw.get("defense", c["default_panel"]["defense"]))
        hp = float(raw.get("hp", c["default_panel"].get("hp", 3500.0)))
        dmg_bonus = float(raw.get("dmg_bonus", c["default_panel"].get("dmg_bonus", 0.0)))
        if dmg_bonus > 2.0:
            dmg_bonus /= 100.0

        # Base stats (character + light cone) for relic substat budget calculation
        base_atk = float(c["base_stats"]["atk"]) + float(lc["base_stats"]["atk"])
        base_hp = float(c["base_stats"]["hp"]) + float(lc["base_stats"]["hp"])
        base_def = float(c["base_stats"]["def"]) + float(lc["base_stats"]["def"])
        hp_scaling = bool(c.get("hp_scaling", False))

        # Compute realistic legal panel SPD bounds coupled to the relic substat budget
        # already consumed by the user's entered CR / CD / ATK / HP / DEF!
        base_spd = float(c["base_stats"]["spd"])
        trace_spd = float(c["trace_stats"].get("SpeedDelta", 0.0))
        cone_spd_pct = float(lc["flat_s1"].get("SpeedAddedRatio", 0.0))
        if cone_spd_pct and lc["flat_s5"].get("SpeedAddedRatio"):
            s1, s5 = cone_spd_pct, float(lc["flat_s5"]["SpeedAddedRatio"])
            cone_spd_pct = s1 + (s5 - s1) * (sup - 1) / 4.0
        relic_spd_pct = float(cav["flat_stats"].get("SpeedAddedRatio", 0.0)) + float(pln["flat_stats"].get("SpeedAddedRatio", 0.0))
        no_boots_spd = base_spd * (1.0 + cone_spd_pct + relic_spd_pct) + trace_spd

        # Estimate non-SPD substat rolls already spent on the entered build
        base_cr = float(c["base_stats"]["crit_rate"]) + float(c["trace_stats"].get("CriticalChanceBase", 0.0))
        base_cd = float(c["base_stats"]["crit_dmg"]) + float(c["trace_stats"].get("CriticalDamageBase", 0.0))
        # Account for 1 Crit body main stat (32.4% CR or 64.8% CD)
        cr_excess = max(0.0, cr - base_cr)
        cd_excess = max(0.0, cd - base_cd)
        if cd_excess >= 0.60:
            cd_excess = max(0.0, cd_excess - 0.648)
        elif cr_excess >= 0.30:
            cr_excess = max(0.0, cr_excess - 0.324)
        crit_rolls = cr_excess / 0.0291 + cd_excess / 0.0583

        # Detect whether entered ATK/HP/DEF implies main-stat boots (non-SPD boots)
        atk_ratio_est = max(0.0, (atk - 352.0) / max(1.0, base_atk) - 1.0 - float(c["trace_stats"].get("AttackAddedRatio", 0.0)))
        hp_ratio_est = max(0.0, (hp - 705.0) / max(1.0, base_hp) - 1.0 - float(c["trace_stats"].get("HPAddedRatio", 0.0)))
        def_ratio_est = max(0.0, defense / max(1.0, base_def) - 1.0 - float(c["trace_stats"].get("DefenceAddedRatio", 0.0)))
        is_support = c["id"] in ("1502", "1503") or c["path"] in ("Harmony", "Preservation", "Abundance")
        # High ATK% (>0.75) on DPS strongly indicates ATK% boots + ATK% orb/rope
        assumed_spd_boots = is_support or (atk_ratio_est < 0.72 and not hp_scaling)
        stat_rolls = (
            max(0.0, atk_ratio_est - (0.432 if not assumed_spd_boots else 0.0)) / 0.0389
            if not is_support else 0.0
        )
        spent_rolls = min(42.0, crit_rolls + stat_rolls)
        # Across 6 relics (user-chosen budget: 30 / 35 / 40 / 45 / 50 subs), remaining rolls for SPD
        max_spd_rolls = 22.0 if is_support else 16.0
        rem_spd_rolls = max(2.0, min(max_spd_rolls, max_subs - spent_rolls))
        max_spd_subs = rem_spd_rolls * 2.3

        spd_min = round(no_boots_spd, 1)
        # Without SPD boots: [no_boots_spd, no_boots_spd + max_spd_subs]
        # With SPD boots (+25, trading off main-stat boots via with_spd): up to no_boots_spd + 25 + max_spd_subs
        spd_max = round(no_boots_spd + 25.0 + max_spd_subs, 1)

        raw_spd = raw.get("spd")
        auto_spd = bool(raw.get("auto_spd", False)) or raw_spd in (None, "", "auto")
        if auto_spd:
            if not assumed_spd_boots:
                # Start from realistic non-SPD-boots build (e.g. ~115 on high-crit ATK-boots Evanescia)
                panel_spd = round(min(spd_max, no_boots_spd + min(6.0, max_spd_subs * 0.5)), 1)
            else:
                panel_spd = round(min(spd_max, no_boots_spd + 25.0 + min(14.0, max_spd_subs * 0.6)), 1)
        else:
            panel_spd = float(raw_spd)
            assumed_spd_boots = panel_spd > (no_boots_spd + 16.0)
            spd_min = min(spd_min, panel_spd)
            spd_max = max(spd_max, panel_spd)

        # Pre-battle ERR% (use user value if supplied, otherwise compute from planar/cone/path)
        raw_err = raw.get("err")
        if raw_err not in (None, ""):
            err = float(raw_err)
            if err > 10.0:
                err /= 100.0
        else:
            err = 1.0
            if pln["name"] in ("Sprightly Vonwacq", "Lushaka, the Sunken Seas"):
                err += 0.05
            if c["id"] in ("1502", "1503", "1505") or c["path"] in ("Harmony", "Preservation", "Abundance"):
                err += 0.1944
            if lc["name"] == "Until the Flowers Bloom Again":
                err += 0.208

        # Cone flat Elation (e.g. Mushy S1=12% .. S5=20%)
        cone_el = 0.0
        if lc["name"] == "Mushy Shroomy's Adventures":
            cone_el = 0.12 + 0.02 * (sup - 1)
        elif "ElationDamageAddedRatioBase" in lc["flat_s1"]:
            s1 = lc["flat_s1"]["ElationDamageAddedRatioBase"]
            s5 = lc["flat_s5"].get("ElationDamageAddedRatioBase", s1)
            cone_el = s1 + (s5 - s1) * (sup - 1) / 4.0

        return cls(
            slot=slot,
            char_id=c["id"],
            name=c["name"],
            element=c["element"],
            path=c["path"],
            eidolon=eid,
            max_energy=float(c["max_energy"] or 120),
            cone_id=lc["id"],
            cone_name=lc["name"],
            superimposition=sup,
            cavern_id=cav["id"],
            cavern_name=cav["name"],
            planar_id=pln["id"],
            planar_name=pln["name"],
            panel_spd=panel_spd,
            cr=cr,
            cd=cd,
            atk=atk,
            defense=defense,
            hp=hp,
            dmg_bonus=dmg_bonus,
            full_kit=c["full_kit"],
            skill_profile=c["skill_profile"],
            hp_scaling=hp_scaling,
            trace_elation=float(c["trace_stats"].get("ElationDamageAddedRatioBase", 0.0)),
            cone_elation=cone_el,
            err=err,
            auto_spd=auto_spd,
            spd_min=spd_min,
            spd_max=spd_max,
            no_boots_spd=round(no_boots_spd, 1),
            base_atk=base_atk,
            base_hp=base_hp,
            base_def=base_def,
            orig_atk=atk,
            orig_hp=hp,
            orig_def=defense,
            assumed_spd_boots=assumed_spd_boots,
            spent_non_spd_rolls=round(spent_rolls, 1),
        )


@dataclass
class Add:
    elem: str
    max_hp: float
    hp: float
    ff: bool = True
    tally: int = 0
    disheartened: bool = False
    dead: bool = False
    gauge: float = 10000.0
    spd: float = 158.0


SPECIAL_DIMENSION_CHARS = {
    "1511",  # Aeon ★ Aha (ABRACADABRA! Special Dimension)
    "1321",  # The Dahlia (The Heart Makes the Finest Tomb Special Dimension)
    "1309",  # Robin (Special Dimension)
    "1307",  # Black Swan / etc. (extensible)
}


class UniversalSim:
    """Action-steppable King Pom-Pom Difficulty IV simulator for any 4 UnitSpecs."""

    def __init__(
        self,
        units: list[UnitSpec],
        *,
        as_buff: str = "magic",
        tech_starter: int = 0,
        use_tech: list[bool] | None = None,
        active_dim_slot: int = -1,
        seed: int = 1,
        max_av: float = 200.0,
        forced_hits: list[int | None] | None = None,
    ):
        self.units = units
        self.as_buff = as_buff
        self.tech_starter = max(0, min(3, int(tech_starter)))
        self.use_tech = list(use_tech) if use_tech is not None else [True, True, True, True]
        self.active_dim_slot = active_dim_slot
        self.rng = Random(seed)
        self.max_av = max_av

        self.spd = [u.panel_spd + BIG_SPD for u in units]
        self.elation_slots = [i for i, u in enumerate(units) if u.path == "Elation"]
        self.n_elation = len(self.elation_slots)

        # Find special full-kit unit slots (-1 if not on team)
        self.sw_slot = self._find("1506")
        self.yg_slot = self._find("1502")
        self.sp_slot = self._find("1501")
        self.pe_slot = self._find("1503")
        self.eva_slot = self._find("1505")
        self.aha_slot = self._find("1511")
        self.waven_slot = self._find("1513")
        self.robin_slot = self._find("1512")
        self.himeko_slot = self._find("1510")
        self.march_slot = self._find("1224")
        self.tribbie_slot = self._find("1403")
        self.tingyun_slot = self._find("1202")
        self.dahlia_slot = self._find("1321")
        self.aha_cone_def_ign = any(u.cone_name == 'Upon the First Echo of "Aha"' for u in units)
        # Complete 172-Light-Cone passive effects for all 4 slots
        self.lc_effs = [light_cones.get_lc_effect(u.cone_id, u.superimposition) for u in units]
        self.lc_team_dmg = sum(e.team_dmg for e in self.lc_effs)
        self.lc_team_cd = sum(e.team_cd for e in self.lc_effs)
        self.lc_team_cr = sum(e.team_cr for e in self.lc_effs)
        self.lc_team_el = sum(e.team_elation for e in self.lc_effs)
        self.lc_team_ign = sum(e.team_def_ignore for e in self.lc_effs)
        self.lc_team_vuln = sum(e.team_vuln for e in self.lc_effs)

        # Aha Instant SPD
        s_sorted = sorted(self.spd, reverse=True)
        base_ispd = 106.0 if self.aha_slot >= 0 else 80.0
        self.aha_spd = base_ispd + (
            0.20 * s_sorted[0] + 0.10 * s_sorted[1] + 0.05 * s_sorted[2] + 0.025 * s_sorted[3]
        )

        # Gauges (Vonwacq / God's Moment of Joy -> -4000, Robin Tech -2000, Rise and Sing -3000, March Trace -2500)
        self.gauge = []
        for i, u in enumerate(units):
            g = 10000.0
            if u.planar_name == "Sprightly Vonwacq" and self.spd[i] >= 120.0:
                g -= 4000.0
            if u.planar_name == "God's Moment of Joy" and (u.path == "Elation" or u.trace_elation + u.cone_elation >= 0.40):
                g -= 4000.0
            if i == self.robin_slot and self.use_tech[i]:
                g -= 2000.0  # Technique: 20% AA
            if u.cone_name == "Rise and Sing":
                # S1=30% .. S5=40% combat-start AA (40% Vonwacq + 20% Tech + 40% S5 = 100% -> 0.0 AV!)
                g -= 3000.0 + 250.0 * (u.superimposition - 1)
            if i == self.march_slot:
                g -= 2500.0  # Trace Swan Soar: 25% AA on combat start
            if self.lc_effs[i].start_aa_self > 0:
                g -= 10000.0 * self.lc_effs[i].start_aa_self
            self.gauge.append(max(0.0, g))
        self.aha_gauge = 10000.0 if self.n_elation > 0 else float("inf")
        self.boss_gauge = 10000.0
        self.av = 0.0

        # Shared & per-unit resources
        self.sp = 5
        self.thrill = 0
        self.points = 0
        self.punchline_total = 0
        self.pommy = 0
        self.energy = [
            0.0 if u.char_id in ("1506", "1511") else (0.5 * u.max_energy + (15.0 if u.cone_name == "When She Decided to See" else 0.0))
            for u in units
        ]
        self.mmr = 0
        self.god = 0
        self.e2_bank = 0
        self.e2_given = 0
        self.city_ready = True
        self.city_basics = 0
        self.box_rate = 1.0
        self.item_weights = [1.0, 1.0, 1.0]
        self.ruinous_sw_ready = False

        # Evanescia / Aha resources
        self.eva_fox_acc = 0.0
        self.eva_party = 0.0
        self.eva_overflow = 0.0
        self.aha_wish = 5 if (self.aha_slot >= 0 and units[self.aha_slot].eidolon >= 1) else 0
        self.aha_heal_used = False
        self.ascend = 0
        self.aha_threshold = False
        self.aha_cd_buff = 0

        # Waveflair / Robin Summeretto / Himeko Nova / March Hunt / Tribbie / Tingyun state
        self.waven_fervor = 0
        self.waven_fervor_cap = 50 if (self.waven_slot >= 0 and units[self.waven_slot].eidolon >= 2) else 30
        self.waven_next_thresh = 10
        self.waven_spd_buff = 0
        self.waven_updraft = False
        self.waven_uptrend = False
        self.waven_cd_buff = 0
        self.robin_vibes = 0
        self.robin_songbirds = 0  # 0=none, 1=Bessie, 2=+Drummie, 3=+Paddie (Fever!)
        self.robin_fever = False
        self.robin_memo_gauge = float("inf")
        self.robin_cd_gauge = float("inf")
        self.robin_groove = 0
        self.robin_deliverer = False
        self.robin_e1_tally = 0.0
        self.robin_guest = 0 if self.robin_slot != 0 else 1
        self.robin_dmg_buff = 2 if (self.robin_slot >= 0 and self.use_tech[self.robin_slot]) else 0
        self.himeko_sem = 0
        self.himeko_ult_cnt = 0
        self.himeko_assist_uses = [1 if self.himeko_slot >= 0 else 0] * 4
        self.himeko_extra_assist_cnt = 0
        self.himeko_source = 0
        self.himeko_protocol = "verdict" if self.himeko_slot >= 0 else ""
        self.himeko_decim_charge = 0
        self.dahlia_partner = (self.tech_starter if self.tech_starter != self.dahlia_slot else (0 if self.dahlia_slot != 0 else 1)) if self.dahlia_slot >= 0 else -1
        dahlia_dim_on = (
            self.dahlia_slot >= 0
            and self.use_tech[self.dahlia_slot]
            and self.active_dim_slot in (-1, self.dahlia_slot)
        )
        self.dahlia_zone = 3 if dahlia_dim_on else 0
        self.dahlia_wilt = 3 if (self.dahlia_slot >= 0 and units[self.dahlia_slot].eidolon >= 2) else 0
        self.dahlia_e1_boss_used = False
        self.dahlia_e4_vuln = 0
        self.dahlia_fua_ready = True
        self.dahlia_sig_sp_ready = True
        self.march_shifu = self.tech_starter if (self.march_slot >= 0 and self.tech_starter != self.march_slot) else (0 if self.march_slot != 0 else 1)
        self.march_charge = (min(3, sum(1 for k, on in enumerate(self.use_tech) if on and k != self.march_slot)) if self.march_slot >= 0 else 0)
        self.march_ult_buff = False
        self.march_shifu_cd = 0
        self.march_swordplay = 0
        self.tribbie_num = 3 if (self.tribbie_slot >= 0 and self.use_tech[self.tribbie_slot]) else 0
        self.tribbie_zone = 0
        self.tribbie_fua_used = [False, False, False, False]
        self.tribbie_dmg_stacks = 0
        self.tingyun_bene_target = 0 if self.tingyun_slot != 0 else 1
        self.tingyun_bene_turns = 0
        self.tingyun_ult_dmg = 0
        self._in_reactive_proc = False
        self.p2_first: tuple[tuple[str, int], ...] = ()
        self.zero_tick: int = 0
        self.zero_at: list[int] = [0, 0, 0, 0]
        self.work_bliss: list[bool] = [False, False, False, False]
        self.p2_opening_pending: bool = False
        self.pending_e1_elation: int = 0

        # CB tracking
        self.cb_layers: list[list[list[int]]] = [[], [], [], []]
        self.pearl_cb = 0
        self.pearl_turn_cb = 0
        self.temp_cb_unit = -1
        self.temp_cb_amt = 0
        self.temp_pl_amt = 0

        # Buffs / debuffs
        self.zone = 3 if (self.yg_slot >= 0 and self.use_tech[self.yg_slot]) else 0
        self.fortune = 3 if any(u.cone_name == "When She Decided to See" for u in units) else 0
        self.diviner = False
        self.converging = False
        self.dream_cd = 0
        self.dream_target = -1
        self.keel_count = sum(1 for u in units if u.planar_name == "Broken Keel")
        self.lushaka_count = sum(1 for u in units if u.planar_name == "Lushaka, the Sunken Seas")
        self.respen = [0, 0, 0, 0]
        self.woe = 0
        self.fox_vuln = 0
        self.eva_cone_vuln = 0
        self.mushy_stacks = 0
        self.mushy_timer = 0
        self.generic_team_dmg = 0.0
        self.generic_team_cd = 0.0
        self.pearl_proc = [False, False, False, False]
        self.learn = 2 if self.pe_slot >= 0 else 0
        self.archetype = tech_starter if (self.pe_slot >= 0 and tech_starter != self.pe_slot) else (0 if self.pe_slot != 0 else 1)
        self.firewall = self.archetype if self.pe_slot >= 0 else -1

        self.extras: list[tuple[int, str]] = []
        self.pending_instants: list[int] = []
        self.pending_pommy = 0

        self.active_unit = -1
        self.active_extra = False
        self.active_kind = ""
        self.ult_window = "between turns"
        self.declined_mask = 0
        self.initialized = False
        self.record = False
        self.timeline: list[str] = []
        self.hit_seq: list[int] = []        # ally slot of each single-target boss/add hit, in order (RNG)
        # forced_hits[k] = ally slot the k-th single-target boss/add hit must land on (None = random).
        # The RNG draw still happens, so every other random roll stays as it would be.
        self.forced_hits = list(forced_hits or [])

        # Encounter (King Pom-Pom Difficulty IV)
        self.phase = 1
        self.boss_hp = BOSS_HP[1]
        self.boss_tough = BOSS_TOUGH[1]
        self.stacks = ANTIBAC_STACKS[1]
        self.steam_wash = True
        self.broken = False
        self.duty_prep_used = False
        self.duty_prep_active = False
        self.adds: list[Add] = []
        self.cleared = False
        self.wiped = False
        self.ally_max_hp = [u.hp + BIG_HP for u in units]
        self.ally_hp = list(self.ally_max_hp)
        self.ally_shield = [0.0, 0.0, 0.0, 0.0]
        self._spawn_phase(1)

    def _grant_party_shield(self, amt: float, cap_mult: float = 1.2):
        for k in range(4):
            cap = self.ally_max_hp[k] * cap_mult
            self.ally_shield[k] = min(cap, max(self.ally_shield[k], amt) if self.ally_shield[k] <= amt else self.ally_shield[k] + amt * 0.5)
        if self.robin_slot >= 0:
            self.robin_groove = min(4, self.robin_groove + 1)

    def _heal_party(self, amt: float = 0.0, pct: float = 0.0):
        for k in range(4):
            if self.ally_hp[k] > 0:
                self.ally_hp[k] = min(self.ally_max_hp[k], self.ally_hp[k] + amt + pct * self.ally_max_hp[k])
        if self.robin_slot >= 0:
            self.robin_groove = min(4, self.robin_groove + 1)

    def _enemy_hit(self, idx: int, raw_dmg: float):
        if self.wiped or self.cleared:
            return
        ally_def = self.units[idx].defense + BIG_DEF
        dmg = raw_dmg * (1100.0 / (1100.0 + ally_def))
        if self.pe_slot >= 0 and idx == self.firewall:
            dmg *= 0.80  # Pearl Firewall damage mitigation
        if self.ally_shield[idx] > 0:
            absorbed = min(self.ally_shield[idx], dmg)
            self.ally_shield[idx] -= absorbed
            dmg -= absorbed
        self.ally_hp[idx] = max(0.0, self.ally_hp[idx] - dmg)
        if self.lc_effs[idx].hit_energy > 0 and self.ally_hp[idx] > 0:
            self.gain_energy(idx, self.lc_effs[idx].hit_energy)
        if self.ally_hp[idx] <= 0.0:
            self.wiped = True
            self._log(f"[DOWN] {self.units[idx].name} defeated (0 HP) — run failed!")

    def _find(self, cid: str) -> int:
        for i, u in enumerate(self.units):
            if u.char_id == cid:
                return i
        return -1

    def _hit_target(self, rolled: int) -> int:
        k = len(self.hit_seq)
        if k < len(self.forced_hits) and self.forced_hits[k] is not None:
            return self.forced_hits[k]
        return rolled

    def _log(self, msg: str):
        if self.record:
            self.timeline.append(f"[AV {2000.0 - self.av:6.1f}] {msg}")

    def clone(self) -> UniversalSim:
        """Fast manual clone sharing immutable specs (~5-8x faster than copy.deepcopy)."""
        cp = object.__new__(UniversalSim)
        cp.__dict__.update(self.__dict__)
        # Re-create mutable RNG with exact internal state
        r = Random()
        r.setstate(self.rng.getstate())
        cp.rng = r
        # Shallow-copy mutable lists (only 1-2 levels deep where needed)
        cp.gauge = self.gauge.copy()
        cp.energy = self.energy.copy()
        cp.item_weights = self.item_weights.copy()
        cp.cb_layers = [[[a, d] for a, d in layers] for layers in self.cb_layers]
        cp.respen = self.respen.copy()
        cp.pearl_proc = self.pearl_proc.copy()
        cp.extras = self.extras.copy()
        cp.pending_instants = self.pending_instants.copy()
        cp.himeko_assist_uses = self.himeko_assist_uses.copy()
        cp.tribbie_fua_used = self.tribbie_fua_used.copy()
        cp.ally_hp = self.ally_hp.copy()
        cp.ally_shield = self.ally_shield.copy()
        cp.adds = [
            Add(a.elem, a.max_hp, a.hp, a.ff, a.tally, a.disheartened, a.dead, a.gauge, a.spd)
            for a in self.adds
        ]
        cp.timeline = self.timeline.copy() if self.record else []
        cp.hit_seq = self.hit_seq.copy()
        cp.zero_at = self.zero_at.copy()
        cp.work_bliss = self.work_bliss.copy()
        return cp

    def _adv_gauge(self, i: int, amt: float):
        was_pos = self.gauge[i] > 1e-9
        self.gauge[i] = max(0.0, self.gauge[i] - amt)
        if was_pos and self.gauge[i] <= 1e-9:
            self.zero_tick += 1
            self.zero_at[i] = self.zero_tick

    def init_battle(self):
        if self.initialized:
            return
        self.initialized = True
        for i in self.elation_slots:
            self.gain_cb(i, 20)
        # 50% AS starting Energy (240 E) triggers opening Master Fox before Pearl/Eva/YG Tech & Aha Instant!
        if self.eva_slot >= 0 and self.use_tech[self.eva_slot] and self.energy[self.eva_slot] >= 240.0:
            self.eva_fox_acc = 240.0
            self._resolve_triggers()
        if self.pe_slot >= 0 and self.use_tech[self.pe_slot]:
            self.gain_cb(self.pe_slot, 20)  # Pearl Technique (+20 CB -> feeds Eva Watch All Revels!)
            pe_def = self.units[self.pe_slot].defense + BIG_DEF
            self._grant_party_shield(0.18 * pe_def + 350.0)
        if self.n_elation > 0:
            self.gain_punchline(self.n_elation)
        # Evanescia Technique: +20 CB (+Energy via Talent) at battle start
        if self.eva_slot >= 0 and self.use_tech[self.eva_slot]:
            self.gain_cb(self.eva_slot, 20)
        # SW999 Funky Munch Bean ONLY triggers when entering combat on SW999 with Technique on
        if self.sw_slot >= 0 and self.use_tech[self.sw_slot] and self.tech_starter == self.sw_slot:
            self._top_loot_box(embedded=False, fixed_cb=99)
        if self.yg_slot >= 0 and self.use_tech[self.yg_slot]:
            self.gain_punchline(3)
            self.gain_energy(self.yg_slot, 30.0)
            self._log("[TECH] Yao Guang SKILL (+3 PL, +30 E)")
        # Aeon ★ Aha Technique (Special Dimension): opening 20-Punchline Aha Instant at 0.0 AV!
        if self.aha_slot >= 0 and self.use_tech[self.aha_slot] and self.active_dim_slot in (-1, self.aha_slot):
            self.do_instant(fixed=20)
        if self.pending_e1_elation > 0:
            self._fire_e1_elation()
        # Waveflair Technique: +2 Fervor, +20 CB, 100% ATK AoE Quantum
        if self.waven_slot >= 0 and self.use_tech[self.waven_slot]:
            self.gain_cb(self.waven_slot, 20)
            self.waven_fervor = min(self.waven_fervor_cap, self.waven_fervor + 2)
            for t in self.live_targets():
                self._deal_hit(self.waven_slot, t, 1.00, kind="ordinary", tough_dmg=10.0)
        # Robin Summeretto Technique: +6 Vibes, +30% team DMG for 2 turns
        if self.robin_slot >= 0 and self.use_tech[self.robin_slot]:
            self.robin_vibes = 6
            self.robin_dmg_buff = 2
        # Himeko Nova Technique: auto-Skill at 0.0 AV (+30 E, Navigator's Semaphore + Verdict)
        if self.himeko_slot >= 0 and self.use_tech[self.himeko_slot]:
            self.himeko_sem = 3
            self.gain_energy(self.himeko_slot, 30.0)
        # March 7th Hunt Technique: +30 E
        if self.march_slot >= 0 and self.use_tech[self.march_slot]:
            self.gain_energy(self.march_slot, 30.0)
        # Tribbie Trace: +30 E at battle start
        if self.tribbie_slot >= 0:
            self.gain_energy(self.tribbie_slot, 30.0)
        # Tingyun Technique: can be cast twice before battle (+100 E -> full 130/130 Ult at 0.0 AV!)
        if self.tingyun_slot >= 0 and self.use_tech[self.tingyun_slot]:
            self.gain_energy(self.tingyun_slot, 100.0)
        # The Dahlia Talent + Technique: +35 E, Zone active (WBE +50%), E2 Wilt active (-23% DEF)
        if self.dahlia_slot >= 0:
            self.gain_energy(self.dahlia_slot, 35.0)
            if self.units[self.dahlia_slot].cone_name == "Never Forget Her Flame" and self.dahlia_wilt > 0 and self.dahlia_sig_sp_ready:
                self.dahlia_sig_sp_ready = False
                self.sp = min(5, self.sp + 1)
        # Apply Light Cone combat-start Energy / SP triggers across all 172 cones
        for k, eff in enumerate(self.lc_effs):
            if eff.start_energy > 0:
                self.gain_energy(k, eff.start_energy)
            if eff.team_start_energy > 0:
                for m in range(4):
                    self.gain_energy(m, eff.team_start_energy)
            if eff.start_sp > 0:
                self.sp = min(5, self.sp + eff.start_sp)
        # King Pom-Pom Phase 1 opening Extra Action at 0.0 AV: Soulmend Shears hits a random ally (+10 base Energy)
        hit_slot = self._hit_target(self.rng.randrange(4))
        self.gain_energy(hit_slot, 10.0)
        self._enemy_hit(hit_slot, 1650.0)
        self.hit_seq.append(hit_slot)
        self._log(f"[BOSS] OPENING: Soulmend Shears hits {self.units[hit_slot].name} (+10 E, HP {self.ally_hp[hit_slot]:.0f}/{self.ally_max_hp[hit_slot]:.0f})")
        self._resolve_triggers()

    def _spawn_phase(self, phase: int):
        self.phase = phase
        self.boss_hp = BOSS_HP[phase]
        self.boss_tough = BOSS_TOUGH[phase]
        self.stacks = ANTIBAC_STACKS[phase]
        self.steam_wash = True
        self.broken = False
        self.duty_prep_used = False
        self.duty_prep_active = False
        self.boss_gauge = 10000.0
        self.adds = [Add(e, hp, hp) for e, hp in ADD_SPECS[phase]]
        self.dahlia_e1_boss_used = False
        if self.dahlia_slot >= 0 and self.units[self.dahlia_slot].eidolon >= 2:
            self.dahlia_wilt = 3  # E2: immediately inflicts Wilt on enemies entering field!
        self._log(f"=== PHASE {phase} START (Boss HP {self.boss_hp:,.0f}, Tough {self.boss_tough:.0f}) ===")
        if phase == 2:
            # Defer Phase 2 double opening until any carried-over Phase 1 E1 Elation Skill resolves!
            self.p2_opening_pending = True

    def _flush_p2_opening(self):
        if not self.p2_opening_pending or self.cleared or self.wiped:
            return
        self.p2_opening_pending = False
        # King Pom-Pom Phase 2 opening double AoE:
        # 1) Potent Foam Soap AoE (+10 E, +2 PL, applies Work Is Bliss! 1T to all allies)
        # 2) Any triggered Alloy Pommy EB resolves in between
        # 3) Zero-Blind-Spot Cleanse AoE (+10 E, +3 PL)
        for k in range(4):
            self.gain_energy(k, 10.0)
            self._enemy_hit(k, 1200.0)
            self.work_bliss[k] = True
        self.gain_punchline(2)
        self._log("[BOSS] OPENING 1: Potent Foam Soap AoE (+10 E, +2 PL, Work Is Bliss! to party)")
        self._resolve_triggers()
        if not self.cleared and not self.wiped:
            for k in range(4):
                self.gain_energy(k, 10.0)
                self._enemy_hit(k, 1200.0)
            self.gain_punchline(3)
            self._log("[BOSS] OPENING 2: Zero-Blind-Spot Cleanse AoE (+10 E, +3 PL)")
            self._resolve_triggers()

    def cb(self, i: int) -> int:
        if i == self.pe_slot:
            return self.pearl_cb
        base = sum(a for a, _ in self.cb_layers[i])
        if self.temp_cb_unit == i:
            base += self.temp_cb_amt
        return base

    def gain_cb(self, i: int, amt: int, temp: bool = False, couple: bool = True):
        if amt <= 0 or i < 0:
            return
        if i == self.pe_slot:
            cap = 75 if self.ascend > 0 else 50
            self.pearl_cb = min(cap, self.pearl_cb + amt)
            if self.eva_slot >= 0 and i != self.eva_slot and couple:
                self.gain_cb(self.eva_slot, int(0.5 * amt), couple=True)
            return
        if temp:
            self.temp_cb_unit = i
            self.temp_cb_amt += amt
            if i == self.eva_slot:
                if self.ascend > 0:
                    self.eva_party += amt
                if couple:
                    self.gain_energy(i, min(100, amt), couple=False)
            elif self.eva_slot >= 0 and couple:
                # Evanescia A2 Watch All Revels: 50% (+50% of that at E2 => 75%) of teammates' CB gain
                mult = 0.75 if self.units[self.eva_slot].eidolon >= 2 else 0.50
                self.gain_cb(self.eva_slot, int(mult * amt), couple=True)
        else:
            dur = 3 if i == self.yg_slot else 2
            self.cb_layers[i].append([amt, dur])
            if i == self.eva_slot:
                if self.ascend > 0:
                    self.eva_party += amt
                if couple:
                    self.gain_energy(i, min(100, amt), couple=False)
            elif self.eva_slot >= 0 and couple:
                # Evanescia A2 Watch All Revels: 50% (+50% of that at E2 => 75%) of teammates' CB gain
                mult = 0.75 if self.units[self.eva_slot].eidolon >= 2 else 0.50
                self.gain_cb(self.eva_slot, int(mult * amt), couple=True)

    def gain_mmr(self, amt: int):
        if amt <= 0 or self.sw_slot < 0:
            return
        cap = 420 if self.ascend > 0 else 300
        before = self.mmr
        self.mmr = min(cap, self.mmr + amt)
        delta = self.mmr - before
        if self.god > 0 and delta > 0 and self.units[self.sw_slot].eidolon >= 2:
            self.e2_bank += delta
            while self.e2_bank >= 120 * (self.e2_given + 1):
                self.e2_given += 1
                self.god += 1
                self.extras.append((self.sw_slot, "e2"))

    def gain_punchline(self, n: int, temp: bool = False):
        if n <= 0:
            return
        self.points += n
        self.punchline_total += n
        self.pommy += n
        if temp:
            self.temp_pl_amt += n
        else:
            self.gain_mmr(n)

    def gain_energy(self, i: int, base: float = 0.0, fixed: float = 0.0, couple: bool = True, count_fox: bool = True):
        if i < 0 or i in (self.sw_slot, self.aha_slot):
            return
        u = self.units[i]
        err = u.err + (0.12 if (u.cone_name == "When She Decided to See" and self.fortune > 0) else 0.0)
        gain = base * err + fixed
        if i == self.eva_slot and gain > 0:
            banked = 0.0
            if self.ascend > 0 and count_fox:
                spill = max(0.0, self.energy[i] + gain - u.max_energy)
                cap_ov = 240.0 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 60.0
                prev_ov = self.eva_overflow
                self.eva_overflow = min(cap_ov, prev_ov + spill)
                banked = self.eva_overflow - prev_ov
            self.energy[i] = min(u.max_energy, self.energy[i] + gain)
            fox_gain = gain - banked
            if count_fox and fox_gain > 0:
                self.eva_fox_acc = min(240.0, self.eva_fox_acc + min(240.0, fox_gain))
            if couple:
                self.gain_cb(i, int(min(100.0, gain)), couple=False)
            return
        self.energy[i] = min(u.max_energy, self.energy[i] + gain)

    def live_targets(self) -> list[str | Add]:
        out: list[str | Add] = []
        if self.boss_hp > 0:
            out.append("boss")
        for a in self.adds:
            if not a.dead:
                out.append(a)
        return out

    def boss_weakness_protected(self) -> bool:
        return self.duty_prep_active or any(a.ff and not a.dead for a in self.adds)

    def boss_immune(self, elem: str) -> bool:
        return any(a.ff and not a.dead and a.elem == elem for a in self.adds)

    def elation_stat(self, i: int) -> float:
        u = self.units[i]
        magic = 0.0
        if self.as_buff == "magic":
            magic = (0.0, 0.10, 0.20, 0.30, 0.60)[min(4, self.n_elation)]
        div = 0.10 if (self.diviner and any(x.cavern_name == "Diviner of Distant Reach" for x in self.units)) else 0.0
        dream = 0.16 if (self.dream_target == i) else 0.0

        def _own(idx: int) -> float:
            ux = self.units[idx]
            val = ux.trace_elation + ux.cone_elation
            if ux.planar_name == "Punklorde Stage Zero":
                val += 0.08
            if idx == self.sw_slot and self.spd[idx] >= 160.0:
                val += 0.50 + min(100, math.floor(self.spd[idx] - 160.0)) * 0.02
            elif idx == self.yg_slot and self.spd[idx] >= 120.0:
                val += 0.30 + min(200, math.floor(self.spd[idx] - 120.0)) * 0.01
            elif idx == self.sp_slot:
                val += min(0.80, max(0, math.floor((ux.atk + BIG_ATK - 2000.0) / 100.0)) * 0.05)
            elif idx == self.pe_slot and (ux.defense + BIG_DEF) >= 2400.0:
                val += 0.32 + min(36, math.floor((ux.defense + BIG_DEF - 2400.0) / 100.0)) * 0.03
            elif idx == self.aha_slot:
                val += 1.50 if self.spd[idx] >= 150.0 else (1.20 if self.spd[idx] >= 125.0 else 0.0)
            elif idx == self.eva_slot:
                _, cd_eva = self.crit_stats(idx)
                val += 0.20 * cd_eva
            elif idx == self.waven_slot:
                # Trace Party in Perfect Paradise (SPD->Elation) + Revel in Raging Tides + Summer Rides the Surf
                eff_spd = self.spd[idx] * (1.0 + (0.39 if self.waven_spd_buff > 0 else 0.0) + (0.24 if self.waven_updraft else 0.0))
                val += min(0.80, max(0.0, (eff_spd - 120.0) * 0.015) + 0.30)
                if self.waven_uptrend:
                    val += 0.40
            if self.waven_slot >= 0:
                val += 0.25  # Revel in Raging Tides teamwide Elation
            if self.aha_slot >= 0 and idx == (self.waven_slot if self.waven_slot >= 0 else 0):
                val += 0.25  # Emanator of Elation (+25% Elation on target)
            val += self.lc_effs[idx].elation_bonus + self.lc_team_el
            return val

        yg_direct = (_own(self.yg_slot) + div + magic + (0.16 if self.dream_target == self.yg_slot else 0.0)) if self.yg_slot >= 0 else 0.0
        if i == self.yg_slot:
            return yg_direct * (1.20 if self.zone > 0 else 1.0)
        zone_share = 0.20 * yg_direct if (self.yg_slot >= 0 and self.zone > 0) else 0.0
        return _own(i) + div + magic + dream + zone_share

    def crit_stats(self, i: int) -> tuple[float, float]:
        u = self.units[i]
        cr = u.cr + (0.10 if self.fortune > 0 else 0.0) + self.lc_effs[i].cr_bonus + self.lc_team_cr
        cd = u.cd + BIG_CD + (0.30 if self.fortune > 0 else 0.0) + self.lc_effs[i].cd_bonus + self.lc_team_cd
        cd += 0.10 * self.keel_count + (0.12 if self.dream_cd > 0 else 0.0) + (0.40 if self.aha_cd_buff > 0 else 0.0)
        cd += self.generic_team_cd
        if self.waven_cd_buff > 0:
            cd += 0.40
        if self.march_shifu_cd > 0 and i == self.march_shifu:
            cd += 0.60
        if self.himeko_slot >= 0 and i == self.himeko_slot:
            cd += 1.00  # Talent Of Fire and Far Faring: +100% CRIT DMG
        if self.himeko_slot >= 0 and self.himeko_sem > 0:
            cd += 1.25  # Companion Protocol: Decimation (+125% team CRIT DMG)
        if self.robin_slot >= 0 and i == self.robin_slot:
            cr += 0.50  # Trace Rebuilt Harmony: +50% CRIT Rate for Robin & Songbirds
        if self.sp_slot >= 0:
            cd += min(0.80, 0.08 * self.points)
        if self.converging and any(x.planar_name == "City of Converging Stars" for x in self.units):
            cd += 0.12
        if u.planar_name == "Punklorde Stage Zero":
            cd += 0.32
        if i == self.sw_slot:
            used = min(self.mmr, max(0, math.ceil((1.0 - cr) / 0.004 - 1e-9)))
            cr = min(1.0, cr + 0.004 * used)
            cd += 0.008 * (self.mmr - used) + (0.40 if self.ascend > 0 else 0.0)
        elif i == self.yg_slot:
            if u.cavern_name == "Diviner of Distant Reach":
                cr += 0.18 if u.panel_spd >= 160.0 else (0.10 if u.panel_spd >= 120.0 else 0.0)
            cd += 0.60
        elif i == self.eva_slot:
            cr += 0.30
        elif i == self.aha_slot and self.ascend > 0:
            cr += 0.20 if u.eidolon >= 2 else 0.12
        return min(1.0, cr), cd

    def _deal_hit(
        self,
        unit: int,
        target: str | Add,
        coef: float,
        *,
        kind: str = "elation",
        elem: str | None = None,
        points: int | None = None,
        original: float = 1.0,
        merry: float = 0.0,
        is_skill: bool = False,
        is_ult: bool = False,
        stat_unit: int | None = None,
        tough_dmg: float = 0.0,
    ) -> float:
        su = unit if stat_unit is None else stat_unit
        u = self.units[su]
        el = self.units[unit].element if elem is None else elem

        if target == "boss":
            if self.boss_hp <= 0 or self.boss_immune(el):
                return 0.0
            res = 0.0 if el in ("Physical", "Fire", "Quantum", "Imaginary") else 0.60
            dr = 1.0 - (1.0 - (0.50 if not self.broken else 0.0)) * (1.0 - ANTIBAC_DR[self.phase] * self.stacks)
            vuln = (
                (0.16 if self.woe > 0 else 0.0)
                + (0.20 if (self.sw_slot >= 0 and self.units[self.sw_slot].eidolon >= 1 and self.god > 0) else 0.0)
                + (0.12 if self.fox_vuln > 0 else 0.0)
                + (0.15 if self.eva_cone_vuln > 0 else 0.0)
                + (0.375 if self.tribbie_zone > 0 else 0.0)
                + ((0.0, 0.112, 0.168, 0.224)[min(3, self.robin_songbirds)])
                + (0.12 if self.dahlia_e4_vuln > 0 else 0.0)
                + (1.00 if self.broken else 0.0)
            )
            tough_mult = 1.0 if (self.broken or (self.phase == 2 and not self.steam_wash)) else 0.9
        else:
            assert isinstance(target, Add)
            if target.dead or (target.ff and target.elem == el):
                return 0.0
            res = (0.80 if target.elem == el else 0.0) - (0.60 if target.disheartened and target.elem == el else 0.0)
            dr = 0.75 if target.ff else 0.0
            vuln = (
                (0.16 if self.woe > 0 else 0.0)
                + (0.20 if (self.sw_slot >= 0 and self.units[self.sw_slot].eidolon >= 1 and self.god > 0) else 0.0)
                + (0.375 if self.tribbie_zone > 0 else 0.0)
                + ((0.0, 0.112, 0.168, 0.224)[min(3, self.robin_songbirds)])
                + (0.12 if self.dahlia_e4_vuln > 0 else 0.0)
                + (0.30 if target.disheartened else 0.0)
            )
            tough_mult = 0.9

        himeko_rp = 0.0
        if self.himeko_slot >= 0:
            he = self.units[self.himeko_slot].eidolon
            if su == self.himeko_slot:
                himeko_rp = 0.25 + (0.10 if he >= 4 else 0.0) + (0.20 if he >= 6 else 0.0)
            elif he >= 4:
                himeko_rp = 0.25
        res_pen = (
            (0.20 if self.respen[su] > 0 else 0.0)
            + (0.20 if (su == self.eva_slot and u.eidolon >= 1) else 0.0)
            + (0.24 if (su == self.waven_slot and u.eidolon >= 1) else 0.0)
            + (0.18 if (self.robin_slot >= 0 and self.units[self.robin_slot].eidolon >= 2) else 0.0)
            + (0.30 if self.tribbie_num > 0 else 0.0)
            + (0.20 if (self.dahlia_slot >= 0 and self.units[self.dahlia_slot].eidolon >= 2) else 0.0)
            + himeko_rp
        )
        cr, cd = self.crit_stats(su)
        crit_m = (1.0 + cd) if (cr >= 1.0 or self.rng.random() < cr) else 1.0

        eff_su = self.lc_effs[su]
        vuln += eff_su.vuln + self.lc_team_vuln
        res_pen += eff_su.res_pen
        robin_def_ign = (0.175 + 0.005 * self.robin_vibes) if self.robin_fever else 0.0
        dahlia_def_shred = 0.23 if self.dahlia_wilt > 0 else 0.0
        if kind == "elation":
            vuln += 0.15 + (0.10 * self.mushy_stacks if self.mushy_timer > 0 else 0.0)
            ign = (0.16 if self.aha_cone_def_ign else 0.0) + robin_def_ign + dahlia_def_shred + eff_su.def_ignore + self.lc_team_ign
            if self.yg_slot >= 0 and self.units[self.yg_slot].eidolon >= 1:
                ign += 0.20
            if u.cavern_name == "Ever-Glorious Magical Girl":
                ign += 0.10 + min(10, self.punchline_total // 5) * 0.01
            if u.cone_name == "Welcome to the Cosmic City":
                ign += 0.20 + 0.04 * (u.superimposition - 1)
            if su == self.eva_slot and self.ascend > 0:
                ign += 0.24 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 0.10
            if su == self.aha_slot and self.ascend > 0:
                ign += 0.60 if u.eidolon >= 2 else 0.30
            if self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 1:
                merry += 0.15
            pts = self.cb(su) if points is None else points
            el_val = self.elation_stat(su)
            dmg = (
                E80 * coef * original * crit_m * (1.0 + el_val) * punchline_mult(pts)
                * (1.0 + merry) * def_mult(ign) * (1.0 - (res - res_pen))
                * (1.0 + vuln) * (1.0 - dr) * tough_mult
            )
        else:
            if is_skill:
                vuln += 0.25
            boost = (
                u.dmg_bonus
                + eff_su.dmg_bonus
                + self.lc_team_dmg
                + (eff_su.skill_dmg if is_skill else 0.0)
                + (eff_su.ult_dmg if is_ult else 0.0)
                + (0.50 if (self.as_buff == "banana" and (is_skill or is_ult)) else 0.0)
                + self.generic_team_dmg
            )
            if self.robin_dmg_buff > 0:
                boost += 0.30
            if self.robin_deliverer:
                boost += 0.15  # World-Remaking Deliverer 4pc team +15% DMG
            if self.himeko_sem > 0:
                boost += 0.25
                if su == self.himeko_slot:
                    boost += 1.25 + (1.25 if is_ult else 0.0)
            if su == self.tribbie_slot:
                boost += 0.72 * min(3, self.tribbie_dmg_stacks)
            if self.tingyun_ult_dmg > 0 and su == self.tingyun_bene_target:
                boost += 0.65
            if su == self.march_slot and u.cone_name == "Swordplay":
                boost += min(5, self.march_swordplay) * (0.08 + 0.02 * (u.superimposition - 1))
            if su == self.pe_slot:
                base_stat = u.defense + BIG_DEF
            elif u.hp_scaling or su in (self.robin_slot, self.tribbie_slot):
                base_stat = u.hp + BIG_HP
                if su == self.robin_slot and self.robin_deliverer:
                    base_stat *= 1.24  # World-Remaking Deliverer 4pc +24% Max HP
                if su == self.tribbie_slot and self.tribbie_zone > 0:
                    base_stat += 0.09 * sum(self.ally_max_hp)
            else:
                base_stat = u.atk + BIG_ATK + (110.0 * self.lushaka_count if su == 0 else 0.0)
                if self.robin_slot >= 0 and self.robin_vibes > 0:
                    base_stat += (0.18 + 0.005 * self.robin_vibes) * self.ally_max_hp[self.robin_slot]
                if self.tingyun_bene_turns > 0 and su == self.tingyun_bene_target:
                    base_stat += min(0.625 * u.base_atk, 0.30 * (self.units[self.tingyun_slot].atk + BIG_ATK))
            ign_ord = (0.16 if self.aha_cone_def_ign else 0.0) + robin_def_ign + dahlia_def_shred + eff_su.def_ignore + self.lc_team_ign
            dmg = (
                base_stat * coef * original * crit_m * (1.0 + boost)
                * def_mult(ign_ord) * (1.0 - (res - res_pen)) * (1.0 + vuln) * (1.0 - dr) * tough_mult
            )

        wbe = 1.50 if self.dahlia_zone > 0 else 1.0
        eff_tough = tough_dmg * wbe
        bypass_weak = (unit == self.himeko_slot) or (el in ("Physical", "Fire", "Quantum", "Imaginary")) or (self.dahlia_wilt > 0)
        self._apply_dmg(target, dmg, tough_dmg=eff_tough if (target == "boss" and bypass_weak) else 0.0, killer=unit)
        # The Dahlia Zone Super Break conversion (even while unbroken!)
        if self.dahlia_slot >= 0 and self.dahlia_zone > 0 and eff_tough > 0 and target == "boss" and self.boss_hp > 0:
            de = self.units[self.dahlia_slot].eidolon
            is_dp = unit in (self.dahlia_slot, self.dahlia_partner)
            if is_dp or de >= 1:
                sb_mult = (0.75 + (0.40 if (is_dp and de >= 1) else 0.0))
                be_val = (1.50 if (is_dp and de >= 6) else 0.0) + 0.80
                brk_bonus = 0.32 if (is_dp and self.units[self.dahlia_slot].cone_name == "Never Forget Her Flame") else 0.0
                ign_sb = min(1.0, (0.16 if self.aha_cone_def_ign else 0.0) + robin_def_ign + dahlia_def_shred + self.lc_team_ign)
                sb_dmg = 3767.55 * (eff_tough / 10.0) * sb_mult * (1.0 + be_val) * (1.0 + brk_bonus) * def_mult(ign_sb) * (1.0 - (res - res_pen)) * (1.0 + vuln) * (1.0 - dr)
                self._apply_dmg("boss", sb_dmg)
                dmg += sb_dmg
        if self.robin_slot >= 0 and self.units[self.robin_slot].eidolon >= 1 and dmg > 0:
            self.robin_e1_tally += dmg
        return dmg

    def _apply_dmg(self, target: str | Add, dmg: float, tough_dmg: float = 0.0, bypass_wp: bool = False, killer: int = -1):
        if target == "boss":
            if self.boss_hp <= 0:
                return
            self.boss_hp = max(0.0, self.boss_hp - dmg)
            if tough_dmg > 0 and not self.broken and (bypass_wp or not self.boss_weakness_protected()):
                self.boss_tough = max(0.0, self.boss_tough - tough_dmg)
                if self.boss_tough <= 1e-6:
                    self._break_boss()
            if (
                self.phase == 2
                and not self.steam_wash
                and not self.broken
                and not self.duty_prep_used
                and self.boss_hp > 0
                and self.boss_hp <= 0.50 * BOSS_HP[2]
            ):
                self.duty_prep_used = True
                self.duty_prep_active = True
        else:
            assert isinstance(target, Add)
            if target.dead:
                return
            target.hp = max(0.0, target.hp - dmg)
            if target.hp <= 0.0:
                target.dead = True
                target.ff = False
                self.converging = True
                self.pommy += 80
                if killer >= 0:
                    self.gain_energy(killer, 10.0)

    def _break_boss(self):
        self.broken = True
        self.duty_prep_active = False
        self.boss_gauge = 150.0 * BOSS_SPD
        self._log(f"[BREAK] BOSS WEAKNESS BROKEN (Phase {self.phase}) — Ruinous Embers refills all Ults & heals 50% HP!")
        self._heal_party(pct=0.50)
        for i, u in enumerate(self.units):
            if i == self.sw_slot:
                self.mmr = max(self.mmr, 60)
                self.ruinous_sw_ready = True
            elif i == self.aha_slot:
                self.aha_wish = max(self.aha_wish, 8)
            elif i == self.eva_slot:
                fill = max(0.0, u.max_energy - self.energy[i])
                self.energy[i] = u.max_energy
                if fill > 0:
                    self.eva_fox_acc = min(240.0, self.eva_fox_acc + min(240.0, fill))
            else:
                self.energy[i] = u.max_energy

    def _tally_adds(self, targets: list[str | Add], elation_atk: bool):
        inc = 2 if elation_atk else 1
        for t in targets:
            if isinstance(t, Add) and not t.dead and t.ff:
                t.tally += inc
                if t.tally >= 16:
                    t.ff = False
                    t.disheartened = True
                    t.hp = max(1.0, t.hp - 0.30 * t.max_hp)

    def _waven_cheers(self):
        if self.waven_slot < 0 or self.cleared:
            return
        i = self.waven_slot
        live = self.live_targets()
        if not live:
            return
        pts = max(self.cb(i), 20)
        self._log("[FuA] Aventurine Waveflair: Cheers! To Summer's Blaze")
        if self.units[i].cone_name == "Summer Rides the Surf":
            self.waven_updraft = True
            self.waven_uptrend = True
        for t in live:
            self._deal_hit(i, t, 0.75, kind="elation", points=pts, tough_dmg=10.0)
        for _ in range(10):
            lv = self.live_targets()
            if not lv:
                break
            self._deal_hit(i, self.rng.choice(lv), 0.225, kind="elation", points=pts, tough_dmg=2.5)
        self._tally_adds(live, True)
        self.gain_energy(i, 5.0)
        self._resolve_triggers()

    def _gain_fervor(self, n: int):
        if self.waven_slot < 0 or n <= 0 or self.cleared:
            return
        self.waven_fervor = min(self.waven_fervor_cap, self.waven_fervor + n)
        u = self.units[self.waven_slot]
        max_th = 50 if u.eidolon >= 2 else (30 if u.eidolon >= 1 else 10)
        while self.waven_next_thresh <= max_th and self.waven_fervor >= self.waven_next_thresh and not self.cleared:
            self.waven_next_thresh += 10
            self._waven_cheers()

    def _gain_robin_vibes(self, amt: int):
        if self.robin_slot < 0 or amt <= 0 or self.cleared:
            return
        u = self.units[self.robin_slot]
        v_cap = 70 if u.eidolon >= 2 else 50
        self.robin_vibes = min(v_cap, self.robin_vibes + amt)
        # Trace Improvised Blues: consume 1 Groove -> +15 fixed Energy
        if self.robin_groove > 0:
            self.robin_groove -= 1
            self.gain_energy(self.robin_slot, fixed=15.0)
        # Auto-summon Drummie (6+ Vibes) and Paddie (12+ Vibes -> Fever Zone!)
        if self.robin_songbirds >= 1:
            if self.robin_songbirds < 2 and self.robin_vibes >= 6:
                self.robin_songbirds = 2
                self.gain_energy(self.robin_slot, 20.0)
            if self.robin_songbirds < 3 and self.robin_vibes >= 12:
                self.robin_songbirds = 3
                self.gain_energy(self.robin_slot, 20.0)
                if not self.robin_fever:
                    self.robin_fever = True
                    self.robin_memo_gauge = 10000.0
                    self.robin_cd_gauge = 10000.0
                    if u.eidolon >= 4:
                        self.robin_vibes = min(v_cap, self.robin_vibes + 12)
                    self._log(f"[ROBIN] FEVER ZONE ACTIVE (Vibes={self.robin_vibes}, DEF Ign={17.5 + 0.5*self.robin_vibes:.1f}%)")

    def _robin_songbird_attack(self):
        if self.robin_slot < 0 or self.cleared:
            return
        i = self.robin_slot
        live = self.live_targets()
        if not live:
            return
        # Songbirds Max HP = 70% of Robin Max HP; Chirrup Quartet = 210% Songbirds Max HP (= 1.47x Robin Max HP)
        dmg_mult = 1.0 + 0.84 + 0.028 * self.robin_vibes
        if self.units[i].eidolon >= 6:
            dmg_mult *= 2.0
        for t in live:
            self._deal_hit(i, t, 1.47, kind="ordinary", original=dmg_mult, tough_dmg=15.0)
        if self.units[i].eidolon >= 1 and self.robin_e1_tally > 0 and self.boss_hp > 0:
            true_dmg = (0.11 + 0.001 * self.robin_vibes) * self.robin_e1_tally
            self.robin_e1_tally *= 0.50  # E1 clears 50% of tally (keeps 50%!)
            self._apply_dmg("boss", true_dmg)
        self._tally_adds(live, False)
        self._resolve_triggers()

    def _himeko_assist_skill(self, caster: int = -1):
        if self.himeko_slot < 0 or self.cleared:
            return
        i = self.himeko_slot
        u = self.units[i]
        live = self.live_targets()
        if not live:
            return
        orig = (1.30 if u.eidolon >= 2 else 1.0) * (1.75 if u.eidolon >= 6 else 1.0)
        is_self = (caster < 0 or caster == i)
        if is_self:
            self._log("[FuA] Himeko Nova: Assist Skill (auto)")
        aoe_c = 2.50 if is_self else 2.00
        b_c = 0.39 if is_self else 0.30
        n_b = (4 if is_self else 3) + (1 if u.eidolon >= 1 else 0)
        for t in live:
            self._deal_hit(i, t, aoe_c, kind="ordinary", original=orig, is_skill=True, tough_dmg=20.0)
        for _ in range(n_b):
            lv = self.live_targets()
            if not lv:
                break
            self._deal_hit(i, self.rng.choice(lv), b_c, kind="ordinary", original=orig, is_skill=True, tough_dmg=5.0)
        self._tally_adds(live, False)
        # Himeko Assist Skill energy (+15 base + A Star That Lights the Night +6 E!)
        self.gain_energy(i, 15.0 + self.lc_effs[i].skill_energy)
        if u.eidolon >= 6:
            self.himeko_source = min(6, self.himeko_source + 1)
        self._resolve_triggers()

    def _dahlia_fua(self):
        if self.dahlia_slot < 0 or self.cleared:
            return
        i = self.dahlia_slot
        u = self.units[i]
        n_hits = 10 if u.eidolon >= 4 else 5
        if u.eidolon >= 4:
            self.dahlia_e4_vuln = 2
        live = self.live_targets()
        if not live:
            return
        self._log(f"[FuA] The Dahlia: Talent Follow-up ({n_hits} hits)")
        for _ in range(n_hits):
            lv = self.live_targets()
            if not lv:
                break
            rt = self.rng.choice(lv)
            self._deal_hit(i, rt, 0.375, kind="ordinary", tough_dmg=5.0)
        self._tally_adds(live, False)
        # Trace Outgrow the Old, Espouse the New: +20 fixed Fire Toughness to Wilt targets + 10% Max Energy!
        if self.dahlia_wilt > 0 and self.boss_hp > 0:
            self._apply_dmg("boss", 0.0, tough_dmg=20.0 * (1.5 if self.dahlia_zone > 0 else 1.0), bypass_wp=True)
            self.gain_energy(i, fixed=0.10 * u.max_energy)
        self.gain_energy(i, 10.0)
        self.sp = min(5, self.sp + 1)  # Trace Lament, Lost Soul: +1 SP
        if u.eidolon >= 6:
            # E6: advances BOTH Dance Partners by 20%!
            self.gauge[i] = max(0.0, self.gauge[i] - 2000.0)
            if self.dahlia_partner >= 0:
                self.gauge[self.dahlia_partner] = max(0.0, self.gauge[self.dahlia_partner] - 2000.0)
        self._resolve_triggers()

    def _tribbie_fua(self):
        if self.tribbie_slot < 0 or self.cleared:
            return
        i = self.tribbie_slot
        live = self.live_targets()
        if not live:
            return
        self._log("[FuA] Tribbie: Busy as Tribbie (AoE)")
        for t in live:
            self._deal_hit(i, t, 0.225, kind="ordinary", tough_dmg=10.0)
        self._tally_adds(live, False)
        self.gain_energy(i, 5.0)
        self.tribbie_dmg_stacks = min(3, self.tribbie_dmg_stacks + 1)
        self._resolve_triggers()

    def _post_attack_procs(self, unit: int, hit_targets: list[str | Add], spent_sp: bool = False):
        if self.pearl_proc[unit] and hit_targets:
            self.pearl_proc[unit] = False
            pts = self.cb(unit)
            if pts > 0:
                coef = (0.10, 0.15, 0.20, 0.40)[min(3, max(0, self.n_elation - 1))]
                for t in hit_targets:
                    self._deal_hit(unit, t, coef, kind="elation", points=pts)
        if self.yg_slot >= 0 and self.cb(self.yg_slot) > 0 and hit_targets:
            yg_cb = self.cb(self.yg_slot)
            gb_orig = (1.40 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 1.20) if self.ascend > 0 else 1.0
            for _ in range(2 if spent_sp else 1):
                lv = [t for t in hit_targets if (self.boss_hp > 0 if t == "boss" else not t.dead)]
                if not lv:
                    break
                tgt = self.rng.choice(lv)
                su = unit if self.elation_stat(unit) >= self.elation_stat(self.yg_slot) else self.yg_slot
                self._deal_hit(unit, tgt, 0.20, kind="elation", points=yg_cb, original=gb_orig, stat_unit=su, elem=self.units[unit].element)
        if self._in_reactive_proc or not hit_targets or self.cleared:
            return
        self._in_reactive_proc = True
        try:
            # Tribbie: +1.5 Energy per enemy hit + Zone Additional DMG + E1 24% True DMG
            if self.tribbie_slot >= 0 and unit != self.tribbie_slot:
                self.gain_energy(self.tribbie_slot, 1.5 * len(hit_targets))
            if self.tribbie_slot >= 0 and self.tribbie_zone > 0 and self.boss_hp > 0:
                t_dmg = 0.0
                for _ in range(len(hit_targets)):
                    t_dmg += self._deal_hit(self.tribbie_slot, "boss", 0.15, kind="ordinary")
                if self.units[self.tribbie_slot].eidolon >= 1 and t_dmg > 0 and self.boss_hp > 0:
                    self._apply_dmg("boss", 0.24 * t_dmg * 3.0)  # E1 24% of attack total DMG as True DMG to boss
            # Waveflair: teammate attack grants +2 Fervor (+2 more under Faces of Elation ★ Three-Card Monte!), +1 PL, +40% team CD
            if self.waven_slot >= 0 and unit != self.waven_slot:
                self.waven_cd_buff = 2
                three_card = (self.ascend > 0 and self.aha_slot >= 0 and self.n_elation == 2)
                self.gain_punchline(3 if three_card else 1)
                if three_card:
                    self.gain_cb(self.waven_slot, 2)
                self._gain_fervor(4 if three_card else 2)
            # Robin Summeretto: ally attack grants Vibes (+ Groove energy + Fever Zone auto-summon)
            if self.robin_slot >= 0:
                v_add = 1 + (2 if unit == self.robin_guest else 0) + (2 if self.units[self.robin_slot].eidolon >= 2 else 0)
                self._gain_robin_vibes(v_add)
            # March 7th Hunt: Shifu attacks grant Charge (+ E2 60% ATK FuA -> +1 Charge, +5 E)
            if self.march_slot >= 0 and unit == self.march_shifu:
                self.march_charge += 1
                if self.units[self.march_slot].eidolon >= 2 and self.boss_hp > 0:
                    self._log("[FuA] March 7th: E2 Shifu Follow-up -> King Pom-Pom")
                    self.march_swordplay = min(5, self.march_swordplay + 1)
                    self._deal_hit(self.march_slot, "boss", 0.60, kind="ordinary", tough_dmg=10.0)
                    self.gain_energy(self.march_slot, 5.0)
                    self.march_charge += 1
                if self.march_charge >= 7 and not any(u == self.march_slot and k == "march_eba" for u, k in self.extras):
                    self.extras.append((self.march_slot, "march_eba"))
            # Tingyun Benediction: +50% ATK Lightning Additional DMG on Shifu/Beneficiary attack
            if self.tingyun_slot >= 0 and self.tingyun_bene_turns > 0 and unit == self.tingyun_bene_target and self.boss_hp > 0:
                self._deal_hit(self.tingyun_slot, "boss", 0.50, kind="ordinary", stat_unit=unit)
            # Himeko • Nova Companion Protocol: Decimation (free Assist Skill every 6/9 enemy hits)
            if self.himeko_slot >= 0 and self.himeko_sem > 0 and unit != self.himeko_slot and not self.cleared:
                self.himeko_decim_charge += len(hit_targets)
                req_c = 6 if self.units[self.himeko_slot].eidolon >= 1 else 9
                if self.himeko_decim_charge >= req_c:
                    self.himeko_decim_charge -= req_c
                    self._himeko_assist_skill(caster=self.himeko_slot)
            # The Dahlia: E1 25% Max Toughness fixed chunk + Talent FuA (E4 10 hits + E6 20% AA to Dance Partners)
            if self.dahlia_slot >= 0 and unit == self.dahlia_partner and not self.cleared:
                de = self.units[self.dahlia_slot].eidolon
                if de >= 1 and not self.dahlia_e1_boss_used and "boss" in hit_targets and self.boss_hp > 0:
                    self.dahlia_e1_boss_used = True
                    chunk = min(300.0, max(10.0, 0.25 * BOSS_TOUGH[self.phase]))
                    self._apply_dmg("boss", 0.0, tough_dmg=chunk, bypass_wp=True)
                    self._log(f"[DAHLIA] E1: -{chunk:.0f} fixed Boss Toughness!")
                if self.dahlia_fua_ready:
                    self.dahlia_fua_ready = False
                    self._dahlia_fua()
        finally:
            self._in_reactive_proc = False

    def _resolve_pommy(self):
        while self.pommy >= 80 and self.boss_hp > 0:
            self.pommy -= 80
            self._apply_dmg("boss", POMMY_TRUE[self.phase], tough_dmg=100.0, bypass_wp=True)
            if self.stacks > 0:
                self.stacks -= 1
                self._log(f"[POMMY] Alloy Pommy EB (-80 Charge, rem {self.pommy}): -100 Tough, Antibac={self.stacks}")
                if self.stacks == 0:
                    self._apply_dmg("boss", math.floor(0.10 * BOSS_HP[self.phase]), tough_dmg=0.0)
                    self.steam_wash = False
                    self._log(f"[POMMY] Steam Wash EXITS (-10% Boss HP True DMG, Tough={self.boss_tough:.0f})")
            else:
                self._log(f"[POMMY] Alloy Pommy EB (-80 Charge, rem {self.pommy}): -100 Tough (Boss HP {self.boss_hp/BOSS_HP[self.phase]*100:.1f}%, Tough={self.boss_tough:.0f})")

    def _resolve_triggers(self, defer_pommy: bool = False):
        if self.aha_slot >= 0 and self.points >= 40 and not self.aha_threshold:
            self.aha_threshold = True
            self.aha_cd_buff = 3
            self.aha_wish = min(10, self.aha_wish + 1)
            self._log("[PROC] Aeon ★ Aha: Work Wonders with THEM (+40% team CD, +1 Wishpower)")
        # HSR priority: Follow-Up Attacks (Master Fox) resolve BEFORE Extra Turns (Alloy Pommy EB, E1 Elation Skill)
        if self.eva_slot >= 0 and not self.cleared:
            guard = 0
            while self.eva_fox_acc >= 240.0 and not self.cleared and guard < 6:
                guard += 1
                self.eva_fox_acc -= 240.0
                ev = self.eva_slot
                self.fox_vuln = 3
                self._log("[FuA] Evanescia: Master Fox")
                live = self.live_targets()
                if live:
                    pts = self.cb(ev)
                    for t in live:
                        self._deal_hit(ev, t, 1.00, kind="ordinary", tough_dmg=10.0)
                        if pts > 0:
                            self._deal_hit(ev, t, 0.25, kind="elation", points=pts)
                    self._tally_adds(live, True)
                    self._post_attack_procs(ev, live)
                self.gain_energy(ev, 10.0)
                if self.units[ev].eidolon >= 1:
                    self.pending_e1_elation += 1
                if self.boss_hp <= 0:
                    if self.phase == 1:
                        self._spawn_phase(2)
                    else:
                        self.cleared = True
                        break
        if defer_pommy:
            return
        self._resolve_pommy()
        if self.boss_hp <= 0 or (self.aha_slot >= 0 and self.boss_hp <= 0.10 * BOSS_HP[self.phase] and self.boss_hp < BOSS_HP[self.phase] * 0.99):
            # Aeon ★ Aha Talent: The True Story of Aha (Elation Debt capped at 10% target Max HP)
            if self.boss_hp > 0:
                self.boss_hp = 0.0
            if self.phase == 1:
                self._spawn_phase(2)
            else:
                self.cleared = True
                return
        # Do NOT force E1 Elation Skill ahead of ready Player Ults or queued Extra Turns;
        # settle() resolves pending_e1_elation in exact HSR priority order (and carries it
        # into Phase 2 before Potent Foam Soap if Ults finish Phase 1 first!).
        if (
            self.pending_e1_elation > 0
            and not self.extras
            and not self.p2_opening_pending
            and not self.cleared
            and not any(self.can_ult(k) for k in range(4))
        ):
            while self.pending_e1_elation > 0 and not self.cleared and not any(self.can_ult(k) for k in range(4)):
                self._fire_e1_elation()

    def _fire_e1_elation(self):
        if self.eva_slot < 0 or self.cleared or self.pending_e1_elation <= 0:
            return
        ev = self.eva_slot
        self.pending_e1_elation -= 1
        self._log("[FuA] Evanescia: E1 Elation Skill")
        if self.units[ev].cone_name == "Until the Flowers Bloom Again":
            self.eva_cone_vuln = 2
        lv2 = self.live_targets()
        if lv2:
            pts2 = self.cb(ev)
            for t in lv2:
                self._deal_hit(ev, t, 1.10, kind="elation", points=pts2, tough_dmg=15.0)
            self._post_attack_procs(ev, lv2)
        self.gain_cb(ev, 15)
        self.gain_energy(ev, 5.0)
        self._resolve_pommy()
        self.declined_mask = 0
        if self.boss_hp <= 0 or (
            self.aha_slot >= 0
            and self.boss_hp <= 0.10 * BOSS_HP[self.phase]
            and self.boss_hp < BOSS_HP[self.phase] * 0.99
        ):
            if self.boss_hp > 0:
                self.boss_hp = 0.0
            if self.phase == 1:
                self._spawn_phase(2)
            else:
                self.cleared = True

    def _top_loot_box(self, embedded: bool = False, fixed_cb: int | None = None, proc_tag: str = ""):
        if self.sw_slot < 0:
            return
        live = self.live_targets()
        if not live:
            return
        w = list(self.item_weights)
        w[1] *= 10.0 if self.sp <= 1 else (0.001 if self.sp >= 5 else (0.1 if self.sp >= 4 else 1.0))
        w[2] *= 10.0 if self.mmr < 60 else (0.001 if self.mmr >= 300 else (0.1 if self.mmr >= 120 else 1.0))
        r = self.rng.random() * sum(w)
        item = 0 if r < w[0] else (1 if r < w[0] + w[1] else 2)
        self.item_weights = [1.0, 1.0, 1.0]
        self.item_weights[item] = 0.01 * w[item]

        orig = 1.0 + (0.15 * min(2, self.mmr // 60) if embedded else 0.0)
        pts = self.cb(self.sw_slot) if fixed_cb is None else fixed_cb
        coef = 0.90 / len(live)
        tot = 0.0
        for t in live:
            tot += self._deal_hit(self.sw_slot, t, coef, kind="elation", points=pts, original=orig, tough_dmg=0.0 if embedded else 10.0)
        item_name = "+20% Bonus DMG"
        if item == 0 and tot > 0:
            lv2 = self.live_targets()
            if lv2:
                hi = max(lv2, key=lambda t: self.boss_hp if t == "boss" else t.hp)
                self._apply_dmg(hi, 0.20 * tot)
        elif item == 1:
            self.sp = min(5, self.sp + 2)
            item_name = "+2 SP"
        else:
            self.gain_punchline(3)
            item_name = "+3 Punchline"
        src = proc_tag or ("EBA embedded" if embedded else "Funky Munch Bean (99 CB)" if fixed_cb == 99 else "Top Loot Box")
        if embedded:
            self._log(f"  [{src}] SW999 Top Loot Box -> {item_name}")
        else:
            self._log(f"[PROC] SW999 Top Loot Box ({src}) -> {item_name}")
        if not embedded:
            self._tally_adds(live, True)
            self._post_attack_procs(self.sw_slot, live)

    def _sp_trigger_box(self):
        if self.sw_slot >= 0 and self.god > 0 and self.cb(self.sw_slot) > 0:
            rate_now = self.box_rate
            if rate_now >= 1.0 or self.rng.random() < rate_now:
                self.box_rate *= 0.2
                self._top_loot_box(embedded=False, proc_tag=f"SP-spend proc {rate_now*100:.0f}% RNG")
                self._resolve_triggers()

    def _sw_eba(self):
        sw = self.sw_slot
        pts = self.cb(sw)
        kind = "elation" if pts > 0 else "ordinary"
        orig = 1.0 + 0.15 * min(2, self.mmr // 60)
        for box_idx, n_b in enumerate((33, 33, 34), 1):
            live = self.live_targets()
            if not live:
                break
            if len(live) == 1:
                self._deal_hit(sw, live[0], 0.024 * n_b, kind=kind, points=pts, original=orig, tough_dmg=10.0 if live[0] == "boss" else 0.0)
            else:
                cnts = [0] * len(live)
                for _ in range(n_b):
                    cnts[self.rng.randrange(len(live))] += 1
                for idx, c in enumerate(cnts):
                    if c > 0:
                        t = live[idx]
                        self._deal_hit(sw, t, 0.024 * c, kind=kind, points=pts, original=orig, tough_dmg=(10.0 * c / n_b) if t == "boss" else 0.0)
            self._top_loot_box(embedded=True, proc_tag=f"EBA Box {box_idx}/3")
            orig = 1.0 + 0.15 * min(2, self.mmr // 60)
            self._resolve_triggers()
            if self.cleared:
                return
        live = self.live_targets()
        if live:
            for t in live:
                self._deal_hit(sw, t, 1.0 / len(live), kind=kind, points=pts, original=orig)
            self._tally_adds(live, pts > 0)
            self._post_attack_procs(sw, live)
            self._resolve_triggers()
        self.god -= 1
        if not self.city_ready:
            self.city_basics += 1
            if self.city_basics >= 3:
                self.city_ready, self.city_basics = True, 0
        if self.god <= 0:
            self.god = 0
            self.mmr = int(0.20 * self.mmr) if self.units[sw].eidolon >= 1 else 0
            self.e2_bank = self.e2_given = 0

    def do_instant(self, fixed: int = 0):
        n = fixed if fixed > 0 else self.points
        if fixed == 0:
            self.points = 0
            self.aha_gauge = 10000.0
        self._log(f"[AHA] Aha Instant ({'fixed ' if fixed else 'natural '}{n} PL)")
        mushy_used = 0
        total_inst_dmg = 0.0
        for i in self.elation_slots:
            if self.cleared:
                return
            u = self.units[i]
            if u.cone_name == "Mushy Shroomy's Adventures":
                mushy_used += 1
                self.mushy_stacks = max(self.mushy_stacks, mushy_used)
                self.mushy_timer = 2
            merry = 0.0
            if self.as_buff == "empire" and i == 0:
                self.gain_punchline(10)
                merry = 0.20
            if i == self.pe_slot:
                self.pearl_proc = [True, True, True, True]
                self.gain_energy(i, 5.0)
            elif i == self.yg_slot:
                self.diviner = True
                self.woe = 3
                live = self.live_targets()
                if live:
                    for t in live:
                        total_inst_dmg += self._deal_hit(i, t, 1.00, kind="elation", points=n, merry=merry, tough_dmg=15.0)
                    for _ in range(5):
                        lv = self.live_targets()
                        if not lv:
                            break
                        total_inst_dmg += self._deal_hit(i, self.rng.choice(lv), 0.20, kind="elation", points=n, merry=merry, tough_dmg=5.0)
                    self._tally_adds(live, True)
                    self._post_attack_procs(i, live)
                self.sp = min(5, self.sp + 1)
                self.gain_energy(i, 5.0)
            elif i == self.sp_slot:
                live = self.live_targets()
                if live:
                    for t in live:
                        total_inst_dmg += self._deal_hit(i, t, 0.50, kind="elation", points=n, merry=merry, tough_dmg=10.0)
                    for _ in range(20):
                        lv = self.live_targets()
                        if not lv:
                            break
                        total_inst_dmg += self._deal_hit(i, self.rng.choice(lv), 0.25, kind="elation", points=n, merry=merry, tough_dmg=1.5)
                    self._tally_adds(live, True)
                    self._post_attack_procs(i, live)
                self.thrill += 2
                self.gain_energy(i, 5.0)
            elif i == self.sw_slot:
                if self.god > 0:
                    live = self.live_targets()
                    for _ in range(6):
                        lv = self.live_targets()
                        if not lv:
                            break
                        total_inst_dmg += self._deal_hit(i, self.rng.choice(lv), 0.90, kind="elation", points=n, merry=merry, tough_dmg=5.0)
                    if live:
                        self._tally_adds(live, True)
                        self._post_attack_procs(i, live)
                    self.box_rate = 1.0
                else:
                    self.gain_mmr(15)
                self.gain_mmr((20 if n >= 20 else 0) + (20 if n >= 40 else 0))
            elif i == self.eva_slot:
                if u.cone_name == "Until the Flowers Bloom Again":
                    self.eva_cone_vuln = 2
                live = self.live_targets()
                for t in live:
                    total_inst_dmg += self._deal_hit(i, t, 1.10, kind="elation", points=n, merry=merry, tough_dmg=15.0)
                if live:
                    self._tally_adds(live, True)
                    self._post_attack_procs(i, live)
                self.gain_cb(i, 15 if u.eidolon >= 1 else 5)
                self.gain_energy(i, 5.0)
            elif i == self.aha_slot:
                live = self.live_targets()
                for t in live:
                    total_inst_dmg += self._deal_hit(i, t, 0.60, kind="elation", points=n, merry=merry, tough_dmg=10.0)
                if live and total_inst_dmg > 0:
                    for t in live:
                        self._apply_dmg(t, 0.20 * total_inst_dmg / len(live))
                if live:
                    self._tally_adds(live, True)
                    self._post_attack_procs(i, live)
                self.aha_wish = min(10, self.aha_wish + 1)
            elif i == self.waven_slot:
                # All In! To Summer's Blaze: 75% AoE + 10x 22.5% + Fervor x 26.2% Quantum Elation
                if u.cone_name == "Summer Rides the Surf":
                    self.waven_updraft = True
                    self.waven_uptrend = True
                fervor_used = self.waven_fervor
                self.waven_fervor = 4 if u.eidolon >= 2 else 0
                self.waven_next_thresh = 10
                live = self.live_targets()
                for t in live:
                    total_inst_dmg += self._deal_hit(i, t, 0.75, kind="elation", points=n, merry=merry, tough_dmg=10.0)
                for _ in range(10):
                    lv = self.live_targets()
                    if not lv:
                        break
                    total_inst_dmg += self._deal_hit(i, self.rng.choice(lv), 0.225, kind="elation", points=n, merry=merry, tough_dmg=2.5)
                for _ in range(fervor_used):
                    lv = self.live_targets()
                    if not lv:
                        break
                    total_inst_dmg += self._deal_hit(i, self.rng.choice(lv), 0.262, kind="elation", points=n, merry=merry, tough_dmg=2.0)
                if live:
                    self._tally_adds(live, True)
                    self._post_attack_procs(i, live)
                self.gain_energy(i, 5.0)
            else:
                # Generic Elation character
                live = self.live_targets()
                coef = max(0.5, u.skill_profile.get("elation_coef", 0.8))
                for t in live:
                    total_inst_dmg += self._deal_hit(i, t, coef, kind="elation", points=n, merry=merry, tough_dmg=10.0)
                if live:
                    self._tally_adds(live, True)
                    self._post_attack_procs(i, live)
                self.gain_energy(i, 5.0)
            self._resolve_triggers()

        for i in self.elation_slots:
            self.gain_cb(i, n)
        if fixed == 0:
            self.aha_threshold = False
            self.gain_punchline(self.n_elation)
        elif fixed >= 40 and self.ascend == 0:
            # Yao Guang Ult's 40-PL Aha Instant grants +1 PL per Elation ally (matching rem 10 -> 39 -> 59 -> 1!)
            self.gain_punchline(self.n_elation)
        if self.aha_slot >= 0 and self.ascend > 0 and n > 0:
            # Aeon ★ Aha 151129 Faces of Elation ★ Ex Nihilo: recovers 10% of consumed Bliss when Aha Instant ends
            self.gain_punchline(int(0.10 * n))
        self._resolve_triggers()

    def can_ult(self, i: int) -> bool:
        if self.declined_mask & (1 << i):
            return False
        if i == self.sw_slot:
            return self.god == 0 and (self.mmr >= 60 or self.ruinous_sw_ready)
        if i == self.aha_slot:
            return self.aha_wish >= 8
        if i == self.eva_slot:
            return self.energy[i] >= 240.0 - 1e-6
        return self.energy[i] >= self.units[i].max_energy - 1e-6

    def cast_ult(self, i: int, target: int = 0):
        self.declined_mask = 0
        u = self.units[i]
        ban = 10 if self.as_buff == "banana" else 0
        if u.cavern_name == "Eagle of Twilight Line" and i != self.sw_slot:
            self._adv_gauge(i, 2500.0)
        eff_u = self.lc_effs[i]
        if eff_u.ult_aa_team > 0:
            adv = 10000.0 * eff_u.ult_aa_team
            for k in range(4):
                self._adv_gauge(k, adv)
        if eff_u.ult_aa_self > 0:
            self._adv_gauge(i, 10000.0 * eff_u.ult_aa_self)
        if eff_u.ult_energy > 0:
            self.gain_energy(i, eff_u.ult_energy)
        if eff_u.ult_sp > 0:
            self.sp = min(5, self.sp + eff_u.ult_sp)
        if eff_u.ult_punchline > 0:
            self.gain_punchline(eff_u.ult_punchline)
        if self.pe_slot >= 0 and i == self.firewall:
            self.gain_energy(self.pe_slot, fixed=90.0)
            self.firewall = -1

        if i == self.sw_slot:
            self.ruinous_sw_ready = False
            self.god = 3
            self.box_rate = 1.0
            if u.eidolon >= 2:
                if self.respen[i] > 0:
                    self.respen[i] += 1
                for layer in self.cb_layers[i]:
                    layer[1] += 1
                self.e2_bank = self.mmr
                self.e2_given = 0
            self.gain_mmr(20)
            if u.cone_name == "Welcome to the Cosmic City" and self.city_ready:
                self.city_ready = False
                self.gain_punchline(20 + 5 * (u.superimposition - 1))
            if ban:
                self.gain_punchline(ban)
            self.gauge[i] = 0.0
        elif i == self.yg_slot:
            if u.cone_name == "When She Decided to See":
                self.fortune = 3
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            if self.ascend > 0:
                fixed_e = 30.0 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 12.0
                self.gain_energy(i, fixed=fixed_e)
                self.gain_punchline(10)
            self.respen = [3, 3, 3, 3]
            self.gain_punchline(5 + ban)
            self.pending_instants.append(40 if u.eidolon >= 1 else 20)
        elif i == self.sp_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            a4_pl = 8 if self.n_elation >= 3 else (4 if self.n_elation == 2 else 2)
            self.gain_punchline(2 + a4_pl + ban)
            self.thrill += 4 if self.n_elation >= 3 else 1
            live = self.live_targets()
            if live:
                atk_coef = 0.60 * self.elation_stat(i) + 0.50
                pts = self.cb(i)
                for t in live:
                    self._deal_hit(i, t, atk_coef, kind="ordinary", is_ult=True, tough_dmg=20.0)
                    if pts > 0:
                        self._deal_hit(i, t, 0.48, kind="elation", points=pts)
                self._tally_adds(live, pts > 0)
                self._post_attack_procs(i, live)
        elif i == self.pe_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            self.gain_cb(i, 20)
            self.archetype = target
            self.firewall = target
            self.learn = 3
            if u.cavern_name == "Dreamlit Actor":
                self.dream_target = target
                self.dream_cd = 3
            if ban:
                self.gain_punchline(ban)
            if self.n_elation >= 3:
                self._adv_gauge(target, 3000.0)
                self.extras.append((target, "pearl"))
            else:
                adv = 1500.0 if self.n_elation == 2 else 1000.0
                self._adv_gauge(target, adv)
        elif i == self.eva_slot:
            self.energy[i] = max(0.0, self.energy[i] - 240.0)
            if self.eva_overflow > 0:
                ov = self.eva_overflow
                self.eva_overflow = 0.0
                self.gain_energy(i, fixed=ov, couple=False, count_fox=True)
            self.gain_energy(i, 5.0)
            if ban:
                self.gain_punchline(ban)
            boost_k = 1.0
            if self.ascend > 0 and self.eva_party >= 480.0:
                self.eva_party -= 480.0
                boost_k = 2.5 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 1.75
            live = self.live_targets()
            if live:
                pts = max(self.cb(i), 480)
                for t in live:
                    self._deal_hit(i, t, 1.60, kind="ordinary", original=boost_k, is_ult=True, tough_dmg=20.0)
                    self._deal_hit(i, t, 0.24, kind="elation", original=boost_k, points=pts)
                n_b = 5 + (4 if len(live) == 1 else (2 if len(live) == 2 else 1))
                for _ in range(n_b):
                    lv = self.live_targets()
                    if not lv:
                        break
                    rt = self.rng.choice(lv)
                    self._deal_hit(i, rt, 1.20, kind="ordinary", original=boost_k, is_ult=True, tough_dmg=5.0)
                    self._deal_hit(i, rt, 0.28, kind="elation", original=boost_k, points=pts)
                self._tally_adds(live, True)
                self._post_attack_procs(i, live)
        elif i == self.aha_slot:
            self.aha_wish -= 8
            self.aha_heal_used = False
            self.ascend = 3
            self._heal_party(pct=0.15)  # Aeon ★ Aha Ult party heal
            self.aha_gauge = max(0.0, self.aha_gauge - 2000.0)  # Aha Instant advances by 20%
            self._adv_gauge(i, 2000.0)
            if self.eva_slot >= 0:
                self.gain_energy(self.eva_slot, 100.0, couple=False)
            if ban:
                self.gain_punchline(ban)
            live = self.live_targets()
            pts = self.cb(i)
            for t in live:
                self._deal_hit(i, t, 2.40, kind="elation", points=pts, tough_dmg=20.0)
            for _ in range(5):
                lv = self.live_targets()
                if not lv:
                    break
                self._deal_hit(i, self.rng.choice(lv), 0.72, kind="elation", points=pts, tough_dmg=5.0)
            if live:
                self._tally_adds(live, True)
                self._post_attack_procs(i, live)
        elif i == self.waven_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            self.waven_spd_buff = 4
            self.gain_punchline(6 + ban)
            live = self.live_targets()
            pts = self.cb(i)
            for t in live:
                self._deal_hit(i, t, 4.80, kind="ordinary", is_ult=True, tough_dmg=20.0)
                if pts > 0:
                    self._deal_hit(i, t, 0.90, kind="elation", points=pts)  # Talent: +90% AoE Quantum Elation while holding CB!
            if live:
                self._tally_adds(live, pts > 0)
                self._post_attack_procs(i, live)
            self._gain_fervor(8)
        elif i == self.robin_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            if ban:
                self.gain_punchline(ban)
            if u.cone_name == "Rise and Sing":
                self.sp = min(5, self.sp + 1)
            tgt = target if (0 <= target < 4 and target != i) else (self.waven_slot if self.waven_slot >= 0 else (0 if i != 0 else 1))
            self.robin_guest = tgt
            self.gauge[tgt] = 0.0  # 100% Action Advance!
            self.gain_energy(tgt, fixed=0.24 * self.units[tgt].max_energy)
            if self.robin_songbirds < 1:
                self.robin_songbirds = 1
                self.gain_energy(i, 20.0)
            self._gain_robin_vibes(2)
        elif i == self.himeko_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            self.himeko_extra_assist_cnt = 0
            if ban:
                self.gain_punchline(ban)
            orig = 1.30 if u.eidolon >= 2 else 1.0
            src_cap = 6 if u.eidolon >= 6 else 3
            self.himeko_source = min(src_cap, self.himeko_source + (6 if u.eidolon >= 6 else 3))
            live = self.live_targets()
            if live:
                # 6x Hyperluminal Particle Beam (40% AoE) + Orbital Annihilation Pulse + Final Hit (3x 100%)
                for t in live:
                    self._deal_hit(i, t, 2.40, kind="ordinary", original=orig, is_ult=True, tough_dmg=30.0)
                if self.boss_hp > 0:
                    self._deal_hit(i, "boss", 9.525, kind="ordinary", original=orig, is_ult=True, tough_dmg=30.0)
                for t in live:
                    if t != "boss":
                        self._deal_hit(i, t, 3.15, kind="ordinary", original=orig, is_ult=True)
                if u.eidolon >= 6 and self.himeko_source >= 6:
                    for t in self.live_targets():
                        self._deal_hit(i, t, 1.60, kind="ordinary", original=orig, is_ult=True, tough_dmg=10.0)
                for _ in range(3):
                    lv = self.live_targets()
                    if not lv:
                        break
                    self._deal_hit(i, self.rng.choice(lv), 1.00, kind="ordinary", original=orig, is_ult=True, tough_dmg=10.0)
                self.himeko_source = 0
                # Starblazer fires 6 Particle Beams + 1 Orbital Pulse + 1 Final Hit
                for _ in range(8):
                    self._tally_adds(live, False)
                self._post_attack_procs(i, live)
        elif i == self.march_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            if ban:
                self.gain_punchline(ban)
            self.march_ult_buff = True
            etgt = self._resolve_enemy_target(target)
            if etgt is not None:
                self.march_swordplay = min(5, self.march_swordplay + 1)
                self._deal_hit(i, etgt, 2.88, kind="ordinary", is_ult=True, tough_dmg=30.0)
                self._tally_adds([etgt], False)
                self._post_attack_procs(i, [etgt])
        elif i == self.tribbie_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            if ban:
                self.gain_punchline(ban)
            self.tribbie_zone = 2
            self.tribbie_fua_used = [False, False, False, False]
            live = self.live_targets()
            for t in live:
                self._deal_hit(i, t, 0.375, kind="ordinary", is_ult=True, tough_dmg=20.0)
            if live:
                self._tally_adds(live, False)
                self._post_attack_procs(i, live)
        elif i == self.tingyun_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            if ban:
                self.gain_punchline(ban)
            tgt = target if (0 <= target < 4 and target != i) else (self.himeko_slot if self.himeko_slot >= 0 else (0 if i != 0 else 1))
            self.tingyun_bene_target = tgt
            self.tingyun_ult_dmg = 2
            self.gain_energy(tgt, fixed=60.0 if u.eidolon >= 6 else 50.0)
        elif i == self.dahlia_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            if ban:
                self.gain_punchline(ban)
            self.dahlia_wilt = 4
            if u.cone_name == "Never Forget Her Flame":
                self.dahlia_sig_sp_ready = True
                self.sp = min(5, self.sp + 1)
            live = self.live_targets()
            if live:
                coef = 3.60 / len(live)
                for t in live:
                    self._deal_hit(i, t, coef, kind="ordinary", is_ult=True, tough_dmg=20.0)
                self._tally_adds(live, False)
                self._post_attack_procs(i, live)
        else:
            # Data-driven generic Ultimate
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            if ban:
                self.gain_punchline(ban)
            sp = u.skill_profile
            if sp["ult_scope"] in ("Support", "Enhance", "Defence"):
                self.generic_team_dmg = min(0.80, self.generic_team_dmg + 0.30)
                self.generic_team_cd = min(0.80, self.generic_team_cd + 0.25)
                if u.path == "Preservation":
                    self._grant_party_shield(0.32 * (u.defense + BIG_DEF) + 450.0)
                elif u.path == "Abundance":
                    self._heal_party(amt=0.24 * (u.hp + BIG_HP) + 450.0)
            else:
                live = self.live_targets()
                tgts = live if sp["ult_scope"] == "AoEAttack" else live[:1]
                for t in tgts:
                    self._deal_hit(i, t, sp["ult_coef"], kind="ordinary", is_ult=True, tough_dmg=25.0)
                if tgts:
                    self._tally_adds(tgts, False)
                    self._post_attack_procs(i, tgts)
        # Reactive Ult triggers: Tribbie Talent FuA + Himeko Nova Verdict Assist Skill + March Shifu Ult Charge
        if not self.cleared:
            if self.tribbie_slot >= 0 and i != self.tribbie_slot and not self.tribbie_fua_used[i]:
                self.tribbie_fua_used[i] = True
                self._tribbie_fua()
            if self.himeko_slot >= 0 and i != self.himeko_slot and self.himeko_sem > 0:
                self.himeko_ult_cnt += 1
                req = 1 if self.units[self.himeko_slot].eidolon >= 1 else 2
                if self.himeko_ult_cnt >= req:
                    self.himeko_ult_cnt = 0
                    self._himeko_assist_skill()
            if self.march_slot >= 0 and i == self.march_shifu:
                self.march_charge += 1
                if self.march_charge >= 7 and not any(u_x == self.march_slot and k_x == "march_eba" for u_x, k_x in self.extras):
                    self.extras.append((self.march_slot, "march_eba"))
        self._resolve_triggers()

    def _start_turn(self, i: int, extra: bool = False, kind: str = ""):
        if not extra:
            if i == self.yg_slot:
                self.zone = max(0, self.zone - 1)
            if i == self.pe_slot:
                self.pearl_turn_cb = 0
            if i == self.aha_slot:
                self.ascend = max(0, self.ascend - 1)
            if i == self.dahlia_slot:
                self.dahlia_zone = max(0, self.dahlia_zone - 1)
                self.dahlia_fua_ready = True
            if self.himeko_slot >= 0 and self.himeko_sem > 0:
                cap_a = 2 if self.units[self.himeko_slot].eidolon >= 2 else 1
                self.himeko_assist_uses[i] = min(cap_a, self.himeko_assist_uses[i] + 1)
            if self.lc_effs[i].turn_energy > 0:
                self.gain_energy(i, self.lc_effs[i].turn_energy)
            if self.aha_slot >= 0 and i == (self.waven_slot if self.waven_slot >= 0 else 0):
                self.aha_wish = min(10, self.aha_wish + 1)  # Emanator of Elation: +1 Wishpower on turn start
            self.gauge[i] = 10000.0
            self.zero_at[i] = 0
        if self.pe_slot >= 0 and self.pearl_turn_cb < 50:
            self.gain_cb(self.pe_slot, 5)
            self.pearl_turn_cb += 5
        if extra and kind == "pearl":
            self.gain_cb(i, 30, temp=True)
            self.gain_punchline(60, temp=True)

    def _end_turn(self, i: int, extra: bool = False):
        if extra:
            if self.temp_cb_unit == i:
                ended_temp = self.temp_cb_amt
                ended_pl = self.temp_pl_amt
                self.temp_cb_unit = -1
                self.temp_cb_amt = 0
                # Pearl 150329 Faces of Elation ★ Leaping Off the Page: retain 10%/20% of temp CB & PL on ascend
                retain = (0.20 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 0.10) if self.ascend > 0 else 0.0
                self.points = max(0, self.points - int(round(ended_pl * (1.0 - retain))))
                self.temp_pl_amt = 0
                if retain > 0 and ended_temp > 0:
                    self.gain_cb(i, int(round(ended_temp * retain)), couple=True)
                # Evanescia A6 Best All Blooms: when a teammate's Certified Banger ends, convert 50% (100% at E2)
                if self.eva_slot >= 0 and i != self.eva_slot and ended_temp > 0:
                    mult = 1.0 if self.units[self.eva_slot].eidolon >= 2 else 0.50
                    self.gain_cb(self.eva_slot, int(mult * ended_temp), couple=True)
                self._resolve_triggers()
            return
        if i not in (self.pe_slot, self.eva_slot):
            expired_cb = sum(a for a, d in self.cb_layers[i] if d <= 1)
            self.cb_layers[i] = [[a, d - 1] for a, d in self.cb_layers[i] if d > 1]
            if self.eva_slot >= 0 and expired_cb > 0:
                mult = 1.0 if self.units[self.eva_slot].eidolon >= 2 else 0.50
                self.gain_cb(self.eva_slot, int(mult * expired_cb), couple=True)
                self._resolve_triggers()
        if self.respen[i] > 0:
            self.respen[i] -= 1
        if i == self.yg_slot and self.fortune > 0:
            self.fortune -= 1

    def settle(self, max_av: float):
        self.init_battle()
        while not self.cleared and not self.wiped and self.av < max_av:
            if self.p2_opening_pending:
                # Carried-over Phase 1 E1 Elation Skill fires into Phase 2 BEFORE Potent Foam Soap!
                if self.pending_e1_elation > 0:
                    self._fire_e1_elation()
                    continue
                self._flush_p2_opening()
                continue
            if any(self.can_ult(i) for i in range(4)):
                if self.pending_instants:
                    self.ult_window = "before queued Aha Instant"
                elif self.pending_e1_elation > 0:
                    self.ult_window = "before queued E1 Elation Skill"
                return
            if self.pending_e1_elation > 0 and not self.extras and self.active_unit < 0:
                self._fire_e1_elation()
                continue
            if self.pending_instants:
                pl = self.pending_instants.pop(0)
                self.do_instant(fixed=pl)
                self.declined_mask = 0
                self.ult_window = "after Yao Guang Aha Instant"
                continue
            if self.active_unit >= 0:
                return
            if self.extras:
                u, kind = self.extras.pop(0)
                self.active_unit = u
                self.active_extra = True
                self.active_kind = kind
                self.ult_window = f"start of {self.units[u].name}'s {kind} extra turn (before action)"
                self.declined_mask = 0
                self._start_turn(u, extra=True, kind=kind)
                return
            cands = [(self.gauge[i] / self.spd[i], -self.zero_at[i] if self.gauge[i] <= 1e-9 else 0, "ally", i) for i in range(4) if not (i == self.robin_slot and self.robin_fever)]
            if self.n_elation > 0:
                cands.append((self.aha_gauge / self.aha_spd, 0, "aha", -1))
            if self.robin_fever and self.robin_slot >= 0:
                memo_spd = self.spd[self.robin_slot] * 1.80
                cands.append((self.robin_memo_gauge / memo_spd, 0, "robin_memo", -1))
                cands.append((self.robin_cd_gauge / 140.0, 0, "robin_cd", -1))
            cands.append((self.boss_gauge / BOSS_SPD, 0, "boss", -1))
            for idx, a in enumerate(self.adds):
                if not a.dead:
                    cands.append((a.gauge / a.spd, 0, "add", idx))
            dt, _, etype, eid = min(cands, key=lambda x: (x[0], x[1]))
            if self.av + dt > max_av:
                self.av = max_av
                return
            self.av += dt
            for i in range(4):
                if not (i == self.robin_slot and self.robin_fever):
                    self.gauge[i] = max(0.0, self.gauge[i] - dt * self.spd[i])
            if self.n_elation > 0:
                self.aha_gauge = max(0.0, self.aha_gauge - dt * self.aha_spd)
            if self.robin_fever and self.robin_slot >= 0:
                self.robin_memo_gauge = max(0.0, self.robin_memo_gauge - dt * (self.spd[self.robin_slot] * 1.80))
                self.robin_cd_gauge = max(0.0, self.robin_cd_gauge - dt * 140.0)
            self.boss_gauge = max(0.0, self.boss_gauge - dt * BOSS_SPD)
            for a in self.adds:
                if not a.dead:
                    a.gauge = max(0.0, a.gauge - dt * a.spd)
            self.declined_mask = 0
            if etype == "aha":
                self.ult_window = "after natural Aha Instant"
                self.do_instant(fixed=0)
            elif etype == "robin_memo":
                self.robin_memo_gauge = 10000.0
                self._log(f"[FuA] Summer Songbirds: Chirrup Quartet (Vibes={self.robin_vibes})")
                self.ult_window = "after Summer Songbirds action"
                self._robin_songbird_attack()
            elif etype == "robin_cd":
                self.robin_cd_gauge = 10000.0
                deduct = max(12, int(self.robin_vibes * 0.5))
                self.robin_vibes = max(0, self.robin_vibes - deduct)
                if self.robin_vibes <= 0:
                    self.robin_fever = False
                    self.robin_songbirds = 0
                    self.robin_memo_gauge = float("inf")
                    self.robin_cd_gauge = float("inf")
                    self.gauge[self.robin_slot] = max(0.0, self.gauge[self.robin_slot] - 5000.0)
                    self._log("[ROBIN] FEVER ENDED (Robin +50% AA)")
                self.ult_window = "after Fever countdown"
            elif etype == "ally":
                self.active_unit = eid
                self.active_extra = False
                self.active_kind = ""
                self.ult_window = f"start of {self.units[eid].name}'s turn (before action)"
                self._start_turn(eid, extra=False)
                return
            elif etype == "boss":
                self.boss_gauge = 10000.0
                if self.broken:
                    self.broken = False
                    self.boss_tough = BOSS_TOUGH[self.phase]
                    self._log("[BOSS] RECOVERS from Break & acts (+10 E to party)")
                else:
                    self._log("[BOSS] ACTION: King Pom-Pom attacks (+10 E to party)")
                self.duty_prep_active = False
                self.woe = max(0, self.woe - 1)
                if self.mushy_timer > 0:
                    self.mushy_timer -= 1
                    if self.mushy_timer == 0:
                        self.mushy_stacks = 0
                for k in range(4):
                    self.gain_energy(k, 10.0)
                    self._enemy_hit(k, 2400.0)
                if self.phase == 2:
                    self.gain_punchline(2)
                self.ult_window = "after Boss action"
                self._resolve_triggers()
            else:
                a = self.adds[eid]
                a.gauge = 10000.0
                hit_u = self._hit_target(self.rng.randrange(4))
                self.gain_energy(hit_u, 10.0)
                self._enemy_hit(hit_u, 1500.0)
                self.hit_seq.append(hit_u)
                self._log(f"[ADD] ACTION: {a.elem} Daybreak hits {self.units[hit_u].name} (+10 E, HP {self.ally_hp[hit_u]:.0f}/{self.ally_max_hp[hit_u]:.0f})")
                self.ult_window = f"after {a.elem} add action"

    def _enemy_target_options(self) -> list[int]:
        """Return compact enemy target codes: -10 = King Pom-Pom, -11-k = alive add k."""
        opts: list[int] = []
        if self.boss_hp > 0:
            opts.append(-10)
        for idx, a in enumerate(self.adds):
            if not a.dead:
                opts.append(-11 - idx)
        return opts or [-10]

    def _resolve_enemy_target(self, code: int) -> str | Add | None:
        if code == -10:
            if self.boss_hp > 0:
                return "boss"
        elif code <= -11:
            idx = -11 - code
            if 0 <= idx < len(self.adds) and not self.adds[idx].dead:
                return self.adds[idx]
        lv = self.live_targets()
        return lv[0] if lv else None

    def _target_label(self, code: int, actor: int = -1) -> str:
        if 0 <= code < 4 and code != actor:
            return f" -> {self.units[code].name}"
        if code == -10:
            return " -> King Pom-Pom"
        if code <= -11:
            idx = -11 - code
            if 0 <= idx < len(self.adds):
                return f" -> {self.adds[idx].elem} Daybreak"
        return ""

    def legal_actions(self) -> list[tuple]:
        acts: list[tuple] = []
        any_ult = False
        e_opts = self._enemy_target_options()
        for i in range(4):
            if self.can_ult(i):
                if i in (self.pe_slot, self.tingyun_slot, self.robin_slot):
                    for tgt in range(4):
                        if tgt != i:
                            acts.append(("ult", i, tgt))
                elif i == self.march_slot:
                    for et in e_opts[:3]:
                        acts.append(("ult", i, et))
                else:
                    acts.append(("ult", i, i))
                any_ult = True
        if any_ult:
            acts.append(("wait", -1, -1))
            return acts
        i = self.active_unit
        if i < 0:
            return acts
        if i == self.sw_slot:
            if self.god > 0:
                acts.append(("eba", i, -1))
            else:
                if self.sp > 0:
                    acts.append(("skill", i, -1))
                for et in e_opts[:2]:
                    acts.append(("basic", i, et))
        elif i == self.sp_slot:
            if self.thrill > 0 or self.sp > 0:
                acts.append(("farm", i, 20))
            acts.append(("farm", i, 0))
        elif i == self.pe_slot:
            if self.learn > 0:
                acts.append(("eba", i, -1))
            else:
                if self.sp > 0:
                    acts.append(("skill", i, -1))
                for et in e_opts[:2]:
                    acts.append(("basic", i, et))
        elif i == self.march_slot and self.active_kind == "march_eba":
            for et in e_opts[:3]:
                acts.append(("eba", i, et))
        elif i == self.eva_slot:
            if self.sp > 0:
                for et in e_opts:
                    acts.append(("skill", i, et))
            for et in e_opts[:2]:
                acts.append(("basic", i, et))
        elif i in (self.tingyun_slot, self.march_slot):
            if self.sp > 0:
                for tgt in range(4):
                    if tgt != i:
                        acts.append(("skill", i, tgt))
            for et in e_opts[:2]:
                acts.append(("basic", i, et))
        else:
            if self.sp > 0:
                acts.append(("skill", i, -1))
            for et in e_opts[:2]:
                acts.append(("basic", i, et))
        # Himeko • Nova Territory: teammates can press Assist Skill (grants Extra Turn on March or E2+!)
        if self.himeko_slot >= 0 and i != self.himeko_slot and self.himeko_assist_uses[i] > 0 and self.active_kind != "himeko_assist":
            acts.append(("assist", i, -1))
        return acts

    def step(self, act: tuple):
        kind, u_idx, arg = act
        if self.phase == 2 and len(self.p2_first) < 2 and kind != "wait":
            self.p2_first = self.p2_first + ((kind, u_idx),)
        if kind == "ult":
            tgt_s = self._target_label(arg, actor=u_idx)
            self._log(f"[ULT] {self.units[u_idx].name}{tgt_s}  ({self.ult_window})")
            self.cast_ult(u_idx, target=arg)
            return
        if kind == "wait":
            for k in range(4):
                if self.can_ult(k):
                    self.declined_mask |= 1 << k
            return

        i = self.active_unit
        extra = self.active_extra
        extra_kind = self.active_kind
        self.active_unit = -1
        self.active_extra = False
        self.active_kind = ""
        self.declined_mask = 0
        tag = f" ({extra_kind} extra turn)" if extra else ""
        farm_log_idx = -1
        if kind == "farm":
            if arg == 0:
                self._log(f"[TURN] {self.units[i].name} BASIC -> King Pom-Pom (+1 SP){tag}")
            else:
                self._log(f"[TURN] {self.units[i].name}: {arg} Engagement Farming clicks + Bloom{tag}")
                if self.record:
                    farm_log_idx = len(self.timeline) - 1
        else:
            tgt_s = self._target_label(arg, actor=i)
            self._log(f"[TURN] {self.units[i].name} {kind.upper()}{tgt_s}{tag}")
        live = self.live_targets()

        if live:
            if i == self.sw_slot and kind == "eba":
                self._sw_eba()
            elif i == self.sw_slot and kind == "skill":
                self.sp -= 1
                self.gain_punchline(5)
                pts = self.cb(i)
                for t in live:
                    self._deal_hit(i, t, 1.60, kind="ordinary", is_skill=True, tough_dmg=10.0)
                    if pts > 0:
                        self._deal_hit(i, t, 0.40, kind="elation", points=pts)
                self._tally_adds(live, pts > 0)
                self._post_attack_procs(i, live, spent_sp=True)
                self._resolve_triggers()
            elif i == self.yg_slot and kind == "skill":
                self.sp -= 1
                self.zone = 3
                self.gain_energy(i, 30.0)
                self.gain_punchline(3)
                self._sp_trigger_box()
                self._resolve_triggers(defer_pommy=(extra and self.temp_cb_unit == i))
            elif i == self.yg_slot and kind == "basic":
                self.sp = min(5, self.sp + 1)
                self.gain_energy(i, 30.0)
                self.gain_punchline(3)
                self._deal_hit(i, live[0], 0.90, kind="ordinary", tough_dmg=10.0)
                for adj in live[1:3]:
                    self._deal_hit(i, adj, 0.30, kind="ordinary")
                self._tally_adds(live[:3], False)
                self._post_attack_procs(i, live[:3])
                self._resolve_triggers(defer_pommy=(extra and self.temp_cb_unit == i))
            elif i == self.sp_slot and kind == "farm":
                clicks = 0
                while clicks < arg and (self.thrill > 0 or self.sp > 0):
                    if self.thrill > 0:
                        self.thrill -= 1
                    else:
                        self.sp -= 1
                    clicks += 1
                    if self.rng.random() < 0.5:
                        self.gain_punchline(2)
                        self.sp = min(5, self.sp + 2)
                    else:
                        self.gain_punchline(1)
                    self._sp_trigger_box()
                    if self.cleared:
                        break
                if farm_log_idx >= 0 and clicks != arg:
                    self.timeline[farm_log_idx] = self.timeline[farm_log_idx].replace(
                        f"{arg} Engagement Farming clicks", f"{clicks}/{arg} Engagement Farming clicks"
                    )
                if not self.cleared:
                    lv = self.live_targets()
                    if lv:
                        pts = self.cb(i)
                        self._deal_hit(i, lv[0], 1.0 + 0.20 * clicks, kind="ordinary", tough_dmg=20.0)
                        if pts > 0:
                            self._deal_hit(i, lv[0], 0.40, kind="elation", points=pts)
                        for adj in lv[1:3]:
                            self._deal_hit(i, adj, 0.50 + 0.10 * clicks, kind="ordinary")
                            if pts > 0:
                                self._deal_hit(i, adj, 0.20, kind="elation", points=pts)
                        if pts > 0 and clicks > 0:
                            blast = lv[:3]
                            for _ in range(clicks):
                                bl = [t for t in blast if (self.boss_hp > 0 if t == "boss" else not t.dead)]
                                if not bl:
                                    break
                                self._deal_hit(i, self.rng.choice(bl), 0.20, kind="elation", points=pts)
                        self._tally_adds(lv[:3], pts > 0)
                        self._post_attack_procs(i, lv[:3], spent_sp=(clicks > 0))
                    self.gain_energy(i, 30.0 if clicks > 0 else 20.0)
                    if clicks == 0:
                        self.sp = min(5, self.sp + 1)
                    self._resolve_triggers()
            elif i == self.pe_slot and kind == "eba":
                self.learn -= 1
                self.sp = min(5, self.sp + 1)
                self.gain_energy(i, 30.0)
                pts_pe = self.cb(i)
                pts_ar = self.cb(self.archetype)
                for t in live:
                    self._deal_hit(i, t, 1.00, kind="ordinary")
                    if pts_pe > 0:
                        self._deal_hit(i, t, 0.15, kind="elation", points=pts_pe)
                    if pts_ar > 0:
                        self._deal_hit(i, t, 0.60, kind="elation", elem="Ice", points=pts_ar, stat_unit=self.archetype)
                self._tally_adds(live, True)
                self._post_attack_procs(i, live)
                self._grant_party_shield(0.22 * (self.units[i].defense + BIG_DEF) + 350.0)
                if self.aha_slot >= 0 and not self.aha_heal_used:
                    self.aha_heal_used = True
                    self.aha_wish = min(10, self.aha_wish + 1)
                self._resolve_triggers()
            elif i == self.march_slot and kind == "eba":
                self.march_charge = max(0, self.march_charge - 7)
                self.sp = min(5, self.sp + 1)
                self.gain_energy(i, 30.0)
                hits = 6 if self.march_ult_buff else 4
                self.march_ult_buff = False
                self.march_shifu_cd = 2
                etgt = self._resolve_enemy_target(arg)
                for _ in range(hits):
                    if etgt is None or (self.boss_hp <= 0 if etgt == "boss" else etgt.dead):
                        etgt = self._resolve_enemy_target(-10)
                        if etgt is None:
                            break
                    self.march_swordplay = min(5, self.march_swordplay + 1)
                    self._deal_hit(i, etgt, 1.12, kind="ordinary", original=2.0, tough_dmg=5.0)
                if etgt is not None:
                    self._tally_adds([etgt], False)
                    self._post_attack_procs(i, [etgt])
                self._resolve_triggers()
            elif kind == "assist":
                self.himeko_assist_uses[i] = max(0, self.himeko_assist_uses[i] - 1)
                self.gain_energy(i, 4.0)
                self._himeko_assist_skill(caster=i)
                # Trace Hark! The Express's Pulse Roars (March / Trailblaze Companions, or ANY ally at E2+)
                if i == self.march_slot or self.units[self.himeko_slot].eidolon >= 2:
                    self.extras.append((i, "himeko_assist"))
                self._resolve_triggers()
            elif kind == "skill":
                self.sp -= 1
                self.gain_energy(i, 30.0 + self.lc_effs[i].skill_energy + self.lc_effs[i].attack_energy)
                if self.lc_effs[i].skill_punchline > 0:
                    self.gain_punchline(self.lc_effs[i].skill_punchline)
                if i == self.eva_slot:
                    self.gain_punchline(10)
                    pts = self.cb(i)
                    # Blast skill: center target (3.00 + 20 Tough) + adjacent neighbors (1.50 + 10 Tough)
                    # Spatial layout: [Add0, Add1, Boss, Add2, Add3] (P2) or [Add0, Boss, Add1] (P1)
                    mid = len(self.adds) // 2
                    layout: list[str | Add] = list(self.adds[:mid]) + ["boss"] + list(self.adds[mid:])
                    etgt = self._resolve_enemy_target(arg) or live[0]
                    try:
                        cidx = layout.index(etgt)
                    except ValueError:
                        cidx = mid
                    adj_list: list[str | Add] = []
                    for off in (-1, 1):
                        ni = cidx + off
                        if 0 <= ni < len(layout):
                            cand = layout[ni]
                            if (self.boss_hp > 0) if cand == "boss" else (not cand.dead):
                                adj_list.append(cand)
                    self._deal_hit(i, etgt, 3.00, kind="ordinary", is_skill=True, tough_dmg=20.0)
                    if pts > 0:
                        self._deal_hit(i, etgt, 0.16, kind="elation", points=pts)
                    for adj in adj_list:
                        self._deal_hit(i, adj, 1.50, kind="ordinary", is_skill=True, tough_dmg=10.0)
                        if pts > 0:
                            self._deal_hit(i, adj, 0.16, kind="elation", points=pts)
                    hit_all = [etgt] + adj_list
                    self._tally_adds(hit_all, pts > 0)
                    self._post_attack_procs(i, hit_all, spent_sp=True)
                elif i == self.aha_slot:
                    pts = self.cb(i)
                    if self.units[i].cone_name == 'Upon the First Echo of "Aha"':
                        self.gain_punchline(10)
                    self._log("[FuA] Aeon Aha: Emanator Follow-up (AoE)")
                    for t in live:
                        self._deal_hit(i, t, 0.625, kind="elation", points=pts, tough_dmg=15.0)
                        self._deal_hit(i, t, 0.40, kind="elation", points=pts)  # Trace A Prank on Aeons
                    self._tally_adds(live, True)
                    self._post_attack_procs(i, live, spent_sp=True)
                    self.sp = min(5, self.sp + 1)
                    self.aha_wish = min(10, self.aha_wish + 1)
                elif i == self.waven_slot:
                    self.gain_punchline(4)
                    pts = self.cb(i)
                    for t in live:
                        self._deal_hit(i, t, 3.00, kind="ordinary", is_skill=True, tough_dmg=15.0)
                        if pts > 0:
                            self._deal_hit(i, t, 0.50, kind="elation", points=pts)  # Talent: +50% AoE Quantum Elation while holding CB!
                    self._tally_adds(live, pts > 0)
                    self._post_attack_procs(i, live, spent_sp=True)
                    self._gain_fervor(4)
                elif i == self.robin_slot:
                    if self.robin_songbirds < 1:
                        self.robin_songbirds = 1
                        self.gain_energy(i, 20.0)  # Near the Sea's Heartbeat: +20 E on summon
                    if self.units[i].cavern_name == "World-Remaking Deliverer":
                        self.robin_deliverer = True
                    self._gain_robin_vibes(6)
                    if self.robin_fever:
                        self._robin_songbird_attack()
                elif i == self.himeko_slot:
                    self.himeko_sem = 3
                    cap_a = 2 if self.units[i].eidolon >= 2 else 1
                    self.himeko_assist_uses = [cap_a, cap_a, cap_a, cap_a]
                    self._himeko_assist_skill(caster=i)
                elif i == self.march_slot:
                    self.march_shifu = arg if (0 <= arg < 4 and arg != i) else (self.himeko_slot if self.himeko_slot >= 0 else (0 if i != 0 else 1))
                elif i == self.tribbie_slot:
                    self.tribbie_num = 3
                elif i == self.tingyun_slot:
                    self.tingyun_bene_target = arg if (0 <= arg < 4 and arg != i) else (self.himeko_slot if self.himeko_slot >= 0 else (0 if i != 0 else 1))
                    self.tingyun_bene_turns = 3
                elif i == self.dahlia_slot:
                    self.dahlia_zone = 3
                    tgts = live[:3]
                    for t in tgts:
                        self._deal_hit(i, t, 2.00, kind="ordinary", is_skill=True, tough_dmg=15.0)
                    self._tally_adds(tgts, False)
                    self._post_attack_procs(i, tgts, spent_sp=True)
                else:
                    sp_prof = self.units[i].skill_profile
                    if sp_prof["skill_scope"] in ("Support", "Enhance", "Defence"):
                        self.generic_team_dmg = min(0.80, self.generic_team_dmg + 0.25)
                        if i == self.pe_slot:
                            self.gain_cb(i, 15)
                            self._grant_party_shield(0.24 * (self.units[i].defense + BIG_DEF) + 400.0)
                        elif self.units[i].path == "Preservation":
                            self._grant_party_shield(0.28 * (self.units[i].defense + BIG_DEF) + 400.0)
                        elif self.units[i].path == "Abundance":
                            self._heal_party(amt=0.22 * (self.units[i].hp + BIG_HP) + 400.0)
                    else:
                        tgts = live if sp_prof["skill_scope"] == "AoEAttack" else live[:1]
                        for t in tgts:
                            self._deal_hit(i, t, sp_prof["skill_coef"], kind="ordinary", is_skill=True, tough_dmg=20.0)
                        self._tally_adds(tgts, False)
                        self._post_attack_procs(i, tgts, spent_sp=True)
                self._sp_trigger_box()
                self._resolve_triggers(defer_pommy=(extra and self.temp_cb_unit == i))
            else:  # basic
                self.sp = min(5, self.sp + 1)
                self.gain_energy(i, 20.0 + self.lc_effs[i].attack_energy)
                if self.lc_effs[i].basic_aa_self > 0:
                    self.gauge[i] = max(0.0, self.gauge[i] - 10000.0 * self.lc_effs[i].basic_aa_self)
                if i == self.sw_slot and not self.city_ready:
                    self.city_basics += 1
                    if self.city_basics >= 3:
                        self.city_ready, self.city_basics = True, 0
                coef = self.units[i].skill_profile["basic_coef"]
                etgt = self._resolve_enemy_target(arg) or live[0]
                self._deal_hit(i, etgt, coef, kind="ordinary", tough_dmg=10.0)
                if i == self.sw_slot and self.cb(i) > 0:
                    self._deal_hit(i, etgt, 0.40, kind="elation", points=self.cb(i))
                self._tally_adds([etgt], i == self.sw_slot and self.cb(i) > 0)
                self._post_attack_procs(i, [etgt])
                self._resolve_triggers(defer_pommy=(extra and self.temp_cb_unit == i))
        if self.work_bliss[i]:
            if kind == "skill":
                self.work_bliss[i] = False
                self.sp = min(5, self.sp + 1)  # Work Is Bliss! -> Pristine (+1 SP)
            elif kind in ("basic", "eba"):
                self.work_bliss[i] = False
                self.gain_punchline(5)  # Work Is Bliss! -> Shiny (+5 PL + 2% Max HP True DMG)
                if self.boss_hp > 0:
                    self._apply_dmg("boss", 0.02 * BOSS_HP[self.phase], killer=i)
                    self._resolve_triggers()
        self._end_turn(i, extra)
        self.ult_window = f"after {self.units[i].name}'s action (between turns)"
        if self.cleared:
            self._log(f"[VICTORY] Remaining AV {2000.0 - self.av:.1f} (+{self.av:.1f} AV)")


def _heuristic(s: UniversalSim, av_pen: float = 0.28) -> float:
    if s.cleared:
        return 1000.0 - av_pen * s.av
    rem_hp_m = ((s.boss_hp + BOSS_HP[2]) if s.phase == 1 else s.boss_hp) * 1e-6
    ff_rem = sum(max(0, 16 - a.tally) for a in s.adds if not a.dead and a.ff)
    alive_adds = sum(1 for a in s.adds if not a.dead)
    progress = (
        -(rem_hp_m + av_pen * s.av)
        - 0.012 * s.boss_tough
        - 1.8 * s.stacks
        - 0.12 * ff_rem
        - 0.8 * alive_adds
        + (4.0 if s.broken else 0.0)
    )
    econ = (
        0.015 * s.pommy
        + 0.008 * sum(s.energy)
        + 0.012 * s.mmr
        + 0.010 * min(200, s.points)
        + 1.6 * len(s.extras)
        + 1.8 * len(s.pending_instants)
        + 0.7 * s.god
    )
    return progress + econ


def _div_key(s: UniversalSim, path: list[tuple] | None = None) -> tuple:
    # Include Ult-vs-Turn ratio & Pearl target in diversity key so branches that
    # hold Ults to take natural Skills (e.g. Aha Skill -> Eva Skill -> YG Ult)
    # get their own beam slots instead of being evicted by pure Ult-spam!
    if path:
        n_turns = sum(1 for a in path if a[0] in ("skill", "basic", "eba", "farm", "assist"))
        n_waits = sum(1 for a in path if a[0] == "wait")
        p_tgts = tuple(a[2] for a in path if a[0] == "ult" and a[1] == s.pe_slot)[:2]
    else:
        n_turns = n_waits = 0
        p_tgts = ()
    # The last two decisions (kind and unit): n_turns / n_waits are capped, so by phase 2 every path has
    # the same values and "ult now" vs "hold for the next turn" shared one bucket; the hold branch then lost
    # its slot to the ult branch (more immediate progress) and no clear ever held there.
    recent = tuple((a[0], a[1]) for a in path[-2:]) if path else ()
    return (
        s.phase,
        int(s.av // 6.0),
        s.stacks,
        min(4, n_turns),
        min(2, n_waits),
        p_tgts,
        s.active_unit,
        s.broken,
        recent,
    )


def _strategy_signature(path: list[tuple]) -> tuple:
    """Who acts and who ults when, and where ults are held, over the whole fight.
    Preserves ally targets (e.g. Pearl/Tingyun/March Ult/Skill ally slot >= 0) while ignoring enemy targets (< 0)."""
    return tuple((a[0], a[1], a[2] if len(a) > 2 and a[2] >= 0 else -1) for a in path)


def diverse_order(items: list, path_of, score_of) -> list:
    """Best clear of each strategy first (by score), then the rest by score. Top-K then shows different
    strategies instead of many near-copies of the best one."""
    ranked = sorted(items, key=score_of, reverse=True)
    firsts, rest, seen = [], [], set()
    for it in ranked:
        sig = _strategy_signature(path_of(it))
        (rest if sig in seen else firsts).append(it)
        seen.add(sig)
    return firsts + rest


def _rotation_signature(path: list[tuple]) -> tuple:
    """Coarse structural signature so Top-K shows genuinely distinct strategies
    (different Ult orders, Hold-Ult windows, Pearl targets, Skill vs Basic)
    instead of 25 near-clones differing only in late overkill steps."""
    core = []
    for a in path:
        if a[0] == "wait":
            core.append(("W",))
        else:
            core.append(a)
        if len(core) >= 14:
            break
    return tuple(core)


# ---- Search cache ---------------------------------------------------------------------------------------
# Results carry across runs, settings and server restarts: every verify seed's result per clear (so Verify
# Seeds 100 -> 150 only runs seeds 101-150) and every finished beam search (so re-running, or changing Top
# Clears / Beam Width, reuses all searches already done). It is saved under solver/.cache/ and keyed to a
# hash of the sim code and game data, so editing either throws the old results away.
import hashlib
import os
import pickle
import threading

_HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_PATH = os.path.join(_HERE, ".cache", "search_cache.pkl")
_CACHE_LOCK = threading.Lock()
MAX_VERIFY_KEYS = 60000
MAX_BEAM_KEYS = 20000


def _code_version() -> str:
    h = hashlib.sha256()
    for name in ("universal_sim.py", "roster.py", "light_cones.py"):
        try:
            with open(os.path.join(_HERE, name), "rb") as f:
                h.update(f.read())
        except OSError:
            pass
    data = os.path.join(_HERE, "data", "starrailres")
    for root, _dirs, files in os.walk(data):
        for fn in sorted(files):
            st = os.stat(os.path.join(root, fn))
            h.update(f"{fn}:{st.st_size}:{int(st.st_mtime)}".encode())
    return h.hexdigest()[:16]


CACHE: dict = {"version": None, "verify": {}, "beam": {}}


def load_cache() -> str:
    """Load the saved cache if it matches the current code; returns a one-line summary."""
    ver = _code_version()
    with _CACHE_LOCK:
        CACHE.update({"version": ver, "verify": {}, "beam": {}})
        try:
            with open(CACHE_PATH, "rb") as f:
                saved = pickle.load(f)
            if saved.get("version") == ver:
                CACHE["verify"], CACHE["beam"] = saved["verify"], saved["beam"]
                return f"search cache: {len(CACHE['verify'])} clears' seeds, {len(CACHE['beam'])} beam searches"
            return "search cache: code or data changed since it was saved, starting fresh"
        except (OSError, EOFError, pickle.UnpicklingError, KeyError, AttributeError, ImportError):
            return "search cache: none saved yet"


def save_cache() -> None:
    with _CACHE_LOCK:
        if CACHE["version"] is None:
            return
        for k, cap in (("verify", MAX_VERIFY_KEYS), ("beam", MAX_BEAM_KEYS)):
            d = CACHE[k]
            if len(d) > cap:                          # drop the oldest entries
                for key in list(d)[: len(d) - cap]:
                    del d[key]
        blob = pickle.dumps({k: CACHE[k] for k in ("version", "verify", "beam")}, protocol=pickle.HIGHEST_PROTOCOL)
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    tmp = CACHE_PATH + ".tmp"
    with open(tmp, "wb") as f:
        f.write(blob)
    os.replace(tmp, CACHE_PATH)


def _units_key(units: list[UnitSpec]) -> str:
    return hashlib.sha256(repr(units).encode()).hexdigest()[:20]


def _verify_key(units, path, as_buff, tech_starter, use_tech, dim, max_av, forced_hits) -> tuple:
    return (_units_key(units), tuple(path), as_buff, tech_starter, tuple(use_tech) if use_tech else None, dim,
            float(max_av), tuple(forced_hits) if forced_hits else None)


def _beam_key(units, as_buff, tech_starter, use_tech, dim, seed, width, max_av, top_k, forced_hits) -> tuple:
    return (_units_key(units), as_buff, tech_starter, tuple(use_tech) if use_tech else None, dim, seed, width,
            float(max_av), top_k, tuple(forced_hits) if forced_hits else None)


def beam_search_top_k(
    units: list[UnitSpec],
    *,
    as_buff: str,
    tech_starter: int = 0,
    use_tech: list[bool] | None = None,
    active_dim_slot: int = -1,
    seed: int = 5,
    width: int = 24,
    max_av: float = 200.0,
    top_k: int = 5,
    should_stop: Callable[[], bool] | None = None,
    on_progress: Callable[[dict], None] | None = None,
    forced_hits: list[int | None] | None = None,
) -> list[tuple[float, list[tuple]]]:
    """Return up to top_k distinct clearing (rem_av, path) tuples.

    should_stop is called before each node is expanded. It may block (a paused job) and returns True to stop;
    the clears found so far are still returned.
    """
    bkey = _beam_key(units, as_buff, tech_starter, use_tech, active_dim_slot, seed, width, max_av, top_k, forced_hits)
    cached = CACHE["beam"].get(bkey)
    if cached is not None:
        return [(r, list(p)) for r, p in cached]
    user_stop = should_stop or (lambda: False)
    was_stopped = [False]

    def stop() -> bool:
        if user_stop():
            was_stopped[0] = True
            return True
        return False

    report = on_progress or (lambda _p: None)
    clears: dict[tuple, tuple[float, tuple | None]] = {}
    pool_limit = max(top_k * 2, top_k + 4)

    def _run_pass(horizon: float):
        root = UniversalSim(
            units,
            as_buff=as_buff,
            tech_starter=tech_starter,
            use_tech=use_tech,
            active_dim_slot=active_dim_slot,
            seed=seed,
            max_av=horizon,
            forced_hits=forced_hits,
        )
        root.settle(horizon)
        frontier = [(root, [])]
        for depth in range(120):
            if not frontier:
                break
            report({"horizon": horizon, "depth": depth, "frontier": len(frontier), "clears": len(clears),
                    "best": max(v[0] for v in clears.values()) if clears else None, "av": min(st.av for st, _ in frontier)})
            nxt = []
            shortcut_nxt = []
            if len(clears) >= top_k:
                kth_rem = sorted((v[0] for v in clears.values()), reverse=True)[top_k - 1]
                av_cap = min(horizon, max(0.05, 2000.0 - kth_rem + 1e-4))
            else:
                av_cap = horizon
            for st, path in frontier:
                if stop():
                    return
                if st.wiped:
                    continue
                if st.cleared:
                    rem = 2000.0 - st.av
                    key = tuple(path)
                    if key not in clears or rem > clears[key][0]:
                        clears[key] = (rem, st.p2_first)
                    continue
                if st.av >= av_cap:
                    continue
                # Expand every normal legal action into `nxt`, PLUS if 'wait' leads directly to a
                # 0-AV turn action (wait -> [wait ->] skill/basic/eba/farm/assist), collect it in
                # `shortcut_nxt` so it feeds the additive Phase-2 opening lanes without stealing
                # any slot from the main `width` beam.
                for act in st.legal_actions():
                    ch = st.clone()
                    ch.step(act)
                    ch.settle(av_cap)
                    if ch.wiped:
                        continue
                    npath = path + [act]
                    if ch.cleared:
                        rem = 2000.0 - ch.av
                        key = tuple(npath)
                        if key not in clears or rem > clears[key][0]:
                            clears[key] = (rem, ch.p2_first)
                    elif ch.av < av_cap:
                        # If an Ult queued a pending Aha Instant and paused for pre-Instant Ults
                        # (e.g. Pearl Ult before Aha Instant), put the immediate post-Instant state
                        # into `nxt` (zero depth lag / zero beam pollution) and keep the pre-Instant
                        # cut-in state in `shortcut_nxt` so both lines are explored cleanly.
                        if ch.pending_instants and ("wait", -1, -1) in ch.legal_actions():
                            shortcut_nxt.append((ch, npath))
                            ch2 = ch.clone()
                            ch2.step(("wait", -1, -1))
                            ch2.settle(av_cap)
                            if not ch2.wiped:
                                npath2 = npath + [("wait", -1, -1)]
                                if ch2.cleared:
                                    rem2 = 2000.0 - ch2.av
                                    key2 = tuple(npath2)
                                    if key2 not in clears or rem2 > clears[key2][0]:
                                        clears[key2] = (rem2, ch2.p2_first)
                                elif ch2.av < av_cap:
                                    nxt.append((ch2, npath2))
                        else:
                            nxt.append((ch, npath))
                        if act[0] == "wait" and abs(ch.av - st.av) < 1e-6:
                            w_cur, w_path = ch, npath
                            for _ in range(3):
                                w_acts = w_cur.legal_actions()
                                turn_acts = [a for a in w_acts if a[0] in ("skill", "basic", "eba", "farm", "assist")]
                                if turn_acts:
                                    for ta in turn_acts:
                                        tch = w_cur.clone()
                                        tch.step(ta)
                                        tch.settle(av_cap)
                                        if tch.wiped:
                                            continue
                                        tpath = w_path + [ta]
                                        if tch.cleared:
                                            rem = 2000.0 - tch.av
                                            key = tuple(tpath)
                                            if key not in clears or rem > clears[key][0]:
                                                clears[key] = (rem, tch.p2_first)
                                        elif tch.av < av_cap:
                                            shortcut_nxt.append((tch, tpath))
                                    break
                                if ("wait", -1, -1) in w_acts:
                                    w_next = w_cur.clone()
                                    w_next.step(("wait", -1, -1))
                                    w_next.settle(av_cap)
                                    if w_next.wiped or w_next.cleared or abs(w_next.av - st.av) >= 1e-6:
                                        break
                                    w_cur, w_path = w_next, w_path + [("wait", -1, -1)]
                                else:
                                    break
            nxt.sort(key=lambda x: _heuristic(x[0]), reverse=True)
            selected, overflow, seen, picked_ids = [], [], set(), set()
            div_cap = int(width * 0.8)
            for idx_item, item in enumerate(nxt):
                k = _div_key(item[0], item[1])
                if len(selected) < div_cap and k not in seen:
                    seen.add(k)
                    selected.append(item)
                    picked_ids.add(idx_item)
                else:
                    overflow.append((idx_item, item))
            for idx_item, item in overflow[: max(0, width - len(selected))]:
                selected.append(item)
                picked_ids.add(idx_item)
            # Additive Phase-2 opening lanes (never stealing from `width`): guarantee diverse
            # states per distinct non-basic Phase-2 opening (1st action, plus 2nd action after a
            # non-Ult 1st action such as Aha Skill -> Eva Skill vs Aha Skill -> YG Ult) all the
            # way to victory so immediate Ult-spam cannot evict Hold-Ult turn-first lines.
            lane_cap_1 = max(4, width // 4)
            lane_cap_2 = max(4, width // 6)
            p2_lane_cnt: dict[tuple, int] = {}
            for item in selected:
                pf = item[0].p2_first
                if pf:
                    p2_lane_cnt[pf] = p2_lane_cnt.get(pf, 0) + 1
            extra_pool = [item for idx_item, item in enumerate(nxt) if idx_item not in picked_ids] + shortcut_nxt
            extra_pool.sort(key=lambda x: _heuristic(x[0]), reverse=True)
            lane_seen: set[tuple] = set()
            for item in extra_pool:
                st_e = item[0]
                pf = st_e.p2_first
                if not pf:
                    continue
                if len(pf) == 1:
                    if pf[0][0] == "basic":
                        continue
                    cap = lane_cap_1
                else:
                    # Only branch 2-step lanes when the 1st P2 action wasn't an Ult (keeps beam fast)
                    # and neither step is a Basic.
                    if pf[0][0] == "ult" or pf[0][0] == "basic" or pf[1][0] == "basic":
                        continue
                    cap = lane_cap_2
                if p2_lane_cnt.get(pf, 0) < cap:
                    lk = (
                        pf,
                        round(st_e.boss_hp, -4),
                        round(st_e.boss_tough),
                        st_e.stacks,
                        st_e.pommy // 10,
                        st_e.points // 10,
                        st_e.active_unit,
                        tuple(st_e.extras),
                        tuple(int(e // 10) for e in st_e.energy),
                    )
                    if lk not in lane_seen:
                        lane_seen.add(lk)
                        selected.append(item)
                        p2_lane_cnt[pf] = p2_lane_cnt.get(pf, 0) + 1
            frontier = selected

    # Fast 0-AV horizon probe first so higher-AV branches cannot evict 0-AV Ult chains.
    if max_av > 1.0:
        _run_pass(0.1)
    if len(clears) < top_k and not stop():
        _run_pass(max_av)
    # Surface one best clear per distinct Phase-2 opening first (within the same AV tier),
    # then fill with diverse strategies so Hold-Ult turn-first clears are never buried.
    raw_items = [(rem, list(p), pf) for p, (rem, pf) in clears.items()]
    raw_items.sort(key=lambda x: x[0], reverse=True)
    p2_heads, p2_rest, seen_pf = [], [], set()
    for it in raw_items:
        pf_key = (round(it[0], 1), it[2])
        if it[2] and pf_key not in seen_pf:
            seen_pf.add(pf_key)
            p2_heads.append((it[0], it[1]))
        else:
            p2_rest.append((it[0], it[1]))
    ordered = p2_heads + diverse_order(p2_rest, path_of=lambda x: x[1], score_of=lambda x: x[0])
    result = ordered[:pool_limit]
    if not was_stopped[0]:                    # a stopped search is incomplete: don't cache it
        CACHE["beam"][bkey] = [(r, tuple(p)) for r, p in result]
    return result


def beam_search_universal(
    units: list[UnitSpec],
    *,
    as_buff: str,
    tech_starter: int = 0,
    seed: int = 5,
    width: int = 24,
    max_av: float = 200.0,
) -> tuple[float, list[tuple]] | None:
    hits = beam_search_top_k(
        units,
        as_buff=as_buff,
        tech_starter=tech_starter,
        seed=seed,
        width=width,
        max_av=max_av,
        top_k=1,
    )
    return hits[0] if hits else None


HIT_FILTER_DEPTH = 4   # how many boss/add hits the web UI's RNG Hit Filter can pin


def verify_universal_mc(
    units: list[UnitSpec],
    path: list[tuple],
    *,
    as_buff: str,
    tech_starter: int = 0,
    use_tech: list[bool] | None = None,
    active_dim_slot: int = -1,
    seeds: int = 100,
    max_av: float = 200.0,
    forced_hits: list[int | None] | None = None,
    wait: Callable[[], None] | None = None,
) -> dict:
    """wait() is called before each seed; a paused job blocks there. It never cuts the run short, so the
    stats always cover all seeds."""
    vkey = _verify_key(units, path, as_buff, tech_starter, use_tech, active_dim_slot, max_av, forced_hits)
    recs = CACHE["verify"].get(vkey, [])
    for s in range(len(recs) + 1, seeds + 1):       # only seeds not run before
        if wait is not None:
            wait()
        recs = recs + [_run_seed(units, path, as_buff, tech_starter, use_tech, active_dim_slot, s, max_av, forced_hits)]
        if s % 10 == 0 or s == seeds:
            CACHE["verify"][vkey] = recs
    if len(recs) > len(CACHE["verify"].get(vkey, [])):
        CACHE["verify"][vkey] = recs
    return _mc_from_records(recs[:seeds], forced_hits)


def _run_seed(units, path, as_buff, tech_starter, use_tech, active_dim_slot, s, max_av, forced_hits) -> tuple:
    """One verify seed: (remaining AV or -1, wiped, first hit targets, number of single-target hits)."""
    sim = UniversalSim(
        units,
        as_buff=as_buff,
        tech_starter=tech_starter,
        use_tech=use_tech,
        active_dim_slot=active_dim_slot,
        seed=s,
        max_av=max_av,
        forced_hits=forced_hits,
    )
    sim.settle(max_av)
    idx, steps = 0, 0
    while not sim.cleared and not sim.wiped and sim.av < max_av and steps < 260:
        steps += 1
        legal = sim.legal_actions()
        if not legal:
            break
        if idx < len(path) and path[idx] in legal:
            act = path[idx]
            idx += 1
        else:
            act = next((a for a in legal if a[0] != "wait"), legal[0])
        sim.step(act)
        sim.settle(max_av)
    rem = (2000.0 - sim.av) if (sim.cleared and not sim.wiped) else -1.0
    return (rem, bool(sim.wiped), tuple(sim.hit_seq[:HIT_FILTER_DEPTH]), len(sim.hit_seq))


def _mc_from_records(recs: list[tuple], forced_hits=None) -> dict:
    seeds = len(recs)
    rems_with_seed = [(r[0], i + 1) for i, r in enumerate(recs)]
    wiped_cnt = sum(1 for r in recs if r[1])
    seed_hits = [list(r[2]) for r in recs]
    pinned = [k for k, h in enumerate(forced_hits or []) if h is not None]
    pinned_upto = (max(pinned) + 1) if pinned else 0
    reached = sum(1 for r in recs if pinned_upto and r[3] >= pinned_upto)
    rems = sorted((r for r, _ in rems_with_seed), reverse=True)
    k10 = max(1, math.ceil(0.10 * seeds))
    av10 = rems[k10 - 1]
    rate10 = sum(1 for x in rems if x >= av10 - 1e-6) / seeds
    clear_rate = sum(1 for x in rems if x > 0) / seeds
    sample_seed = next((s for r, s in rems_with_seed if r >= av10 - 1e-6), 5)
    return {
        "av10": round(av10, 1),
        "rate10": round(rate10 * 100.0, 1),
        "median": round(rems[seeds // 2], 1),
        "best": round(rems[0], 1),
        "clear_rate": round(clear_rate * 100.0, 1),
        "wipe_rate": round((wiped_cnt / seeds) * 100.0, 1),
        "sample_seed": sample_seed,
        # Per seed (seed s at index s-1): remaining AV (-1 = no clear) and the first boss/add hit targets.
        "seed_rems": [round(r, 1) for r, _ in rems_with_seed],
        "seed_hits": seed_hits,
        # With forced_hits: seeds in which every pinned hit actually happened (a fast clear may end first).
        "hits_reached": reached,
    }


def replay_timeline(
    units: list[UnitSpec],
    path: list[tuple],
    *,
    as_buff: str,
    tech_starter: int = 0,
    use_tech: list[bool] | None = None,
    active_dim_slot: int = -1,
    seed: int = 5,
    max_av: float = 220.0,
    forced_hits: list[int | None] | None = None,
) -> list[str]:
    sim = UniversalSim(
        units,
        as_buff=as_buff,
        tech_starter=tech_starter,
        use_tech=use_tech,
        active_dim_slot=active_dim_slot,
        seed=seed,
        max_av=max_av,
        forced_hits=forced_hits,
    )
    sim.record = True
    sim.timeline.append(f"[AV 2000.0] === PHASE 1 START (Boss HP {BOSS_HP[1]:,.0f}, Tough {BOSS_TOUGH[1]:.0f}) ===")
    sim.settle(max_av)
    idx, steps = 0, 0
    while not sim.cleared and not sim.wiped and sim.av < max_av and steps < 260:
        steps += 1
        legal = sim.legal_actions()
        if not legal:
            break
        if idx < len(path) and path[idx] in legal:
            act = path[idx]
            idx += 1
        else:
            act = next((a for a in legal if a[0] != "wait"), legal[0])
        sim.step(act)
        sim.settle(max_av)
    if sim.cleared and (not sim.timeline or "VICTORY" not in sim.timeline[-1]):
        sim.timeline.append(f"[AV {2000.0 - sim.av:.1f}] [VICTORY] Remaining AV {2000.0 - sim.av:.1f} (+{sim.av:.1f} AV)")
    return sim.timeline


def format_path(units: list[UnitSpec], path: list[tuple]) -> list[str]:
    out = []
    for k, u, arg in path:
        if k == "ult":
            s = f"ULT {units[u].name}" + (f" -> {units[arg].name}" if arg != u else "")
        elif k == "wait":
            s = "Hold Ults"
        elif k == "farm":
            s = f"{units[u].name}: {arg} Engagement Farming clicks + Bloom"
        else:
            s = f"{units[u].name} {k.upper()}"
        out.append(s)
    return out


def _extract_hit_targets(timeline: list[str], unit_names: list[str]) -> list[str]:
    hits: list[str] = []
    for line in timeline:
        if "hits " in line and ("[BOSS]" in line or "[ADD]" in line):
            for nm in unit_names:
                if f"hits {nm}" in line:
                    hits.append(nm)
                    break
    return hits


FILTER_POOL = 60   # clears verified at the end even when fewer are shown (backs up the RNG Hit Filter)


def replay_rotation(store: dict, pool_idx: int, seed: int, forced_hits: list[int | None] | None = None) -> list[str]:
    units, path, buff, dim = store["pool"][pool_idx]
    return replay_timeline(units, path, as_buff=buff, tech_starter=store["tech_starter"],
                           use_tech=store["use_tech"], active_dim_slot=dim, seed=seed, max_av=store["max_av"],
                           forced_hits=forced_hits)


_POOL = None
MAX_DRY = 5   # RNG Hit Filter search: give up after this many rounds in a row with no new clear


def _proc_pool():
    """Worker processes for scoring many rotations at once (the sim is pure Python, so threads don't help)."""
    global _POOL
    if _POOL is None:
        import concurrent.futures, os
        _POOL = concurrent.futures.ProcessPoolExecutor(max_workers=max(1, min(16, (os.cpu_count() or 2) - 2)))
    return _POOL


def _forced_verify_one(args):
    """Worker process: returns the per-seed records (the parent caches them and derives the stats)."""
    units, path, buff, dim, tech_starter, use_tech, max_av, seeds, forced, start = args
    return [_run_seed(units, path, buff, tech_starter, use_tech, dim, s, max_av, forced) for s in range(start + 1, seeds + 1)]


def _cached_or_dispatch_verify(items, ts, ut, mx, seeds, forced, stop):
    """Stats for each (units, path, buff, dim); only seeds not already cached run, in the worker processes."""
    keys = [_verify_key(u, p, b, ts, ut, d, mx, forced) for u, p, b, d in items]
    have = [CACHE["verify"].get(k, []) for k in keys]
    todo = [i for i, h in enumerate(have) if len(h) < seeds]
    if todo:
        res = _pmap(_forced_verify_one, [(*items[i], ts, ut, mx, seeds, forced, len(have[i])) for i in todo], stop)
        if res is None:
            return None
        for i, new in zip(todo, res):
            have[i] = have[i] + new
            CACHE["verify"][keys[i]] = have[i]
    out = []
    for h in have:
        mc = _mc_from_records(h[:seeds], forced)
        mc.pop("seed_hits", None)
        out.append(mc)
    return out


def _forced_beam_one(args):
    units, buff, dim, tech_starter, use_tech, max_av, width, plan_seed, k, forced = args
    return beam_search_top_k(units, as_buff=buff, tech_starter=tech_starter, use_tech=use_tech,
                             active_dim_slot=dim, seed=plan_seed, width=width, max_av=max_av, top_k=k,
                             forced_hits=forced)


def _pmap(fn, items: list, stop: Callable[[], bool]) -> list | None:
    """Run fn over items in the worker processes, in order. None if stopped (queued work is dropped)."""
    import concurrent.futures
    futs = [_proc_pool().submit(fn, it) for it in items]
    pending = set(futs)
    while pending:
        _done, pending = concurrent.futures.wait(pending, timeout=0.2)
        if stop():
            for f in pending:
                f.cancel()
            return None
    return [f.result() for f in futs]


def verify_forced_hits(store: dict, forced_hits: list[int | None], seeds: int, need: int = 0,
                       progress: Callable[[str], None] | None = None,
                       should_stop: Callable[[], bool] | None = None) -> dict:
    """RNG Hit Filter. Seeds 1..seeds are re-run with the boss/add hits pinned to forced_hits (None = random),
    so every seed has that hit order; every other roll stays random. Every clear in the pool is scored on them.

    While fewer than `need` clear, the search runs again with the hits pinned; each round that ends short
    starts the next (new plan seeds, more builds, wider beam). Only Stop ends it early, or MAX_DRY rounds in a
    row with no new clear. New clears join the pool (so other hit orders get to use them too).

    Everything is cached per hit order in store["forced_cache"]: scores per pool rotation, each finished beam
    search, and the round reached. A restart, a Stop then retry, or picking the filter again does only new work.

    Returns {"stats": [mc per pool index, all pool], "new": [pool indices this hit order's search added],
             "stopped": bool, "exhausted": bool}; stats is None if stopped before the pool was scored.
    """
    say = progress or (lambda _m: None)
    stop = should_stop or (lambda: False)
    ts, ut, mx = store["tech_starter"], store["use_tech"], store["max_av"]
    pool = store["pool"]
    fkey = tuple(h if h is None else int(h) for h in forced_hits)
    c = store.setdefault("forced_cache", {}).setdefault(fkey, {"stats": {}, "rnd": 0, "dry": 0, "new": []})

    def score_missing() -> bool:
        todo = [i for i in range(len(pool)) if i not in c["stats"]]
        if not todo:
            return True
        say(f"Scoring {len(todo)} clear(s) on {seeds} seeds with this hit order"
            + (f" ({len(c['stats'])} already cached)..." if c["stats"] else "..."))
        res = _cached_or_dispatch_verify([_unpack(pool[i]) for i in todo], ts, ut, mx, seeds, forced_hits, stop)
        if res is None:
            return False
        c["stats"].update(zip(todo, res))
        return True

    def result(stopped=False, exhausted=False):
        stats = [c["stats"].get(i) for i in range(len(pool))]
        return {"stats": stats if all(m is not None for m in stats) else None,
                "new": list(range(store.get("base_n", len(pool)), len(pool))),   # added by any hit order's search
                "stopped": stopped, "exhausted": exhausted}

    if not score_missing():
        return result(stopped=True)
    n_clear = sum(1 for m in c["stats"].values() if m["best"] > 0)
    known = {(b, d, tuple(round(x.panel_spd, 1) for x in u), tuple(p)) for u, p, b, d in pool}
    base_w = store.get("width", 32)
    while n_clear < need:
        if c["dry"] >= MAX_DRY:
            return result(exhausted=True)
        rnd = c["rnd"]
        order = sorted(c["stats"], key=lambda i: -c["stats"][i]["av10"])
        configs, seen_cfg = [], set()
        for i in order:
            u, _, b, d = pool[i]
            key = (b, d, tuple(round(x.panel_spd, 1) for x in u))
            if key not in seen_cfg:
                seen_cfg.add(key)
                configs.append((key, u, b, d))
            if len(configs) >= 4 + 2 * rnd:
                break
        width = min(96, base_w + 16 * rnd)
        plan = range(4 * rnd + 1, 4 * rnd + 5)
        k_need = max(need * 2, 10)
        jobs = [(_beam_key(u, b, ts, ut, d, ps, width, mx, k_need, forced_hits), ck, u, b, d, ps)
                for ck, u, b, d in configs for ps in plan]
        todo = [j for j in jobs if j[0] not in CACHE["beam"]]
        say(f"Round {rnd + 1}: {n_clear}/{need} clear on this hit order; searching with it pinned "
            f"({len(todo)} new searches, {len(jobs) - len(todo)} cached; beam width {width}, plan seeds {plan.start}-{plan.stop - 1})...")
        found = _pmap(_forced_beam_one, [(u, b, d, ts, ut, mx, width, ps, k_need, forced_hits)
                                         for _bk, _ck, u, b, d, ps in todo], stop)
        if found is None:
            return result(stopped=True)
        for j, f in zip(todo, found):
            CACHE["beam"][j[0]] = [(r, tuple(p)) for r, p in f]
        cand = []
        for bk, ck, u, b, d, ps in jobs:
            for _rem, path in CACHE["beam"][bk]:
                key = (*ck, tuple(path))
                if key not in known:
                    known.add(key)
                    cand.append((u, list(path), b, d))
        added = 0
        if cand:
            say(f"Round {rnd + 1}: scoring {len(cand)} new clear(s) on the pinned seeds...")
            cstats = _cached_or_dispatch_verify(cand, ts, ut, mx, seeds, forced_hits, stop)
            if cstats is None:
                return result(stopped=True)     # finished beams stay cached; their clears get scored next time
            for cd, m in sorted(zip(cand, cstats), key=lambda x: -x[1]["av10"]):
                if m["best"] <= 0:
                    continue
                pool.append(cd)
                c["stats"][len(pool) - 1] = m
                c["new"].append(len(pool) - 1)
                n_clear += 1
                added += 1
        c["dry"] = 0 if added else c["dry"] + 1
        c["rnd"] = rnd + 1
    return result()


def _unpack(item):
    units, path, buff, dim = item
    return units, path, buff, dim


def rotation_info(store: dict, pool_idx: int, seed: int = 1, forced_hits=None) -> dict:
    """Display fields for one pool rotation (used for clears the RNG Hit Filter's search adds)."""
    units, path, buff, dim = store["pool"][pool_idx]
    subs = [u.est_total_subs() for u in units]
    return {
        "as_buff": buff, "dim_name": units[dim].name if dim >= 0 else "",
        "speeds": [round(u.panel_spd, 1) for u in units], "unit_names": [u.name for u in units],
        "unit_subs": subs, "max_unit_subs": max(subs), "pool_idx": pool_idx,
        "steps": replay_rotation(store, pool_idx, seed, forced_hits),
    }


def run_bilevel_job(
    payload: dict,
    progress_cb: Callable[[dict], None] | None = None,
    cancel_event=None,
    pause_event=None,
    replay_store: dict | None = None,
) -> dict:
    """Entry point called by Web UI or CLI.

    cancel_event set = stop (finish with the clears found so far). pause_event set = pause: the search blocks
    at its next checkpoint until the event is cleared or the job is stopped. Paused time is left out of every
    reported elapsed time.

    replay_store, if given, receives what replay_rotation() needs to rebuild any final rotation's timeline
    on another seed (the web UI uses it to show a seed that matches the RNG Hit Filter).
    """
    t0 = time.time()
    emit = progress_cb or (lambda _e: None)

    def _stopped() -> bool:
        return cancel_event is not None and cancel_event.is_set()

    last_tick = [0.0]

    def beam_progress(tag: str):
        def cb(p: dict) -> None:
            now = time.time()
            if now - last_tick[0] < 0.4:              # at most ~2 updates a second
                return
            last_tick[0] = now
            best = f"{p['best']:.1f}" if p["best"] is not None else "none yet"
            emit({
                "type": "tick",
                "msg": f"{tag} beam (horizon {p['horizon']:.1f} AV): depth {p['depth']}, frontier {p['frontier']}, "
                       f"lowest AV used {p['av']:.1f}, clears found {p['clears']}, best remaining AV {best}",
                "elapsed": round(now - t0, 1),
            })
        return cb

    def wait_if_paused() -> None:
        nonlocal t0
        if pause_event is None or not pause_event.is_set() or _stopped():
            return
        paused_at = time.time()
        emit({"type": "paused", "elapsed": round(paused_at - t0, 1)})
        while pause_event.is_set() and not _stopped():
            time.sleep(0.05)
        t0 += time.time() - paused_at            # paused time doesn't count
        emit({"type": "resumed", "elapsed": round(time.time() - t0, 1)})

    def is_cancelled() -> bool:
        wait_if_paused()
        return _stopped()

    max_subs = max(25.0, min(54.0, float(payload.get("max_subs", 40.0))))
    units = [UnitSpec.from_ui(i, raw, max_subs=max_subs) for i, raw in enumerate(payload["units"])]
    as_buff_req = payload.get("as_buff", "auto")
    buffs = ["magic", "banana", "empire"] if as_buff_req == "auto" else [as_buff_req]
    spd_mode = payload.get("speed_mode")
    if spd_mode == "auto_all":
        for u in units:
            u.auto_spd = True
        opt_speeds = True
    elif spd_mode == "fixed":
        for u in units:
            u.auto_spd = False
        opt_speeds = False
    else:
        opt_speeds = bool(payload.get("optimize_speeds", True)) or any(u.auto_spd for u in units)
    width = max(8, min(64, int(payload.get("beam_width", 20))))
    verify_seeds = max(20, min(300, int(payload.get("verify_seeds", 100))))
    raw_top_k = int(payload.get("top_k", 5))
    search_mode = payload.get("search_mode", "beam")
    proof_seeds = max(1, min(50, int(payload.get("proof_seeds", 4))))
    proof_time = max(5.0, min(3600.0, float(payload.get("proof_time", 60))))
    top_k = 200 if raw_top_k <= 0 else max(1, min(200, raw_top_k))
    max_av = float(payload.get("max_av", 220.0))
    forced_hits = payload.get("forced_hits") or None

    # Combat starter (default Slot 1 = index 0) and per-slot Technique toggles (all ON by default)
    tech_starter = max(0, min(3, int(payload.get("tech_starter", 0))))
    use_tech = [bool(raw.get("use_tech", True)) for raw in payload["units"]]
    # Conflicting Special Dimensions (only 1 can be active in HSR): run ALL dimension worlds!
    dim_holders = [i for i, u in enumerate(units) if u.char_id in SPECIAL_DIMENSION_CHARS and use_tech[i]]
    dim_worlds = dim_holders if len(dim_holders) >= 2 else [-1]

    auto_names = [u.name for u in units if u.auto_spd]
    dim_msg = f" | Conflicting Dimensions: {' vs '.join(units[d].name for d in dim_worlds)}" if len(dim_worlds) >= 2 else ""
    off_tech = [u.name for u, on in zip(units, use_tech) if not on]
    emit({
        "type": "status",
        "msg": f"Loaded team: {', '.join(u.name for u in units)} | Enter: {units[tech_starter].name} | Buffs: {', '.join(buffs)} | Top {top_k} clears"
        + (f" | Auto-SPD: {', '.join(auto_names)}" if auto_names else "")
        + (f" | Tech OFF: {', '.join(off_tech)}" if off_tech else "")
        + dim_msg,
    })

    best_overall = None
    clear_pool: dict[tuple, tuple] = {}
    last_lb_sig = None

    def _emit_live_leaderboard():
        nonlocal last_lb_sig
        if not clear_pool:
            return
        top_items = diverse_order(
            list(clear_pool.values()), lambda item: item[3],
            lambda item: (item[0]["av10"], item[0]["rate10"], item[0]["median"], item[0]["best"]),
        )[:top_k]                      # the live list shows as many as Top Clears asks for
        sig = tuple((it[2], it[4], tuple(round(u.panel_spd, 1) for u in it[1]), it[0]["av10"], it[0]["rate10"]) for it in top_items)
        if sig == last_lb_sig:
            return
        last_lb_sig = sig
        live_rots = []
        for rank_idx, (r_mc, r_units, r_buff, r_path, r_dim) in enumerate(top_items, 1):
            u_subs = [u.est_total_subs() for u in r_units]
            tl = replay_timeline(
                r_units, r_path, as_buff=r_buff, tech_starter=tech_starter,
                use_tech=use_tech, active_dim_slot=r_dim,
                seed=r_mc.get("sample_seed", 5), max_av=max_av,
            )
            u_names = [u.name for u in r_units]
            live_rots.append({
                "rank": rank_idx,
                "as_buff": r_buff,
                "dim_name": r_units[r_dim].name if r_dim >= 0 else "",
                "speeds": [round(u.panel_spd, 1) for u in r_units],
                "unit_names": u_names,
                "unit_subs": u_subs,
                "max_unit_subs": max(u_subs),
                "hit_targets": _extract_hit_targets(tl, u_names),
                "mc": r_mc,
                "steps": tl,
            })
        emit({"type": "leaderboard", "rotations": live_rots, "total_found": len(clear_pool), "elapsed": round(time.time() - t0, 1)})

    def _record_clear(mc: dict, cand_units: list[UnitSpec], buff: str, path: list[tuple], dim_slot: int):
        # Keep any rotation that clears on at least one seed, not only those whose 10th-best seed clears:
        # one that is weak overall can still be the best on a given boss-hit order (RNG Hit Filter).
        if mc["best"] <= 0:
            return
        spds = tuple(round(u.panel_spd, 1) for u in cand_units)
        # Deduplicate by structural rotation signature (first 14 core decisions)
        # so Top-K tabs display genuinely different strategies instead of clones!
        # Distinct = a different action sequence (the old key, the first 14 core decisions, merged most
        # clears into a handful, so "All Found" / Top-K could not fill up).
        key = (buff, dim_slot, spds, tuple(path))
        prev = clear_pool.get(key)
        score = (mc["av10"], mc["rate10"], mc["median"], mc["best"])
        if prev is None or score > (prev[0]["av10"], prev[0]["rate10"], prev[0]["median"], prev[0]["best"]):
            clear_pool[key] = (mc, copy.deepcopy(cand_units), buff, list(path), dim_slot)

    def eval_build(cand_units: list[UnitSpec], buff: str, dim_slot: int, score_seeds: int = 30, collect_k: int = 1):
        best_local = None
        seen_paths: set[tuple] = set()
        # Pick planning seeds that cover all 4 Soulmend Shears opening targets (slots 0..3)
        plan_seeds: list[int] = []
        seen_hits: set[int] = set()
        for s_cand in range(1, 30):
            h_slot = Random(s_cand).randrange(4)
            if h_slot not in seen_hits:
                seen_hits.add(h_slot)
                plan_seeds.append(s_cand)
                if len(plan_seeds) == 4:
                    break
        for ps in plan_seeds:
            if is_cancelled():
                break
            found_list = beam_search_top_k(
                cand_units,
                as_buff=buff,
                tech_starter=tech_starter,
                use_tech=use_tech,
                active_dim_slot=dim_slot,
                seed=ps,
                width=width,
                max_av=max_av,
                top_k=collect_k,
                should_stop=is_cancelled,
                on_progress=beam_progress(f"{buff.upper()} SPD={[round(u.panel_spd, 1) for u in cand_units]} seed {ps}"),
            )
            tag = f"{buff.upper()} SPD={[round(u.panel_spd, 1) for u in cand_units]} seed {ps}"
            best_rem = f"{found_list[0][0]:.1f}" if found_list else "none"
            emit({"type": "status", "msg": f"[{time.time() - t0:.1f}s] {tag}: beam found {len(found_list)} clear(s), "
                  f"best remaining AV {best_rem}" + (f"; scoring each over {score_seeds} seeds" if found_list else "")})
            for n_done, (_, path) in enumerate(found_list):
                if is_cancelled():
                    break
                pk = tuple(path)
                if pk in seen_paths:
                    continue
                seen_paths.add(pk)
                now = time.time()
                if now - last_tick[0] >= 0.4:
                    last_tick[0] = now
                    emit({"type": "tick", "msg": f"{tag}: scoring clear {n_done + 1}/{len(found_list)}",
                          "elapsed": round(now - t0, 1)})
                if n_done and n_done % 10 == 0:
                    _emit_live_leaderboard()
                mc = verify_universal_mc(
                    cand_units, path, as_buff=buff, tech_starter=tech_starter,
                    use_tech=use_tech, active_dim_slot=dim_slot, seeds=score_seeds, max_av=max_av,
                    wait=wait_if_paused,
                )
                _record_clear(mc, cand_units, buff, path, dim_slot)
                if best_local is None or (mc["av10"], mc["rate10"], mc["median"]) > (
                    best_local[0]["av10"],
                    best_local[0]["rate10"],
                    best_local[0]["median"],
                ):
                    best_local = (mc, path)
        _emit_live_leaderboard()
        return best_local

    for dim_slot in dim_worlds:
        if is_cancelled():
            break
        dim_tag = f" [Dim: {units[dim_slot].name}]" if dim_slot >= 0 else ""
        for buff in buffs:
            if is_cancelled():
                emit({"type": "status", "msg": "Stopped by user — finalizing best clears found so far..."})
                break
            emit({"type": "status", "msg": f"Searching AS buff: {buff.upper()}{dim_tag}..."})
            cur_units = copy.deepcopy(units)
            res = eval_build(cur_units, buff, dim_slot, score_seeds=30, collect_k=top_k if not opt_speeds else 1)
            if not res:
                emit({"type": "status", "msg": f"  [{buff}{dim_tag}] No clear found within {max_av:.0f} AV."})
                continue
            cur_mc, cur_path = res
            emit({
                "type": "candidate",
                "buff": buff,
                "speeds": [round(u.panel_spd, 1) for u in cur_units],
                "mc": cur_mc,
                "elapsed": round(time.time() - t0, 1),
            })

            if opt_speeds:
                free_slots = [i for i, u in enumerate(cur_units) if u.auto_spd] or list(range(4))
                bounds = [(u.spd_min, u.spd_max) for u in cur_units]
                for step in (12.0, 5.0, 2.0):
                    if is_cancelled():
                        break
                    if cur_mc["av10"] >= 2000.0 - 1e-6 and cur_mc["median"] >= 2000.0 - 1e-6:
                        emit({"type": "status", "msg": f"  [{buff}{dim_tag}] Reached 2000.0 AV (0-AV, median 2000.0) — stopping speed search early!"})
                        break
                    improved = True
                    while improved:
                        if is_cancelled() or (cur_mc["av10"] >= 2000.0 - 1e-6 and cur_mc["median"] >= 2000.0 - 1e-6):
                            break
                        improved = False
                        for idx in free_slots:
                            if is_cancelled():
                                break
                            lo, hi = bounds[idx]
                            for delta in (step, -step):
                                if is_cancelled():
                                    break
                                nv = round(cur_units[idx].panel_spd + delta, 1)
                                if nv < lo or nv > hi:
                                    continue
                                cand = copy.deepcopy(cur_units)
                                cand[idx] = cand[idx].with_spd(nv)
                                emit({
                                    "type": "tick",
                                    "msg": f"Testing {buff.upper()}{dim_tag} step±{step:g} SPD={[round(u.panel_spd, 1) for u in cand]}...",
                                    "elapsed": round(time.time() - t0, 1),
                                })
                                r2 = eval_build(cand, buff, dim_slot, score_seeds=30, collect_k=1)
                                if r2 and (r2[0]["av10"], r2[0]["median"]) > (cur_mc["av10"] + 0.05, cur_mc["median"]):
                                    cur_units, cur_mc, cur_path = cand, r2[0], r2[1]
                                    improved = True
                                    emit({
                                        "type": "candidate",
                                        "buff": buff,
                                        "speeds": [round(u.panel_spd, 1) for u in cur_units],
                                        "mc": cur_mc,
                                        "elapsed": round(time.time() - t0, 1),
                                    })
                                    if cur_mc["av10"] >= 2000.0 - 1e-6 and cur_mc["median"] >= 2000.0 - 1e-6:
                                        break
                            if cur_mc["av10"] >= 2000.0 - 1e-6 and cur_mc["median"] >= 2000.0 - 1e-6:
                                break
                if top_k > 1 and not is_cancelled():
                    eval_build(cur_units, buff, dim_slot, score_seeds=30, collect_k=top_k)

            if best_overall is None or (cur_mc["av10"], cur_mc["median"]) > (best_overall[0]["av10"], best_overall[0]["median"]):
                best_overall = (cur_mc, cur_units, buff, cur_path, dim_slot)

    proofs: list[dict] = []
    proof_paths: dict[tuple, dict] = {}
    if search_mode == "exhaustive" and best_overall is not None and not _stopped():
        # Exhaustive proof on the best build the beam found: for each proof seed, every action sequence is
        # tried (or provably cut), so the result is the best possible on that seed for this build and buff.
        import exhaustive
        _, p_units, p_buff, _, p_dim = best_overall
        spd_txt = [round(u.panel_spd, 1) for u in p_units]
        emit({"type": "status", "msg": f"Exhaustive proof on the best build ({p_buff.upper()} SPD={spd_txt}): "
              f"{proof_seeds} seed(s), up to {proof_time:.0f}s each..."})
        for ps in range(1, proof_seeds + 1):
            if _stopped():
                break
            inc = beam_search_top_k(p_units, as_buff=p_buff, tech_starter=tech_starter, use_tech=use_tech,
                                    active_dim_slot=p_dim, seed=ps, width=width, max_av=max_av, top_k=1,
                                    forced_hits=forced_hits, should_stop=is_cancelled)
            pr = exhaustive.exhaustive_parallel(
                p_units, as_buff=p_buff, seed=ps, tech_starter=tech_starter, use_tech=use_tech,
                active_dim_slot=p_dim, max_av=max_av, forced_hits=forced_hits, time_limit=proof_time,
                incumbent=inc[0] if inc else None, should_stop=_stopped,
                is_paused=lambda: pause_event is not None and pause_event.is_set(),
                on_progress=lambda d: emit({"type": "tick", "elapsed": round(time.time() - t0, 1),
                    "msg": f"Proof seed {d['seed']}: {d['subtrees'] - d['subtrees_left']}/{d['subtrees']} subtrees done, "
                           f"best so far {d['best_rem']}"}),
            )
            beam_best = round(inc[0][0], 1) if inc else None
            line = {"PROVEN": f"PROVEN best {pr['best_rem']} remaining AV",
                    "NONE": "NONE: no clear exists within the AV limit",
                    "INCOMPLETE": f"INCOMPLETE ({pr['why']}): best found {pr['best_rem']}"
                                  + (f", nothing unexplored can beat {pr['upper_limit']}" if pr["upper_limit"] is not None else "")}[pr["status"]]
            emit({"type": "status", "msg": f"[{time.time() - t0:.1f}s] Proof seed {ps}: {line} "
                  f"(beam had {beam_best}; {pr['nodes']:,} states, {pr['elapsed']}s)"})
            pr = {k: v for k, v in pr.items() if k != "path"} | {"beam_best": beam_best, "path": pr["path"]}
            proofs.append({k: v for k, v in pr.items() if k != "path"})
            if pr["path"]:
                proof_paths.setdefault(tuple(pr["path"]), pr)
                mc = verify_universal_mc(p_units, pr["path"], as_buff=p_buff, tech_starter=tech_starter,
                                         use_tech=use_tech, active_dim_slot=p_dim, seeds=30, max_av=max_av,
                                         forced_hits=forced_hits, wait=wait_if_paused)
                key = (p_buff, p_dim, tuple(round(u.panel_spd, 1) for u in p_units), tuple(pr["path"]))
                clear_pool.setdefault(key, (mc, copy.deepcopy(p_units), p_buff, list(pr["path"]), p_dim))

    if best_overall is None or not clear_pool:
        return {"cleared": False, "elapsed": round(time.time() - t0, 1), "message": f"No clear found within {max_av:.0f} AV."}

    ranked_pool = diverse_order(
        list(clear_pool.values()), lambda item: item[3],
        lambda item: (item[0]["av10"], item[0]["rate10"], item[0]["median"], item[0]["best"]),
    )
    # Proven routes first, so they are always listed and verified.
    ranked_pool.sort(key=lambda item: tuple(item[3]) not in proof_paths)
    # Verify more than are shown, so the RNG Hit Filter can still fill the list from clears that rank lower
    # overall but better on the filtered hit order.
    display_k = len(ranked_pool) if raw_top_k <= 0 else top_k
    ranked_pool = ranked_pool[: max(top_k, FILTER_POOL)]

    emit({"type": "status", "msg": f"Verifying {len(ranked_pool)} distinct clear(s) across {verify_seeds} seeds "
          f"(showing top {min(display_k, len(ranked_pool))}; the rest back up the RNG Hit Filter)..."})
    rotations = []
    for v_idx, (_, r_units, r_buff, r_path, r_dim) in enumerate(ranked_pool):
        emit({"type": "tick", "msg": f"Verifying clear {v_idx + 1}/{len(ranked_pool)}", "elapsed": round(time.time() - t0, 1)})
        v_mc = verify_universal_mc(
            r_units, r_path, as_buff=r_buff, tech_starter=tech_starter,
            use_tech=use_tech, active_dim_slot=r_dim, seeds=verify_seeds, max_av=max_av,
            wait=wait_if_paused,
        )
        v_tl = replay_timeline(
            r_units,
            r_path,
            as_buff=r_buff,
            tech_starter=tech_starter,
            use_tech=use_tech,
            active_dim_slot=r_dim,
            seed=v_mc.get("sample_seed", 5),
            max_av=max_av,
        )
        unit_subs = [u.est_total_subs() for u in r_units]
        u_names = [u.name for u in r_units]
        rotations.append({
            "as_buff": r_buff,
            "dim_name": r_units[r_dim].name if r_dim >= 0 else "",
            "speeds": [round(u.panel_spd, 1) for u in r_units],
            "unit_names": u_names,
            "unit_subs": unit_subs,
            "max_unit_subs": max(unit_subs),
            "hit_targets": _extract_hit_targets(v_tl, u_names),
            "mc": v_mc,
            "steps": v_tl,
            "pool_idx": v_idx,
            "proof": ({k: v for k, v in proof_paths[tuple(r_path)].items() if k != "path"}
                      if tuple(r_path) in proof_paths else None),
        })
    if replay_store is not None:
        replay_store.update({
            "pool": [(r_units, r_path, r_buff, r_dim) for _, r_units, r_buff, r_path, r_dim in ranked_pool],
            "tech_starter": tech_starter, "use_tech": use_tech, "max_av": max_av, "verify_seeds": verify_seeds,
            "width": width, "base_n": len(ranked_pool),
        })
    rotations = diverse_order(
        rotations, lambda r: ranked_pool[r["pool_idx"]][3],
        lambda r: (r["mc"]["av10"], r["mc"]["rate10"], r["mc"]["median"], r["mc"]["best"]),
    )
    rotations.sort(key=lambda r: r["proof"] is None)          # proven routes first (stable otherwise)
    for idx, rot in enumerate(rotations, 1):
        rot["rank"] = idx

    top1 = rotations[0]
    result = {
        "cleared": top1["mc"]["av10"] > 0,
        "encounter": payload.get("encounter", "as_pompom_iv"),
        "as_buff": top1["as_buff"],
        "speeds": top1["speeds"],
        "unit_names": top1["unit_names"],
        "full_kit_flags": [u.full_kit for u in best_overall[1]],
        "mc": top1["mc"],
        "steps": top1["steps"],
        "rotations": rotations,
        "top_k": top_k,
        "display_k": display_k,
        "proofs": proofs,
        "verify_seeds": verify_seeds,
        "elapsed": round(time.time() - t0, 1),
    }
    emit({"type": "done", "result": result})
    return result


if __name__ == "__main__":
    p = roster.presets()[0]
    p["as_buff"] = "banana"
    p["optimize_speeds"] = False
    p["beam_width"] = 16
    p["verify_seeds"] = 40
    res = run_bilevel_job(p, progress_cb=lambda e: print("EVENT:", e))
    print("FINAL:", res["mc"], "steps:", len(res.get("steps", [])))
