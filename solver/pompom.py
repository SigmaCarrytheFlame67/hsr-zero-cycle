"""Deterministic 0.0 AV ledger for 4.7 Apocalyptic Shadow, King Pom-Pom (Difficulty IV), buff "Teaching and Learning Go Banana in Peel"
(MazeBuff 3111096: Skill/Ult DMG +50%, +10 Punchline per Ult). Not Magic Time.

Team: Evanescia E1S1, Yao Guang E1 + Mushy S5, Aha E2 + Mushy S5, Pearl E0 + Mushy S5.
Every action happens at 0.0 AV: techniques, Instants, Ultimates, extra turns, follow-ups, Pommy,
and natural turns only when an action gauge reaches 0 through advances.

Facts marked OBS come from frames of a non-0 AV clear (see POMPOM_0AV.md); KIT from the kit text;
DATA from TurnBasedGameData. Everything in ASSUME is a guess the result depends on.
Crits are treated as certain (every damage dealer is built to >=100% CRIT Rate). Bounces use the
expected split over the enemies still standing; bounce targeting is the run's only RNG.
"""

from __future__ import annotations

import argparse
import json

from damage import hit_damage

MAXHP = 19_357_998            # OBS: floor(19,357,998 x 0.10) = 1,935,799 (phase-1 Steam Wash end)
P2_HP = 1.2                   # OBS: phase-2 Steam Wash end 2,322,959 = floor(1.2 x MAXHP x 0.10)
ADD_HP = {"Quantum": 1_211_000, "Fire": 1_430_000, "Physical": 1_430_000, "Imaginary": 1_211_000}

ASSUME = {
    "antibac_dr": {1: 0.44, 2: 0.22},  # DATA params; per stack, additive
    "forcefield_dr": 0.9,              # adds' "DMG taken reduced" in forcefield; WR shows ~10k Elation hits ("high RES")
    "pommy_true": {1: 292_835, 2: 174_221},  # OBS per Enhanced Basic
    "exit_true": 0.10,                 # OBS: 1,935,799 = 10% Max HP
    "eva_energy_after_instant": 221,   # OBS (WR screenshot: 46% of 480)
    "temp_punchline_feeds_pommy": True,  # OBS: "+60" then Pommy charge completes
    "fox_counts_ruinous_fill": True,   # Ruinous Embers' refill counts as one Energy gain (capped 240)
    "ruinous_eva_energy": 480,         # "activates their Ultimates": Eva filled to max (2 charges)
    "phase2_boss_aoe_punchline": 2,    # OBS "+2"
    "dispersal_hp_loss": 0.30,         # DATA params [0.3, 0.6, 2, 0.3]
    "yg_ult_after_basic_p1": False,    # old hack (YG Ult ahead of Fox); the WR video shows Fox/Pommy resolve first
    "dmg_scale": 1.0,                  # OBS (WR video): pre-break damage matches the formula (Aha Instant 2.75M, boss 99%->96%)
    "broken_scale": 7.5,               # fit: first post-break Eva Ult = 11.08M vs 11,115,260 displayed (replay 1:31)
    "add_hp_scale": 1.5,               # OBS fit: at 1.5 both phase-1 adds survive YG's Instant (video); 1.0 kills them
    # DATA (MonsterSkillConfig 501402408/409): 1 Charge per Punchline gained; Enhanced Basic at 80, consumes 80,
    # overflow carries (several in a row). A Daybreak Squadron kill grants an immediate free Enhanced Basic.
    "eva_energy_scale": 1.0,           # leftover fit knob; ascension Energy closed the gap, so it stays 1.0
    "ascend_eva_energy": 100,          # HYPOTHESIS: on ascension her held CB is re-gained as Party Trick; Talent turns it into
                                       # Energy capped at 100 per instance (x ERR). Fits the WR HUD 139% -> 197% (+139.2)
    "overflow_feeds_fox": True,
    "aha_turn_skill": True,            # OBS: Aha's phase-2 natural turn is her Skill on Evanescia, not an Instant        # does the post-Ult overflow refund count toward Master Fox's 240? (not stated)
    # OBS (WR video): Steam Wash ending is NOT the break. Afterwards the boss's Toughness must still be depleted.
    # Points per post-exit event; break when the phase's threshold is reached. Phase 1: Ult, Ult, Pommy -> break.
    # Phase 2: Pommy, Ult, Pommy, Eva Skill, Pommy -> break.
    "tough_pts": {"eva_ult": 1.0, "eva_skill": 0.5, "pommy": 1.0},
    "tough_need": {1: 3.0, 2: 4.5},
}

