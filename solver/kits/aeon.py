"""Aeon ★ Aha (1511), distinct from the shared 70002 Instant.

The playable slot uses the simulator's established insert and CB interfaces.
See docs/KITS_AEON.md for 4.7 release paths, ordering and assumptions.
"""
from __future__ import annotations

import skill_data
from pommy import skill_toughness


def first_echo(rank: int):
    """23065, Improv Tour. The first property changes BaseSpeed itself."""
    return skill_data.table("light_cone_ranks")["23065"]["params"][rank - 1]


class AeonEngine:
    def _aeon_base_spd(self) -> float:
        # GlobalSkill_Nihilux_10 (1000–1074) reads BaseSpeed, excluding
        # all SpeedDelta and SpeedAddedRatio bonuses. No teammate is added.
        if self.aha_slot >= 0:
            return max(80., self.units[self.aha_slot].base_spd)
        if getattr(self, "global_aha", False):
            return max(80., float(getattr(self, "global_aha_base_spd", 94.)))
        return 80.

    def _init_aeon(self):
        """The account passive belongs to 70002. Everything here needs 1511."""
        self._aeon_e = self.units[self.aha_slot].eidolon if self.aha_slot >= 0 else -1
        e = self._aeon_e
        self.aha_wish = int(skill_data.rank("1511", 1)) if e >= 1 else 0
        self.aha_heal_used = False
        self.aha_threshold = False
        self.aha_cd_turns = [0] * 4
        self.aha_cone_def_ign = 0.
        self.ascend = 0
        self.emanator = -1
        self._aeon_first_ult = True
        self._aeon_pending = ()
        self._first_echo_cd = 0
        self._aeon_debt_floor = skill_data.rank("1511", 6) if e >= 6 else 0.
        self._aeon_debt_ratio, _, cap = skill_data.params("1511", 0, 31)
        self._aeon_talent = skill_data.params("1511", max(e, 0), 4)
        if e < 0:
            self._aeon_debt_ratio = 0.
            return
        self._aeon_debt_cap = max(self._aeon_debt_floor, cap)
        self._aeon_skill = skill_data.params("1511", e, 2)
        self._aeon_faces = skill_data.params("1511", e, 29, level=1 + (e >= 2))

    def _aeon_debt_phase(self):
        # MSkillAeon_DirtyHP.OnStack and the phase event use MaxSet for
        # E6 and preserve a capped *fraction*, even for different bar sizes.
        if self.aha_slot >= 0:
            self.elation_debt = max(self._aeon_debt_floor, min(self._aeon_debt_cap, self.elation_debt))

    def _aeon_debt_adds(self):
        if self._aeon_debt_floor:
            for enemy in self.adds:
                enemy.debt = max(enemy.debt, self._aeon_debt_floor)
                enemy.hp = min(enemy.hp, enemy.max_hp * (1. - enemy.debt))

    def _aeon_wish(self, amount=1):
        # CurrentSpecialSP + CurExtraSpecialSP, 8 + at most 2 more.
        self.aha_wish = min(int(self._aeon_talent[10]), self.aha_wish + int(amount))

    def _aha_sustain(self):
        if self.aha_slot >= 0 and not self.aha_heal_used:
            self.aha_heal_used = True
            self._aeon_wish(skill_data.trace("1511", 102))

    def _aeon_turn_start(self, actor):
        # Called for Phase1, never for an inserted extra turn.
        if actor == self.aha_slot:
            if self.ascend:
                self.ascend -= 1
                if not self.ascend and self.pe_slot >= 0:
                    self._pearl_cap()
            if self._first_echo_cd:
                self._first_echo_cd -= 1
        elif actor == self.emanator:
            self._aeon_wish(self._aeon_skill[5])

    def _aeon_schedule(self, key):
        if key in self.inserts.abilities or key in self._aeon_pending:
            return
        if self.cc[self.aha_slot]:
            self._aeon_pending += (key,)
        else:
            self._request_ability(key)

    def _aeon_retry(self):
        # The passive may retry on a cleanse or new wave. The queued
        # Emanator attack may additionally retry after a revive.
        if self.cc[self.aha_slot] or not self.live_targets():
            return
        pending, self._aeon_pending = self._aeon_pending, ()
        for key in pending:
            self._aeon_schedule(key)

    def _aeon_reset_threshold(self):
        self.aha_threshold = False
        if "aha_crit" in self._aeon_pending:
            self._aeon_pending = tuple(k for k in self._aeon_pending if k != "aha_crit")

    def _aeon_crit(self):
        self.aha_threshold = True
        self._aeon_wish(self._aeon_talent[2])
        self.aha_cd_turns = [int(self._aeon_talent[9])] * 4
        self._log(f"[PROC] Aeon ★ Aha: Work Wonders with THEM (+{self._aeon_talent[8]:.0%} team CD, "
                  f"+1 Wishpower, PL={self.points}, Wishpower={self.aha_wish})")

    def _aeon_points(self, points):
        # MRank04 samples every other ally's live ElationEchoPoint at
        # OnBeforeHitAll. It changes the damage input, never their ledgers.
        return points + skill_data.rank("1511", 4) * sum(
            self.cb(j) for j in range(4) if j != self.aha_slot and self.ally_hp[j] > 0)

    def _aeon_action(self, kind, arg):
        i = self.aha_slot
        if kind == "basic":
            self.spend_sp(i, 1)
            if self.lc_effs[i].basic_aa_self:
                self._adv_gauge(i, 10000. * self.lc_effs[i].basic_aa_self)
            enemy = self._resolve_enemy_target(arg)
            self._deal_hit(i, enemy, skill_data.params("1511", self._aeon_e, 1)[0],
                           kind="elation", points=self.cb(i), tough_dmg=skill_toughness(151101),
                           tag="basic")
            self._post_attack_procs(i, [enemy], elation_atk=True, tag="basic")
        elif kind == "skill":
            if not 0 <= arg < 4 or arg == i or self.ally_hp[arg] <= 0:
                raise ValueError("Emanator requires a living teammate other than Aeon ★ Aha")
            if self.sp <= 0:
                raise ValueError("Emanator requires a Skill Point")
            u = self.units[i]
            if u.cone_id == "23065" and not self._first_echo_cd:
                # Equip47 only creates the team aura on an eligible use.
                _, pl, gap, ignore = first_echo(u.superimposition)
                self._first_echo_cd = int(gap) + 1
                self.gain_punchline(int(pl))
                self.aha_cone_def_ign = ignore
            self.spend_sp(i, -1)
            if self.lc_effs[i].skill_punchline:
                self.gain_punchline(self.lc_effs[i].skill_punchline)
            self.emanator = arg
            self._aeon_schedule("emanator")
        else:
            raise ValueError(f"Unknown Aeon ★ Aha action {kind}")
        self._aeon_wish(self._aeon_talent[6])
        self._resolve_triggers()

    def _aeon_emanator(self):
        i, ally = self.aha_slot, self.emanator
        live = self.live_targets()
        self._log("[FuA] Aeon Aha: Emanator Follow-up (AoE)")
        points = self.cb(i)
        for t in live:
            self._deal_hit(i, t, self._aeon_skill[1], kind="elation", points=points,
                           tough_dmg=skill_toughness(151102), tag="fua")
        # PointB1 overrides both the attacker and damage property source.
        # It grants no second attack, Toughness packet or Wishpower.
        if ally >= 0 and self.ally_hp[ally] > 0:
            for t in live:
                self._deal_hit(ally, t, skill_data.trace("1511", 101), kind="elation",
                               points=self.cb(ally), tag="fua", attack_owner=i)
        self.spend_sp(i, int(skill_data.trace("1511", 101, 2)))
        # The preceding Skill spent an SP. The insert starts its own attack.
        self._post_attack_procs(i, live, elation_atk=True, tag="fua")

    def _aeon_elation(self, n, merry, in_instant):
        i = self.aha_slot
        coef, ratio = skill_data.params("1511", self._aeon_e, 20)
        live = self.live_targets()
        for t in live:
            self._deal_hit(i, t, coef, kind="elation", points=n, merry=merry,
                           tough_dmg=skill_toughness(151120), tag="elation")
        # The accumulator includes our direct AoE, excludes converted True
        # DMG and closes before attack-end riders. Never convert a standalone
        # skill such as Elation Trailblazer's targeted Ultimate here.
        if in_instant and self._instant_damage and live:
            if self._aeon_e >= 4:
                ratio *= 1. + skill_data.rank("1511", 4, 1)
            targets = self.live_targets() or live
            amount = ratio * self._instant_damage / len(targets)
            self._instant_damage = 0.
            for t in targets:
                self._apply_dmg(t, amount, killer=i)
                if self.listeners:
                    self.emit("hit", actor=i, target=t, tag="true", damage=amount, crit=False,
                              is_summon=False, is_ult=False, is_true=True)
                if self.record:
                    self.hit_log.append((i, "King" if t == "boss" else t.elem,
                                         "true", ratio, False, amount, self.boss_tough))
        if live:
            self._post_attack_procs(i, live, elation_atk=True, tag="elation")
        self._aeon_wish(self._aeon_talent[6])

    def _aeon_ult(self):
        i = self.aha_slot
        cost, aoe, count, bounce, advance, turns = skill_data.params("1511", self._aeon_e, 3)
        overflow = max(0, self.aha_wish - int(cost))
        self.aha_wish = 0
        self.ascend = int(turns)
        self.aha_gauge = max(0., self.aha_gauge - 10000. * advance)
        live = self.live_targets()
        points = self.cb(i)
        for t in live:
            self._deal_hit(i, t, aoe, kind="elation", points=points, is_ult=True,
                           tough_dmg=skill_toughness(151103), tag="ult")
        if live:
            tough = skill_data.attack_info("1511", self._aeon_e, 3)[1] / 3.
            for _ in range(int(count)):
                self._deal_hit(i, self._bounce_target("Aha bounce", live), bounce, kind="elation",
                               points=points, tough_dmg=tough, include_limbo=True, is_ult=True, tag="ult")
            self._post_attack_procs(i, live, elation_atk=True, tag="ult")
        # OnAfterSkillUse restores CurExtraSpecialSP without banking it
        # again, even if Ruinous Embers already filled the Ultimate mid-hit.
        self.aha_heal_used = False
        self.aha_wish = max(self.aha_wish, min(int(cost), self.aha_wish + overflow))
        if self._aeon_e >= 6 and self._aeon_first_ult:
            self._aeon_first_ult = False
            self.gain_punchline(int(skill_data.rank("1511", 6, 1)))
            self.aha_gauge = max(0., self.aha_gauge - 10000. * skill_data.rank("1511", 6, 2))
