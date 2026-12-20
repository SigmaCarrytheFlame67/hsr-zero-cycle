"""Pearl (1503), legacy slot. Sources and timing in docs/KITS_PEARL.md."""
from __future__ import annotations

from math import floor

from skill_data import attack_info, params, rank, table, trace
from .memory import MortenaxBlade, _memos


class PearlEngine:
    """Use the encounter's shared CB, Punchline, queue and damage services."""

    def _pearl_setup(self):
        self.learn = 0
        self.archetype = self.firewall = -1
        self.pearl_cb = self.pearl_turn_cb = 0.
        self.pearl_proc = [False] * 4
        self.pearl_memo_proc = 0
        self.pearl_retain = (0., 0.)
        self.pearl_ink = ()
        self.pearl_cone = ()
        self.dream_fresh = ()  # (effect, recipient) refreshed on their open turn
        self.dream_due = ()    # last stack remains through this turn's queued actions
        self.pearl_e = self.units[self.pe_slot].eidolon if self.pe_slot >= 0 else -1
        self.pearl_saves = int(rank("1503", 1, 4)) if self.pearl_e >= 1 else 0
        self.pearl_pen = rank("1503", 6) if self.pearl_e >= 6 else 0.
        self.pearl_merry = rank("1503", 2) if self.pearl_e >= 2 else 0.
        self.pearl_elation = (rank("1503", 1, min(4, self.n_elation) - 2)
                              if self.pearl_e >= 1 and self.n_elation >= 2 else 0.)
        if self.pe_slot >= 0:
            u = self.units[self.pe_slot]
            if u.cone_id == "23055":
                self.pearl_cone = tuple(table("light_cone_ranks")["23055"]["params"][u.superimposition - 1])

    def _pearl_enter(self):
        charges, points = params("1503", self.pearl_e, 7)
        if self.tech_starter != self.pe_slot:
            self._pearl_learn(self.tech_starter, charges)
        # Maze-in-level grants the CB outside the non-self test.
        self.gain_cb(self.pe_slot, points)

    def _pearl_learn(self, target, charges):
        self.archetype = target
        self.learn = int(charges)
        self.firewall = target if target in self.elation_slots else -1

    def _pearl_targets(self):
        return [j for j, hp in enumerate(self.ally_hp) if j != self.pe_slot and hp > 0.]

    def _pearl_actions(self):
        i = self.pe_slot
        # Skill03_Caster remaps Skill01 only. Skill02 remains independent.
        acts = [("eba", i, -1)] if self.learn else [
            ("basic", i, code) for code in self._enemy_target_options()]
        if self.sp > 0:
            acts.append(("skill", i, -1))
        return acts

    def _pearl_ult(self, target):
        i = self.pe_slot
        n = self.n_elation
        p = params("1503", self.pearl_e, 3)
        if self.units[i].cavern_name == "Dreamlit Actor":
            # Equip46 Ability51331 fires before Pearl gains Ultimate CB.
            self._pearl_dream(0, target)
            if self.cb(i) >= 10.:
                for j, hp in enumerate(self.ally_hp):
                    if hp > 0:
                        self._pearl_dream(1, j)
                for memo in _memos(self):
                    self.dream_cd_turns[4 + memo.i] = 3
        self.energy[i] = 0.
        advance = 10000. * p[2 + min(3, n)]
        if self.pearl_e >= 2:
            for ally in self.elation_slots:
                if ally not in (i, target) and self.ally_hp[ally] > 0:
                    self._adv_gauge(ally, advance)
        self._adv_gauge(target, advance)
        self.gain_cb(i, p[2])
        self._pearl_learn(target, p[0])
        self.gain_energy(i, attack_info("1503", self.pearl_e, 3)[0])
        if n >= 4:
            self._follow_on(("pearl", target, -1))

    def _pearl_refund(self):
        self.firewall = -1
        self.gain_energy(self.pe_slot, fixed=trace("1503", 103))

    def _pearl_dream(self, effect, recipient):
        # 0 is target Elation, 1 is party CD. Both clocks belong to
        # the wearer of the buff. ReplaceByCaster resets the lifetime.
        timer = self.dream_cd_turns if effect else self.dream_turns
        timer[recipient] = 3
        key = (effect, recipient)
        if recipient == self.normal_owner and key not in self.dream_fresh:
            self.dream_fresh += (key,)
        if key in self.dream_due:
            self.dream_due = tuple(x for x in self.dream_due if x != key)

    def _pearl_turn_end(self, actor, followups):
        for effect, timers in enumerate((self.dream_turns, self.dream_cd_turns)):
            key = (effect, actor)
            if timers[actor] and key not in self.dream_fresh:
                if followups and timers[actor] == 1:
                    self.dream_due += (key,)
                else:
                    timers[actor] -= 1
        self.dream_fresh = ()

    def _pearl_expire_dream(self):
        for effect, actor in self.dream_due:
            timer = self.dream_cd_turns if effect else self.dream_turns
            timer[actor] = max(0, timer[actor] - 1)
        self.dream_due = ()

    def _pearl_faces(self):
        level = 2 if self.aha_slot >= 0 and self.units[self.aha_slot].eidolon >= 2 else 1
        return params("1503", self.pearl_e, 29, level)

    def _pearl_limit(self):
        return self._pearl_faces()[0] if self.ascend > 0 else params("1503", self.pearl_e, 4)[2]

    def _pearl_cap(self):
        if self.pe_slot >= 0:
            excess = self.pearl_cb - self._pearl_limit()
            if excess > 0:
                self.pearl_cb -= excess
                self._recycle_cb(self.pe_slot, excess)

    def _pearl_cb_gain(self, amount):
        self.pearl_cb = min(self._pearl_limit(), self.pearl_cb + amount)

    def _pearl_turn(self, actor):
        if actor == self.pe_slot:
            self.pearl_turn_cb = 0.
        credit = min(trace("1503", 102), trace("1503", 102, 1) - self.pearl_turn_cb)
        if credit > 0.:
            self.pearl_turn_cb += credit
            self.gain_cb(self.pe_slot, credit)

    def _pearl_start_extra(self, i):
        # The script snapshots retention at OnInsertActionStart and removes
        # a percentage of the actual positive deltas after interception.
        self.pearl_retain = self._pearl_faces()[1:] if self.ascend > 0 else (0., 0.)
        pl, cb = params("1503", self.pearl_e, 3)[6:8]
        mult = 1 + rank("1503", 2, 1) if self.pearl_e >= 2 else 1
        self.gain_punchline(int(pl * mult), temp=True)
        self.gain_cb(i, cb * mult, temp=True)
        self._log(f"[START] Pearl extra turn: {self.units[i].name}, "
                  f"PL={self.points} (+{self.temp_pl_amt} temporary), Wishpower={self.aha_wish}")

    def _pearl_end_extra(self, i):
        retained, kept_pl = self.pearl_retain
        cb = self.temp_cb_amt
        self.points = max(0, self.points - round(self.temp_pl_amt * (1. - kept_pl)))
        self.temp_cb_unit = -1
        self.temp_cb_amt = self.temp_pl_amt = 0
        self.pearl_retain = (0., 0.)
        if cb * retained > 0:
            # Keep part of the existing layer without firing a second
            # CB gain, energy conversion, transfer or MMR event.
            turns = self.eva_duration if i == self.eva_slot else 3 if i in (self.yg_slot, self.waven_slot) else 2
            self.cb_layers[i].append([cb * retained, turns + int(self.normal_owner == i)])
        self._log(f"[END] Pearl extra turn: {self.units[i].name}, PL={self.points}, Wishpower={self.aha_wish}")
        self._recycle_cb(i, cb * (1. - retained))
        self._resolve_triggers()

    def _pearl_def_bonus(self):
        defense = self.live_stat(self.pe_slot, "def")
        excess = defense - trace("1503", 101)
        if excess < 0.:
            return 0.
        steps = floor(min(excess, trace("1503", 101, 4)) / trace("1503", 101, 2))
        return trace("1503", 101, 1) + steps * trace("1503", 101, 3)

    def live_stat(self, actor, key):
        value = super().live_stat(actor, key)
        if self.pe_slot >= 0:
            if key == "res" and self.pearl_cb > 0:
                return value + trace("1503", 102, 2)
            if key == "healing" and actor == self.pe_slot:
                elation = self.elation_stat(actor) + self.modifiers(actor, None, "panel").get("elation", 0.)
                return value + trace("1503", 101, 5) * elation
        return value

    def _pearl_protect(self, damage, hp_fraction):
        threshold, block, _, reduction, capacity = params("1503", self.pearl_e, 4)
        if hp_fraction <= threshold:
            damage *= 1. - reduction
        # Repellency is a shared TeamBlock, separate from ordinary shields.
        if self.pearl_cb > 0. and damage > 0.:
            pool = self.pearl_cb * capacity
            absorbed = min(pool, block * damage)
            loss = self.pearl_cb if absorbed >= pool else absorbed / capacity
            self.pearl_cb -= loss
            self._recycle_cb(self.pe_slot, loss)
            damage -= absorbed
        return damage

    def _pearl_revive(self, actor):
        # Infinite Fury resolves at -80, earlier than Pearl's -70.
        if isinstance(self.kits[actor], MortenaxBlade) and self.kits[actor].zone:
            return
        # Rank01_ReviveListen targets RemoveServant. The revived character
        # is the HealHP healer, so Pearl's own outgoing bonus is not used.
        self.pearl_saves -= 1
        self.cleanse(actor)
        self.heal_unit(actor, rank("1503", 1, 3) * self.ally_max_hp[actor], actor)
        self._log(f"[PEARL] Restored {self.units[actor].name}, {self.pearl_saves} saves left")

    def _pearl_heal(self, ratio, flat=0., *, cleanse=True):
        i = self.pe_slot
        amount = self.live_stat(i, "def") * ratio + flat
        slots = [j for j, hp in enumerate(self.ally_hp) if hp > 0]
        memos = _memos(self)
        if cleanse:
            for j in slots:
                self.cleanse(j)
        for j in slots:
            self.heal_unit(j, amount, i)
        for memo in memos:
            memo.restore(self, amount, i)
        if cleanse:
            # The retarget and HP% sort run AFTER the team heal.
            candidates = [(self.ally_hp[j] / self.ally_max_hp[j], j) for j in slots]
            candidates.extend((k.memo_hp(self) / k.memo_max(self), 10 + k.i)
                              for k in memos if k.memo_friendly(self))
            if candidates:
                _, lowest = min(candidates)
                if lowest >= 10:
                    self.kits[lowest - 10].restore(self, amount, i)
                else:
                    self.heal_unit(lowest, amount, i)

    def _pearl_elation(self):
        # 23055 is OnBeforeSkillUse, only for allied Elation targets.
        i = self.pe_slot
        if self.pearl_cone:
            _, fixed, turns, _, heal = self.pearl_cone
            self._pearl_heal(heal, cleanse=False)
            self.gain_energy(i, fixed=fixed)
            self.pearl_ink = tuple((self.enemy_code(t), int(turns)) for t in self.live_targets())
        self.pearl_proc = [hp > 0 for hp in self.ally_hp]
        self.pearl_memo_proc = sum(1 << k.i for k in _memos(self))
        self.gain_energy(i, attack_info("1503", self.pearl_e, 20)[0])

    def enemy_end(self, target):
        super().enemy_end(target)
        if self.pearl_ink:
            code = self.enemy_code(target)
            self.pearl_ink = tuple((k, n - (k == code)) for k, n in self.pearl_ink
                                   if k != code or n > 1)

    def _pearl_rider(self, actor, targets, is_summon):
        memo = is_summon and hasattr(self.kits[actor], "memo_friendly")
        if memo:
            if not self.pearl_memo_proc & (1 << actor):
                return False
            self.pearl_memo_proc &= ~(1 << actor)
        elif not self.pearl_proc[actor]:
            return False
        else:
            self.pearl_proc[actor] = False
        coef = params("1503", self.pearl_e, 20)[min(4, self.n_elation) - 1]
        if self.pearl_e >= 4:
            coef *= 1 + rank("1503", 4)
        # No CB predicate in Skill04_Buff. The owner uses its own stats,
        # element and remaining CB, even when the latter is zero.
        seen = set()
        for target in targets:
            code = self.enemy_code(target)
            if code in seen or (self.boss_hp <= 0 if target == "boss" else target.dead):
                continue
            seen.add(code)
            if memo:
                self.kits[actor]._memo_hit(self, target, coef, "elation", points=0)
            else:
                self._deal_hit(actor, target, coef, kind="elation", points=self.cb(actor))
        return bool(seen)

    def _pearl_action(self, kind, arg):
        i = self.pe_slot
        e = self.pearl_e
        eff = self.lc_effs[i]
        if kind == "skill":
            cb, heal, flat = params("1503", e, 2)
            self.spend_sp(i, -1)
            self.gain_cb(i, cb)
            self._pearl_heal(heal, flat)
            self.gain_energy(i, attack_info("1503", e, 2)[0] + eff.skill_energy)
            if eff.skill_punchline:
                self.gain_punchline(eff.skill_punchline)
            self._resolve_triggers()
            return
        self.spend_sp(i, 1)
        if eff.basic_aa_self:
            self._adv_gauge(i, 10000. * eff.basic_aa_self)
        if kind == "basic":
            target = self._resolve_enemy_target(arg)
            energy, tough, _, _ = attack_info("1503", e, 1)
            self.gain_energy(i, energy + eff.attack_energy)
            self._deal_hit(i, target, params("1503", e, 1)[0], kind="ordinary",
                           stat="def", tough_dmg=tough / 3.)
            self._post_attack_procs(i, [target], elation_atk=False, tag="basic")
        elif kind == "eba":
            linked = self.archetype in self.elation_slots
            sid = 8 if linked else 10
            p = params("1503", e, sid)
            energy, _, tough, _ = attack_info("1503", e, sid)
            self.gain_energy(i, energy + eff.attack_energy)
            live = self.live_targets()
            for t in live:
                self._deal_hit(i, t, p[0], kind="ordinary", stat="def", tough_dmg=tough / 3.)
            if linked and self.cb(i) > 0:
                for t in live:
                    self._deal_hit(i, t, p[4], kind="elation")
            if e >= 6:
                for t in live:
                    self._deal_hit(i, t, rank("1503", 6, 1), kind="elation", elem="Ice",
                                   stat_unit=self.archetype)
            self._pearl_heal(p[1], p[3])
            if linked:
                for t in live:
                    self._deal_hit(i, t, params("1503", e, 3)[1], kind="elation", elem="Ice",
                                   stat_unit=self.archetype)
            self._post_attack_procs(i, live, elation_atk=linked or e >= 6, tag="basic")
            # The last Enhanced Basic and its riders keep E6 PEN. The
            # separate OnBeforeSkillUse refund outlives Deep Learning.
            self.learn -= 1
            if not self.learn:
                self.archetype = -1
        else:
            raise ValueError(f"Unknown Pearl command {kind!r}")
        self._resolve_triggers()