EVA, YG, PEARL, AHA = "Eva", "YG", "Pearl", "Aha"
ERR = {EVA: 1.402, YG: 1.244, PEARL: 1.194}           # rope 19.44% + sig 20.8% / Vonwacq 5%
import builds as _b                                     # before-battle builds (user, matches the WR panels)
# In-combat values: before-battle panels + the event buff "Aha's Big Help" (+300 ATK, +12 SPD, +30% CRIT DMG to all).
BASE_CD = {EVA: _b.EVA["crit_dmg"] + _b.PUNKLORDE_CD + _b.BIG_HELP_CD, YG: _b.YG["crit_dmg"] + _b.BIG_HELP_CD,
           AHA: _b.AHA["crit_dmg"] + _b.BIG_HELP_CD}
EVA_ATK, EVA_PHYS = _b.eva_atk(), 0.0                  # her orb and boots are ATK% (user): no Physical DMG%
SPD = {w: _b.BUILDS[n]["spd"] + _b.BIG_HELP_SPD
       for w, n in ((EVA, "Evanescia"), (AHA, "Aha"), (YG, "Yao Guang"), (PEARL, "Pearl"))}
YG_EL = 0.10 + 0.30 + min(200, SPD[YG] - 120) * 0.01 + 0.20   # own Elation (trace, SPD trace, Mushy)
AHA_EL = (1.50 if SPD[AHA] >= 150 else 1.20 if SPD[AHA] >= 125 else 0) + 0.20  # SPD trace, Mushy


