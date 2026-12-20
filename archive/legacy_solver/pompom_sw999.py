"""King Pom-Pom Difficulty IV (4.7 Apocalyptic Shadow Node 1, stage 420564) combat simulator
for SW999 E2S1 / Yao Guang E1S1 / Sparxie E0S5 Mushy / Pearl E0S5 Mushy.

All damage formulas match solver/sw999_pompom_check.py (verified to 0.01%-0.06% against
Recording 2026-12-18 180350.mp4). Designed for fast Monte Carlo & speed/rotation search.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from random import Random

E80 = 7535.107
BIG_ATK, BIG_DEF, BIG_HP, BIG_SPD, BIG_CD = 300.0, 240.0, 600.0, 12.0, 0.30

SW, YG, SP, PE = 0, 1, 2, 3
NAMES = ("SW999", "YG", "Sparxie", "Pearl")
ELEMENTS = ("Imaginary", "Physical", "Fire", "Ice")

BOSS_HP = {1: 19_357_998.0, 2: 23_229_598.0}
BOSS_TOUGH = {1: 440.0, 2: 770.0}
ANTIBAC_STACKS = {1: 2, 2: 4}
ANTIBAC_DR = {1: 0.44, 2: 0.22}
POMMY_TRUE = {1: 292_835.0, 2: 174_221.0}
BOSS_SPD = 175.4  # ~57 AV per action (P1 boss acts at 1943 AV = 57 AV elapsed)

# Effective kill HP for Voracity-corrupted Daybreak Squadron adds
ADD_SPECS = {
    1: [("Physical", 2_350_000.0), ("Fire", 2_350_000.0)],
    2: [
        ("Physical", 2_350_000.0),
        ("Fire", 2_350_000.0),
        ("Quantum", 2_050_000.0),
        ("Imaginary", 2_050_000.0),
    ],
}

# Fixed non-speed panel stats from user's account
PANEL_STATS = {
    SW: dict(cr=0.661, cd=2.195, atk=1500.0, err=1.0),
    YG: dict(cr=0.710, cd=0.798, atk=1800.0, err=1.0 + 0.1944 + 0.05),  # ERR rope + Vonwacq (+0.12 w/ Great Fortune)
    SP: dict(cr=0.805, cd=1.641, atk=2055.0, err=1.0),
    PE: dict(cr=0.108, cd=0.558, defense=1531.0, err=1.0 + 0.1944 + 0.05),  # ERR rope + Vonwacq
}
DEFAULT_PANEL_SPD = (181.0, 201.0, 140.0, 178.0)


def def_mult(ignore: float, enemy_lv: int = 90, atk_lv: int = 80) -> float:
    a = 200.0 + 10.0 * atk_lv
    d = 200.0 + 10.0 * enemy_lv
    return a / (a + d * max(0.0, 1.0 - ignore))


def punchline_mult(points: float) -> float:
    return 1.0 + 5.0 * points / (points + 240.0)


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


@dataclass
class Policy:
    """Parameterized decision policy & gear-set choices for fast search over rotations."""
    as_buff: str = "empire"         # "empire" | "magic" | "banana"
    tech_archetype: int = SW        # SW, YG, or SP (who enters combat with Pearl's Technique)
    pearl_ult_target: str = "sw"    # "sw" | "sp" | "sp_unbroken" | "sp_ff" | ...
    pearl_ult_before_sw_ult: bool = False
    # Cavern / Planar set options (accurately models all stat/buff trade-offs!)
    sp_eagle: bool = False          # Sparxie: Eagle (-25% AV on Ult) instead of Magical Girl (-16% CD, -20% Elation DEF ign)
    sp_vonwacq: bool = False        # Sparxie: Vonwacq (-40% opening AV, +5% ERR) instead of Converging Stars (-12% team CD)
    yg_eagle: bool = False          # Yao Guang: Eagle (-25% AV on Ult) instead of Diviner (-18% YG CR, -10% team Elation)
    sw_vonwacq: bool = False        # SW999: Vonwacq (-40% opening AV) instead of Punklorde (-8% Elation, -32% CD)
    hold_sw_ult_p1_antibac: bool = False
    hold_yg_ult_for_break_p1: bool = False
    hold_yg_ult_for_break_p2: bool = False
    hold_pearl_ult_for_sw_god: bool = True
    hold_pearl_ult_for_p2: bool = False
    hold_pearl_ult_p1_broken: bool = False  # Save Pearl's P1 Break Ult for Phase 2!
    sp_skill_max_clicks: int = 20   # max Engagement Farming clicks per Sparxie turn
    sp_min_sp_reserve: int = 0      # SP to keep if not in SW Godmode
    sp_ult_immediate: bool = True
    hold_sp_ult_p1_broken: bool = False  # Save Sparxie's Phase 1 Break Ult for Phase 2!
    hold_sp_ult_p2_ff: bool = False      # Hold Sparxie Ult in Phase 2 until adds' Forcefields drop!
    yg_use_skill_if_zone_low: bool = True
    yg_skill_for_energy: bool = False
    pearl_use_skill_when_no_eba: bool = False
    sw_use_skill: bool = True       # SW outside Godmode: Skill (+5 PL) vs Basic
    sw_ult_before_instant: bool = True
    delay_sw_ult_after_p2_exit: bool = False


class PomPomSim:
    def __init__(
        self,
        panel_spd: tuple[float, float, float, float] = DEFAULT_PANEL_SPD,
        policy: Policy | None = None,
        seed: int = 1,
        *,
        expected_rng: bool = False,
        verbose: bool = False,
        max_av: float = 400.0,
    ):
        self.panel_spd = tuple(float(x) for x in panel_spd)
        self.spd = tuple(x + BIG_SPD for x in self.panel_spd)
        self.policy = policy or Policy()
        self.rng = Random(seed)
        self.expected_rng = expected_rng
        self.verbose = verbose
        self.max_av = max_av

        # Aha Instant SPD (verified exact: 80 + 0.2*s1 + 0.1*s2 + 0.05*s3 + 0.025*s4)
        s_sorted = sorted(self.spd, reverse=True)
        self.aha_spd = 80.0 + (
            0.20 * s_sorted[0] + 0.10 * s_sorted[1] + 0.05 * s_sorted[2] + 0.025 * s_sorted[3]
        )

        # Action gauges (Vonwacq 40% advance -> start at 6000)
        self.gauge = [
            6000.0 if self.policy.sw_vonwacq else 10000.0,
            6000.0,
            6000.0 if self.policy.sp_vonwacq else 10000.0,
            6000.0,
        ]
        self.aha_gauge = 10000.0
        self.boss_gauge = 10000.0
        self.av = 0.0

        # Team resources
        self.sp = 5
        self.thrill = 0
        self.points = 0
        self.punchline_total = 0
        self.pommy = 0
        self.energy = [0.0, 105.0, 80.0, 90.0]  # YG starts 90 + 15 fixed (S1), Sparxie 50% of 160, Pearl 50% of 180
        self.mmr = 0
        self.god = 0
        self.e2_bank = 0
        self.e2_given = 0
        self.city_ready = True
        self.city_basics = 0
        self.box_rate = 1.0
        self.item_weights = [1.0, 1.0, 1.0]
        self.ruinous_sw_ready = False

        # CB tracking (SW/YG/SP expire after 2/3/2 own turns; Pearl persistent cap 50)
        self.cb_layers: list[list[list[int]]] = [[], [], [], []]
        self.pearl_cb = 20  # Pearl Technique
        self.pearl_turn_cb = 0
        self.temp_cb_unit = -1
        self.temp_cb_amt = 0
        self.temp_pl_amt = 0

        # Buffs / debuffs
        self.zone = 3          # YG Technique
        self.fortune = 3       # YG S1 Great Fortune
        self.diviner = False
        self.converging = False
        self.respen = [0, 0, 0, 0]
        self.woe = 0
        self.mushy_stacks = 0  # 0, 1, or 2 (Pearl + Sparxie stack)
        self.mushy_timer = 0
        self.pearl_proc = [False, False, False, False]
        self.learn = 2         # Pearl Technique Deep Learning on tech_archetype
        self.archetype = self.policy.tech_archetype
        self.firewall = self.policy.tech_archetype

        # Extra turn & Instant queues
        self.extras: list[tuple[int, str]] = []  # (unit, "pearl" | "e2")
        self.pending_instants: list[int] = []    # fixed Punchline count (40 for YG E1 Ult)
        self.pending_pommy = 0

        # Encounter state
        self.phase = 1
        self.boss_hp = BOSS_HP[1]
        self.boss_tough = BOSS_TOUGH[1]
        self.stacks = ANTIBAC_STACKS[1]
        self.steam_wash = True
        self.broken = False
        self.duty_prep_used = False
        self.duty_prep_active = False  # P2 Raring to Go (Weakness Protected until boss next turn)
        self.adds: list[Add] = []
        self.cleared = False
        self.p1_clear_av: float | None = None
        self.p2_break_av: float | None = None
        self.log_lines: list[str] = []

        self._spawn_phase(1)

    # ---- helpers ----
    def log(self, msg: str):
        if self.verbose:
            line = f"[AV {2000.0 - self.av:6.1f} | +{self.av:5.1f}] {msg}"
            self.log_lines.append(line)

    def cb(self, unit: int) -> int:
        if unit == PE:
            return self.pearl_cb
        base = sum(amt for amt, _ in self.cb_layers[unit])
        if self.temp_cb_unit == unit:
            base += self.temp_cb_amt
        return base

    def gain_cb(self, unit: int, amt: int, temporary: bool = False):
        if amt <= 0:
            return
        if unit == PE:
            self.pearl_cb = min(50, self.pearl_cb + amt)
            return
        if temporary:
            self.temp_cb_unit = unit
            self.temp_cb_amt += amt
        else:
            dur = 3 if unit == YG else 2
            self.cb_layers[unit].append([amt, dur])

    def gain_mmr(self, amt: int):
        if amt <= 0:
            return
        before = self.mmr
        self.mmr = min(300, self.mmr + amt)
        delta = self.mmr - before
        if self.god > 0 and delta > 0:
            self.e2_bank += delta
            while self.e2_bank >= 120 * (self.e2_given + 1):
                self.e2_given += 1
                self.god += 1
                self.extras.append((SW, "e2"))
                self.log(f"  SW E2 extra turn! (bank={self.e2_bank}, god={self.god})")

    def gain_punchline(self, n: int, temp: bool = False):
        if n <= 0:
            return
        self.points += n
        self.punchline_total += n
        self.pommy += n
        # Verified from video (2:13.5 MMR=100, 4:28 MMR=101): Pearl's temporary +60 PL
        # feeds Alloy Pommy (+60), but does NOT grant SW999 Hidden MMR.
        if temp:
            self.temp_pl_amt += n
        else:
            self.gain_mmr(n)

    def gain_energy(self, unit: int, base: float = 0.0, fixed: float = 0.0):
        if unit == SW:
            return
        cap = 180.0 if unit in (YG, PE) else 160.0
        err = PANEL_STATS[unit]["err"]
        if unit == SP and self.policy.sp_vonwacq:
            err += 0.05
        if unit == YG and self.fortune > 0:
            err += 0.12
        self.energy[unit] = min(cap, self.energy[unit] + base * err + fixed)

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
        self.adds = [Add(elem, hp, hp) for elem, hp in ADD_SPECS[phase]]
        self.log(f"=== PHASE {phase} START (Boss HP {self.boss_hp:,.0f}, Tough {self.boss_tough:.0f}) ===")

    def boss_weakness_protected(self) -> bool:
        if any(a.ff and not a.dead for a in self.adds):
            return True
        if self.duty_prep_active:
            return True
        return False

    def boss_immune(self, elem: str) -> bool:
        return any(a.ff and not a.dead and a.elem == elem for a in self.adds)

    def live_targets(self) -> list[str | Add]:
        res: list[str | Add] = []
        if self.boss_hp > 0:
            res.append("boss")
        for a in self.adds:
            if not a.dead:
                res.append(a)
        return res

    # ---- combat stats ----
    def elation_stat(self, unit: int) -> float:
        magic = 0.60 if self.policy.as_buff == "magic" else 0.0
        div = 0.10 if (self.diviner and not self.policy.yg_eagle) else 0.0
        yg_direct = 0.10 + 0.30 + min(200, math.floor(self.spd[YG] - 120.0)) * 0.01 + div + magic
        if unit == YG:
            return yg_direct * (1.20 if self.zone > 0 else 1.0)
        zone_share = 0.20 * yg_direct if self.zone > 0 else 0.0
        if unit == SW:
            punk = 0.0 if self.policy.sw_vonwacq else 0.08
            own = 0.10 + punk + (0.50 + min(100, math.floor(self.spd[SW] - 160.0)) * 0.02 if self.spd[SW] >= 160 else 0.0)
        elif unit == SP:
            sp_atk = PANEL_STATS[SP]["atk"] + BIG_ATK
            own = 0.28 + 0.20 + min(0.80, math.floor((sp_atk - 2000.0) / 100.0) * 0.05)
        else:  # PE
            pe_def = PANEL_STATS[PE]["defense"] + BIG_DEF
            own = 0.10 + 0.20 + (0.32 + min(36, math.floor((pe_def - 2400.0) / 100.0)) * 0.03 if pe_def >= 2400 else 0.0)
        return own + div + magic + zone_share

    def crit_stats(self, unit: int) -> tuple[float, float]:
        cr = PANEL_STATS[unit]["cr"] + (0.10 if self.fortune > 0 else 0.0)
        cd = PANEL_STATS[unit]["cd"] + BIG_CD + (0.30 if self.fortune > 0 else 0.0)
        cd += min(0.80, 0.08 * self.points)  # Sparxie A6
        if self.converging and not self.policy.sp_vonwacq:
            cd += 0.12
        if unit == SW:
            if not self.policy.sw_vonwacq:
                cd += 0.32  # Punklorde 2-pc (Elation always >= 80%)
            used = min(self.mmr, max(0, math.ceil((1.0 - cr) / 0.004 - 1e-9)))
            cr = min(1.0, cr + 0.004 * used)
            cd += 0.008 * (self.mmr - used)
        elif unit == YG:
            if not self.policy.yg_eagle:
                cr += 0.18 if self.panel_spd[YG] >= 160 else (0.10 if self.panel_spd[YG] >= 120 else 0.0)
            cd += 0.60  # Poised and Sated
        elif unit == SP and self.policy.sp_eagle:
            cd -= 0.16  # gave up Magical Girl 2-pc (+16% CD) for Eagle 4-pc
        return min(1.0, cr), cd

    def _roll_crit_mult(self, unit: int) -> float:
        cr, cd = self.crit_stats(unit)
        if cr >= 1.0:
            return 1.0 + cd
        if self.expected_rng:
            return 1.0 + cr * cd
        return (1.0 + cd) if self.rng.random() < cr else 1.0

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
        el = ELEMENTS[unit] if elem is None else elem
        if target == "boss":
            if self.boss_hp <= 0 or self.boss_immune(el):
                return 0.0
            res = 0.0 if el in ("Physical", "Fire", "Quantum", "Imaginary") else 0.60
            dr = 1.0 - (1.0 - (0.50 if not self.broken else 0.0)) * (1.0 - ANTIBAC_DR[self.phase] * self.stacks)
            vuln = (0.16 if self.woe > 0 else 0.0) + (0.20 if self.god > 0 else 0.0) + (1.00 if self.broken else 0.0)
            # Verified Phase 2 unbroken boss uses 1.0x toughness after Steam Wash; P1 unbroken uses 0.9x
            tough_mult = 1.0 if (self.broken or (self.phase == 2 and not self.steam_wash)) else 0.9
        else:
            assert isinstance(target, Add)
            if target.dead or (target.ff and target.elem == el):
                return 0.0
            res = (0.80 if target.elem == el else 0.0) - (0.60 if target.disheartened and target.elem == el else 0.0)
            dr = 0.75 if target.ff else 0.0
            vuln = (0.16 if self.woe > 0 else 0.0) + (0.20 if self.god > 0 else 0.0) + (0.30 if target.disheartened else 0.0)
            tough_mult = 0.9

        res_pen = 0.20 if self.respen[su] > 0 else 0.0
        crit_m = self._roll_crit_mult(su)

        if kind == "elation":
            vuln += 0.15 + (0.10 * self.mushy_stacks if self.mushy_timer > 0 else 0.0)
            def_ign = 0.20  # YG E1
            if su == SW or (su == SP and not self.policy.sp_eagle):
                def_ign += 0.10 + min(10, self.punchline_total // 5) * 0.01  # Magical Girl 4pc
            if su == SW:
                def_ign += 0.20  # Cosmic City S1
            pts = self.cb(su) if points is None else points
            el_val = self.elation_stat(su)
            dmg = (
                E80 * coef * original * crit_m * (1.0 + el_val) * punchline_mult(pts)
                * (1.0 + merry) * def_mult(def_ign) * (1.0 - (res - res_pen))
                * (1.0 + vuln) * (1.0 - dr) * tough_mult
            )
        else:
            if is_skill:
                vuln += 0.25  # Ruinous Embers BPSkill vuln
            dmg_boost = 0.50 if (self.policy.as_buff == "banana" and (is_skill or is_ult)) else 0.0
            base_stat = (PANEL_STATS[su]["defense"] + BIG_DEF) if su == PE else (PANEL_STATS[su]["atk"] + BIG_ATK)
            dmg = (
                base_stat * coef * original * crit_m * (1.0 + dmg_boost)
                * def_mult(0.0) * (1.0 - (res - res_pen)) * (1.0 + vuln) * (1.0 - dr) * tough_mult
            )

        self._apply_dmg(target, dmg, tough_dmg=tough_dmg if (target == "boss" and el in ("Physical", "Fire", "Quantum", "Imaginary")) else 0.0)
        return dmg

    def _apply_dmg(self, target: str | Add, dmg: float, tough_dmg: float = 0.0, bypass_wp: bool = False):
        if target == "boss":
            if self.boss_hp <= 0:
                return
            self.boss_hp = max(0.0, self.boss_hp - dmg)
            if tough_dmg > 0 and not self.broken and (bypass_wp or not self.boss_weakness_protected()):
                self.boss_tough = max(0.0, self.boss_tough - tough_dmg)
                if self.boss_tough <= 1e-6:
                    self._break_boss()
            # Trigger P2 Duty Prep once after Steam Wash ends & boss < 50% HP while unbroken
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
                self.log(f"  Boss triggers Duty Prep in Progress (Weakness Protected until next boss turn; Tough={self.boss_tough:.0f})")
        else:
            assert isinstance(target, Add)
            if target.dead:
                return
            target.hp = max(0.0, target.hp - dmg)
            if target.hp <= 0.0:
                target.dead = True
                target.ff = False
                self.converging = True
                self.pending_pommy += 1
                self.log(f"  {target.elem} add defeated -> Pommy free EB! (Converging Stars ON)")

    def _break_boss(self):
        self.broken = True
        self.duty_prep_active = False
        self.boss_gauge = 150.0 * BOSS_SPD  # AS Break delay: 150 AV
        # Ruinous Embers: activates every ally's Ultimate! (Verified at 2:02->2:13.5: SW MMR filled to 60)
        self.energy[YG] = 180.0
        self.energy[SP] = 160.0
        self.energy[PE] = 180.0
        if self.mmr < 60:
            self.mmr = 60
        self.ruinous_sw_ready = True
        if self.phase == 2 and self.p2_break_av is None:
            self.p2_break_av = self.av
        self.log(f"  *** BOSS WEAKNESS BROKEN (Phase {self.phase})! Ruinous Embers: all Ults ready! ***")

    def _tally_adds(self, targets: list[str | Add], elation_atk: bool):
        inc = 2 if elation_atk else 1
        for t in targets:
            if isinstance(t, Add) and not t.dead and t.ff:
                t.tally += inc
                if t.tally >= 16:
                    t.ff = False
                    t.disheartened = True
                    t.hp = max(1.0, t.hp - 0.30 * t.max_hp)
                    self.log(f"  {t.elem} add Forcefield broken (-30% HP, Disheartened +30% vuln)")

    def _post_attack_procs(self, unit: int, hit_targets: list[str | Add], spent_sp: bool = False):
        # Pearl Elation Skill proc (+40% Elation DMG on next attack)
        if self.pearl_proc[unit] and hit_targets:
            self.pearl_proc[unit] = False
            pts = self.cb(unit)
            if pts > 0:
                for t in hit_targets:
                    self._deal_hit(unit, t, 0.40, kind="elation", points=pts)
        # Yao Guang Great Boon (20% Elation DMG to 1 random hit target; x2 if attack spent SP)
        yg_cb = self.cb(YG)
        if yg_cb > 0 and hit_targets:
            n_boon = 2 if spent_sp else 1
            for _ in range(n_boon):
                live = [t for t in hit_targets if (self.boss_hp > 0 if t == "boss" else not t.dead)]
                if not live:
                    break
                tgt = live[0] if self.expected_rng else self.rng.choice(live)
                # Great Boon uses max(attacker Elation, YG Elation), YG's CB, attacker's Type/CR/CD
                self._deal_hit(unit, tgt, 0.20, kind="elation", points=yg_cb, stat_unit=unit if self.elation_stat(unit) >= self.elation_stat(YG) else YG, elem=ELEMENTS[unit])

    def _resolve_triggers(self):
        # Check Pommy Flash Charge (80 per EB) and add-kill free EBs
        while (self.pommy >= 80 or self.pending_pommy > 0) and self.boss_hp > 0:
            if self.pending_pommy > 0:
                self.pending_pommy -= 1
                reason = "add-kill"
            else:
                self.pommy -= 80
                reason = "80-PL"
            self._pommy_eb(reason)
            if self.boss_hp <= 0:
                break
        # Check phase transition / clear
        if self.boss_hp <= 0:
            if self.phase == 1:
                self.p1_clear_av = self.av
                self.log(f"*** PHASE 1 CLEARED at AV {2000.0 - self.av:.1f} (+{self.av:.1f}) ***")
                self._spawn_phase(2)
            else:
                self.cleared = True
                self.log(f"*** PHASE 2 CLEARED! VICTORY at AV {2000.0 - self.av:.1f} (+{self.av:.1f}) ***")

    def _pommy_eb(self, reason: str):
        if self.boss_hp <= 0:
            return
        self._apply_dmg("boss", POMMY_TRUE[self.phase], tough_dmg=100.0, bypass_wp=True)
        if self.stacks > 0:
            self.stacks -= 1
            self.log(f"  Pommy EB ({reason}): {POMMY_TRUE[self.phase]:,.0f} True, Antibac={self.stacks}, Tough={self.boss_tough:.0f}")
            if self.stacks == 0:
                exit_dmg = math.floor(0.10 * BOSS_HP[self.phase])
                self._apply_dmg("boss", exit_dmg, tough_dmg=0.0)
                self.steam_wash = False
                self.log(f"  Steam Wash EXITS! {exit_dmg:,.0f} True (Boss HP {self.boss_hp/BOSS_HP[self.phase]*100:.1f}%, Tough {self.boss_tough:.0f})")
        else:
            self.log(f"  Pommy EB ({reason}): {POMMY_TRUE[self.phase]:,.0f} True (Boss HP {self.boss_hp/BOSS_HP[self.phase]*100:.1f}%, Tough {self.boss_tough:.0f})")

    # ---- SW999 Top Loot Box & EBA ----
    def _box_weights(self) -> tuple[float, float, float]:
        s, b, n = self.item_weights
        b *= 10.0 if self.sp <= 1 else (0.001 if self.sp >= 5 else (0.1 if self.sp >= 4 else 1.0))
        n *= 10.0 if self.mmr < 60 else (0.001 if self.mmr >= 300 else (0.1 if self.mmr >= 120 else 1.0))
        return s, b, n

    def _top_loot_box(self, embedded: bool = False, fixed_cb: int | None = None):
        live = self.live_targets()
        if not live:
            return
        w = self._box_weights()
        if self.expected_rng:
            # Deterministic expected mode: pick highest-weight item (usually Sword/Bean)
            item = max(range(3), key=lambda i: w[i])
        else:
            r = self.rng.random() * sum(w)
            item = 0 if r < w[0] else (1 if r < w[0] + w[1] else 2)
        self.item_weights = [1.0, 1.0, 1.0]
        self.item_weights[item] = 0.01 * w[item]

        orig = 1.0 + (0.15 * min(2, self.mmr // 60) if embedded else 0.0)
        pts = self.cb(SW) if fixed_cb is None else fixed_cb
        coef = 0.90 / len(live)
        total_dmg = 0.0
        for t in live:
            total_dmg += self._deal_hit(SW, t, coef, kind="elation", points=pts, original=orig, tough_dmg=10.0 if not embedded else 0.0)
        if item == 0 and total_dmg > 0:
            # Big Flipping Sword: 20% True DMG to highest-HP enemy
            live2 = self.live_targets()
            if live2:
                hi = max(live2, key=lambda t: self.boss_hp if t == "boss" else t.hp)
                self._apply_dmg(hi, 0.20 * total_dmg)
        elif item == 1:
            self.sp = min(5, self.sp + 2)
        else:
            self.gain_punchline(3)
        if not embedded:
            self._tally_adds(live, True)
            self._post_attack_procs(SW, live)

    def _sp_trigger_box(self):
        if self.god > 0 and self.cb(SW) > 0:
            proc = (self.box_rate >= 1.0) or (not self.expected_rng and self.rng.random() < self.box_rate)
            if self.expected_rng and self.box_rate < 1.0:
                proc = self.box_rate >= 0.2  # 2nd proc is 20%
            if proc:
                self.box_rate *= 0.2
                self._top_loot_box(embedded=False)
                self._resolve_triggers()

    def _sw_eba(self):
        # 100 bounces (2.40 total) + 3 embedded boxes + Finisher (1.00 split)
        # Toughness: 30 total on boss (if hit)
        orig = 1.0 + 0.15 * min(2, self.mmr // 60)
        pts = self.cb(SW)
        kind = "elation" if pts > 0 else "ordinary"
        self.log(f"SW999 EBA (CB={pts}, MMR={self.mmr}, god={self.god}, targets={len(self.live_targets())})")

        hit_set: list[str | Add] = []
        # Split into 3 segments of bounces + 3 embedded boxes + Finisher
        for seg_idx, n_bounces in enumerate((33, 33, 34)):
            live = self.live_targets()
            if not live:
                break
            hit_set = live
            if self.expected_rng or len(live) == 1:
                # Exact / fast split across living targets
                for t in live:
                    share = n_bounces / len(live)
                    td = (10.0 * share / n_bounces) if t == "boss" else 0.0
                    self._deal_hit(SW, t, 0.024 * share, kind=kind, points=pts, original=orig, tough_dmg=td)
            else:
                # Sample multinomial bounce counts
                counts = [0] * len(live)
                for _ in range(n_bounces):
                    counts[self.rng.randrange(len(live))] += 1
                for idx, cnt in enumerate(counts):
                    if cnt > 0:
                        t = live[idx]
                        td = (10.0 * cnt / n_bounces) if t == "boss" else 0.0
                        self._deal_hit(SW, t, 0.024 * cnt, kind=kind, points=pts, original=orig, tough_dmg=td)
            self._top_loot_box(embedded=True)
            # Re-read orig if Bean increased MMR past 60/120
            orig = 1.0 + 0.15 * min(2, self.mmr // 60)
            self._resolve_triggers()
            if self.cleared:
                return

        live = self.live_targets()
        if live:
            coef = 1.0 / len(live)
            for t in live:
                self._deal_hit(SW, t, coef, kind=kind, points=pts, original=orig)
            self._tally_adds(live, pts > 0)
            self._post_attack_procs(SW, live)
            self._resolve_triggers()

        self.god -= 1
        if not self.city_ready:
            self.city_basics += 1
            if self.city_basics >= 3:
                self.city_ready = True
                self.city_basics = 0
        if self.god <= 0:
            self.god = 0
            self.mmr = int(0.20 * self.mmr)  # E1 keeps 20% MMR
            self.e2_bank = 0
            self.e2_given = 0

    # ---- Aha Instant ----
    def do_instant(self, fixed: int = 0):
        n = fixed if fixed > 0 else self.points
        if fixed == 0:
            self.points = 0
            self.aha_gauge = 10000.0
        self.log(f">>> AHA INSTANT ({'fixed ' if fixed else 'natural '}PL={n}) <<<")

        # 1. Pearl Elation Skill: +40% next-attack proc + Mushy (+10% Elation vuln)
        self.pearl_proc = [True, True, True, True]
        self.mushy_stacks = max(self.mushy_stacks, 1)
        self.mushy_timer = 2
        self.gain_energy(PE, 5.0)

        # 2. Yao Guang Elation Skill: Diviner (+10% Elation) + Woe (+16% vuln) + 100% AoE + 5x20% bounce + 1 SP
        self.diviner = True
        self.woe = 3
        live = self.live_targets()
        if live:
            for t in live:
                self._deal_hit(YG, t, 1.00, kind="elation", points=n, tough_dmg=15.0)
            for _ in range(5):
                lv = self.live_targets()
                if not lv:
                    break
                tgt = lv[0] if self.expected_rng else self.rng.choice(lv)
                self._deal_hit(YG, tgt, 0.20, kind="elation", points=n, tough_dmg=5.0)
            self._tally_adds(live, True)
            self._post_attack_procs(YG, live)
        self.sp = min(5, self.sp + 1)
        self.gain_energy(YG, 5.0)
        self._resolve_triggers()
        if self.cleared:
            return

        # 3. Sparxie Elation Skill: Mushy stack #2 (+20% total) + 50% AoE + 20x25% bounce + 2 Thrill
        self.mushy_stacks = 2
        self.mushy_timer = 2
        live = self.live_targets()
        if live:
            for t in live:
                self._deal_hit(SP, t, 0.50, kind="elation", points=n, tough_dmg=10.0)
            for _ in range(20):
                lv = self.live_targets()
                if not lv:
                    break
                tgt = lv[0] if self.expected_rng else self.rng.choice(lv)
                self._deal_hit(SP, tgt, 0.25, kind="elation", points=n, tough_dmg=1.5)
            self._tally_adds(live, True)
            self._post_attack_procs(SP, live)
        self.thrill += 2
        self.gain_energy(SP, 5.0)
        self._resolve_triggers()
        if self.cleared:
            return

        # 4. SW999 Elation Skill: Empire of Wealth (+10 PL/+10 MMR pre-hit, +20% Merrymake!)
        merry = 0.0
        if self.policy.as_buff == "empire":
            self.gain_punchline(10)
            merry = 0.20
        if self.god > 0:
            # Honkai-DMG Demo: 6 x 90% random Imaginary Elation DMG + resets box_rate
            live = self.live_targets()
            for _ in range(6):
                lv = self.live_targets()
                if not lv:
                    break
                tgt = lv[0] if self.expected_rng else self.rng.choice(lv)
                self._deal_hit(SW, tgt, 0.90, kind="elation", points=n, merry=merry, tough_dmg=5.0)
            if live:
                self._tally_adds(live, True)
                self._post_attack_procs(SW, live)
            self.box_rate = 1.0
        else:
            self.gain_mmr(15)
        # True Ending Unlocked (+20 at >=20 PL, +40 at >=40 PL) applies after hit (verified at 5:52!)
        self.gain_mmr((20 if n >= 20 else 0) + (20 if n >= 40 else 0))

        # All Elation characters gain CB equal to n
        for u in (SW, YG, SP, PE):
            self.gain_cb(u, n)
        if fixed == 0:
            self.gain_punchline(4)  # 1 per Elation character after natural Instant
        self._resolve_triggers()

    # ---- Ultimates ----
    def can_ult(self, unit: int) -> bool:
        if unit == SW:
            return self.god == 0 and (self.mmr >= 60 or self.ruinous_sw_ready)
        if unit == YG:
            return self.energy[YG] >= 180.0 - 1e-6
        if unit == SP:
            return self.energy[SP] >= 160.0 - 1e-6
        return self.energy[PE] >= 180.0 - 1e-6

    def cast_ult(self, unit: int, pearl_target: int = SW):
        if unit == SW:
            self.ruinous_sw_ready = False
            self.god = 3
            self.box_rate = 1.0
            # E2: extend buffs on SW by 1 turn
            if self.respen[SW] > 0:
                self.respen[SW] += 1
            for layer in self.cb_layers[SW]:
                layer[1] += 1
            self.e2_bank = self.mmr
            self.e2_given = 0
            self.gain_mmr(20)  # Secret Level Maxed
            if self.city_ready:
                self.city_ready = False
                self.gain_punchline(20)
            if self.policy.as_buff == "banana":
                self.gain_punchline(10)
            self.gauge[SW] = 0.0  # 100% advance
            if self.firewall == SW:
                self.gain_energy(PE, fixed=90.0)
                self.firewall = -1
            self.log(f"ULT SW999 (God Mode ON! MMR={self.mmr}, PL={self.points}, god={self.god})")
        elif unit == YG:
            self.fortune = 3
            self.energy[YG] = 0.0
            self.gain_energy(YG, 5.0)
            self.respen = [3, 3, 3, 3]
            self.gain_punchline(5 + (10 if self.policy.as_buff == "banana" else 0))
            if self.firewall == YG:
                self.gain_energy(PE, fixed=90.0)
                self.firewall = -1
            if self.policy.yg_eagle:
                self.gauge[YG] = max(0.0, self.gauge[YG] - 2500.0)  # Eagle 4pc 25% advance
            self.log(f"ULT Yao Guang (RES PEN 3t, fixed 40-PL Instant queued, PL={self.points})")
            self.pending_instants.append(40)  # E1: fixed 40 Punchline
        elif unit == SP:
            self.energy[SP] = 0.0
            self.gain_energy(SP, 5.0)
            self.gain_punchline(10 + (10 if self.policy.as_buff == "banana" else 0))  # 2 base + 8 A4
            self.thrill += 4
            if self.policy.sp_eagle:
                self.gauge[SP] = max(0.0, self.gauge[SP] - 2500.0)  # Eagle 4pc 25% advance
            if self.firewall == SP:
                self.gain_energy(PE, fixed=90.0)
                self.firewall = -1
            live = self.live_targets()
            if live:
                atk_coef = 0.60 * self.elation_stat(SP) + 0.50
                pts = self.cb(SP)
                for t in live:
                    self._deal_hit(SP, t, atk_coef, kind="ordinary", is_ult=True, tough_dmg=20.0)
                    if pts > 0:
                        self._deal_hit(SP, t, 0.48, kind="elation", points=pts)
                self._tally_adds(live, pts > 0)
                self._post_attack_procs(SP, live)
            self.log(f"ULT Sparxie (+10 PL, +4 Thrill, PL={self.points})")
        else:  # PE
            self.energy[PE] = 0.0
            self.gain_energy(PE, 5.0)
            self.gain_cb(PE, 20)
            self.archetype = pearl_target
            self.firewall = pearl_target
            self.learn = 3
            self.gauge[PE] = max(0.0, self.gauge[PE] - 2500.0)  # Eagle 4pc 25% advance
            if self.policy.as_buff == "banana":
                self.gain_punchline(10)
            self.extras.append((pearl_target, "pearl"))
            self.log(f"ULT Pearl -> {NAMES[pearl_target]} (extra turn +30 CB +60 PL, Eagle -25%)")
        self._resolve_triggers()

    def _try_ults(self, before_instant: bool = False):
        p = self.policy
        changed = True
        while changed and not self.cleared:
            changed = False
            # Optional Pearl Ult BEFORE SW999 Ult (queues Pearl's extra turn ahead of SW999's E2 extra turn!)
            if p.pearl_ult_before_sw_ult and self.can_ult(PE) and self.can_ult(SW):
                pre_tgt = SP if p.pearl_ult_target.startswith("sp") else SW
                self.cast_ult(PE, pre_tgt)
                changed = True
                continue
            # SW999 Ult
            if self.can_ult(SW):
                skip = False
                if p.hold_sw_ult_p1_antibac and self.phase == 1 and self.stacks > 0 and not before_instant:
                    skip = True
                if p.delay_sw_ult_after_p2_exit and self.phase == 2 and self.stacks > 0 and not before_instant:
                    skip = True
                if before_instant and not p.sw_ult_before_instant:
                    skip = True
                if not skip:
                    self.cast_ult(SW)
                    changed = True
                    continue
            # Sparxie Ult
            if self.can_ult(SP) and p.sp_ult_immediate:
                skip_sp = False
                if p.hold_sp_ult_p1_broken and self.phase == 1 and self.broken:
                    skip_sp = True
                if p.hold_sp_ult_p2_ff and self.phase == 2 and any(a.ff and not a.dead for a in self.adds):
                    skip_sp = True
                if not skip_sp:
                    self.cast_ult(SP)
                    changed = True
                    continue
            # Yao Guang Ult
            if self.can_ult(YG):
                skip_yg = False
                if p.hold_yg_ult_for_break_p1 and self.phase == 1 and not self.broken and self.stacks == 0 and self.boss_tough > 80:
                    skip_yg = True
                if p.hold_yg_ult_for_break_p2 and self.phase == 2 and not self.broken and self.stacks > 0:
                    skip_yg = True
                if not skip_yg:
                    self.cast_ult(YG)
                    changed = True
                    continue
            # Pearl Ult
            if self.can_ult(PE):
                if p.pearl_ult_target == "sp":
                    tgt = SP
                elif p.pearl_ult_target == "sp_unbroken":
                    tgt = SP if (not self.broken and self.god > 0) else SW
                elif p.pearl_ult_target == "sp_ff":
                    tgt = SP if any(a.ff and not a.dead for a in self.adds) else SW
                elif p.pearl_ult_target == "sp_p1":
                    tgt = SP if (self.phase == 1 and not self.broken) else SW
                elif p.pearl_ult_target == "sp_when_sw_god_else_sw":
                    tgt = SP if (self.god > 0 and not self.broken and self.energy[SP] < 160.0) else SW
                elif p.pearl_ult_target == "yg_unbroken":
                    tgt = YG if (not self.broken and self.energy[YG] < 180.0) else SW
                else:
                    tgt = SW
                skip_pe = False
                if p.hold_pearl_ult_for_sw_god and self.god == 0:
                    skip_pe = True
                if p.hold_pearl_ult_for_p2 and self.phase == 1 and self.boss_hp < 0.25 * BOSS_HP[1]:
                    skip_pe = True
                if p.hold_pearl_ult_p1_broken and self.phase == 1 and self.broken:
                    skip_pe = True
                if not skip_pe:
                    self.cast_ult(PE, tgt)
                    changed = True
                    continue

    # ---- Unit turns ----
    def _start_turn(self, unit: int, extra: bool = False, kind: str = ""):
        if not extra:
            if unit == YG:
                self.zone = max(0, self.zone - 1)
            if unit == PE:
                self.pearl_turn_cb = 0
        if self.pearl_turn_cb < 50:
            self.gain_cb(PE, 5)
            self.pearl_turn_cb += 5
        if extra and kind == "pearl":
            self.gain_cb(unit, 30, temporary=True)
            self.gain_punchline(60, temp=True)
            self._resolve_triggers()

    def _end_turn(self, unit: int, extra: bool = False):
        if extra:
            if self.temp_cb_unit == unit:
                self.temp_cb_unit = -1
                self.temp_cb_amt = 0
                self.points = max(0, self.points - self.temp_pl_amt)
                self.temp_pl_amt = 0
            return
        if unit != PE:
            new_layers = []
            for amt, dur in self.cb_layers[unit]:
                if dur > 1:
                    new_layers.append([amt, dur - 1])
            self.cb_layers[unit] = new_layers
        if self.respen[unit] > 0:
            self.respen[unit] -= 1
        if unit == YG and self.fortune > 0:
            self.fortune -= 1

    def _take_turn(self, unit: int, extra: bool = False, kind: str = ""):
        self._start_turn(unit, extra, kind)
        if self.cleared:
            return
        if not extra:
            self.gauge[unit] = 10000.0

        live = self.live_targets()
        if not live:
            self._end_turn(unit, extra)
            return

        if unit == SW:
            if self.god > 0:
                self._sw_eba()
            elif self.policy.sw_use_skill and self.sp > 0:
                self.sp -= 1
                self.gain_punchline(5)
                pts = self.cb(SW)
                for t in live:
                    self._deal_hit(SW, t, 1.60, kind="ordinary", is_skill=True, tough_dmg=10.0)
                    if pts > 0:
                        self._deal_hit(SW, t, 0.40, kind="elation", points=pts)
                self._tally_adds(live, pts > 0)
                self._post_attack_procs(SW, live, spent_sp=True)
                self.log(f"SW999 Skill (+5 PL, SP={self.sp})")
                self._resolve_triggers()
            else:
                self.sp = min(5, self.sp + 1)
                if not self.city_ready:
                    self.city_basics += 1
                    if self.city_basics >= 3:
                        self.city_ready, self.city_basics = True, 0
                tgt = live[0]
                pts = self.cb(SW)
                self._deal_hit(SW, tgt, 1.00, kind="ordinary", tough_dmg=10.0)
                if pts > 0:
                    self._deal_hit(SW, tgt, 0.40, kind="elation", points=pts)
                self._tally_adds([tgt], pts > 0)
                self._post_attack_procs(SW, [tgt])
                self.log(f"SW999 Basic (SP={self.sp})")
                self._resolve_triggers()

        elif unit == YG:
            self.gain_energy(YG, 30.0)
            if self.zone <= 1 and self.sp > 0 and self.policy.yg_use_skill_if_zone_low:
                self.sp -= 1
                self.zone = 3
                self.gain_punchline(3)
                self.log(f"YG Skill (Zone=3, +3 PL, SP={self.sp})")
                self._sp_trigger_box()
            else:
                self.sp = min(5, self.sp + 1)
                self.gain_punchline(3)
                tgt = live[0]
                self._deal_hit(YG, tgt, 0.90, kind="ordinary", tough_dmg=10.0)
                for adj in live[1:3]:
                    self._deal_hit(YG, adj, 0.30, kind="ordinary")
                self._tally_adds(live[:3], False)
                self._post_attack_procs(YG, live[:3])
                self.log(f"YG Basic (+3 PL, E={self.energy[YG]:.0f}, SP={self.sp})")
            self._resolve_triggers()

        elif unit == SP:
            # Sparxie: Engagement Farming (spend Thrill/SP up to max_clicks) then Bloom! Winner Takes All
            clicks = 0
            min_res = 0 if self.god > 0 else self.policy.sp_min_sp_reserve
            while clicks < self.policy.sp_skill_max_clicks and (self.thrill > 0 or self.sp > min_res):
                if self.thrill > 0:
                    self.thrill -= 1
                else:
                    self.sp -= 1
                clicks += 1
                # 50/50 Straight Fire (+2 PL, +2 SP) vs Unreal Banger (+1 PL)
                if self.expected_rng:
                    straight = (clicks % 2 == 1)
                else:
                    straight = self.rng.random() < 0.5
                if straight:
                    self.gain_punchline(2)
                    self.sp = min(5, self.sp + 2)
                else:
                    self.gain_punchline(1)
                # Spending SP/Thrill counts as spending SP -> triggers SW999 Zone Top Loot Box!
                self._sp_trigger_box()
                if self.cleared:
                    break
            if not self.cleared:
                live = self.live_targets()
                if live:
                    pts = self.cb(SP)
                    tgt = live[0]
                    main_atk = 1.0 + 0.20 * clicks
                    adj_atk = 0.50 + 0.10 * clicks
                    self._deal_hit(SP, tgt, main_atk, kind="ordinary", tough_dmg=20.0)
                    if pts > 0:
                        self._deal_hit(SP, tgt, 0.40, kind="elation", points=pts)
                    for adj in live[1:3]:
                        self._deal_hit(SP, adj, adj_atk, kind="ordinary")
                        if pts > 0:
                            self._deal_hit(SP, adj, 0.20, kind="elation", points=pts)
                    if pts > 0 and clicks > 0:
                        blast = live[:3]
                        for _ in range(clicks):
                            lv = [t for t in blast if (self.boss_hp > 0 if t == "boss" else not t.dead)]
                            if not lv:
                                break
                            rt = lv[0] if self.expected_rng else self.rng.choice(lv)
                            self._deal_hit(SP, rt, 0.20, kind="elation", points=pts)
                    self._tally_adds(live[:3], pts > 0)
                    self._post_attack_procs(SP, live[:3], spent_sp=(clicks > 0))
                self.gain_energy(SP, 30.0 if clicks > 0 else 20.0)
                if clicks == 0:
                    self.sp = min(5, self.sp + 1)
                self.log(f"Sparxie turn ({clicks} clicks, SP={self.sp}, Thrill={self.thrill}, E={self.energy[SP]:.0f})")
                self._resolve_triggers()

        else:  # PE
            if self.learn > 0:
                self.learn -= 1
                self.sp = min(5, self.sp + 1)
                self.gain_energy(PE, 30.0)
                pts_pe = self.cb(PE)
                pts_arch = self.cb(self.archetype)
                for t in live:
                    self._deal_hit(PE, t, 1.00, kind="ordinary")
                    if pts_pe > 0:
                        self._deal_hit(PE, t, 0.15, kind="elation", points=pts_pe)
                    if pts_arch > 0:
                        self._deal_hit(PE, t, 0.60, kind="elation", elem="Ice", points=pts_arch, stat_unit=self.archetype)
                self._tally_adds(live, True)
                self._post_attack_procs(PE, live)
                self.log(f"Pearl EBA (learn={self.learn}, E={self.energy[PE]:.0f}, SP={self.sp})")
            elif self.policy.pearl_use_skill_when_no_eba and self.sp > 0:
                self.sp -= 1
                self.gain_energy(PE, 30.0)
                self.gain_cb(PE, 15)
                self.log(f"Pearl Skill (E={self.energy[PE]:.0f}, SP={self.sp})")
                self._sp_trigger_box()
            else:
                self.sp = min(5, self.sp + 1)
                self.gain_energy(PE, 20.0)
                tgt = live[0]
                self._deal_hit(PE, tgt, 0.90, kind="ordinary")
                self._tally_adds([tgt], False)
                self._post_attack_procs(PE, [tgt])
                self.log(f"Pearl Basic (E={self.energy[PE]:.0f}, SP={self.sp})")
            self._resolve_triggers()

        self._end_turn(unit, extra)

    def _boss_turn(self):
        self.boss_gauge = 10000.0
        if self.broken:
            self.broken = False
            self.boss_tough = BOSS_TOUGH[self.phase]
            self.log(f"Boss RECOVERS from Break! (Tough={self.boss_tough:.0f})")
        if self.duty_prep_active:
            self.duty_prep_active = False
            self.log("Boss discharges Duty Prep -> Weakness Protected REMOVED!")
        # Boss AoE hits all allies (+10 Energy to YG/SP/PE, ticks enemy debuffs)
        self.woe = max(0, self.woe - 1)
        if self.mushy_timer > 0:
            self.mushy_timer -= 1
            if self.mushy_timer == 0:
                self.mushy_stacks = 0
        for u in (YG, SP, PE):
            self.gain_energy(u, 10.0)
        if self.phase == 2:
            self.gain_punchline(2)
        self._resolve_triggers()

    def run(self) -> dict:
        # Battle start: 4 Punchline + 20 CB each + YG Tech (+3 PL, +30 E).
        # Funky Munch Bean (99 CB Top Loot Box) ONLY triggers when entering combat on SW999!
        for u in (SW, YG, SP):
            self.gain_cb(u, 20)
        self.gain_punchline(4)
        if self.policy.tech_archetype == SW:
            self._top_loot_box(embedded=False, fixed_cb=99)
        self.gain_punchline(3)  # YG Technique Skill
        self.gain_energy(YG, 30.0)
        self._resolve_triggers()

        steps = 0
        while not self.cleared and self.av <= self.max_av and steps < 400:
            steps += 1
            # 1. Process queued fixed Aha Instants (from YG Ult)
            if self.pending_instants:
                pl = self.pending_instants.pop(0)
                self.do_instant(fixed=pl)
                self._try_ults()
                continue
            # 2. Check Ultimates before extra turns
            self._try_ults()
            if self.cleared or self.pending_instants:
                continue
            # 3. Process queued extra turns (Pearl Ult, SW999 E2)
            if self.extras:
                u, kind = self.extras.pop(0)
                self._take_turn(u, extra=True, kind=kind)
                self._try_ults()
                continue

            # 4. Advance AV to next scheduled event (allies, Aha Instant, boss)
            candidates = [(self.gauge[u] / self.spd[u], "ally", u) for u in range(4)]
            candidates.append((self.aha_gauge / self.aha_spd, "aha", -1))
            candidates.append((self.boss_gauge / BOSS_SPD, "boss", -1))
            # Add turns (only give minor hit energy to party)
            for idx, a in enumerate(self.adds):
                if not a.dead:
                    candidates.append((a.gauge / a.spd, "add", idx))
            dt, etype, eid = min(candidates, key=lambda x: x[0])
            if self.av + dt > self.max_av:
                self.av = self.max_av
                break
            self.av += dt
            for u in range(4):
                self.gauge[u] = max(0.0, self.gauge[u] - dt * self.spd[u])
            self.aha_gauge = max(0.0, self.aha_gauge - dt * self.aha_spd)
            self.boss_gauge = max(0.0, self.boss_gauge - dt * BOSS_SPD)
            for a in self.adds:
                if not a.dead:
                    a.gauge = max(0.0, a.gauge - dt * a.spd)

            if etype == "aha":
                self._try_ults(before_instant=True)
                if not self.cleared:
                    self.do_instant(fixed=0)
            elif etype == "ally":
                self._try_ults()
                if not self.cleared and not self.pending_instants and not self.extras:
                    self._take_turn(eid, extra=False)
            elif etype == "boss":
                self._boss_turn()
            else:
                a = self.adds[eid]
                a.gauge = 10000.0
                # Single-target add hit -> +10 energy to random ally
                tgt = YG if self.expected_rng else self.rng.choice((YG, SP, PE))
                self.gain_energy(tgt, 10.0)

            self._try_ults()

        return dict(
            cleared=self.cleared,
            elapsed_av=round(self.av, 2),
            remaining_av=round(2000.0 - self.av, 2),
            phase=self.phase,
            boss_hp_pct=round(100.0 * self.boss_hp / BOSS_HP[self.phase], 1),
            p1_clear_av=None if self.p1_clear_av is None else round(self.p1_clear_av, 2),
            p2_break_av=None if self.p2_break_av is None else round(self.p2_break_av, 2),
        )


if __name__ == "__main__":
    sim = PomPomSim(DEFAULT_PANEL_SPD, Policy(as_buff="empire"), seed=1, expected_rng=False, verbose=True)
    res = sim.run()
    for line in sim.log_lines:
        print(line)
    print("RESULT:", res)
