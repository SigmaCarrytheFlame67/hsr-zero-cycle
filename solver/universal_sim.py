"""Universal King Pom-Pom Difficulty IV simulator + cold-start Bilevel Search.

See docs/CHARACTER_TODO.txt for supported characters and verification gaps.
- Experimental mechanics for 4.7 Elation units (SW999, Yao Guang, Sparxie, Pearl, Evanescia, Aeon Aha)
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

from action_priority import ABILITY_KEYS, ABILITY_PRIORITY, SUMMON_ORDER, InsertQueue, cast_order, shares_cb
from input_windows import describe, count_prompt, describe_window
from rangers import Add, spawn as spawn_rangers
from pommy import (BOSS_HP, BOSS_TOUGH, ANTIBAC_STACKS, ANTIBAC_DR, enhanced_basic,
                   skill_toughness, toughness_multiplier, reduce_toughness)
import light_cones
import roster
import skill_data
import relic_builds
from kits.relics import RelicEngine
from kits.globals import Account, GlobalEngine, KEYS as GLOBAL_KEYS
from kits.revels import RevelsEngine
from kits.nova import NovaEngine
from kits.pearl import PearlEngine
from kits.summer import SummerEngine
from kits.aeon import AeonEngine, first_echo

# Monster 501402404. SPHitBase, ParamList[0], Punchline from SkillParam.
# Skill04 is cast before Skill02 in the second opening. See tools/stage_check.py.
OPENING = {"Skill01": (10, 3.0, 0), "Skill04": (10, 1.5, 2), "Skill02": (10, 3.0, 3)}
E80 = 7535.107
BIG_ATK, BIG_DEF, BIG_HP, BIG_SPD, BIG_CD = 300.0, 240.0, 600.0, 12.0, 0.30

BOSS_SPD = 175.4
BOSS_ATK = 18.0 * 36.821384  # Lv 90, HardLevelGroup 1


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
    base_atk: float = 1000.0
    base_hp: float = 2000.0
    base_def: float = 900.0
    relic_plan: relic_builds.Plan | None = field(default=None, repr=False)
    gear: relic_builds.Gear | None = field(default=None, repr=False)
    base_spd: float = 100.
    ehr: float = 0.
    be: float = 0.
    res: float = 0.
    healing: float = 0.
    explicit_res: bool = False  # Manual percentage-point panels can specify an actual Keel threshold.
    # One immutable account travels with slot 0 through speed variants,
    # cache keys, worker processes, verification and exact replay.
    account: Account = Account()

    def est_total_subs(self) -> int | None:
        """Actual useful rolls for generated pieces. Panel-only inputs have no count."""
        return self.gear.useful if self.gear else None

    def with_spd(self, new_spd: float) -> UnitSpec:
        return relic_builds.at_speed(self, new_spd)

    @classmethod
    def from_ui(cls, slot: int, raw: dict, max_subs: float = 40.0) -> UnitSpec:
        c = roster.character_by_id(raw["char_id"])
        lc = roster.light_cone_by_id(raw["cone_id"])
        cavs, plns = roster.all_relic_sets()
        # Mixed and unrecognized sets have no modeled bonus. Falling back
        # to the first catalog entry could silently grant Diviner or Keel.
        cav = next((x for x in cavs if x["id"] == str(raw["cavern_id"])),
                   {"name": "Mixed caverns", "id": "mixed"})
        pln = next((x for x in plns if x["id"] == str(raw["planar_id"])),
                   {"name": "Mixed planars", "id": "mixed"})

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

        base_spd = float(c["base_stats"]["spd"])
        if lc["id"] == "23065" and c["path"] == "Elation":
            # Improv Tour affects the base used by SPD% and battle event
            # 70002. A manually supplied SPD already includes this property.
            base_spd += first_echo(sup)[0]
        raw_spd = raw.get("spd")
        auto_spd = bool(raw.get("auto_spd", False)) or raw_spd in (None, "", "auto")
        panel_spd = float(c["default_panel"]["spd"] if raw_spd in (None, "", "auto") else raw_spd)
        if not math.isfinite(panel_spd) or panel_spd <= 0.:
            raise ValueError("Panel SPD must be positive and finite")

        # Pre-battle ERR% (use user value if supplied, otherwise compute from planar/cone/path)
        raw_err = raw.get("err")
        if raw_err not in (None, ""):
            err = float(raw_err)
            if err > 10.0:
                err /= 100.0
        else:
            err = 1.0
            if pln["name"] in ("Sprightly Vonwacq", "Lushaka, the Sunken Seas", "Penacony, Land of the Dreams"):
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

        if c["path"] != lc["path"]:
            cone_el = 0.
        unit = cls(
            slot=slot,
            account=Account.from_raw(raw) if slot == 0 else Account(),
            char_id=c["id"],
            name=c["name"],
            element=c["element"],
            path=c["path"],
            eidolon=eid,
            max_energy=float(c["max_energy"] or 0.),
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
            skill_profile=roster.skill_profile(c["id"], eid),
            base_spd=base_spd,
            ehr=float(raw["ehr"]) / 100 if "ehr" in raw else c["trace_stats"].get("StatusProbabilityBase", 0.),
            be=(float(raw["be"]) / 100 if "be" in raw else
                c["trace_stats"].get("BreakDamageAddedRatioBase", 0.)
                + (.60 + .15 * (sup - 1) if c["id"] == "1321" and lc["id"] == "23050" else 0.)),
            res=float(raw["res"]) / 100 if "res" in raw else c["trace_stats"].get("StatusResistanceBase", 0.),
            healing=float(raw["healing"]) / 100 if "healing" in raw else c["trace_stats"].get("HealRatioBase", 0.),
            explicit_res=bool(raw.get("percent_points") and "res" in raw),
            hp_scaling=hp_scaling,
            trace_elation=float(c["trace_stats"].get("ElationDamageAddedRatioBase", 0.0)),
            cone_elation=cone_el,
            err=err,
            auto_spd=auto_spd,
            spd_min=panel_spd,
            spd_max=panel_spd,
            base_atk=base_atk,
            base_hp=base_hp,
            base_def=base_def,
        )
        return relic_builds.configure(unit, raw, max_subs) if auto_spd else unit


def units_from_payload(payload):
    """Resolve speed mode before constructing a panel, including mixed teams."""
    budget = float(payload.get("max_subs", 40.))
    if not math.isfinite(budget) or not 0 <= budget <= 54:
        raise ValueError("Useful roll budget must be in 0..54")
    mode = payload.get("speed_mode")
    if mode not in (None, "auto_all", "fixed", "custom"):
        raise ValueError("Unknown speed mode")
    units = []
    for i, original in enumerate(payload["units"]):
        raw = dict(original)
        if i == 0:
            raw.update({key: payload[key] for key in GLOBAL_KEYS if key in payload})
        for key in ("initial_substats", "substat_tier", "speed_tier"):
            if key in payload:
                raw.setdefault(key, payload[key])
        if mode == "fixed":
            if raw.get("spd") in (None, "", "auto"):
                raise ValueError("Enter a panel SPD for every fixed slot.")
            raw["auto_spd"] = False
        elif mode == "auto_all" or (mode is None and payload.get("optimize_speeds") is True):
            raw["auto_spd"] = True
        unit = UnitSpec.from_ui(i, raw, max_subs=budget)
        units.append(unit)
    if len(units) != 4 or len({u.char_id for u in units}) != 4:
        raise ValueError("Choose four distinct characters.")
    if sum(u.char_id.startswith("80") for u in units) > 1:
        raise ValueError("A team can contain only one Trailblazer form.")
    return units


def build_summary(units):
    rolls = [u.est_total_subs() for u in units]
    return dict(unit_subs=rolls, max_unit_subs=max((n for n in rolls if n is not None), default=None),
                relic_builds=[relic_builds.report(u) for u in units],
                speeds=[u.panel_spd for u in units], unit_names=[u.name for u in units])


SPECIAL_DIMENSION_CHARS = {
    "1511",  # Aeon ★ Aha (ABRACADABRA! Special Dimension)
    "1321",  # The Dahlia (The Heart Makes the Finest Tomb Special Dimension)
    "1309",  # Robin (Special Dimension)
    "1307",  # Black Swan / etc. (extensible)
}


class UniversalSim(GlobalEngine, RevelsEngine, AeonEngine, SummerEngine, NovaEngine, PearlEngine, RelicEngine):
    """Action-steppable King Pom-Pom Difficulty IV simulator for any 4 UnitSpecs."""

    stage_atk, stage_def = BIG_ATK, BIG_DEF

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
        self.elation_order = tuple(sorted(self.elation_slots, key=lambda i: cast_order(units[i].char_id)))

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
        self.tingyun_slot = self._find("1202")
        self.dahlia_slot = self._find("1321")
        # Resolve modeled Light Cone effects for each slot.
        self.lc_effs = [light_cones.get_lc_effect(u.cone_id, u.superimposition) for u in units]
        # Along the Passing Shore. Ability23024 separates the one-turn mark
        # from the temporary, per-attack target lock. The CRIT DMG is on panel.
        self._mirage = tuple(
            tuple(roster.light_cone_by_id(u.cone_id)["params_by_s"][u.superimposition - 1][1:3])
            if u.cone_id == "23024" else None for u in units)
        self._mirage_seen = [0] * len(units)
        self._umbra = {
            i: tuple(roster.light_cone_by_id(u.cone_id)["params_by_s"][u.superimposition - 1][1:])
            for i, u in enumerate(units) if u.cone_id == "23056"}
        self.lc_team_dmg = sum(e.team_dmg for e in self.lc_effs)
        self.lc_team_cd = sum(e.team_cd for e in self.lc_effs)
        self.lc_team_cr = sum(e.team_cr for e in self.lc_effs)
        self.lc_team_el = sum(e.team_elation for e in self.lc_effs)
        self.lc_team_ign = sum(e.team_def_ignore for e in self.lc_effs)
        self.lc_team_vuln = sum(e.team_vuln for i, e in enumerate(self.lc_effs) if i not in self._umbra)

        self._init_globals()
        self._setup_revels()
        self._refresh_instant_speed()

        # Gauges (Vonwacq / God's Moment of Joy -> -4000, Robin Tech -2000, Rise and Sing -3000, March Trace -2500)
        self.gauge = []
        for i, u in enumerate(units):
            g = 10000.0
            if u.planar_name == "Sprightly Vonwacq" and self.spd[i] >= 120.0:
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
        self.sp = 3
        self.thrill = 0
        self.points = 0
        self.punchline_total = 0
        self.pommy = 0
        self.energy = [
            0.0 if u.char_id in ("1506", "1511") else 0.5 * u.max_energy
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
        self.ult_snapshot: tuple | None = None
        self.eva_boost = False
        self.elation_debt = 0.0
        self.eva_overflow = 0.0
        self._init_aeon()

        self._in_reactive_proc = False
        self.p2_first: tuple[tuple[str, int], ...] = ()
        self.zero_tick: int = 0
        self.zero_at: list[int] = [0, 0, 0, 0]
        self.work_bliss: list[bool] = [False, False, False, False]
        self.p2_opening_pending = 0
        self.p1_opening_pending = False

        # CB tracking
        self.cb_layers: list[list[list[float]]] = [[], [], [], []]
        self._pearl_setup()
        self.temp_cb_unit = -1
        self.temp_cb_amt = 0
        self.temp_pl_amt = 0

        # Buffs / debuffs
        self.zone = 0  # Yao Guang Technique creates the Zone on execution
        self.diviner = False
        # Immutable per-branch snapshots. Resolving an action on a child must
        # never unlock the parent's or a sibling's Punklorde threshold.
        self.punk_cd = (0., 0., 0., 0.)
        self.punk_pending = tuple(i for i, u in enumerate(units)
                                  if u.planar_id == "325" and self.n_elation)
        self.converging = False
        self.keel_count = sum(1 for u in units if u.planar_name == "Broken Keel"
                              and (not (u.auto_spd or u.explicit_res) or u.res >= .30 - 1e-8))
        # Only a wearer to the right of the first slot can buff the leader.
        self.lushaka_count = sum(1 for u in units[1:] if u.planar_name == "Lushaka, the Sunken Seas")
        self.penacony = tuple(.10 * sum(
            1 for j, ally in enumerate(units) if j != i and ally.element == u.element
            and ally.planar_name == "Penacony, Land of the Dreams"
        ) for i, u in enumerate(units))
        self.respen = [0, 0, 0, 0]
        self.woe = 0
        self.fox_vuln = 0
        self.eva_cone_vuln = 0
        self.mushy_stacks = 0
        self.mushy_timer = 0
        self.generic_team_dmg = 0.0
        self.generic_team_cd = 0.0

        self.inserts = InsertQueue()
        self.pending_pommy = False

        self.active_unit = -1
        self.active_extra = False
        self.active_kind = ""
        self.ult_window = "between turns"
        self.declined_mask = 0
        self.initialized = False
        self.record = False
        self._instant_damage: float | None = None
        self._refills_pending = False
        self._kill_credits: tuple[tuple[int, str], ...] = ()
        self.damage_total = 0.0
        self.hit_log: list[tuple] = []
        self.timeline: list[str] = []
        self.hit_seq: list[int] = []        # ally slot of each single-target boss/add hit, in order (RNG)
        self.first_odds = ()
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
        self.all_targets = False
        self._spawn_phase(1)
        self._init_kits()
        for i, (_, turns, _, _) in self._umbra.items():
            self._gear["umbra", i] = turns
        self._sync_umbra()

    def _sync_umbra(self):
        """A halo affects all enemies but is not a separate attack."""
        if not self._umbra:
            return
        active = any(self._gear.get(("umbra", i)) for i in self._umbra)
        for t in range(len(self.adds) + 1):
            key = (-10 - t, "Umbra Devourer")
            if active:
                self.debuffs[key] = 10**9
            else:
                self.debuffs.pop(key, None)

    def _umbra_attack(self, i):
        # Ability23056 refreshes before each fourth Insert attack. Packets
        # within the same attack have one shared counter increment.
        if self._gear.get(("umbra_attack", i)):
            return
        self._gear["umbra_attack", i] = True
        threshold, turns, _, _ = self._umbra[i]
        count = (self._gear.get(("umbra_count", i), 0) + 1) % threshold
        self._gear["umbra_count", i] = count
        if count == 0:
            self._gear["umbra", i] = turns + (self.normal_owner == i)
            self._sync_umbra()

    def modifiers(self, actor, target, tag):
        m = super().modifiers(actor, target, tag)
        if self._umbra and not self._setting_up:
            vuln = 0.
            for i, (_, _, atk, amp) in self._umbra.items():
                if self._gear.get(("umbra", i)):
                    if actor == i:
                        m["atk"] = m.get("atk", 0.) + atk
                    vuln = max(vuln, amp)
            if target is not None:
                m["vuln"] = m.get("vuln", 0.) + vuln
        return m

    def _grant_party_shield(self, amt: float, cap_mult: float = 1.2):
        for k in range(4):
            cap = self.ally_max_hp[k] * cap_mult
            self.ally_shield[k] = min(cap, max(self.ally_shield[k], amt) if self.ally_shield[k] <= amt else self.ally_shield[k] + amt * 0.5)
            if self.listeners and amt > 0:
                self.emit("shield", actor=k, source=self._currently_acting, amount=amt)
            if k == self.aha_slot and amt > 0 and self._currently_acting not in (-1, k):
                self._aha_sustain()

    def _heal_party(self, amt: float = 0.0, pct: float = 0.0, source: int = -1):
        if source < 0 and amt > 0:
            source = self._currently_acting
        for k in range(4):
            if self.ally_hp[k] > 0:
                self.heal_unit(k, amt + pct * self.ally_max_hp[k], source)

    def _enemy_hit(self, idx: int, raw_dmg: float, *, target="boss"):
        if self.wiped or self.cleared:
            return
        ally_def = self.live_stat(idx, "def")
        dmg = raw_dmg * (1100.0 / (1100.0 + ally_def))
        if self.listeners:
            packet = {"damage": dmg * max(0., 1. - self.live_stat(idx, "dr"))}
            self.emit("before_damage", actor=idx, source=-1, target=target, packet=packet)
            dmg = max(0., packet["damage"])
        if self.pe_slot >= 0:
            dmg = self._pearl_protect(dmg, self.ally_hp[idx] / self.ally_max_hp[idx])
        if self.ally_shield[idx] > 0:
            absorbed = min(self.ally_shield[idx], dmg)
            self.ally_shield[idx] -= absorbed
            dmg -= absorbed
        actual = min(self.ally_hp[idx], dmg)
        self.ally_hp[idx] -= actual
        if self.listeners:
            if actual:
                self.emit("hp", actor=idx, delta=-actual, source=-1)
            self.emit("attacked", actor=idx, damage=actual, target=target, source=-1)
        if self.ally_hp[idx] <= 0. and self.pearl_saves:
            self._pearl_revive(idx)
        if self.listeners and self.ally_hp[idx] <= 0.:
            self.emit("fatal", actor=idx, source=-1)
        if self.offteam_moon and self.ally_hp[idx] <= 0.:
            self.offteam_moon.rescue(self, idx)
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

    def _observe(self, event: str, slot: int = -1):
        """Optional trace hook just before a new action changes state."""

    def _log(self, msg: str):
        if self.record:
            self.timeline.append(f"[AV {2000.0 - self.av:6.1f}] {msg}")

    def clone(self) -> UniversalSim:
        """Fast manual clone sharing immutable specs (~5-8x faster than copy.deepcopy)."""
        cp = object.__new__(type(self))
        cp.__dict__.update(self.__dict__)
        # Re-create mutable RNG with exact internal state
        r = Random(0)
        r.setstate(self.rng.getstate())
        cp.rng = r
        # Shallow-copy mutable lists (only 1-2 levels deep where needed)
        cp.gauge = self.gauge.copy()
        cp.energy = self.energy.copy()
        cp._mirage_seen = self._mirage_seen.copy()
        cp.item_weights = self.item_weights.copy()
        cp.cb_layers = [[[a, d] for a, d in layers] for layers in self.cb_layers]
        cp.respen = self.respen.copy()
        cp.pearl_proc = self.pearl_proc.copy()
        cp.inserts = self.inserts.clone()
        cp.aha_cd_turns = self.aha_cd_turns.copy()
        cp.ally_hp = self.ally_hp.copy()
        cp.ally_shield = self.ally_shield.copy()
        cp.adds = [a.clone() for a in self.adds]
        cp.hit_log = self.hit_log.copy() if self.record else []
        cp.timeline = self.timeline.copy() if self.record else []
        cp.hit_seq = self.hit_seq.copy()
        cp.zero_at = self.zero_at.copy()
        cp.work_bliss = self.work_bliss.copy()
        if self.offteam_moon:
            cp.offteam_moon = self.offteam_moon.clone()
        self._clone_kits(cp)
        return cp

    def _adv_gauge(self, i: int, amt: float):
        if self.robin_slot >= 0 and amt > 0 and self._guest_blocks(i):
            return
        was_pos = self.gauge[i] > 1e-9
        self.gauge[i] = max(0.0, self.gauge[i] - amt)
        if was_pos and self.gauge[i] <= 1e-9:
            self.zero_tick += 1
            self.zero_at[i] = self.zero_tick

    def init_battle(self):
        if self.initialized:
            return
        self.initialized = True
        self._observe("entry")
        for k in self.listeners:
            k.entry(self)
        self.refresh_stats()
        self._observe_planars()
        for i, u in enumerate(self.units):
            if u.planar_id == "329" and self.elation_stat(i) + 1e-9 >= .40:
                self._adv_gauge(i, 4000.)
        # Entry requests are made in lineup order. The initial Fox is an
        # ability, so it gets the next boundary before either extra action.
        self.p1_opening_pending = True
        if self.aha_slot >= 0:
            self._adv_gauge(self.aha_slot, 3000.0)  # PointB3, once on battle entry
        for i in range(4):
            if not self.use_tech[i]:
                continue
            if i == self.yg_slot:
                self.inserts.enqueue(("yg_tech", i, -1))
            elif i == self.himeko_slot and self.tech_starter == i:
                self.inserts.enqueue(("kit_auto:nova_entry", i, -1))
            elif i == self.aha_slot and self.active_dim_slot in (-1, i):
                self.inserts.enqueue(("instant", i, 20))
        ev = self.eva_slot
        if ev >= 0:
            self.eva_fox_acc = self.energy[ev]
            self.gain_cb(ev, self.energy[ev], couple=False)
        # Equip40 / MEquip_23054_Sub2. The modifier grants its fixed Energy on
        # creation. The recurring listener only fires on waves after the first.
        if self.fortune_owner >= 0:
            for u in self.units:
                if u.path == "Elation" and u.cone_id == "23054":
                    self.gain_energy(u.slot, fixed=self.great_fortune[5])
        # Stage -90 precedes Eva's marks (-85). Only Eva's own +20 converts
        # to Energy. The initiating hit 150507 has no separate SPBase.
        for i in self.elation_slots:
            self.gain_cb(i, 20, couple=i == ev)
        if self.n_elation:
            # The helper attaches after the initial deposit. It listens for
            # positive changes, without reading the existing stock of PL.
            self.gain_punchline(self.n_elation, charge=False)
        if self.pe_slot >= 0 and self.use_tech[self.pe_slot]:
            self._pearl_enter()
        if ev >= 0 and self.tech_starter == ev and self.use_tech[ev]:
            self.gain_cb(ev, 20)
            # Entry StanceBreak (-70) runs before AvatarDamage (-60).
            # The Ranger force fields do not exist until the summon.
            if self.dahlia_slot >= 0:
                self.kits[self.dahlia_slot].opening_stance(self, ev, skill_toughness(150507))
            else:
                self.boss_tough = reduce_toughness(self.boss_tough, skill_toughness(150507))
            # The technique itself has no SPBase, but it is an attack and
            # can trigger Yao's Great Boon on the sole enemy before the summon.
            before = self.damage_total
            self._deal_hit(ev, "boss", 1.00, kind="ordinary")
            self._post_attack_procs(ev, ["boss"], elation_atk=False)
            self._log(f"[TECH] Evanescia entry attack ({int(self.damage_total - before):,} DMG, "
                      f"Tough={self.boss_tough:.0f})")
        if self.sp_slot >= 0 and self.use_tech[self.sp_slot]:
            self.kits[self.sp_slot].opening(self)
        if self.waven_slot >= 0:
            self.kits[self.waven_slot].opening(self)
        if self.dahlia_slot >= 0:
            self.kits[self.dahlia_slot].opening_end(self)
        self.adds = spawn_rangers(1)
        self._sync_umbra()
        self._aeon_debt_adds()
        # Apply combat-start Energy / SP triggers.
        for k, eff in enumerate(self.lc_effs):
            if eff.start_energy > 0:
                self.gain_energy(k, eff.start_energy)
            if eff.team_start_energy > 0:
                for m in range(4):
                    self.gain_energy(m, eff.team_start_energy)
            if eff.start_sp > 0:
                self.spend_sp(k, eff.start_sp)
        for kit in self.listeners:
            kit.after_entry(self)
        self.refresh_stats()
        self._resolve_triggers()

    def _open_phase_one(self):
        self.p1_opening_pending = False
        self._observe("shears")
        # King Pom-Pom Phase 1 opening Extra Action at 0.0 AV: Soulmend Shears hits a random ally (+10 base Energy)
        hit_slot = self.roll_target()
        energy, scale, _ = OPENING["Skill01"]
        name = self.receive_single(hit_slot, scale * BOSS_ATK, energy)
        self.hit_seq.append(hit_slot)
        hp = f", HP {self.ally_hp[hit_slot]:.0f}/{self.ally_max_hp[hit_slot]:.0f}" if hit_slot < 4 else ""
        self._log(f"[BOSS] OPENING: Soulmend Shears hits {name} (+10 E{hp})")
        self._observe("steam")
        self.stacks = ANTIBAC_STACKS[1]
        self.steam_wash = True
        self._log("[BOSS] High-Temperature Sterilization (Steam Wash, Antibac 2/2)")
        self._resolve_triggers()

    def _spawn_phase(self, phase: int):
        self.inherited_break = phase > 1 and self.broken
        self.phase = phase
        self._aeon_debt_phase()
        self.boss_hp = BOSS_HP[phase] * (1.0 - self.elation_debt)
        self.boss_tough = BOSS_TOUGH[phase]
        self.stacks = ANTIBAC_STACKS[phase] if phase == 2 else 0
        self.steam_wash = phase == 2
        self.broken = False
        self.duty_prep_used = False
        self.duty_prep_active = False
        self.boss_gauge = 10000.0
        self.adds = spawn_rangers(phase) if phase == 2 else []
        self._aeon_debt_adds()
        self._log(f"=== PHASE {phase} START (Boss HP {self.boss_hp:,.0f}, Tough {self.boss_tough:.0f}) ===")
        if phase == 2:
            # New enemies have none of the previous phase's applied debuffs.
            self.woe = self.fox_vuln = self.eva_cone_vuln = 0
            self._update_mushy(())
            # Defer Phase 2 double opening until any carried-over Phase 1 E1 Elation Skill resolves!
            self.p2_opening_pending = 1
            self.debuffs.clear()
            self._sync_umbra()
            self._mirage_seen[:] = [0] * len(self.units)
            self.pearl_ink = ()
            self.enemy_buffs.clear()
            self.emit("phase", phase=phase)
            self.refresh_stats()

    def _open_phase_two(self):
        # Resolve one attack per boundary. In particular, an inserted Pommy
        # (or Fox) can be selected between the two hits.
        first = self.p2_opening_pending == 1
        self._observe("soap" if first else "cleanse")
        self.p2_opening_pending = 2 if first else 0
        energy, scale, punchline = OPENING["Skill04" if first else "Skill02"]
        for k in range(4):
            self.gain_energy(k, energy)
            self._enemy_hit(k, scale * 1.3 * BOSS_ATK)
            if first:
                self.work_bliss[k] = True
        self.hit_memos(scale * 1.3 * BOSS_ATK, energy=energy)
        self.gain_punchline(punchline)
        if first:
            self._log("[BOSS] OPENING 1: Potent Foam Soap AoE (+10 E, +2 PL, Work Is Bliss! to party)")
        else:
            self._log("[BOSS] OPENING 2: Zero-Blind-Spot Cleanse AoE (+10 E, +3 PL)")

    def cb(self, i: int) -> float:
        base = self.pearl_cb if i == self.pe_slot else sum(a for a, _ in self.cb_layers[i])
        return base + (self.temp_cb_amt if self.temp_cb_unit == i else 0.0)

    def _recycle_cb(self, i: int, loss: float):
        ev = self.eva_slot
        if ev >= 0 and i != ev and loss > 0:
            self.gain_cb(ev, loss * 0.50)
            if self.units[ev].eidolon >= 2:
                self.gain_cb(ev, loss * 0.50)

    def gain_cb(self, i: int, amt: float, temp: bool = False, couple: bool = True):
        if amt <= 0 or i < 0:
            return
        ev = self.eva_slot
        if ev >= 0 and couple and i != ev and shares_cb(self.units[i].char_id):
            # A2 intercepts a *share*. The marked unit receives the remainder.
            # E2 adds half of the transferred amount on Eva's side.
            share = 0.5 * amt
            amt -= share
            self.gain_cb(ev, share)
            if self.units[ev].eidolon >= 2:
                self.gain_cb(ev, share * 0.5)
        if temp:
            self.temp_cb_unit = i
            self.temp_cb_amt += amt
        elif i == self.pe_slot:
            self._pearl_cb_gain(amt)
        else:
            duration = self.eva_duration if i == ev else 3 if i in (self.yg_slot, self.waven_slot) else 2
            self.cb_layers[i].append([amt, duration + int(self.normal_owner == i)])
        if i == self.sw_slot:
            self.kits[i].on_cb_gain(self, amt)
        if i == ev:
            if self.ascend > 0:
                self.eva_party += amt
                if self.eva_party >= 480.0:
                    self.eva_party %= 480.0
                    self.eva_boost = True
            if couple:
                self.gain_energy(i, min(100.0, amt), couple=False)

    def gain_mmr(self, amt: int):
        if self.sw_slot >= 0 and amt > 0:
            self.kits[self.sw_slot].gain_mmr(self, amt)

    def gain_punchline(self, n: int, temp: bool = False, *, charge: bool = True):
        if n <= 0:
            return
        self.points += n
        self.punchline_total += n
        if self.listeners:
            self.emit("punchline", amount=n, temp=temp)
        if charge:
            self._charge_pommy(n)
        # Positive delta listener. The action is reserved now even if Pearl
        # removes her temporary Punchline before the buff can execute.
        if self.aha_slot >= 0 and self.points >= self._aeon_talent[1] and not self.aha_threshold:
            self._aeon_schedule("aha_crit")
        if temp:
            self.temp_pl_amt += n
        # SW's OnElationPointChange counts all positive deltas. Removal
        # at the end of Pearl's extra turn never subtracts banked MMR.
        self.gain_mmr(n)

    def gain_energy(self, i: int, base: float = 0.0, fixed: float = 0.0, couple: bool = True, count_fox: bool = True):
        if self.repeating or i < 0 or i in (self.sw_slot, self.aha_slot):
            return 0.
        if self.kits[i] and not self.kits[i].accepts_energy(self):
            return 0.
        u = self.units[i]
        err = u.err + (self.great_fortune[4] if i == self.fortune_owner and self.fortune > 0 else 0.)
        if self.listeners:
            err += self.modifiers(i, None, "panel").get("energy_regen", 0.)
        gain = base * err + fixed
        if i == self.eva_slot and gain > 0:
            # ClampedAdd goes into the bank. Only a *real* increase in Energy
            # builds Fox. 240 caps each individual credit, not the whole meter.
            actual = min(max(0.0, u.max_energy - self.energy[i]), gain)
            self.energy[i] += actual
            if self.ascend > 0:
                cap = 240.0 if self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2 else 60.0
                self.eva_overflow = min(cap, self.eva_overflow + gain - actual)
            if count_fox:
                self.eva_fox_acc += min(240.0, actual)
                # Schedule on the threshold crossing. If this is a Pearl
                # extra-turn grant, control is already committed.
                if self.eva_fox_acc >= 240.0:
                    self._resolve_triggers()
            if couple:
                self.gain_cb(i, actual, couple=False)
        else:
            prev = self.energy[i]
            self.energy[i] = min(self._summer_energy_cap(i), max(0., prev + gain))
            actual = self.energy[i] - prev
        if self.listeners and gain > 0.:
            self.emit("energy", actor=i, amount=actual, attempted=gain, overflow=max(0., gain - actual))
        return actual

    def _critical(self, rate: float, actor: int, target: str | Add, kind: str, coef: float) -> bool:
        return rate >= 1.0 or self.rng.random() < rate

    def _random_target(self, reason: str, targets: list[str | Add]) -> str | Add:
        pick = self.rng.choice(targets)
        if self.record:
            self._log(f"[RNG] {reason} -> {'King' if pick == 'boss' else pick.elem}")
        return pick

    def _bounce_target(self, reason: str, initial: list[str | Add]) -> str | Add:
        # Bounce_SelectTarget (GlobalTaskListTemplate 3281-3326) admits
        # limbo when no living target remains. Finish the display packets
        # without awarding another kill, break, or phase transition.
        return self._random_target(reason, self.live_targets() or initial)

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

    def has_weakness(self, target, elem):
        # Absolute Weakness does not disable force fields or Toughness locks.
        return ((self.sw_slot >= 0 and self.units[self.sw_slot].eidolon >= 6)
                or super().has_weakness(target, elem))

    def _observe_planars(self):
        # Equip41 MRelic_325_Main uses a per-wearer high-water mark. CD can
        # itself raise Evanescia's Elation, so recheck after the lower tier.
        for i in self.punk_pending:
            for _ in range(2):
                elation = self.elation_stat(i) + 1e-9
                cd = .32 if elation >= .8 else (.20 if elation >= .4 else 0.)
                if cd <= self.punk_cd[i]:
                    break
                self.punk_cd = self.punk_cd[:i] + (cd,) + self.punk_cd[i+1:]
                if cd == .32:
                    self.punk_pending = tuple(j for j in self.punk_pending if j != i)
                    break

    def elation_stat(self, i: int) -> float:
        u = self.units[i]
        magic = 0.0
        if self.as_buff == "magic":
            magic = (0.0, 0.10, 0.20, 0.30, 0.60)[min(4, self.n_elation)]
        div = 0.10 if (self.diviner and any(x.cavern_name == "Diviner of Distant Reach" for x in self.units)) else 0.0
        dream = .16 * self._dream_count(0, i)

        def _own(idx: int) -> float:
            ux = self.units[idx]
            val = ux.trace_elation + ux.cone_elation
            if self.zone:
                val += self.yao_zone_elation
            if ux.planar_name == "Punklorde Stage Zero":
                val += 0.08
            if idx in (self.sw_slot, self.sp_slot):
                val += self.kits[idx].elation_bonus(self)
            elif idx == self.yg_slot and self.spd[idx] >= 120.0:
                val += 0.30 + min(200, math.floor(self.spd[idx] - 120.0)) * 0.01
            elif idx == self.pe_slot:
                val += self._pearl_def_bonus()
            elif idx == self.aha_slot:
                val += 1.50 if self.spd[idx] >= 150.0 else (1.20 if self.spd[idx] >= 125.0 else 0.0)
            elif idx == self.eva_slot:
                _, cd_eva = self.crit_stats(idx)
                val += self.eva.talent[4] * cd_eva
            if self.waven_slot >= 0:
                val += self.kits[self.waven_slot].elation_bonus(self, idx)
            if self.aha_slot >= 0 and idx == self.emanator:
                val += self._aeon_skill[0]
            val += self.lc_effs[idx].elation_bonus + self.lc_team_el + self.pearl_elation
            return val

        yg_direct = (_own(self.yg_slot) + div + magic + .16 * self._dream_count(0, self.yg_slot)) if self.yg_slot >= 0 else 0.0
        zone_share = self.yao.skill[1] * yg_direct if self.yg_slot >= 0 and self.zone > 0 else 0.0
        if i == self.yg_slot:
            return yg_direct + zone_share
        return _own(i) + div + magic + dream + zone_share

    def crit_stats(self, i: int) -> tuple[float, float]:
        u = self.units[i]
        cr = u.cr + (self.great_fortune[1] if self.fortune > 0 else 0.) + self.lc_effs[i].cr_bonus + self.lc_team_cr
        cd = u.cd + BIG_CD + (self.great_fortune[2] if self.fortune > 0 else 0.) + self.lc_effs[i].cd_bonus + self.lc_team_cd
        cd += 0.10 * self.keel_count + .12 * self._dream_count(1, i)
        if self.aha_cd_turns[i] > 0:
            cd += self._aeon_talent[8]
        cd += self.generic_team_cd
        if self.sp_slot >= 0:
            cd += self.kits[self.sp_slot].team_cd(self)
        if self.converging and any(x.planar_name == "City of Converging Stars" for x in self.units):
            cd += 0.12
        cd += self.punk_cd[i]
        if u.cavern_name == "Diviner of Distant Reach":
            cr += 0.18 if u.panel_spd >= 160.0 else (0.10 if u.panel_spd >= 120.0 else 0.0)
        if i == self.sw_slot:
            cr, cd = self.kits[i].crit(self, cr, cd)
        elif i == self.yg_slot:
            cd += 0.60
        elif i == self.eva_slot:
            cr += 0.30
            if u.eidolon >= 2:
                cd += skill_data.rank("1505", 2)
        elif i == self.aha_slot and self.ascend > 0:
            cr += self._aeon_faces[2]
        return min(1.0, cr), cd

    def _vulnerability(self) -> float:
        # Fox PointB2 and cone 23058 both select AllEnemy, including Rangers.
        return (
            (0.16 if self.woe > 0 else 0.0)
            + (self.kits[self.sw_slot].rank(1, 1) if self.sw_slot >= 0 and self.units[self.sw_slot].eidolon >= 1
               and self.kits[self.sw_slot].in_godmode else 0.0)
            + (0.12 if self.fox_vuln > 0 else 0.0)
            + (self.flower_vuln if self.eva_cone_vuln > 0 else 0.)
            + self.lc_team_vuln
        )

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
        elation_override: float | None = None,
        tough_dmg: float = 0.0,
        include_limbo: bool = False,
        tag: str | None = None, stat: str | None = None, mods: dict | None = None,
        flat: float = 0., can_crit: bool = True, attack_owner: int | None = None,
    ) -> float:
        if self.punk_pending:
            self._observe_planars()
        su = unit if stat_unit is None else stat_unit
        u = self.units[su]
        el = self.units[unit].element if elem is None else elem
        # Ability53261 triggers on the wearer's attack before its first hit.
        # An Emanator rider borrows damage stats without starting an attack.
        if tag == "fua" and u.planar_id == "326" and unit == su and attack_owner in (None, unit):
            self._gear["city", unit] = 2 + int(self.normal_owner == unit)
        tag = tag or ("ult" if is_ult else "skill" if is_skill else self._current_tag or
                      ("elation" if kind == "elation" else "fua"))
        if unit in self._umbra and unit == su and tag == "fua":
            self._umbra_attack(unit)
        if self.robin_slot >= 0:
            mods = self._songbird_attack_start(unit, tag, mods)

        if target == "boss":
            if (not include_limbo and self.boss_hp <= 0) or (
                    self.boss_immune(el) and not (mods and mods.get("true_damage"))):
                return 0.0
            res = 0.0 if el in ("Physical", "Fire", "Quantum", "Imaginary") else 0.60
            dr = 1.0 - (1.0 - (0.50 if not self.broken else 0.0)) * (1.0 - ANTIBAC_DR[self.phase] * self.stacks)
            vuln = self._vulnerability() + (1.0 if self.broken else 0.0)
            tough_mult = toughness_multiplier(self.broken, self.inherited_break)
        else:
            assert isinstance(target, Add)
            if (not include_limbo and target.dead) or (target.ff and target.elem == el):
                return 0.0
            res = (0.80 if target.elem == el else 0.0) - (0.60 if target.disheartened and target.elem == el else 0.0)
            dr = 0.75 if target.ff else 0.0
            vuln = self._vulnerability() + (0.30 if target.disheartened else 0.0)
            tough_mult = 0.9

        if self.sw_slot >= 0 and self.units[self.sw_slot].eidolon >= 6:
            # Only base RES is overridden. Disheartened remains a separate delta.
            if target == "boss":
                res = -self.kits[self.sw_slot].rank(6) if res == 0. else 0.
            elif target.elem == el:
                res = -.60 if target.disheartened else 0.
            else:
                res = -self.kits[self.sw_slot].rank(6)
        res_pen = (
            (self.yao.ult[1] if self.respen[su] > 0 and self.yao else 0.0)
            + (0.20 if (su == self.eva_slot and u.eidolon >= 1) else 0.0)
            + (self.kits[su].rank(6) if su == self.himeko_slot and u.eidolon >= 6 and el == "Fire" else 0.)
        )
        mirage = self._mirage[su]
        marked = False
        if mirage and unit == su:
            code = self.enemy_code(target)
            bit = 1 << (-10 - code)
            key = f"Mirage Fizzle:{su}"
            if not self._mirage_seen[su] & bit and self.apply_debuff(su, target, key, 1, float("inf")):
                self._mirage_seen[su] |= bit
            marked = self.debuffs.get((code, key), 0) > 0
        # Evanescia’s legacy team has no kit listeners, but Master Fox can
        # still activate the wearer’s ATK buff before its ordinary packet.
        m = self.modifiers(su, target, tag) if self.listeners or self._timed_sets else {}
        if mods:
            for key, val in mods.items():
                m[key] = m.get(key, 0.) + val
        if self.listeners:
            self.emit("before_hit", actor=unit, target=target, tag=tag, mods=m)
        is_ult = is_ult or bool(m.get("is_ult"))
        cr, cd = self.crit_stats(su)
        cr += m.get("crit", 0.)
        cd += m.get("cd", 0.)
        coef += m.get("mult", 0.)
        flat += m.get("flat", 0.)
        merry += m.get("merry", 0.)
        if su == self.eva_slot and self.eva_ignore:
            m["ignore"] = m.get("ignore", 0.) + self.eva_ignore
        res_pen += m.get("pen", 0.)
        vuln += m.get("vuln", 0.)
        if self.learn:
            res_pen += self.pearl_pen
        if self.pearl_ink and any(k == self.enemy_code(target) for k, _ in self.pearl_ink):
            vuln += self.pearl_cone[3]
        crit = can_crit and tag not in ("break", "dot") and not m.get("true_damage") and (
            bool(m.get("force_crit")) or self._critical(cr, su, target, kind, coef))
        crit_m = (1.0 + cd) if crit else 1.0

        eff_su = self.lc_effs[su]
        vuln += eff_su.vuln
        res_pen += eff_su.res_pen
        if kind == "elation":
            merry += self.pearl_merry
            vuln += 0.15 + self._mushy_bonus_for(target)
            ign = self.aha_cone_def_ign + eff_su.def_ignore + self.lc_team_ign
            if self.yg_slot >= 0 and self.units[self.yg_slot].eidolon >= 1:
                ign += 0.20
            if u.cavern_name == "Ever-Glorious Magical Girl":
                ign += 0.10 + min(10, self.punchline_total // 5) * 0.01
            if u.cone_name == "Welcome to the Cosmic City":
                ign += 0.20 + 0.04 * (u.superimposition - 1)
            if su in (self.sw_slot, self.sp_slot):
                ign += self.kits[su].elation_ignore()
            if su == self.eva_slot and self.ascend > 0:
                ign += 0.24 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 0.10
            if su == self.aha_slot and self.ascend > 0:
                ign += self._aeon_faces[1]
            if self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 1:
                merry += 0.15
            merry += self.yao_merry
            if su == self.eva_slot and u.eidolon >= 6:
                merry += self._eva_merry()
            if self.yao_instant and tag != "rider":
                original *= skill_data.rank("1502", 4)
            pts = self.cb(su) if points is None else points
            if unit == self.aha_slot and self._aeon_e >= 4:
                pts = self._aeon_points(pts)
            # The skill consumes whole points for damage. Keep fractions
            # on the underlying CB/Energy ledger for future thresholds.
            pts = math.floor(pts + 1e-8)
            el_val = self.elation_stat(su) if elation_override is None else elation_override
            el_val += m.get("elation", 0.)
            ign += m.get("ignore", 0.)
            dmg = (
                E80 * coef * original * crit_m * (1.0 + el_val) * punchline_mult(pts)
                * (1.0 + merry) * def_mult(ign) * (1.0 - (res - res_pen))
                * (1.0 + vuln) * (1.0 - dr) * tough_mult
            )
        else:
            if is_skill:
                vuln += 0.25
            boost = (
                u.dmg_bonus + self.penacony[su]
                + eff_su.dmg_bonus
                + self.lc_team_dmg
                + (eff_su.skill_dmg if is_skill else 0.0)
                + ((mirage[0] + (mirage[1] if is_ult else 0.)) if marked else 0.)
                + (eff_su.ult_dmg if is_ult and not mirage else 0.0)
                + (0.50 if (self.as_buff == "banana" and (is_skill or is_ult)) else 0.0)
                + self.generic_team_dmg
            )
            boost += m.get("dmg", 0.)
            if tag == "break":
                boost = 0.
            if stat == "flat":
                base_stat = 0.
            elif stat == "def" or (stat is None and su == self.pe_slot):
                base_stat = u.defense + self.stage_def + u.base_def * m.get("def", 0.) + m.get("flat_def", 0.)
            elif stat == "hp" or (stat is None and (u.hp_scaling or su == self.robin_slot)):
                base_stat = self.ally_max_hp[su]
                if mods:
                    base_stat += u.base_hp * mods.get("hp", 0.) + mods.get("flat_hp", 0.)
            else:
                base_stat = self.raw_stat(su, "atk") + u.base_atk * m.get("atk", 0.) + m.get("flat_atk", 0.)
            ign_ord = self.aha_cone_def_ign + eff_su.def_ignore + self.lc_team_ign
            if su == self.aha_slot and self.ascend > 0:
                ign_ord += self._aeon_faces[1]
            if su == self.eva_slot and self.ascend > 0:
                # Nihilux_AhaArrival.OnBeforeHitAll applies to both kinds.
                ign_ord += 0.24 if self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2 else 0.10
            ign_ord += m.get("ignore", 0.)
            dmg = (
                (base_stat * coef + flat) * original * crit_m * (1.0 + boost)
                * def_mult(ign_ord) * (1.0 - (res - res_pen)) * (1.0 + vuln) * (1.0 - dr) * tough_mult
            )
            if m.get("true_damage"):
                dmg = base_stat * coef + flat
        if m.get("final") and not m.get("true_damage"):
            dmg *= max(0., 1. + m["final"])

        if self.record:
            self.hit_log.append((unit, "King" if target == "boss" else target.elem,
                                 kind, coef, crit_m > 1.0, dmg, self.boss_tough))
        if self._instant_damage is not None and not m.get("true_damage"):
            self._instant_damage += dmg
        wbe = 1. + m.get("wbe", 0.)
        eff_tough = tough_dmg * wbe
        bypass_weak = eff_tough and (self.has_weakness(target, el) or m.get("ignore_weakness"))
        if self.dahlia_slot >= 0 and eff_tough:
            was_broken = self.broken if target == "boss" else getattr(target, "broken", False)
        self._apply_dmg(target, dmg, tough_dmg=eff_tough if (target == "boss" and bypass_weak) else 0.0, killer=unit,
                        elation=kind == "elation")
        if self.listeners:
            self.emit("hit", actor=unit, target=target, tag=tag, damage=dmg, crit=bool(crit),
                      is_summon=bool(m.get("summon")), is_ult=is_ult, is_true=bool(m.get("true_damage")))
        if self.dahlia_slot >= 0 and eff_tough:
            self.kits[self.dahlia_slot].record(self, unit, target, eff_tough, was_broken,
                                               bypass_weak, tag, bool(m.get("summon")))
        if m.get("true", 0.) > 0 and not m.get("true_damage"):
            rider = dmg * m["true"]
            self._apply_dmg(target, rider, killer=unit)
            if self.record:
                self.hit_log.append((unit, "King" if target == "boss" else target.elem,
                                     "true", m["true"], False, rider, self.boss_tough))
            dmg += rider
        return dmg

    def _apply_dmg(self, target: str | Add, dmg: float, tough_dmg: float = 0.0, bypass_wp: bool = False, killer: int = -1, *, elation: bool = False):
        if self.record:
            self.damage_total += dmg
        if target == "boss":
            if self.boss_hp <= 0:
                return
            dealt = min(self.boss_hp, max(0.0, dmg))
            self.boss_hp -= dealt
            if self.aha_slot >= 0 and killer >= 0:
                # Elation Debt records player HP damage. The helper battle
                # event is excluded. This is a ceiling on future HP, not a KO.
                self.elation_debt += self._aeon_debt_ratio * dealt / BOSS_HP[self.phase]
            if self.boss_hp == 0 and self.phase == 2 and killer >= 0:
                self._kill_credits += ((killer, "King Pom-Pom"),)
            if tough_dmg > 0 and not self.broken and (bypass_wp or not self.boss_weakness_protected()):
                self.boss_tough = max(0.0, self.boss_tough - tough_dmg)
                if self.boss_tough <= 1e-6:
                    self._break_boss(killer)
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
            debt = self._aeon_debt_ratio if killer >= 0 else 0.
            if target.hit(dmg, elation=elation, debt_ratio=debt):
                self.converging = True
                if killer >= 0:
                    self._kill_credits += ((killer, target.elem),)
                self._charge_pommy(80, at_end=True)
            elif target.pending_refill:
                self._refills_pending = True

    def _settle_kills(self):
        if self._refills_pending:
            for target in self.adds:
                heal = target.refill()
                if heal and self.record:
                    self._log(f"[ADD] {target.elem} Voracity +{int(heal):,} (usable {target.hp:,.1f})")
            self._refills_pending = False
        # Credit a defeat once, after the attack. Awarding it between
        # bounces would change CB and Party Trick for later hits.
        credits, self._kill_credits = self._kill_credits, ()
        for killer, victim in credits:
            self.gain_energy(killer, 10.0)
            if self.listeners:
                obj = next((t for t in self.adds if t.elem == victim), "boss")
                self.emit("kill", actor=killer, target=obj)
            if self.record:
                tag = "DOWN" if victim == "King Pom-Pom" else "ADD"
                reward = "" if killer in (self.sw_slot, self.aha_slot) else " (+10 base Energy)"
                self._log(f"[{tag}] {victim} defeated by {self.units[killer].name}{reward}")

    def _break_boss(self, killer=-1):
        self.broken = True
        self.duty_prep_active = False
        self.boss_gauge = 150.0 * BOSS_SPD
        self._log(f"[BREAK] BOSS WEAKNESS BROKEN (Phase {self.phase}) — Ruinous Embers refills all Ults & heals 50% HP!")
        self.emit("break", actor=killer, target="boss")
        self._heal_party(pct=0.50)
        for i, u in enumerate(self.units):
            if i == self.aha_slot:
                self.aha_wish = max(self.aha_wish, 8)
            elif hasattr(self.kits[i], "activate_ultimate"):
                self.kits[i].activate_ultimate(self)
            else:
                self.gain_energy(i, fixed=max(0., u.max_energy - self.energy[i]))

    def _tally_adds(self, targets: list[str | Add], elation_atk: bool, riders=()):
        pending = []
        for t in targets:
            if isinstance(t, Add) and not t.dead and t.ff and t.tally < 16:
                inc = 2 if elation_atk or t.elem in riders else 1
                t.tally = min(16, t.tally + inc)
                if t.tally == 16:
                    pending.append(t.elem)
        if pending:
            # Equal priority. Spawn order is consistent with the four
            # simultaneous field losses at 2:28–31. Other ties remain open.
            for elem in sorted(pending, key=SUMMON_ORDER.index):
                self._request_ability("field_" + elem)

    def _collapse_field(self, element: str):
        t = next((a for a in self.adds if a.elem == element), None)
        if t and not t.dead and t.ff and t.tally >= 16:
            t.ff = False
            t.disheartened = True
            before = t.hp
            t.hp = max(1.0, t.hp - 0.30 * t.max_hp)
            self._log(f"[ADD] {element} field removed ({int(before - t.hp):,} HP loss)")

    def _post_attack_procs(self, unit: int, hit_targets: list[str | Add], spent_sp: bool = False,
                           *, elation_atk: bool, tag: str | None = None, is_summon: bool = False):
        # The field commits once per attack per target. A rider can upgrade
        # the provisional +1 on just its target to +2 (Yao Basic at 0:41).
        riders = []
        if self.pe_slot >= 0 and hit_targets and self._pearl_rider(unit, hit_targets, is_summon):
            elation_atk = True
        if self.yg_slot >= 0 and self.cb(self.yg_slot) > 0 and hit_targets:
            yg_cb = self.cb(self.yg_slot)
            gb_orig = (1.40 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 1.20) if self.ascend > 0 else 1.0
            for _ in range(2 if spent_sp else 1):
                lv = [t for t in hit_targets if (self.boss_hp > 0 if t == "boss" else not t.dead)]
                if not lv:
                    break
                tgt = self._random_target("Great Boon", lv)
                if isinstance(tgt, Add):
                    riders.append(tgt.elem)
                bonus_elation = max(self.elation_stat(unit), self.elation_stat(self.yg_slot))
                self._deal_hit(unit, tgt, self.yao.talent[0], kind="elation", points=yg_cb, original=gb_orig, tag="rider",
                               elation_override=bonus_elation)
        self._tally_adds(hit_targets, elation_atk, riders)
        if self.listeners:
            self.emit("attack", actor=unit, targets=hit_targets, spent_sp=spent_sp,
                      elation=elation_atk, is_summon=is_summon,
                      tag=tag or (self._current_tag if unit == self._currently_acting else "") or
                      ("elation" if elation_atk else "fua"))
        if 0 <= unit < len(self._mirage_seen):
            self._mirage_seen[unit] = 0
            if unit in self._umbra:
                self._gear.pop(("umbra_attack", unit), None)
        if self._kill_credits or self._refills_pending:
            self._settle_kills()

    def _request_ability(self, name: str):
        self.inserts.request(name)
        if self.record:
            key = ABILITY_KEYS[name]
            self._log(f"[QUEUE] {name} {key}={ABILITY_PRIORITY[key]}, PL={self.points}")

    def _follow_on(self, action: tuple):
        # The animation input interval precedes the end callback. Do not
        # allow an Ultimate that only became ready later to jump the queue.
        ready = sum(1 << i for i in range(4) if self._ult_ready(i))
        self.inserts.follow_on(action, ready)
        if self.record:
            self._log(f"[QUEUE] {action[0]} at action end, older={self.inserts.actions}")

    def _charge_pommy(self, delta: int, *, at_end: bool = False):
        self.pommy += delta
        # One outstanding request. A second threshold is tested again when
        # Pommy pays 80, never drained in a loop through other pending work.
        if self.pommy >= 80 and not self.pending_pommy:
            self.pending_pommy = True
            if at_end:
                self._follow_on(("pommy", -1, -1))
            else:
                self.inserts.enqueue(("pommy", -1, -1))
            self._log(f"[QUEUE] Alloy Pommy, charge={self.pommy}")

    def _fire_pommy(self):
        self._observe("pommy")
        shot = enhanced_basic(self.phase, self.boss_tough, self.stacks,
                              vulnerability=self._vulnerability(),
                              quantum_immune=self.boss_immune("Quantum"),
                              inherited_break=self.inherited_break)
        self._log(f"[POMMY] Alloy Pommy EB ({shot.display:,} DMG, -80 Charge, rem {self.pommy - 80})")
        for group in shot.groups:
            self._apply_dmg("boss", group.total, tough_dmg=group.toughness_damage, bypass_wp=True)
        self.stacks = shot.stacks_after
        if shot.exit_damage and self.boss_hp > 0:
            self._observe("steam_exit")
            self.steam_wash = False
            self._apply_dmg("boss", shot.exit_damage)
            self._log(f"[BOSS] Steam Wash EXITS ({int(shot.exit_damage):,} True DMG, Tough={self.boss_tough:.0f})")
        self.pending_pommy = False
        self._charge_pommy(-80)

    def _resolve_triggers(self):
        if self._aeon_pending:
            self._aeon_retry()
        # Request only. A recursive drain in the middle of Basic, e.g. before
        # Pearl's OnInsertActionFinish, would use temporary stats twice.
        if (self.eva_slot >= 0 and self.eva_fox_acc >= 240.0 and
                not self.cleared and "fox" not in self.inserts.abilities):
            self._request_ability("fox")

    def _finish_action(self):
        if self.global_castorice or self.firewall_pending:
            self._global_boundary()
        if self.listeners:
            self.refresh_stats()
        if self._kill_credits or self._refills_pending:
            self._settle_kills()
        if self.boss_hp <= 0:
            self.boss_hp = 0.0
            # Field requests are tied to the old monsters, not their colors.
            self.inserts.abilities[:] = [a for a in self.inserts.abilities if not a.startswith("field_")]
            if self.phase == 1:
                self._observe("transition")
                self._spawn_phase(2)
            else:
                self.cleared = True
                return
        self._resolve_triggers()

    def _fire_ability(self, name: str):
        if name in ("aha_crit", "emanator") and self.cc[self.aha_slot]:
            self._aeon_schedule(name)
            return
        self._observe(name)
        if name.startswith("kit:"):
            _, slot, arg, key = name.split(":", 3)
            self.kits[int(slot)].resolve(self, key, int(arg))
        elif name.startswith("field_"):
            self._collapse_field(name[6:])
        elif name == "aha_crit":
            self._aeon_crit()
        elif name == "fox":
            self._fire_fox()
        elif name == "emanator":
            self._aeon_emanator()
        else:
            raise ValueError(f"Unknown pending ability: {name}")

    def _fire_fox(self):
        ev = self.eva_slot
        self.eva_fox_acc -= 240.0
        self.fox_vuln = 3
        self._log("[FuA] Evanescia: Master Fox")
        live = self.live_targets()
        if live:
            for t in live:
                self._deal_hit(ev, t, self.eva.talent[0], kind="ordinary", tough_dmg=10.0, tag="fua")
            for t in live:
                if self.cb(ev) > 0:
                    self._deal_hit(ev, t, self.eva.talent[1], kind="elation", points=self.cb(ev), tag="fua")
            self._post_attack_procs(ev, live, elation_atk=True, tag="fua")
        if self.units[ev].eidolon >= 1:
            self._follow_on(("e1", ev, -1))
        self.gain_energy(ev, self.eva.talent[3])

    def _fire_e1_elation(self):
        self._observe("e1")
        ev = self.eva_slot
        self._log("[PROC] Evanescia: E1 Elation Skill")
        self._elation_cones(ev)
        lv2 = self.live_targets()
        if lv2:
            # A standalone Elation Skill uses the current live Punchline.
            # The 480 minimum is scoped to the Ultimate's Elation packets.
            pts2 = self.points
            for t in lv2:
                self._deal_hit(ev, t, self.eva.elation[1], kind="elation", points=pts2, tough_dmg=skill_toughness(150520))
            self._post_attack_procs(ev, lv2, elation_atk=True)
        self.gain_energy(ev, 5.0)
        self.gain_cb(ev, 15)
        self.emit("elation_skill", actor=ev, points=self.points)

    def trigger_elation(self, i: int, n: int, mushy_used: int = 0, *, in_instant=False):
        """Dispatch just one character. Only a complete Instant has a CB payout."""
        if not in_instant and not self.live_targets():
            return mushy_used
        u = self.units[i]
        if in_instant:
            self._observe("instant", i)
        self._elation_cones(i)
        self._log(f"[AHA] {u.name} Elation Skill")
        if u.cone_name == "Mushy Shroomy's Adventures":
            mushy_used += 1
        merry = 0.0
        if self.as_buff == "empire" and i == 0:
            self.gain_punchline(10)
            merry = 0.20
        if i in (self.sw_slot, self.sp_slot):
            self.kits[i].elation(self, n, merry=merry)
        elif self.kits[i]:
            self.kits[i].elation(self, n)
        elif i == self.pe_slot:
            self._pearl_elation()
        elif i == self.yg_slot:
            self.woe = int(self.yao.elation[3])
            live = self.live_targets()
            if live:
                for t in live:
                    self._deal_hit(i, t, self.yao.elation[1] * self.yao_skill_multiplier, kind="elation",
                                   points=n, merry=merry, tough_dmg=skill_toughness(150220))
                for _ in range(int(self.yao.elation[4])):
                    self._deal_hit(i, self._bounce_target("Yao bounce", live),
                                   self.yao.elation[5] * self.yao_skill_multiplier, kind="elation",
                                   points=n, merry=merry, tough_dmg=5., include_limbo=True)
                self._post_attack_procs(i, live, elation_atk=True)
            self.spend_sp(i, 1)
            self.gain_energy(i, 5.0)
        elif i == self.eva_slot:
            live = self.live_targets()
            for t in live:
                self._deal_hit(i, t, self.eva.elation[1], kind="elation", points=n, merry=merry, tough_dmg=skill_toughness(150520))
            self.gain_energy(i, 5.0)
            if live:
                self._post_attack_procs(i, live, elation_atk=True)
            self.gain_cb(i, 15 if u.eidolon >= 1 else 5)
        elif i == self.aha_slot:
            self._aeon_elation(n, merry, in_instant)
        else:
            # Generic Elation character
            live = self.live_targets()
            coef = max(0.5, u.skill_profile.get("elation_coef", 0.8))
            for t in live:
                self._deal_hit(i, t, coef, kind="elation", points=n, merry=merry, tough_dmg=10.0)
            if live:
                self._post_attack_procs(i, live, elation_atk=True)
            self.gain_energy(i, 5.0)
        self._resolve_triggers()
        self.emit("elation_skill", actor=i, points=n)
        return mushy_used

    def do_instant(self, fixed: int = 0, *, owner=-1):
        n = fixed if fixed > 0 else self.points
        if fixed == 0:
            self.points = 0
            self.aha_gauge = 10000.0
        self._log(f"[AHA] Aha Instant ({'fixed ' if fixed else 'natural '}{n} PL)")
        mushy_used = 0
        self._instant_damage = 0.0
        # Yao E4 is tied to the custom tag on her Ultimate, not to the
        # numeric Punchline budget. Aha's technique also supplies 20.
        self.yao_instant = owner >= 0 and owner == self.yg_slot and self.units[owner].eidolon >= 4
        self.emit("instant_start", points=n, fixed=fixed)
        for i in self.elation_order:
            if self.cleared:
                return
            mushy_used = self.trigger_elation(i, n, mushy_used, in_instant=True)

        self.yao_instant = False
        self._observe("payout")
        self._instant_damage = None
        for i in self.elation_slots:
            self.gain_cb(i, n)
        # MBattleEvent_Elation_ListenElationTimeEnd counts living Elation
        # participants even for non-consuming (Technique / Yao Guang) Instants.
        self.gain_punchline(self.n_elation)
        if fixed == 0 and self.aha_slot >= 0 and self.ascend > 0 and n > 0:
            # Aeon ★ Aha 151129 Faces of Elation ★ Ex Nihilo: recovers 10% of consumed Bliss when Aha Instant ends
            self.gain_punchline(int(self._aeon_faces[0] * n))
        if fixed == 0:
            # 70002 turn end follows all Instant-end listener payouts.
            self._aeon_reset_threshold()
        self.emit("instant_end", points=n, fixed=fixed)
        self._resolve_triggers()

    def can_ult(self, i: int) -> bool:
        if self.active_extra and self.active_kind != "himeko_assist":
            return False
        if self.inserts.after:
            return self.inserts.can_buffer(i) and self._ult_ready(i)
        if self.inserts.actions or self.inserts.abilities:
            return False
        return not (self.declined_mask & (1 << i)) and self._ult_ready(i)

    def _ult_ready(self, i: int) -> bool:
        if self.cleared or self.wiped or self.cc[i] or self.summon_input is not None:
            return False
        if i == self.pe_slot and not self._pearl_targets():
            return False
        kit = self.kits[i]
        if kit:
            return kit.ult_ready(self) and bool(kit.ult_targets(self))
        if i == self.aha_slot:
            return self.aha_wish >= self._aeon_talent[7]
        if i == self.eva_slot:
            return self.energy[i] >= 240.0 - 1e-6
        return self.units[i].max_energy > 0 and self.energy[i] >= self.units[i].max_energy - 1e-6

    def cast_ult(self, i: int, target: int = 0):
        if i == self.pe_slot and target not in self._pearl_targets():
            raise ValueError("Pearl needs another living character as the archetype")
        self._observe("ult", i)
        self._current_tag, self._currently_acting = "ult", i
        self.emit("before_action", actor=i, kind="ult", actual_kind="ult", arg=target)
        self.emit("before_ultimate", actor=i, arg=target)
        self.declined_mask = 0
        u = self.units[i]
        # Stage 3111096 fires on OnBeforeSkillUse, not on Ult settlement.
        if self.as_buff == "banana":
            self.gain_punchline(10)
        if i == self.fortune_owner and (i == self.yg_slot or 0 <= target < 4 and target != i):
            self.fortune = int(self.great_fortune[3])
        if u.cavern_name == "Eagle of Twilight Line" and i != self.sw_slot:
            self._adv_gauge(i, 2500.0)
        eff_u = self.lc_effs[i]
        if eff_u.ult_aa_team > 0:
            adv = 10000.0 * eff_u.ult_aa_team
            for k in range(4):
                self._adv_gauge(k, adv)
        if eff_u.ult_aa_self > 0:
            self._adv_gauge(i, 10000.0 * eff_u.ult_aa_self)
        if eff_u.ult_sp > 0:
            self.spend_sp(i, eff_u.ult_sp)
        if eff_u.ult_punchline > 0:
            self.gain_punchline(eff_u.ult_punchline)
        if self.pe_slot >= 0 and i == self.firewall:
            self._pearl_refund()

        if self.kits[i]:
            self.kits[i].ult(self, target)
        elif i == self.yg_slot:
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
            self.respen = [int(self.yao.ult[2])] * 4
            self.gain_punchline(5)
            self._follow_on(("instant", i, 40 if u.eidolon >= 1 else 20))
            if self.ascend > 0:
                fixed_e = 30.0 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 12.0
                self.gain_energy(i, fixed=fixed_e)
                self.gain_punchline(10)
        elif i == self.pe_slot:
            self._pearl_ult(target)
        elif i == self.eva_slot:
            self.energy[i] = max(0.0, self.energy[i] - 240.0)
            boost_k = 1.0
            if self.ascend > 0 and self.eva_boost:
                self.eva_boost = False
                boost_k = 2.5 if (self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2) else 1.75
            live = self.live_targets()
            if live:
                n_b = 5 + (4 if len(live) == 1 else (2 if len(live) == 2 else 1))
                for t in live:
                    self._deal_hit(i, t, self.eva.ult[0], kind="ordinary", original=boost_k, is_ult=True, tough_dmg=20.0)
                # Skill03_Phase02 SPHitRatio=1. The base Energy lands on
                # the first wave before the Elation damage reads CB.
                self.gain_energy(i, 5.0)
                held = self.cb(i)
                pts = max(held, u.max_energy)
                if self.record:
                    self.ult_snapshot = (held, math.floor(pts), self.eva_party, boost_k, n_b, self.eva_overflow)
                    self._log(f"[PROC] Ult snapshot held CB={held:.2f}, effective={math.floor(pts)}, Party Trick remainder={self.eva_party:.2f}, "
                              f"boost={boost_k:g}x, bounces={n_b}, bank={self.eva_overflow:.2f}")
                if held > 0:
                    for t in live:
                        self._deal_hit(i, t, self.eva.talent[5], kind="elation", original=boost_k, points=pts)
                for _ in range(n_b):
                    rt = self._bounce_target("Eva bounce", live)
                    self._deal_hit(i, rt, self.eva.ult[2], kind="ordinary", original=boost_k,
                                   is_ult=True, tough_dmg=5., include_limbo=True)
                    if held > 0:
                        self._deal_hit(i, rt, self.eva.talent[7], kind="elation", original=boost_k,
                                       points=pts, include_limbo=True)
                self._post_attack_procs(i, live, elation_atk=True)
            # OnAfterSkillUse clears the bank before applying a fixed refund.
            # New overflow during that refund can immediately start a new bank.
            if self.eva_overflow > 0:
                ov, self.eva_overflow = self.eva_overflow, 0.0
                self.gain_energy(i, fixed=ov, couple=False)
                self._log(f"[PROC] Overflow refund {ov:.2f}, new bank {self.eva_overflow:.2f}")
            self._eva_after_ultimate()
        elif i == self.aha_slot:
            self._aeon_ult()
        else:
            # Data-driven generic Ultimate
            self.energy[i] = 0.0
            self.gain_energy(i, 5.0)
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
                    self._post_attack_procs(i, tgts, elation_atk=False)
        if eff_u.ult_energy > 0:
            self.gain_energy(i, eff_u.ult_energy)
        self.emit("after_action", actor=i, kind="ult", actual_kind="ult", arg=target)
        self._current_tag, self._currently_acting = "", -1
        self._resolve_triggers()

    def _start_turn(self, i: int, extra: bool = False, kind: str = ""):
        self._observe("extra" if extra else "start", i)
        if not extra:
            self.normal_owner = i
            if self.offteam_moon:
                self.offteam_moon.check(self, i, turn=True)
                if self.wiped:
                    return
            if i == self.yg_slot:
                self._set_zone(max(0, self.zone - 1))
            if self.aha_slot >= 0:
                self._aeon_turn_start(i)
            if self.lc_effs[i].turn_energy > 0:
                self.gain_energy(i, self.lc_effs[i].turn_energy)
            # The action being chosen is still the current one. Advances
            # before the Basic/Skill is committed have no distance to pull,
            # including while a Pearl extra turn interrupts this prompt.
            self.gauge[i] = 0.0
            self.zero_at[i] = 0
        if not extra and self.pe_slot >= 0:
            self._pearl_turn(i)
        if extra and kind == "pearl":
            self._pearl_start_extra(i)

        self.emit("turn_start", actor=i, extra=extra, kind=kind)
        self.refresh_stats()

    def _end_turn(self, i: int, extra: bool = False, kind: str = "", *, followups=False):
        if not extra and i in self._umbra and self._gear.get(("umbra", i)):
            self._gear["umbra", i] -= 1
            if not self._gear["umbra", i]:
                self._sync_umbra()
        self.emit("turn_end", actor=i, extra=extra, kind=kind)
        if extra:
            self._observe("extra_end", i)
            if kind == "pearl" and self.temp_cb_unit == i:
                self._pearl_end_extra(i)
            return
        self.normal_owner = -1
        self._global_turn_end(i)
        if i != self.pe_slot and self.cb_layers[i]:
            self.cb_layers[i] = [[a, d - 1] for a, d in self.cb_layers[i]]
            if any(d <= 0 for _, d in self.cb_layers[i]):
                self.echo_pending = i
                if not followups:
                    self._expire_echo()
        if self.dream_primary >= 0:
            self._dream_turn_end(i, followups)
        if self.aha_cd_turns[i] > 0:
            self.aha_cd_turns[i] -= 1
        if self.respen[i] > 0:
            self.respen[i] -= 1
        if i == self.fortune_owner and self.fortune > 0:
            self.fortune -= 1

    def _use_ult(self, i: int, target: int, window: str):
        tgt_s = self._target_label(target, actor=i)
        self._log(f"[ULT] {self.units[i].name}{tgt_s}  ({window})")
        self.cast_ult(i, target=target)

    def _insert_action(self, action: tuple):
        kind, i, arg = action
        self.declined_mask = 0
        if kind == "ult":
            self._use_ult(i, arg, "buffered")
        elif kind.startswith("kit_auto:"):
            self.kits[i].resolve(self, kind.removeprefix("kit_auto:"), arg)
        elif kind == "yg_tech":
            self._observe("yao_tech")
            self._set_zone(self.yao.skill[0])
            self.gain_punchline(3)
            self.gain_energy(i, 30.0)
            self._log("[TECH] Yao Guang SKILL (+3 PL, +30 E)")
        elif kind == "instant":
            self.do_instant(fixed=arg, owner=i)
        elif kind == "e1":
            self._fire_e1_elation()
        elif kind == "pommy":
            self._fire_pommy()
        elif kind in ("pearl", "e2", "himeko_assist") or kind.startswith("kit_extra:"):
            kind = kind.removeprefix("kit_extra:")
            if self.active_unit >= 0:
                self.suspended += ((self.active_unit, self.active_extra, self.active_kind, self.ult_window),)
            self.active_unit = i
            self.active_extra = True
            self.active_kind = kind
            self.ult_window = f"start of {self.units[i].name}'s {kind} extra turn"
            self._start_turn(i, extra=True, kind=kind)
            return
        else:
            raise ValueError(f"Unknown inserted action: {action}")
        self.ult_window = f"after {kind}"
        self._finish_action()

    def settle(self, max_av: float):
        self.init_battle()
        queue = self.inserts
        while not self.cleared and not self.wiped and self.av < max_av:
            if self.punk_pending:
                self._observe_planars()
            if self.summon_input:
                return
            if self.active_extra:
                # OnInsertActionStart has fired. Pending abilities may not
                # preempt this turn before the player chooses Basic or Skill.
                return
            opening = self.p1_opening_pending or self.p2_opening_pending
            if queue.after:
                if not opening and any(self.can_ult(i) for i in range(4)):
                    self.ult_window = f"input before {queue.after[0][0]} request"
                    return
                queue.close_input()
            if queue.abilities:
                name = queue.abilities.pop(0)
                self.declined_mask = 0
                self._fire_ability(name)
                self._finish_action()
                self.ult_window = f"after {name}"
                continue
            if queue.actions:
                self._insert_action(queue.actions.pop(0))
                continue
            if opening:
                if self.p1_opening_pending:
                    self._open_phase_one()
                else:
                    self._open_phase_two()
                self._finish_action()
                self.declined_mask = 0
                self.ult_window = "after boss opening"
                continue
            if self.suspended and self.active_unit < 0:
                self.active_unit, self.active_extra, self.active_kind, _ = self.suspended[-1]
                self.suspended = self.suspended[:-1]
                self.ult_window = f"resume {self.units[self.active_unit].name}'s turn"
            if any(self.can_ult(i) for i in range(4)) or self.active_unit >= 0:
                return
            if self.dream_due:
                self._pearl_expire_dream()
            if self.echo_pending >= 0:
                self._expire_echo()
                continue
            cands = [(self.gauge[i] / self.spd[i], -self.zero_at[i] if self.gauge[i] <= 1e-9 else 0, "ally", i) for i in range(4) if not (i == self.robin_slot and self.kits[i].fever)]
            if self.n_elation > 0:
                cands.append((self.aha_gauge / self.aha_spd, 0, "aha", -1))
            for key, obj in self.summons.items():
                cands.append((obj.gauge / obj.spd, 0, "summon", key))
            boss_spd = self.enemy_speed("boss", BOSS_SPD)
            cands.append((self.boss_gauge / boss_spd, 0, "boss", -1))
            add_spd = {}
            for idx, a in enumerate(self.adds):
                if not a.dead:
                    add_spd[idx] = self.enemy_speed(a, a.spd)
                    cands.append((a.gauge / add_spd[idx], 0, "add", idx))
            dt, _, etype, eid = min(cands, key=lambda x: (x[0], x[1]))
            # Match the exclusive loop bound. An inclusive caller supplies
            # nextafter(limit, +inf), allowing events exactly at the limit.
            if self.av + dt >= max_av:
                self.av = max_av
                return
            self.av += dt
            for i in range(4):
                if not (i == self.robin_slot and self.kits[i].fever):
                    self.gauge[i] = max(0.0, self.gauge[i] - dt * self.spd[i])
            if self.n_elation > 0:
                self.aha_gauge = max(0.0, self.aha_gauge - dt * self.aha_spd)
            for obj in self.summons.values():
                obj.gauge = max(0., obj.gauge - dt * obj.spd)
            self.boss_gauge = max(0.0, self.boss_gauge - dt * boss_spd)
            for idx, speed in add_spd.items():
                a = self.adds[idx]
                a.gauge = max(0.0, a.gauge - dt * speed)
            if dt > 0 and self.listeners:
                self.emit("elapsed", av=dt)
            self.declined_mask = 0
            if etype == "summon":
                owner, key = eid
                if eid not in self.summons:
                    continue
                self.summons[eid].gauge = 10000.
                self.ult_window = f"after {key}'s action"
                self._log(f"[SUMMON] {self.units[owner].name} • {key}")
                self.emit("summon_turn", actor=owner, key=key)
                if eid in self.summons:
                    self.kits[owner].summon_turn(self, key)
            elif etype == "aha":
                self.ult_window = "after natural Aha Instant"
                self.do_instant(fixed=0)
            elif etype == "ally":
                self.active_unit = eid
                self.active_extra = False
                self.active_kind = ""
                self.ult_window = f"start of {self.units[eid].name}'s turn (before action)"
                self._start_turn(eid, extra=False)
                if self.cc[eid] > 0:
                    self.cc[eid] -= 1
                    self.gauge[eid] = 10000.0
                    self.active_unit = -1
                    self._log(f"[CC] {self.units[eid].name} loses this turn")
                    self._end_turn(eid)
                    self._finish_action()
                continue
            elif etype == "boss":
                self.boss_gauge = 10000.0
                if self.broken:
                    packet = {"delay": 0.}
                    self.emit("before_recovery", target="boss", packet=packet)
                    if packet["delay"] > 0:
                        self.boss_gauge = 10000. * packet["delay"]
                        self._finish_action()
                        continue
                    self.broken = False
                    self.boss_tough = BOSS_TOUGH[self.phase]
                    self._log("[BOSS] RECOVERS from Break & acts (+10 E to party)")
                else:
                    self._log("[BOSS] ACTION: King Pom-Pom attacks (+10 E to party)")
                self.duty_prep_active = False
                self.woe = max(0, self.woe - 1)
                self.fox_vuln = max(0, self.fox_vuln - 1)
                self.eva_cone_vuln = max(0, self.eva_cone_vuln - 1)
                for k in range(4):
                    self.gain_energy(k, 10.0)
                    self._enemy_hit(k, 2400.0)
                self.hit_memos(2400.)
                self.enemy_end("boss")
                if self.phase == 2:
                    self.gain_punchline(2)
                self.ult_window = "after Boss action"
                self._resolve_triggers()
            else:
                a = self.adds[eid]
                a.gauge = 10000.0
                hit_u = self.roll_target(a)
                name = self.receive_single(hit_u, 1500., 10., a)
                self.hit_seq.append(hit_u)
                hp = f", HP {self.ally_hp[hit_u]:.0f}/{self.ally_max_hp[hit_u]:.0f}" if hit_u < 4 else ""
                self._log(f"[ADD] ACTION: {a.elem} Daybreak hits {name} (+10 E{hp})")
                self.enemy_end(a)
                self.ult_window = f"after {a.elem} add action"
            self._finish_action()

    def _blast(self, code: int) -> tuple[str | Add, list[str | Add]]:
        mid = len(self.adds) // 2
        layout = [*self.adds[:mid], "boss", *self.adds[mid:]]
        center = self._resolve_enemy_target(code)
        if center is None:
            raise ValueError("No live target")
        k = layout.index(center)
        return center, [layout[j] for j in (k - 1, k + 1)
                        if 0 <= j < len(layout) and
                        (self.boss_hp > 0 if layout[j] == "boss" else not layout[j].dead)]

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
        if 10 <= code <= 13:
            return f" -> {self.units[code - 10].name}'s memosprite"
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
        if self.summon_input:
            slot, key = self.summon_input
            return self.kits[slot].choices(self, key)
        acts: list[tuple] = []
        any_ult = False
        e_opts = self._enemy_target_options()
        for i in range(4):
            if self.can_ult(i):
                if self.kits[i]:
                    acts.extend(("ult", i, t) for t in self.kits[i].ult_targets(self))
                elif i == self.pe_slot:
                    acts.extend(("ult", i, t) for t in self._pearl_targets())
                else:
                    acts.append(("ult", i, i))
                any_ult = True
        if any_ult:
            acts.append(("wait", -1, -1))
            return acts
        i = self.active_unit
        if i < 0:
            return acts
        if self.kits[i]:
            acts.extend(self.kits[i].actions(self))
        elif i == self.pe_slot:
            acts.extend(self._pearl_actions())
        elif i == self.yg_slot:
            if self.sp > 0:
                acts.append(("skill", i, -1))
            acts.extend(("basic", i, et) for et in e_opts)
        elif i == self.eva_slot:
            if self.sp > 0:
                for et in e_opts:
                    acts.append(("skill", i, et))
            for et in e_opts[:2]:
                acts.append(("basic", i, et))
        elif i == self.aha_slot:
            if self.sp > 0:
                acts.extend(("skill", i, tgt) for tgt in range(4)
                            if tgt != i and self.ally_hp[tgt] > 0)
            acts.extend(("basic", i, et) for et in e_opts)
        else:
            if self.sp > 0:
                acts.append(("skill", i, -1))
            for et in e_opts[:2]:
                acts.append(("basic", i, et))
        if self.himeko_slot >= 0 and self._can_himeko_assist(i):
            acts.append(("assist", i, -1))
        return acts

    def step(self, act: tuple):
        kind, u_idx, arg = act
        if self.summon_input is not None:
            owner, key = self.summon_input
            if u_idx != owner:
                raise ValueError(f"Wrong owner for {key}")
            self.summon_input = None
            self.declined_mask = 0
            self.kits[owner].choose_action(self, key, kind, arg)
            self._finish_action()
            return
        if self.pe_slot >= 0 and u_idx == self.pe_slot:
            if kind == "ult" and arg not in self._pearl_targets():
                raise ValueError(f"Illegal Pearl Ultimate target: {arg}")
            if kind in ("basic", "eba", "skill") and (self.active_unit != u_idx or tuple(act) not in self._pearl_actions()):
                raise ValueError(f"Illegal Pearl action: {act}")
        if self.phase == 2 and len(self.p2_first) < 2 and kind != "wait":
            self.p2_first = self.p2_first + ((kind, u_idx),)
        if kind == "ult":
            if not self.can_ult(u_idx):
                raise ValueError(f"Illegal Ultimate at {self.ult_window}: {act}")
            if self.inserts.after:
                self.inserts.buffer(act)
                self._log(f"[INPUT] {self.units[u_idx].name} Ult ({self.ult_window})")
            else:
                self._use_ult(u_idx, arg, self.ult_window)
                self._finish_action()
            return
        if kind == "wait":
            if self.inserts.after:
                self.inserts.close_input()
            else:
                for k in range(4):
                    if self.can_ult(k):
                        self.declined_mask |= 1 << k
            return

        i = self.active_unit
        extra = self.active_extra
        extra_kind = self.active_kind
        # Start the next countdown once per regular action. An extra turn
        # and subsequent segments of the same action keep the existing gauge.
        if not extra and not extra_kind:
            self.gauge[i] = 10000.0
            self.zero_at[i] = 0
        self.active_unit = -1
        self.active_extra = False
        self.active_kind = ""
        self.declined_mask = 0
        self._observe(kind, i)
        tag = f" ({extra_kind} extra turn)" if extra else ""
        farm_log_idx = -1
        if kind == "farm":
            if arg == 0:
                self._log(f"[TURN] {self.units[i].name} BASIC -> King Pom-Pom (+1 SP){tag}")
            else:
                code, clicks = self.kits[i].unpack(arg)
                self._log(f"[TURN] {self.units[i].name}: {clicks} Engagement Farming clicks + Bloom"
                          f"{self._target_label(code, actor=i)}{tag}")
                if self.record:
                    farm_log_idx = len(self.timeline) - 1
        else:
            tgt_s = self._target_label(arg, actor=i)
            self._log(f"[TURN] {self.units[i].name} {kind.upper()}{tgt_s}{tag}")
        normal = "basic" if kind in ("basic1", "basic2", "basic3", "eba", "farm") else kind
        self._current_tag, self._currently_acting = normal, i
        self.emit("before_action", actor=i, kind=normal, actual_kind=kind, arg=arg)
        self._perform_turn(i, kind, arg, extra, extra_kind)
        if farm_log_idx >= 0 and self.kits[i].last_clicks != clicks:
            self.timeline[farm_log_idx] = self.timeline[farm_log_idx].replace(
                f"{clicks} Engagement Farming clicks",
                f"{self.kits[i].last_clicks}/{clicks} Engagement Farming clicks"
            )
        self.emit("after_action", actor=i, kind=normal, actual_kind=kind, arg=arg)
        self._current_tag, self._currently_acting = "", -1
        if self.work_bliss[i]:
            if kind == "skill":
                self.work_bliss[i] = False
                self.spend_sp(i, 1)  # Work Is Bliss! -> Pristine (+1 SP)
            elif kind in ("basic", "eba", "farm"):
                self.work_bliss[i] = False
                self.gain_punchline(5)  # Work Is Bliss! -> Shiny (+5 PL + 2% Max HP True DMG)
                if self.boss_hp > 0:
                    self._apply_dmg("boss", 0.02 * BOSS_HP[self.phase], killer=i)
                    self._resolve_triggers()
        if self.next_segment:
            self.active_unit, self.active_extra = i, extra
            self.active_kind, self.next_segment = self.next_segment, None
            self._finish_action()
            self.ult_window = f"between {self.units[i].name}'s attacks"
            return
        self._end_turn(i, extra, extra_kind, followups=True)
        self._finish_action()
        self.ult_window = f"after {self.units[i].name}'s action (between turns)"
        if self.cleared:
            self._log(f"[VICTORY] Remaining AV {2000.0 - self.av:.1f} (+{self.av:.1f} AV)")

    def _perform_turn(self, i, kind, arg, extra, extra_kind):
        live = self.live_targets()

        if live:
            if self.kits[i] and kind != "assist":
                self.kits[i].act(self, kind, arg)
            elif i == self.aha_slot and kind != "assist":
                self._aeon_action(kind, arg)
            elif i == self.yg_slot and kind == "skill":
                self.spend_sp(i, -1)
                self._set_zone(self.yao.skill[0])
                self.gain_energy(i, 30.0)
                self.gain_punchline(3)
                self._resolve_triggers()
            elif i == self.yg_slot and kind == "basic":
                self.spend_sp(i, 1)
                self.gain_energy(i, 30.0)
                self.gain_punchline(3)
                center, adjacent = self._blast(arg)
                for _ in range(4):
                    self._deal_hit(i, center, self.yao.basic[0] / 4, kind="ordinary", tough_dmg=2.5)
                    for adj in adjacent:
                        self._deal_hit(i, adj, self.yao.basic[1] / 4, kind="ordinary", tough_dmg=1.25)
                self._post_attack_procs(i, [center, *adjacent], elation_atk=False)
                self._resolve_triggers()
            elif i == self.pe_slot and kind != "assist":
                self._pearl_action(kind, arg)
            elif kind == "assist":
                self._press_himeko_assist(i, extra_kind)
            elif kind == "skill":
                self.spend_sp(i, -1)
                self.gain_energy(i, 30.0 + self.lc_effs[i].skill_energy + self.lc_effs[i].attack_energy)
                if self.lc_effs[i].skill_punchline > 0:
                    self.gain_punchline(self.lc_effs[i].skill_punchline)
                if i == self.eva_slot:
                    etgt, adj_list = self._blast(arg)
                    for ratio in (0.2, 0.2, 0.2, 0.4):
                        self._deal_hit(i, etgt, self.eva.skill[1] * ratio, kind="ordinary", is_skill=True, tough_dmg=20.0 * ratio)
                    for adj in adj_list:
                        self._deal_hit(i, adj, self.eva.skill[2], kind="ordinary", is_skill=True, tough_dmg=10.0)
                    hit_all = [etgt] + adj_list
                    pts = self.cb(i)
                    if pts > 0:
                        for t in hit_all:
                            self._deal_hit(i, t, self.eva.talent[6], kind="elation", points=pts)
                    self._post_attack_procs(i, hit_all, spent_sp=True, elation_atk=pts > 0)
                    self.gain_punchline(10)
                else:
                    sp_prof = self.units[i].skill_profile
                    if sp_prof["skill_scope"] in ("Support", "Enhance", "Defence"):
                        self.generic_team_dmg = min(0.80, self.generic_team_dmg + 0.25)
                        if self.units[i].path == "Preservation":
                            self._grant_party_shield(0.28 * (self.units[i].defense + BIG_DEF) + 400.0)
                        elif self.units[i].path == "Abundance":
                            self._heal_party(amt=0.22 * (self.units[i].hp + BIG_HP) + 400.0)
                    else:
                        tgts = live if sp_prof["skill_scope"] == "AoEAttack" else live[:1]
                        for t in tgts:
                            self._deal_hit(i, t, sp_prof["skill_coef"], kind="ordinary", is_skill=True, tough_dmg=20.0)
                        self._post_attack_procs(i, tgts, spent_sp=True, elation_atk=False)
                self._resolve_triggers()
            else:  # basic
                self.spend_sp(i, 1)
                self.gain_energy(i, 20.0 + self.lc_effs[i].attack_energy)
                if self.lc_effs[i].basic_aa_self > 0:
                    self._adv_gauge(i, 10000.0 * self.lc_effs[i].basic_aa_self)
                coef = self.units[i].skill_profile["basic_coef"]
                etgt = self._resolve_enemy_target(arg) or live[0]
                self._deal_hit(i, etgt, coef, kind="ordinary", tough_dmg=10.0)
                self._post_attack_procs(i, [etgt], elation_atk=False)
                self._resolve_triggers()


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
        + 1.6 * (s.inserts.count("pearl") + s.inserts.count("e2"))
        + 1.8 * s.inserts.count("instant")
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
    kit_files = sorted(os.path.join("kits", name) for name in os.listdir(os.path.join(_HERE, "kits"))
                       if name.endswith(".py"))
    for name in ("universal_sim.py", "action_priority.py", "pommy.py", "rangers.py", "zero_search.py",
                 "input_windows.py", "verify_batch.py", "roster.py", "light_cones.py", "relic_builds.py", "skill_data.py",
                 "data/relic_params.json", "data/kit_params.json", *kit_files):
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
                        if ch.inserts.count("instant") and ("wait", -1, -1) in ch.legal_actions():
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
                        tuple(st_e.inserts.actions), tuple(st_e.inserts.after),
                        tuple(st_e.inserts.abilities), st_e.inserts.eligible, st_e.emanator,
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
    recs = list(recs)
    for s in range(len(recs) + 1, seeds + 1):       # only seeds not run before
        if wait is not None:
            wait()
        recs.append(_run_seed(units, path, as_buff, tech_starter, use_tech, active_dim_slot, s, max_av, forced_hits))
        if s % 20 == 0 and s > len(CACHE["verify"].get(vkey, [])):
            CACHE["verify"][vkey] = recs.copy()
    if len(recs) > len(CACHE["verify"].get(vkey, [])):
        CACHE["verify"][vkey] = recs
    return _mc_from_records(recs[:seeds], forced_hits)


def replay_steps(sim: UniversalSim, path: list[tuple], max_av: float) -> int:
    """Run only recorded decisions. A divergent seed must not invent a route.

    Return the number of decisions executed. If an earlier KO ends a fight,
    remaining inputs cannot fire and the clear still counts. The verifier
    never appends an attack, auto-picks a target or silently waits for Energy.
    """
    sim.settle(max_av)
    idx = 0
    skipped = {}
    previous, start = None, 0
    while not sim.cleared and not sim.wiped and sim.av < max_av:
        legal = sim.legal_actions()
        if idx >= len(path):
            sim._log(f"[DIVERGENCE] Input {idx + 1} missing, choices={legal}")
            break
        act = tuple(path[idx])
        if act not in legal:
            sim._log(f"[DIVERGENCE] Input {idx + 1} {act} unavailable, choices={legal}")
            break
        if sim.record:
            count = count_prompt(skipped, sim, act, legal)
            cue = describe_window(sim, count, previous, start)
            sim._log(f"[INPUT {idx + 1:02d}] P{sim.phase} · {describe(sim, act)} ({cue})")
            if act[0] != "wait":
                previous, start = (sim.phase, sim.ult_window), len(sim.timeline)
        sim.step(act)
        sim.settle(max_av)
        idx += 1
    return idx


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
    replay_steps(sim, path, max_av)
    return seed_record(sim)


def seed_record(sim):
    """The record shared by scalar replays and prefix-sharing verification."""
    rem = (2000.0 - sim.av) if (sim.cleared and not sim.wiped) else -1.0
    return (rem, bool(sim.wiped), tuple(sim.hit_seq[:HIT_FILTER_DEPTH]), len(sim.hit_seq))


def _mc_from_records(recs: list[tuple], forced_hits=None, *, first_seed=1) -> dict:
    seeds = len(recs)
    rems_with_seed = [(r[0], i + first_seed) for i, r in enumerate(recs)]
    wiped_cnt = sum(1 for r in recs if r[1])
    seed_hits = [list(r[2]) for r in recs]
    pinned = [k for k, h in enumerate(forced_hits or []) if h is not None]
    pinned_upto = (max(pinned) + 1) if pinned else 0
    reached = sum(1 for r in recs if pinned_upto and r[3] >= pinned_upto)
    rems = sorted((r for r, _ in rems_with_seed), reverse=True)
    k10 = max(1, math.ceil(0.10 * seeds))
    av10 = rems[k10 - 1]
    rate10 = sum(1 for x in rems if x >= av10 - 1e-6) / seeds if av10 > 0 else 0.0
    clear_rate = sum(1 for x in rems if x > 0) / seeds
    sample_seed = max(rems_with_seed, key=lambda pair: pair[0])[1]
    opening = {}
    for rem, _, hits, _ in recs:
        if not hits:
            continue
        row = opening.setdefault(hits[0], {"trials": 0, "clears": 0, "zero": 0})
        row["trials"] += 1
        row["clears"] += int(rem > 0.)
        row["zero"] += int(rem == 2000.)
    return {
        "opening": opening,
        "zero_seeds": [n for r, n in rems_with_seed if r == 2000.][:100],
        # Test the raw record. A rounded display of 2000.0 is insufficient.
        "zero_clears": sum(1 for r in rems if r == 2000.),
        "av10": round(av10, 1),
        "rate10": round(rate10 * 100.0, 1),
        "median": round(rems[seeds // 2], 1),
        "best": round(rems[0], 1),
        "clear_rate": round(clear_rate * 100.0, 3),
        "wipe_rate": round((wiped_cnt / seeds) * 100.0, 1),
        "sample_seed": sample_seed,
        "first_seed": first_seed, "clears": sum(1 for x in rems if x > 0),
        # Per seed (seed s at index s-first_seed): remaining AV (-1 = no clear) and the first boss/add hit targets.
        "seed_rems": [round(r, 1) for r, _ in rems_with_seed],
        "seed_hits": seed_hits,
        # With forced_hits: seeds in which every pinned hit actually happened (a fast clear may end first).
        "hits_reached": reached,
    }


def route_score(mc):
    """Keep an actual zero-time clear ahead of safer, slower rotations."""
    zero = mc.get("zero_clears", 0)
    return (bool(zero or mc.get("example_zero")), zero / max(1, len(mc.get("seed_rems", ()))), mc["av10"], mc["rate10"], mc["median"], mc["best"])


def _zero_win(mc):
    return bool(mc.get("zero_clears") or mc.get("example_zero"))


def _preserve_example(mc, units, path, buff, dim, ts, ut, mx, forced_hits, seed):
    """Replay an out-of-sample 0 AV candidate without treating it as an observation."""
    if seed is None or _zero_win(mc):
        return
    first = mc["first_seed"]
    if first <= seed < first + len(mc["seed_rems"]):
        return
    if _run_seed(units, path, buff, ts, ut, dim, seed, mx, forced_hits)[0] == 2000.:
        mc.update(example_zero=True, sample_seed=seed)


def _probe_zero(units, buff, dim, ts, ut, width, seeds, forced_hits, stop, say):
    """Use the zero-time frontier before pruning on reliability in a general beam.

    Probe all 32 planning seeds even when the requested verification sample
    is smaller. Keep an outside-sample win separate from the measured rate.
    """
    import zero_search

    for seed in range(1, 33):
        if stop():
            return
        key = _beam_key(units, buff, ts, ut, dim, seed, width, zero_search.HORIZON, 1, forced_hits)
        key = ("zero_frontier", *key)
        if key not in CACHE["beam"]:
            if seed == 1 or seed % 4 == 0:
                say(f"Looking for 0 AV · {buff} · seed {seed}/32")
            result = zero_search.search(units, seed=seed, as_buff=buff, width=width,
                                        tech_starter=ts, use_tech=ut, active_dim_slot=dim,
                                        forced_hits=forced_hits, should_stop=stop)
            if stop():
                return
            CACHE["beam"][key] = [(2000., tuple(result["path"]))] if result["path"] else []
        found = CACHE["beam"][key]
        if found:
            return seed, list(found[0][1])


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
    replay_steps(sim, path, max_av)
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
            offset, clicks = divmod(arg, 100)
            label = f" -> Ranger {offset}" if offset else " -> King Pom-Pom"
            move = f"{clicks} Engagement Farming clicks + Bloom" if clicks else "Basic"
            s = f"{units[u].name}: {move}{label}"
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
    if "moves" in store and seed != store.get("plan_seed"):
        import zero_search
        _, path = zero_search.play_seed(store, seed, forced_hits)
    return replay_timeline(units, path, as_buff=buff, tech_starter=store["tech_starter"],
                           use_tech=store["use_tech"], active_dim_slot=dim, seed=seed, max_av=store["max_av"],
                           forced_hits=forced_hits)


_POOL = None
WORKERS = max(1, min(6, (os.cpu_count() or 2) - 2))
MAX_DRY = 5   # RNG Hit Filter search: give up after this many rounds in a row with no new clear


def _proc_pool():
    """Worker processes for scoring many rotations at once (the sim is pure Python, so threads don't help)."""
    global _POOL
    if _POOL is None:
        import concurrent.futures, os
        _POOL = concurrent.futures.ProcessPoolExecutor(max_workers=WORKERS)
    return _POOL


def _cached_or_dispatch_verify(items, ts, ut, mx, seeds, forced, stop, *, keep_hits=False, tick=None):
    """Score replays sharing prefixes. Keep raw records ordered even across cache extensions."""
    from verify_batch import jobs_for, run_chunk
    keys = [_verify_key(u, p, b, ts, ut, d, mx, forced) for u, p, b, d in items]
    have = [list(CACHE["verify"].get(k, ())) for k in keys]
    todo = list(jobs_for(items, keys, have, ts, ut, mx, seeds, forced))
    if todo:
        total = sum((job[-1] - job[-2]) * len(idxs) for idxs, job in todo)
        done = 0

        def accept(j, new):
            nonlocal done
            indices, job = todo[j]
            for i, column in zip(indices, new, strict=True):
                if len(have[i]) != job[-2] - 1 or len(column) != job[-1] - job[-2]:
                    raise RuntimeError("Out of order replay records")
                have[i].extend(column)
                done += len(column)
                if len(have[i]) > len(CACHE["verify"].get(keys[i], ())):
                    CACHE["verify"][keys[i]] = have[i].copy()
            if tick:
                tick(done, total)

        if _pmap(run_chunk, [job for _, job in todo], stop, accept=accept) is None:
            return None
    out = []
    for h in have:
        mc = _mc_from_records(h[:seeds], forced)
        if not keep_hits:
            mc.pop("seed_hits", None)
        out.append(mc)
    return out


def _forced_beam_one(args):
    units, buff, dim, tech_starter, use_tech, max_av, width, plan_seed, k, forced = args
    return beam_search_top_k(units, as_buff=buff, tech_starter=tech_starter, use_tech=use_tech,
                             active_dim_slot=dim, seed=plan_seed, width=width, max_av=max_av, top_k=k,
                             forced_hits=forced)


def _pmap(fn, items: list, stop: Callable[[], bool], *, accept=None, until=None,
          serial_fn=None) -> list | None:
    """Ordered results with a bounded queue and resumable cache updates.

    Spawn requires an importable __main__. REPLs and stdin use the same
    algorithm on the calling thread. An optional first match stops the
    ordered stream and limits speculative work to one job per worker.
    """
    import __main__
    import concurrent.futures
    main = getattr(__main__, "__file__", "")
    serial = len(items) <= 1 or WORKERS <= 1 or not main or main.startswith("<")
    results = []
    pending = {}
    nxt = 0
    try:
        for i, item in enumerate(items):
            if stop():
                return None
            if serial:
                result = (serial_fn or fn)(item)
            else:
                while nxt < min(len(items), i + (1 if until else 2) * WORKERS):
                    pending[nxt] = _proc_pool().submit(fn, items[nxt])
                    nxt += 1
                while not concurrent.futures.wait([pending[i]], timeout=0.15).done:
                    if stop():
                        return None
                result = pending.pop(i).result()
            if accept:
                accept(i, result)
            else:
                results.append(result)
            if until and until(result):
                break
    finally:
        for fut in pending.values():
            fut.cancel()
    return results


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
    if "holdout_start" in store:
        import zero_search
        return zero_search.rescore(store, forced_hits, stop)
    ts, ut, mx = store["tech_starter"], store["use_tech"], store["max_av"]
    pool = store["pool"]
    fkey = tuple(h if h is None else int(h) for h in forced_hits)
    c = store.setdefault("forced_cache", {}).setdefault((fkey, seeds), {"stats": {}, "rnd": 0, "dry": 0, "new": []})

    def score_missing() -> bool:
        todo = [i for i in range(len(pool)) if i not in c["stats"]]
        if not todo:
            return True
        say(f"Scoring {len(todo)} clear(s) on {seeds} seeds with this hit order"
            + (f" ({len(c['stats'])} already cached)..." if c["stats"] else "..."))
        res = _cached_or_dispatch_verify([_unpack(pool[i]) for i in todo], ts, ut, mx, seeds, forced_hits, stop)
        if res is None:
            return False
        for i, row in zip(todo, res):
            _preserve_example(row, *pool[i], ts, ut, mx, forced_hits,
                              store.get("examples", {}).get(i))
            c["stats"][i] = row
        return True

    def result(stopped=False, exhausted=False):
        stats = [c["stats"].get(i) for i in range(len(pool))]
        return {"stats": stats if all(m is not None for m in stats) else None,
                "new": list(range(store.get("base_n", len(pool)), len(pool))),   # added by any hit order's search
                "stopped": stopped, "exhausted": exhausted}

    if not score_missing():
        return result(stopped=True)
    if (store.get("probe_zero") and not c.get("zero_checked") and
            not any(_zero_win(m) for m in c["stats"].values())):
        # A large pool of slower clears must not suppress the zero-time search.
        for units, buff, dim in store["probe_zero"]:
            probe = _probe_zero(units, buff, dim, ts, ut, store["width"], seeds, forced_hits, stop, say)
            if stop():
                return result(stopped=True)
            if probe:
                seed, path = probe
                mc = verify_universal_mc(units, path, as_buff=buff, tech_starter=ts, use_tech=ut,
                                         active_dim_slot=dim, seeds=seeds, max_av=mx, forced_hits=forced_hits)
                _preserve_example(mc, units, path, buff, dim, ts, ut, mx, forced_hits, seed)
                if _zero_win(mc):
                    say(f"Found a pinned 0 AV route on seed {seed}.")
                    pool.append((units, path, buff, dim))
                    store.setdefault("examples", {})[len(pool) - 1] = seed
                    c["stats"][len(pool) - 1] = mc
                    c["new"].append(len(pool) - 1)
                    break
        c["zero_checked"] = True
    n_clear = sum(1 for m in c["stats"].values() if m["best"] > 0 or _zero_win(m))
    known = {(b, d, _units_key(u), tuple(p)) for u, p, b, d in pool}
    base_w = store.get("width", 32)
    while n_clear < need:
        if c["dry"] >= MAX_DRY:
            return result(exhausted=True)
        rnd = c["rnd"]
        order = sorted(c["stats"], key=lambda i: route_score(c["stats"][i]), reverse=True)
        configs, seen_cfg = [], set()
        for i in order:
            u, _, b, d = pool[i]
            key = (b, d, _units_key(u))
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
        # Keep unscored paths in the cached beam. If a later request needs
        # more paths, the same round resumes without another planning pass.
        cand = []
        for bk, ck, u, b, d, ps in jobs:
            for rem, path in CACHE["beam"][bk]:
                key = (*ck, tuple(path))
                if key not in known:
                    known.add(key)
                    cand.append((rem, ps, (u, list(path), b, d)))
        cand.sort(key=lambda entry: -entry[0])
        added = 0
        start = 0
        while start < len(cand):
            size = max(8, min(64, 2 * (need - n_clear)))
            end = min(len(cand), start + size)
            # Never discard a possible zero-time record for the quota.
            while end < len(cand) and cand[end][0] == 2000.:
                end += 1
            batch = cand[start:end]
            say(f"Round {rnd + 1} · verifying pinned routes {start + 1}–{end} of {len(cand)}")
            cstats = _cached_or_dispatch_verify([cd for _, _, cd in batch], ts, ut, mx, seeds,
                                               forced_hits, stop)
            if cstats is None:
                return result(stopped=True)
            for (rem, ps, cd), m in sorted(zip(batch, cstats), key=lambda x: route_score(x[1]), reverse=True):
                if rem == 2000.:
                    _preserve_example(m, *cd, ts, ut, mx, forced_hits, ps)
                if m["best"] <= 0 and not _zero_win(m):
                    continue
                pool.append(cd)
                c["stats"][len(pool) - 1] = m
                if _zero_win(m):
                    store.setdefault("examples", {})[len(pool) - 1] = m["sample_seed"]
                c["new"].append(len(pool) - 1)
                n_clear += 1
                added += 1
            start = end
            if n_clear >= need and start < len(cand):
                return result()
        c["dry"] = 0 if added else c["dry"] + 1
        c["rnd"] = rnd + 1
    return result()


def _unpack(item):
    units, path, buff, dim = item
    return units, path, buff, dim


def rotation_info(store: dict, pool_idx: int, seed: int = 1, forced_hits=None) -> dict:
    """Display fields for one pool rotation (used for clears the RNG Hit Filter's search adds)."""
    units, path, buff, dim = store["pool"][pool_idx]
    return {
        "as_buff": buff, "dim_name": units[dim].name if dim >= 0 else "",
        **build_summary(units), "pool_idx": pool_idx,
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

    units = units_from_payload(payload)
    if payload.get("encounter", "as_pompom_iv") != "as_pompom_iv":
        raise ValueError("Only King Pom-Pom IV is implemented here.")
    as_buff_req = payload.get("as_buff", "auto")
    if as_buff_req not in ("auto", "magic", "banana", "empire"):
        raise ValueError("Unknown AS buff")
    buffs = ["magic", "banana", "empire"] if as_buff_req == "auto" else [as_buff_req]
    opt_speeds = any(u.auto_spd for u in units)
    width = max(8, min(64, int(payload.get("beam_width", 20))))
    verify_seeds = max(20, min(10000 if payload.get("search_mode") == "zero" else 300, int(payload.get("verify_seeds", 100))))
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

    if search_mode == "zero":
        import zero_search
        if opt_speeds:
            raise ValueError("Enter a fixed SPD for every character for this mode.")
        return zero_search.web_search(
            units, payload=payload, buffs=buffs, dim_worlds=dim_worlds, width=width,
            verify_seeds=verify_seeds, tech_starter=tech_starter, use_tech=use_tech,
            forced_hits=forced_hits, emit=emit, should_stop=is_cancelled, elapsed=lambda: time.time() - t0,
            store=replay_store if replay_store is not None else {})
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
            lambda item: route_score(item[0]),
        )[:top_k]                      # the live list shows as many as Top Clears asks for
        sig = tuple((it[2], it[4], tuple(u.panel_spd for u in it[1]), route_score(it[0]), tuple(it[3])) for it in top_items)
        if sig == last_lb_sig:
            return
        last_lb_sig = sig
        live_rots = []
        for rank_idx, (r_mc, r_units, r_buff, r_path, r_dim) in enumerate(top_items, 1):
            tl = replay_timeline(
                r_units, r_path, as_buff=r_buff, tech_starter=tech_starter,
                use_tech=use_tech, active_dim_slot=r_dim,
                seed=r_mc.get("sample_seed", 5), max_av=max_av, forced_hits=forced_hits,
            )
            u_names = [u.name for u in r_units]
            live_rots.append({
                "rank": rank_idx,
                "as_buff": r_buff,
                "dim_name": r_units[r_dim].name if r_dim >= 0 else "",
                **build_summary(r_units),
                "hit_targets": _extract_hit_targets(tl, u_names),
                "mc": r_mc,
                "steps": tl,
            })
        emit({"type": "leaderboard", "rotations": live_rots, "total_found": len(clear_pool), "elapsed": round(time.time() - t0, 1)})

    def _record_clear(mc: dict, cand_units: list[UnitSpec], buff: str, path: list[tuple], dim_slot: int):
        # Keep any rotation that clears on at least one seed, not only those whose 10th-best seed clears:
        # one that is weak overall can still be the best on a given boss-hit order (RNG Hit Filter).
        if mc["best"] <= 0 and not _zero_win(mc):
            return
        # Distinct = a different action sequence (the old key, the first 14 core decisions, merged most
        # clears into a handful, so "All Found" / Top-K could not fill up).
        key = (buff, dim_slot, _units_key(cand_units), tuple(path))
        prev = clear_pool.get(key)
        if prev is None or route_score(mc) > route_score(prev[0]):
            clear_pool[key] = (mc, copy.deepcopy(cand_units), buff, list(path), dim_slot)

    def eval_build(cand_units: list[UnitSpec], buff: str, dim_slot: int, score_seeds: int = 30,
                   collect_k: int = 1, probe: bool = False):
        for unit in cand_units:
            relic_builds.verify(unit)
        best_local = None
        seen_paths: set[tuple] = set()
        if probe:
            found = _probe_zero(cand_units, buff, dim_slot, tech_starter, use_tech, width, verify_seeds,
                                forced_hits, is_cancelled, lambda msg: emit({"type": "status", "msg": msg}))
            if found:
                plan_seed, path = found
                mc = verify_universal_mc(cand_units, path, as_buff=buff, tech_starter=tech_starter,
                                         use_tech=use_tech, active_dim_slot=dim_slot, seeds=verify_seeds,
                                         max_av=max_av, wait=wait_if_paused, forced_hits=forced_hits)
                _preserve_example(mc, cand_units, path, buff, dim_slot, tech_starter,
                                  use_tech, max_av, forced_hits, plan_seed)
                if _zero_win(mc):
                    seen_paths.add(tuple(path))
                    _record_clear(mc, cand_units, buff, path, dim_slot)
                    best_local = mc, path
                    emit({"type": "status", "msg": f"0 AV confirmed on seed {plan_seed}. "
                          f"{mc['zero_clears']}/{verify_seeds} at 0 AV in verification."})
                    _emit_live_leaderboard()
                    if collect_k == 1 and not opt_speeds:
                        return best_local
        # Pick planning seeds that cover all 4 Soulmend Shears opening targets (slots 0..3)
        plan_seeds: list[int] = []
        seen_hits: set[int] = set()
        for s_cand in range(1, 65):
            # Entry can consume crit/bounce RNG and can add targetable memosprites.
            trial = UniversalSim(cand_units, as_buff=buff, tech_starter=tech_starter,
                                 use_tech=use_tech, active_dim_slot=dim_slot, seed=s_cand,
                                 max_av=max_av, forced_hits=forced_hits)
            trial.record = False
            trial.settle(max_av)
            h_slot = trial.hit_seq[0] if trial.hit_seq else -1
            if h_slot not in seen_hits:
                seen_hits.add(h_slot)
                plan_seeds.append(s_cand)
                if (len(plan_seeds) >= max(4, len(trial.aggro_weights()))
                        or h_slot == -1 or (forced_hits and forced_hits[0] is not None)):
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
                forced_hits=forced_hits, should_stop=is_cancelled,
                on_progress=beam_progress(f"{buff.upper()} SPD={[round(u.panel_spd, 1) for u in cand_units]} seed {ps}"),
            )
            tag = f"{buff.upper()} SPD={[round(u.panel_spd, 1) for u in cand_units]} seed {ps}"
            best_rem = f"{found_list[0][0]:.1f}" if found_list else "none"
            emit({"type": "status", "msg": f"[{time.time() - t0:.1f}s] {tag}: beam found {len(found_list)} clear(s), "
                  f"best remaining AV {best_rem}" + (f"; scoring each over {score_seeds} seeds" if found_list else "")})
            items = []
            for _, path in found_list:
                if tuple(path) not in seen_paths:
                    seen_paths.add(tuple(path))
                    items.append((cand_units, path, buff, dim_slot))
            if not items or is_cancelled():
                continue
            rows = _cached_or_dispatch_verify(items, tech_starter, use_tech, max_av,
                                              score_seeds, forced_hits, is_cancelled, keep_hits=True)
            if rows is None:
                break
            for (_, path, _, _), mc in zip(items, rows):
                _preserve_example(mc, cand_units, path, buff, dim_slot, tech_starter,
                                  use_tech, max_av, forced_hits, ps)
                _record_clear(mc, cand_units, buff, path, dim_slot)
                if best_local is None or route_score(mc) > route_score(best_local[0]):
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
            res = eval_build(cur_units, buff, dim_slot, score_seeds=30,
                             collect_k=top_k if not opt_speeds else 1, probe=True)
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
                free_slots = [i for i, u in enumerate(cur_units) if u.auto_spd]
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
                                if r2 and route_score(r2[0]) > route_score(cur_mc):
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

            if best_overall is None or route_score(cur_mc) > route_score(best_overall[0]):
                best_overall = (cur_mc, cur_units, buff, cur_path, dim_slot)

    proofs: list[dict] = []
    proof_paths: dict[tuple, dict] = {}

    def proof_key(team, buff, dim, path):
        return buff, dim, _units_key(team), tuple(path)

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
            # Reuse a replayed zero witness. A later plan may have different
            # equipment or a different buff even if its button presses match.
            inc = [(2000., path) for stats, team, buff, path, dim in clear_pool.values()
                   if _zero_win(stats) and stats["sample_seed"] == ps
                   and (p_buff, p_dim, _units_key(p_units)) == (buff, dim, _units_key(team))]
            if not inc:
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
                key = proof_key(p_units, p_buff, p_dim, pr["path"])
                proof_paths.setdefault(key, pr)
                mc = verify_universal_mc(p_units, pr["path"], as_buff=p_buff, tech_starter=tech_starter,
                                         use_tech=use_tech, active_dim_slot=p_dim, seeds=30, max_av=max_av,
                                         forced_hits=forced_hits, wait=wait_if_paused)
                _preserve_example(mc, p_units, pr["path"], p_buff, p_dim, tech_starter, use_tech,
                                  max_av, forced_hits, ps)
                clear_pool.setdefault(key, (mc, copy.deepcopy(p_units), p_buff, list(pr["path"]), p_dim))

    if best_overall is None or not clear_pool:
        return {"cleared": False, "elapsed": round(time.time() - t0, 1), "message": f"No clear found within {max_av:.0f} AV."}

    ranked_pool = diverse_order(
        list(clear_pool.values()), lambda item: item[3],
        lambda item: route_score(item[0]),
    )
    # Proven routes first, so they are always listed and verified.
    ranked_pool.sort(key=lambda item: (not _zero_win(item[0]), proof_key(item[1], item[2], item[4], item[3]) not in proof_paths))
    # Verify more than are shown, so the RNG Hit Filter can still fill the list from clears that rank lower
    # overall but better on the filtered hit order.
    display_k = len(ranked_pool) if raw_top_k <= 0 else top_k
    ranked_pool = ranked_pool[: max(top_k, FILTER_POOL)]

    emit({"type": "status", "msg": f"Verifying {len(ranked_pool)} distinct clear(s) across {verify_seeds} seeds "
          f"(showing top {min(display_k, len(ranked_pool))}; the rest back up the RNG Hit Filter)..."})
    rotations = []

    def verify_tick(done, total):
        now = time.time()
        if now - last_tick[0] >= 0.4 or done == total:
            last_tick[0] = now
            emit({"type": "tick", "msg": f"Checking {done:,}/{total:,} remaining replays",
                  "elapsed": round(now - t0, 1)})

    items = [(u, p, b, d) for _, u, b, p, d in ranked_pool]
    verified = _cached_or_dispatch_verify(items, tech_starter, use_tech, max_av, verify_seeds,
                                           forced_hits, is_cancelled, keep_hits=True, tick=verify_tick)
    if verified is None:
        # Retain the previously measured sample and report its actual size.
        # Do not call an interrupted sample a completed verification.
        verified = [row[0] for row in ranked_pool]
    for v_idx, (initial, r_units, r_buff, r_path, r_dim) in enumerate(ranked_pool):
        v_mc = verified[v_idx]
        if _zero_win(initial):
            _preserve_example(v_mc, r_units, r_path, r_buff, r_dim, tech_starter, use_tech,
                              max_av, forced_hits, initial["sample_seed"])
        v_tl = replay_timeline(
            r_units,
            r_path,
            as_buff=r_buff,
            tech_starter=tech_starter,
            use_tech=use_tech,
            active_dim_slot=r_dim,
            seed=v_mc.get("sample_seed", 5), forced_hits=forced_hits,
            max_av=max_av,
        )
        u_names = [u.name for u in r_units]
        proof = proof_paths.get(proof_key(r_units, r_buff, r_dim, r_path))
        rotations.append({
            "as_buff": r_buff,
            "dim_name": r_units[r_dim].name if r_dim >= 0 else "",
            **build_summary(r_units),
            "hit_targets": _extract_hit_targets(v_tl, u_names),
            "mc": v_mc,
            "steps": v_tl,
            "pool_idx": v_idx,
            "proof": ({k: v for k, v in proof.items() if k != "path"} if proof else None),
        })
    if replay_store is not None:
        replay_store.update({
            "pool": [(r_units, r_path, r_buff, r_dim) for _, r_units, r_buff, r_path, r_dim in ranked_pool],
            "tech_starter": tech_starter, "use_tech": use_tech, "max_av": max_av, "verify_seeds": verify_seeds,
            "width": width, "base_n": len(ranked_pool),
            "examples": {r["pool_idx"]: r["mc"]["sample_seed"] for r in rotations if _zero_win(r["mc"])},
            "probe_zero": [(units, b, d) for d in dim_worlds for b in buffs],
        })
    rotations = diverse_order(
        rotations, lambda r: ranked_pool[r["pool_idx"]][3],
        lambda r: route_score(r["mc"]),
    )
    rotations.sort(key=lambda r: (not _zero_win(r["mc"]), r["proof"] is None))
    for idx, rot in enumerate(rotations, 1):
        rot["rank"] = idx

    top1 = rotations[0]
    result = {
        "cleared": any(_zero_win(r["mc"]) or r["mc"]["best"] > 0 or r["proof"] is not None for r in rotations),
        "encounter": payload.get("encounter", "as_pompom_iv"),
        "as_buff": top1["as_buff"],
        "speeds": top1["speeds"],
        "relic_builds": top1["relic_builds"],
        "unit_subs": top1["unit_subs"],
        "unit_names": top1["unit_names"],
        "full_kit_flags": [u.full_kit for u in best_overall[1]],
        "mc": top1["mc"],
        "steps": top1["steps"],
        "rotations": rotations,
        "top_k": top_k,
        "display_k": display_k,
        "proofs": proofs,
        "verify_seeds": len(top1["mc"]["seed_rems"]),
        "elapsed": round(time.time() - t0, 1),
    }
    if result["cleared"]:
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