class Sim:
    def __init__(self, a=ASSUME, verbose=True):
        self.a, self.v = a, verbose
        self.log, self.phase = [], 1
        self.boss = MAXHP
        self.in_ult = False
        self.adds = {}
        self.stacks = 0
        self.broken = False
        self.exited = False           # Steam Wash over; Toughness now takes damage
        self.tough = 0.0
        self.pool = 0                 # team Punchline
        self.pommy = 0                # Pommy charge
        self.energy = {EVA: 0.0, YG: 90.0, PEARL: 90.0}
        self.wish = 5                 # Aha E1
        self.cb = {EVA: 0.0, YG: 0.0, PEARL: 20.0, AHA: 0.0}
        self.fox_acc = 0.0
        self.gauge = {EVA: 1.0, AHA: 0.60, YG: 0.60, PEARL: 1.0}  # OBS: Aha's first turn lands at the phase-2 start -> 40% (Vonwacq) only
        self.firewall = True          # Pearl trace: Archetype's next Ult gives Pearl 90
        self.archetype = EVA          # Pearl's technique
        self.dream_target = None
        self.ult_log = []
        self.ascend = False
        self.party = 0.0              # Eva Party Trick
        self.overflow = 0.0           # KIT (ascended): Energy past 480 banks up to 240; refunded after her Ult
        self.buff = dict(woe=False, mushy=False, sig=False, fox=False, keel=True,
                         aha40=False, dream=False, diviner=False, respen=False)
        self.threshold_used = False
        self.pearl_proc = set()
        self.hold_fox = False         # Ult inserted before pending Fox / natural turns resolve
        self.dmg = {}
        self.attacks_on_adds = 0

    # ---------- bookkeeping ----------
    def say(self, *x):
        line = " ".join(str(i) for i in x)
        self.log.append(line)
        if self.v:
            print(line)

    def enemies(self):
        if self.phase == 2 and self.boss <= 0:
            return []                          # Apocalyptic Shadow: the boss's death ends the fight
        return (["boss"] if self.boss > 0 else []) + [k for k, h in self.adds.items() if h["hp"] > 0]

    def punch(self, n, temp=False):
        if n <= 0:
            return
        self.pool += n
        if self.ascend:
            pass  # Punchline counted as Bliss; still feeds Pommy (ASSUME)
        if not temp or self.a["temp_punchline_feeds_pommy"]:
            self.pommy += n
        if self.pool >= 40 and not self.threshold_used:
            self.threshold_used = True
            self.buff["aha40"] = True
            self.wish += 1
            self.say(f"    Punchline reached 40: Aha Wishpower {self.wish}/8, team CRIT DMG +40%")

    def gain_cb(self, who, n, couple=True):
        if n <= 0:
            return
        self.cb[who] += n
        if who == EVA:
            if self.ascend:
                self.party += n
            if couple:
                self.gain_energy(EVA, min(n, 100), couple=False)
        elif who in (YG, PEARL):                 # Watch All Revels: lower Participant IDs
            self.gain_cb(EVA, 0.5 * n)

    def gain_energy(self, who, n, couple=True, fixed=False):
        if who == AHA or n <= 0:
            return
        amt = n if fixed else n * ERR[who]
        if who == EVA:
            amt *= self.a["eva_energy_scale"]
        cap = 480 if who == EVA else 180
        if who == EVA and self.ascend:
            spill = max(0.0, self.energy[EVA] + amt - cap)
            self.overflow = min(240.0, self.overflow + spill)
        self.energy[who] = min(cap, self.energy[who] + amt)
        if who == EVA:
            self.fox_acc += min(amt, 240)
            if couple:
                self.gain_cb(EVA, min(amt, 100), couple=False)

    # ---------- damage ----------
    def _hit(self, who, target, coef, kind="elation", element="Physical", points=0, skill=False, tag=""):
        if target == "boss":
            immune = {e for e, h in self.adds.items() if h["ff"] and h["hp"] > 0}
            if element in immune or (self.phase == 2 and element in ("Quantum", "Imaginary") and immune):
                return 0.0
            res, dr = 0.0, self.a["antibac_dr"][self.phase] * self.stacks
        else:
            h = self.adds[target]
            if h["hp"] <= 0 or element == target:
                return 0.0
            res = 0.0 - (0.6 if h["disp"] else 0.0)
            dr = self.a["forcefield_dr"] if h["ff"] else 0.0
        cd = BASE_CD.get(who, 0.5) + 0.10 * self.buff["keel"] + 0.40 * self.buff["aha40"] + 0.12 * self.buff["dream"]
        vul = 0.16 * self.buff["woe"] + 0.15 * self.buff["sig"] + 0.12 * self.buff["fox"]
        if target != "boss" and self.adds[target]["disp"]:
            vul += 0.30
        respen = 0.20 * self.buff["respen"] + (0.20 if who == EVA else 0.0)
        team_el = 0.20 * (YG_EL + 0.10) + 0.10 * self.buff["diviner"]   # YG zone; Diviner (no Magic Time)
        if kind == "elation":
            vul += 0.10 * self.buff["mushy"] + 0.15            # Ruinous Embers: Elation DMG taken
            own = {EVA: 0.26 + 0.2 * cd, YG: YG_EL, AHA: AHA_EL}.get(who, 0.0)
            own += 0.16 if self.dream_target == who else 0.0
            ign = 0.20 + (0.30 if who == AHA and self.ascend else 0) + (0.24 if who == EVA and self.ascend else 0)
            d = hit_damage(coef, kind="elation", enemy_level=90, crit=True, crit_dmg=cd, def_ignore=min(ign, 1),
                           resistance=res, res_pen=respen, vulnerability=vul, broken=self.broken,
                           reduction=min(dr, 1), elation=own + team_el, punchline=points, merrymake=0.15)
        else:
            vul += 0.25 if skill else 0.0                       # Ruinous Embers: Skill DMG taken
            go_banana = _b.GO_BANANA_DMG if (skill or self.in_ult) else 0.0  # Skill/Ult hits only
            d = hit_damage(coef * EVA_ATK, enemy_level=90, crit=True, crit_dmg=cd, dmg_bonus=EVA_PHYS + go_banana,
                           resistance=res, res_pen=respen, vulnerability=vul, broken=self.broken,
                           reduction=min(dr, 1), def_ignore=0.24 if self.ascend else 0)
        if who in self.pearl_proc and kind == "elation" and tag.endswith("main"):
            pass
        d *= self.a["dmg_scale"] * (self.a["broken_scale"] if self.broken and target == "boss" else 1.0)
        self.deal(target, d, f"{who}:{tag}")
        return d

    def deal(self, target, d, tag, true=False):
        if d <= 0:
            return
        self.dmg[tag] = self.dmg.get(tag, 0) + d
        if target == "boss":
            self.boss -= d
        else:
            self.adds[target]["hp"] -= d

    def attack(self, who, parts, elation_attack, element="Physical", skill_points=False, tally=True):
        """parts: list of (coef, kind, scope, points, skill) where scope is 'all', 'main', or ('bounce', n)."""
        before = {k: h["hp"] > 0 for k, h in self.adds.items()}
        tot = 0.0
        for coef, kind, scope, pts, skill in parts:
            alive = self.enemies()
            if not alive:
                break
            if scope == "all":
                for t in alive:
                    tot += self._hit(who, t, coef, kind, element, pts, skill, tag=f"{kind}")
            elif scope == "main":
                tot += self._hit(who, "boss" if "boss" in alive else alive[0], coef, kind, element, pts, skill, "main")
            elif scope == "adj":
                for t in alive:
                    if t != "boss":
                        tot += self._hit(who, t, coef, kind, element, pts, skill, "adj")
            else:
                n = scope[1]
                for t in alive:
                    tot += self._hit(who, t, coef * n / len(alive), kind, element, pts, skill, "bounce")
        if who in self.pearl_proc:                                   # Pearl's Elation Skill: +40% on next attack
            self.pearl_proc.discard(who)
            for t in self.enemies():
                tot += self._hit(who, t, 0.40, "elation", element, self.cb.get(who, 0), tag="pearl")
        if self.cb[YG] > 0 and who != PEARL:                          # Great Boon
            for _ in range(2 if skill_points else 1):
                alive = self.enemies()
                for t in alive:
                    tot += self._hit(YG, t, 0.20 * (1.4 if self.ascend else 1) / len(alive), "elation", element,
                                     self.cb[YG], tag="boon")
        for k, h in self.adds.items():                                # Daybreak tally
            if tally and before.get(k) and h["ff"]:
                h["tally"] += 2 if elation_attack else 1
                if h["tally"] >= 16:
                    h["ff"], h["disp"] = False, True
                    h["hp"] -= ADD_HP[k] * self.a["add_hp_scale"] * self.a["dispersal_hp_loss"]
                    self.say(f"    {k} add: forcefield down (Dispersal, -30% HP)")
        self.after_damage()
        return tot

    # ---------- triggers ----------
    def after_damage(self):
        for k, h in self.adds.items():
            if h["hp"] <= 0 and not h["dead"]:
                h["dead"] = True
                self.say(f"    {k} add killed -> Pommy free extra turn (Enhanced Basic)")
                self.pommy_eb()
        while self.pommy >= 80:
            self.pommy -= 80
            self.pommy_eb()
        if self.boss <= 0 and self.phase == 1:
            self.phase2()
        if self.hold_fox:
            return
        while self.fox_acc >= 240 and self.enemies():
            self.fox_acc -= 240
            self.fox()
        # natural turns are explicit route steps ("Aha turn", "Eva turn"): Ults can be inserted before them

    def pommy_eb(self):
        if self.boss <= 0:
            return
        self.deal("boss", self.a["pommy_true"][self.phase], "Pommy")
        if self.stacks > 0:
            self.stacks -= 1
            self.say(f"    Pommy Enhanced Basic: {self.a['pommy_true'][self.phase]:,} True, Antibac {self.stacks} left")
            if self.stacks == 0:
                self.deal("boss", int(self.a["exit_true"] * self.mhp()), "Steam Wash exit")
                self.say(f"    Steam Wash ends: {int(self.a['exit_true'] * self.mhp()):,} True (boss not broken yet)")
                self.exited = True
        else:
            self.say(f"    Pommy Enhanced Basic: {self.a['pommy_true'][self.phase]:,} True")
            self.toughness("pommy")

    def toughness(self, kind):
        if not self.exited or self.broken or self.boss <= 0:
            return
        self.tough += self.a["tough_pts"][kind]
        if self.tough >= self.a["tough_need"][self.phase] - 1e-9:
            self.broken = True
            self.say(f"    Boss Weakness Broken ({kind}) -> Ruinous Embers: every Ult ready")
            self.ruinous()

    def ruinous(self):
        fill = self.a["ruinous_eva_energy"] - self.energy[EVA]
        self.energy[EVA] = max(self.energy[EVA], self.a["ruinous_eva_energy"])
        if self.a["fox_counts_ruinous_fill"] and fill > 0:
            self.fox_acc += min(fill, 240)
        self.energy[YG] = self.energy[PEARL] = 180
        self.wish = max(self.wish, 8)

    def fox(self):
        self.say("  Master Fox follow-up (+E1 Elation Skill)")
        self.buff["fox"] = True
        self.attack(EVA, [(1.0, "ordinary", "all", 0, False), (0.25, "elation", "all", self.cb[EVA], False)], True,
                    tally=False)                              # OBS: Fox + its Elation Skill add +2 together
        self.gain_energy(EVA, 10)
        self.elation_skill_eva(standalone=True)

    # ---------- abilities ----------
    def elation_skill_eva(self, points=None, standalone=False):
        self.buff["sig"] = True
        pts = self.cb[EVA] if points is None else points
        self.attack(EVA, [(1.10, "elation", "all", pts, False)], True)
        self.gain_cb(EVA, 15)
        self.gain_energy(EVA, 5)

    def instant(self, n, label):
        self.say(f"  Aha Instant ({label}, {n} Punchline)")
        self.pearl_proc = {EVA, YG, AHA}                              # Pearl first
        self.gain_energy(PEARL, 5)
        self.buff["mushy"] = True
        mark = sum(self.dmg.values())
        self.buff["woe"], self.buff["diviner"] = True, True           # YG
        self.attack(YG, [(1.0, "elation", "all", n, False), (1.0, "elation", ("bounce", 5), n, False)], True)
        self.gain_energy(YG, 5)
        self.elation_skill_eva(points=n)                              # Evanescia
        self.attack(AHA, [(0.60, "elation", "all", n, False)], True, element="Quantum")
        nontrue = sum(self.dmg.values()) - mark
        for t in self.enemies():
            self.deal(t, 0.20 * nontrue / len(self.enemies()), "Aha:true")
        self.wish += 1
        for w in (YG, PEARL, AHA, EVA):
            self.gain_cb(w, n)
        self.after_damage()

    def eva_skill(self, label):
        self.say(f"  Evanescia Skill ({label})")
        self.attack(EVA, [(3.0, "ordinary", "main", 0, True), (1.5, "ordinary", "adj", 0, True),
                          (0.16, "elation", "all", self.cb[EVA], False)], True, skill_points=True)
        self.punch(10)
        self.gain_energy(EVA, 30)
        self.toughness("eva_skill")

    def eva_extra_turn(self, label):
        self.say(f"  Evanescia extra turn ({label}): +30 CB, +60 Punchline")
        self.gain_cb(PEARL, 5)
        self.gain_cb(EVA, 30)
        self.punch(60, temp=True)
        self.eva_skill("in extra turn")
        self.pool = max(0, self.pool - 54)                            # 60 removed, 10% kept
        self.cb[EVA] = max(0, self.cb[EVA] - 27)

    def eva_ult(self):
        hp0, ph = self.boss, self.phase
        self._eva_ult()
        self.ult_log.append((EVA, ph, self.broken if self.phase == ph else True, hp0 - max(self.boss, 0) if self.phase == ph else hp0))

    def _eva_ult(self):
        assert self.energy[EVA] >= 240, f"Eva Ult needs 240, has {self.energy[EVA]:.0f}"
        self.energy[EVA] -= 240
        if self.ascend and self.overflow > 0:                         # KIT: refund the bank, no CB gain
            back, self.overflow = self.overflow, 0.0
            self.energy[EVA] = min(480, self.energy[EVA] + back)
            if self.a["overflow_feeds_fox"]:
                self.fox_acc += min(back, 240)
            self.say(f"    Overflow bank refunded: +{back:.0f} Energy ({self.energy[EVA]:.0f})")
        n = len(self.enemies())
        bounces = 5 + {1: 4, 2: 2}.get(n, 1)
        mult = 1.0
        if self.ascend and self.party >= 480:
            mult, self.party = 2.5, self.party - 480                  # Aha E2: +150% per 480 Party Trick
        self.say(f"  Evanescia Ult ({bounces} bounces, x{mult} multiplier, Energy left {self.energy[EVA]:.0f})")
        self.punch(_b.GO_BANANA_PUNCHLINE)                            # stage buff: +10 Punchline per Ult
        self.in_ult = True
        self.attack(EVA, [(1.6 * mult, "ordinary", "all", 0, False), (1.2 * mult, "ordinary", ("bounce", bounces), 0, False),
                          (0.24 * mult, "elation", "all", max(480, self.cb[EVA]), False),
                          (0.28 * mult, "elation", ("bounce", bounces), max(480, self.cb[EVA]), False)], True)
        self.in_ult = False
        self.gain_energy(EVA, 5)
        self.toughness("eva_ult")
        self.gauge[EVA] -= 0.25                                       # Eagle
        self.firewall_check(EVA)
        self.after_damage()

    def firewall_check(self, who):
        if self.firewall and self.archetype == who:
            self.firewall = False
            self.gain_energy(PEARL, 90, fixed=True)
            self.say(f"    Aesthetic Firewall: Pearl +90 Energy ({self.energy[PEARL]:.0f}/180)")

    def pearl_ult(self, target=EVA):
        assert self.energy[PEARL] >= 180, f"Pearl Ult needs 180, has {self.energy[PEARL]:.0f}"
        self.energy[PEARL] = 0
        self.say(f"  Pearl Ult -> {target} (Dreamlit +16% Elation, team CRIT DMG +12%, 30% advance)")
        self.gain_energy(PEARL, 5)
        self.punch(_b.GO_BANANA_PUNCHLINE)
        self.gain_cb(PEARL, 20)
        self.buff["dream"] = True
        self.dream_target = target
        self.archetype, self.firewall = target, True
        self.gauge[target] -= 0.30
        if target == EVA:
            self.eva_extra_turn("Pearl Ult")
        else:
            self.yg_extra_turn()
        self.after_damage()

    def pearl_ult_yg(self):
        if self.phase == 1 and self.a["yg_ult_after_basic_p1"]:
            self.hold_fox = True                     # YG's Ult goes in right after her Basic, ahead of Fox
            self.pearl_ult(YG)
            self.say("  YG Ults immediately after her Basic (before Master Fox / the break resolve)")
            if self.energy[YG] < 180:
                raise RuntimeError(f"YG not ready after her Basic ({self.energy[YG]:.0f}/180)")
            self.yg_ult()
            self.hold_fox = False
            self.after_damage()
        else:
            self.pearl_ult(YG)

    def yg_extra_turn(self):
        self.say("  YG extra turn (Pearl Ult): +30 CB, +60 Punchline; Basic ATK (blast)")
        self.gain_cb(PEARL, 5)
        self.gain_cb(YG, 30)
        self.punch(60, temp=True)
        self.attack(YG, [], False, skill_points=False)               # +1 on each add (adjacent)
        main = next((k for k in ("Fire", "Physical", "Quantum", "Imaginary") if k in self.adds
                     and self.adds[k]["ff"] and self.adds[k]["hp"] > 0), None)
        if main:
            self.adds[main]["tally"] += 1                             # OBS: main target +2 in total
        self.punch(3)
        self.gain_energy(YG, 30)
        self.pool = max(0, self.pool - 54)
        self.cb[YG] = max(0, self.cb[YG] - 27)

    def yg_ult(self):
        assert self.energy[YG] >= 180, f"YG Ult needs 180, has {self.energy[YG]:.0f}"
        self.energy[YG] = 0
        self.say("  YG Ult: +5 Punchline, RES PEN +20%")
        self.buff["respen"] = True
        self.punch(5 + _b.GO_BANANA_PUNCHLINE)
        self.gain_energy(YG, 12 if not self.ascend else 30, fixed=True)
        self.firewall_check(YG)
        if self.ascend:
            self.punch(10)                                            # KIT: YG innate, 10 Bliss after Ult
        self.instant(40, "YG Ult")

    def aha_ult(self):
        hp0, ph = self.boss, self.phase
        self._aha_ult()
        self.ult_log.append((AHA, ph, self.broken, hp0 - max(self.boss, 0) if self.phase == ph else hp0))

    def _aha_ult(self):
        assert self.wish >= 8, f"Aha Ult needs 8 Wishpower, has {self.wish}"
        self.wish -= 8
        self.ascend = True
        if self.a["ascend_eva_energy"]:
            base = min(self.cb[EVA], self.a["ascend_eva_energy"])
            self.gain_energy(EVA, base)
            self.say(f"    Aha's ascension: Evanescia's {self.cb[EVA]:.0f} CB -> +{base:.0f} Energy before ERR ({self.energy[EVA]:.0f})")
        self.say("  Aha Ult: Faces of Elation (Path ascends)")
        self.punch(_b.GO_BANANA_PUNCHLINE)
        self.attack(AHA, [(2.0, "elation", "all", self.cb[AHA], False), (0.6, "elation", ("bounce", 5), self.cb[AHA], False)],
                    True, element="Quantum")
        self.gauge[AHA] -= 0.20 + 0.25
        self.after_damage()

    def turn_aha(self):
        assert self.gauge[AHA] <= 1e-9, "Aha's turn is not due"
        self.gauge[AHA] += 1.0
        self.natural(AHA)

    def turn_eva(self):
        assert self.gauge[EVA] <= 1e-9, "Evanescia's turn is not due"
        self.gauge[EVA] += 1.0
        self.natural(EVA)

    def natural(self, who):
        if who == AHA and self.a["aha_turn_skill"]:
            # OBS (replay checkpoints, 1:49-2:02): playable Aha uses Skill on Evanescia; Punchline pool 103 is kept.
            self.say(f"  Aha natural turn: Skill on Evanescia (Emanator), follow-up 62.5% AoE, pool {self.pool} kept")
            self.attack(AHA, [(0.625, "elation", "all", self.pool, False)], True, element="Quantum")
            self.wish += 1                                            # KIT: +1 Wishpower for Skill
            self.threshold_used = False                               # KIT: 40-Punchline bonus re-arms after Aha's turn
            self.after_damage()
        elif who == AHA:
            self.say("  Aha natural turn (gauge reached 0): Aha Instant with the Punchline pool")
            n, self.pool, self.threshold_used = self.pool, 0, False
            self.instant(n, "Aha turn")
            if self.ascend:
                self.punch(int(n * 0.10))                             # KIT: Bliss recovers 10% when the Instant ends
        else:
            self.say("  Evanescia natural turn (gauge reached 0)")
            self.eva_skill("natural turn")
            self.after_damage()                                       # Pommy acts as soon as Charge reaches 80

    def boss_turn(self, phase):
        if phase == 1:
            self.say("  Boss: Soulmend Shears on YG (+10 Energy), then High-Temp Sterilization: 2 Antibac")
            self.gain_energy(YG, 10)
            self.stacks = 2
        else:
            self.say("  Boss: AoE on the team (+10 Energy each, +2 Punchline), 4 Antibac")
            for w in (EVA, YG, PEARL):
                self.gain_energy(w, 10)
            self.punch(self.a["phase2_boss_aoe_punchline"])
            self.stacks = 4

    def mhp(self):
        return MAXHP * (P2_HP if self.phase == 2 else 1.0)

    def phase2(self):
        self.say(f"\n== Phase 2 (overflow lost) ==")
        self.phase, self.boss, self.broken, self.exited, self.tough = 2, MAXHP * P2_HP, False, False, 0.0
        self.adds = {k: dict(hp=ADD_HP[k] * self.a["add_hp_scale"], ff=True, disp=False, tally=0, dead=False)
                     for k in ("Physical", "Fire", "Quantum", "Imaginary")}
        self.boss_turn(2)

    # ---------- the route ----------
    def opening(self):
        self.say("== Phase 1 ==")
        self.adds = {k: dict(hp=ADD_HP[k] * self.a["add_hp_scale"], ff=True, disp=False, tally=0, dead=False) for k in ("Quantum", "Fire")}
        self.say("  Evanescia technique (Physical 100% ATK, +20 CB); YG technique Skill (+3 Punchline); Pearl technique")
        self.attack(EVA, [(1.0, "ordinary", "all", 0, False)], False)
        for h in self.adds.values():
            h["tally"] += 1                                           # OBS: technique leaves 2/16
        self.gain_cb(EVA, 20)
        self.gain_cb(PEARL, 0)
        self.gain_energy(YG, 30)
        self.punch(3)
        self.gain_cb(PEARL, 5)                                        # Aha's turn begins
        self.instant(20, "Aha technique")
        self.energy[EVA] = self.a["eva_energy_after_instant"]
        self.say(f"    [calibrated] Evanescia Energy {self.energy[EVA]:.0f}; adds "
                 + ", ".join(f"{k} {h['tally']}/16" for k, h in self.adds.items()))

    def status(self, label):
        adds = ", ".join(f"{k} {'dead' if h['dead'] else str(int(h['tally'])) + '/16 ' + format(max(0, h['hp']) / 1e6, '.2f') + 'M'}"
                         for k, h in self.adds.items())
        self.say(f"    [{label}] boss {max(0, self.boss) / self.mhp():.1%} (phase {self.phase}), Antibac {self.stacks}, "
                 f"Pommy {self.pommy:.0f}/80, Eva {self.energy[EVA]:.0f} En / {self.cb[EVA]:.0f} CB / Fox {self.fox_acc:.0f}, "
                 f"YG {self.energy[YG]:.0f}, Pearl {self.energy[PEARL]:.0f}, Aha {self.wish}/8 | {adds}")


def ready(s):
    return {EVA: s.energy[EVA] >= 240, PEARL: s.energy[PEARL] >= 180, YG: s.energy[YG] >= 180, AHA: s.wish >= 8,
            "Aha turn": s.gauge[AHA] <= 1e-9, "Eva turn": s.gauge[EVA] <= 1e-9}


def run(a=ASSUME, verbose=True):
    s = Sim(a, verbose)
    s.opening()
    s.status("after opening Instant")
    s.eva_extra_turn("Pearl technique")
    s.status("after Deep Learning turn")
    s.boss_turn(1)
    order = (AHA, YG, PEARL, EVA)       # ascend first, then the Instant, then Pearl -> Eva, then Eva's Ults
    guard = 0
    while s.enemies() and guard < 60:
        guard += 1
        r = ready(s)
        pick = next((w for w in order if r[w]), None)
        if pick is None:
            break
        {AHA: s.aha_ult, YG: s.yg_ult, PEARL: s.pearl_ult, EVA: s.eva_ult}[pick]()
        s.status(f"after {pick} Ult")
    cleared = not s.enemies()
    s.say(f"\nRESULT: {'CLEAR at 0.0 AV' if cleared else 'STUCK at 0.0 AV (no action left)'}; "
          f"phase {s.phase}, boss {max(0, s.boss):,.0f} HP left ({max(0, s.boss) / MAXHP:.1%} of a bar)")
    return s, cleared


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--set", action="append", default=[], help="override an assumption, e.g. forcefield_dr=0.9")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args()
    a = dict(ASSUME)
    for kv in args.set:
        k, v = kv.split("=", 1)
        a[k] = json.loads(v)
    s, ok = run(a, not args.quiet)
    top = sorted(s.dmg.items(), key=lambda kv: -kv[1])[:8]
    print("\nDamage by source:", ", ".join(f"{k} {v / 1e6:.2f}M" for k, v in top))


ACTS = {"Aha": "aha_ult", "YG": "yg_ult", "Pearl>Eva": "pearl_ult", "Pearl>YG": "pearl_ult_yg", "Eva": "eva_ult",
        "Aha turn": "turn_aha", "Eva turn": "turn_eva"}
NEEDS = {"Aha": AHA, "YG": YG, "Pearl>Eva": PEARL, "Pearl>YG": PEARL, "Eva": EVA, "Aha turn": "Aha turn", "Eva turn": "Eva turn"}


def start(a, verbose=False):
    s = Sim(a, verbose)
    s.opening()
    s.eva_extra_turn("Pearl technique")
    s.boss_turn(1)
    return s


def search(a=ASSUME, limit=400_000, want=1):
    """Depth-first over which ready Ultimate to use next, and Pearl's target. Returns (wins, best, score, nodes)."""
    import copy
    best = [None, (-1, 0.0), 0]
    wins = []

    def score(s):
        return (s.phase, MAXHP - max(0.0, s.boss))

    def dfs(s, path):
        best[2] += 1
        if best[2] > limit or len(wins) >= want:
            return
        if not s.enemies():
            wins.append(path)
            return
        if score(s) > best[1]:
            best[0], best[1] = path, score(s)
        r = ready(s)
        for label, fn in ACTS.items():
            if r[NEEDS[label]]:
                t = copy.deepcopy(s)
                try:
                    getattr(t, fn)()
                except RuntimeError:
                    continue
                dfs(t, path + [label + ("+YG" if fn == "pearl_ult_yg" and s.phase == 1
                                        and a["yg_ult_after_basic_p1"] else "")])

    dfs(start(a), [])
    return wins, best[0], best[1], best[2]


def replay(order, a=ASSUME, verbose=True):
    s = start(a, verbose)
    for w in order:
        getattr(s, ACTS[w])(); s.status(f"after {w}")
    return s
