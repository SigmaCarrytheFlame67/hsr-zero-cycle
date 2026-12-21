"""Support character mechanics for the 4.7 engine.

The shared data loader selects max traces, E3/E5 and Novaflare versions.
Timings, less obvious packet rules and remaining assumptions are documented
in docs/KITS_SUPPORT.md. State here is per owner and per simulated branch.
"""
from __future__ import annotations

from math import floor

import skill_data
import roster
from pommy import BOSS_TOUGH

from .base import Kit


def _allies(s):
    return [i for i, hp in enumerate(s.ally_hp) if hp > 0]


def _party(s):
    """Targeting order includes active memosprites to the right of owners."""
    out = []
    for i in _allies(s):
        out.append(i)
        memo = s.kits[i]
        if hasattr(memo, "memo_friendly") and memo.memo_friendly(s):
            out.append(10 + i)
    return out


def _hp_ratio(s, actor):
    if actor < 10:
        return s.ally_hp[actor] / s.ally_max_hp[actor]
    k = s.kits[actor - 10]
    return k.memo_hp(s) / k.memo_max(s)


def _advance(s, target, fraction):
    if target < 10:
        s._adv_gauge(target, 10000 * fraction)
    else:
        k = s.kits[target - 10]
        k.advance_summon(s, k.key, fraction)


def _stairs(value, threshold, step, increment, cap):
    return min(cap, max(0, floor((value - threshold) / step + 1e-8)) * increment)


class _Support(Kit):
    """Recipient clocks. Owner-start durations use separate counters."""

    target_memos = False

    def setup(self, s):
        self.timers = {}
        self.acting = -1

    def put(self, key, actor, turns):
        # A buff applied during its holder's own action is not immediately
        # charged one turn. Extra turns never age these normal-turn buffs.
        self.timers[key, actor] = int(turns) + (actor == self.acting)

    def active(self, key, actor):
        return (key, actor) in self.timers

    def event(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event == "turn_start" and not kw.get("extra"):
            self.acting = actor
        self.observe(s, event, **kw)
        if event == "turn_end" and not kw.get("extra"):
            self.acting = -1
            self._tick(s, actor)

    def _tick(self, s, actor, clear=False):
        for k in tuple(self.timers):
            if k[1] == actor:
                self.timers[k] -= 1
                if clear or self.timers[k] <= 0:
                    del self.timers[k]
                    self.expire(s, *k)

    def memo_event(self, s, event, owner, **kw):
        if event in ("action", "retire"):
            self._tick(s, 10 + owner, clear=event == "retire")

    def expire(self, s, key, actor):
        pass

    def _aura(self, s, name, active):
        """Expose enemy halo statuses to other kits' debuff checks."""
        for t in s.live_targets():
            if not active:
                s.debuffs.pop((self.code(s, t), name), None)
            elif not self.has_debuff(s, t, name):
                self.debuff(s, t, name, float("inf"), float("inf"))

    def observe(self, s, event, **kw):
        pass

    def actions(self, s):
        """Default to an ally-targeted Skill. Attackers override this."""
        out = [("basic", self.i, t) for t in s._enemy_target_options()]
        if s.sp > 0 or self.free_skill(s):
            targets = _party(s) if self.target_memos else _allies(s)
            out.extend(("skill", self.i, j) for j in targets)
        return out

    def free_skill(self, s):
        return False

    def _basic(self, s, arg, splits, stat="atk"):
        """Preserve the original packet splits for independent CRIT rolls."""
        self.sp(s, 1)
        self.gain(s, 20 + s.lc_effs[self.i].attack_energy)
        s._adv_gauge(self.i, 10000 * s.lc_effs[self.i].basic_aa_self)
        t = s._resolve_enemy_target(arg)
        for part in splits:
            self.hit(s, t, part * self.p(1), "basic", tough=10 * part, stat=stat)
        self.finish(s, [t], "basic")


class Cerydra(_Support):
    """Military Merit, Peerage and Coup de Main (1412)."""

    def setup(self, s):
        super().setup(s)
        self.merit = -1
        self.charge = 0
        self.ult_charge_used = False
        self.procs_left = int(self.p(4, 3))
        self.copying = False
        self.ode_cd = self.ode_charge = 0
        self.source_atk = self.panel(s, self.i, "atk")

    def ode(self, s, targeted, params):
        if targeted:
            self.ode_cd, self.ode_charge = params

    @property
    def peerage(self):
        return self.merit >= 0 and self.charge >= self.p(2, 3)

    def _mark(self, target):
        if self.merit != target:
            self.charge = 0
            self.merit = target

    def _charge(self, s, points):
        if self.copying or self.merit < 0:
            return
        was = self.peerage
        self.charge = min(self.p(2, 2), self.charge + points)
        if self.peerage and not was:
            s.cleanse(self.merit)

    def _refresh(self, s):
        # Ignore this buff's own converted ATK if Cerydra marked herself.
        value = self.stat(s, self.i, "atk")
        if self.merit == self.i:
            value -= self.p(4, 1) * self.source_atk
        self.source_atk = value

    def entry(self, s):
        self._refresh(s)
        if s.use_tech[self.i]:
            self._skill(s, s.tech_starter, opening=True)

    def _skill(self, s, target, opening=False):
        if not opening:
            self.sp(s, -1)
        self._mark(target)
        for j in {self.i, target}:
            self.put("vici", j, self.trace(103, 2))
        if self.e >= 1:
            s.gain_energy(target, fixed=self.rank(1, 2))
        self.gain(s, 30)
        self._charge(s, self.p(2, 1))

    def act(self, s, kind, arg):
        if kind == "skill":
            self._skill(s, arg)
        else:
            super().act(s, kind, arg)

    def ult(self, s, arg):
        self.pay_ult(s)
        self.procs_left = int(self.p(4, 3))
        if self.merit not in _allies(s):
            self._mark(_allies(s)[0])
        self._charge(s, self.p(3, 1))
        targets = s.live_targets()
        coef = self.p(3) + (self.rank(4) if self.e >= 4 else 0)
        for t in targets:
            self.hit(s, t, coef, "ult", tough=20)
        self.finish(s, targets, "ult")

    def stats(self, s, actor, target, tag):
        out = {}
        if actor == self.i:
            out["crit"] = self.trace(102)
            out["cd"] = _stairs(self.source_atk, *(self.trace(101, j) for j in range(4)))
            if self.merit >= 0 and self.merit != actor:
                if self.e >= 2:
                    out["dmg"] = self.rank(2, 1)
                if self.e >= 6:
                    out["pen"] = self.rank(6)
        if self.active("vici", actor):
            out["flat_spd"] = self.trace(103, 1)
        if actor == self.merit:
            out["flat_atk"] = self.source_atk * self.p(4, 1)
            out["cd"] = out.get("cd", 0) + self.ode_cd
            if self.peerage:
                out["pen"] = self.p(2, 4)
                if tag == "skill":
                    out["cd"] += self.p(2)
            if self.e >= 1:
                out["ignore"] = self.rank(1)
                if self.peerage and tag == "skill":
                    out["ignore"] += self.rank(1, 1)
            if self.e >= 2:
                out["dmg"] = self.rank(2)
            if self.e >= 6:
                out["pen"] = out.get("pen", 0) + self.rank(6)
        return out

    def memo_mods(self, s, owner):
        if owner != self.merit:
            return {}
        # Military Merit selects an ally character, excluding their summon.
        return {key: -value for key, value in self.stats(s, owner, None, "summon").items()
                if key != "flat_spd"}

    def observe(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event in ("before_action", "after_action", "turn_start", "phase"):
            self._refresh(s)
        if actor != self.merit or actor < 0:
            return
        if event == "before_action":
            kind = kw["kind"]
            if kind == "ult" and not self.ult_charge_used and self.charge < self.p(2, 2):
                self.ult_charge_used = True
                self._charge(s, self.trace(102, 1))
            elif kind in ("basic", "eba", "skill"):
                # Windfury is decided before cost, before the new point
                # from this ability. Both casts retain Peerage's damage buffs.
                arg = kw["arg"]
                scope = s.units[actor].skill_profile.get("skill_scope")
                attack = arg <= -10 or (arg == -1 and scope in ("AoEAttack", "Blast", "Bounce"))
                self.gain(s, self.trace(103))
                if kind == "skill" and self.peerage and attack and not (s.repeating or self.copying):
                    self.copying = True
                    self.gain(s, self.trace(103))  # PointB3 also listens to the copied skill
                    s.repeat_skill(actor, arg)
                else:
                    self._charge(s, self.p(4))
        elif event == "after_action" and self.copying and kw["kind"] == "skill":
            self.copying = False
            self.charge -= self.p(2, 3)
            self._charge(s, self.ode_charge)
        elif event == "attack" and self.procs_left and not kw.get("is_summon"):
            targets = [t for t in kw["targets"] if t in s.live_targets()]
            if targets:
                self.procs_left -= 1
                t = s._random_target("Military Merit", targets)
                self.hit(s, t, self.p(4, 2) + (self.rank(6, 1) if self.e >= 6 else 0), "additional")


class DanHengPT(_Support):
    """Dan Heng • Permansor Terrae (1414). The summon retains its clock."""

    DRAGON = "Souldragon"
    AURA = "Souldragon vulnerability"

    def setup(self, s):
        super().setup(s)
        self.bond = -1
        self.enhanced = 0
        self.redoubt = [0.] * 4
        self.concert = 0.
        self.redoubt_params = ()
        u = s.units[self.i]
        if u.cone_id in ("23051", "21043"):
            params = roster.light_cone_by_id(u.cone_id)["params_by_s"][u.superimposition - 1]
            if u.cone_id == "23051":
                self.redoubt_params = tuple(params[1:])
            else:
                self.concert = params[1]
        self.shield_bonus = {"103": .20, "128": .22}.get(u.cavern_id, 0.)
        self.pool = [0.] * 14
        self.underlying = [0.] * 14
        self.ode_bonus = self.ode_hits = self.ode_ratio = 0
        self.ode_shield = 1.
        self.ode_free = False
        self.source_atk = self.panel(s, self.i, "atk")

    def _refresh(self, s):
        value = self.stat(s, self.i, "atk")
        if self.bond == self.i:
            value -= self.source_atk * self.trace(101)
        self.source_atk = value

    def entry(self, s):
        s._adv_gauge(self.i, 10000 * self.trace(102))
        self._refresh(s)
        if s.use_tech[self.i]:
            # Free ControlSkill02 targets the party leader on entry.
            if s.units[self.i].cavern_id == "121":
                s._relic_action("before_action", dict(actor=self.i, kind="skill", arg=s.tech_starter))
            self._skill(s, s.tech_starter, opening=True)

    def after_entry(self, s):
        if self.e >= 6 and self.bond >= 0:
            self._aura(s, self.AURA, True)

    @staticmethod
    def _shield_value(s, j):
        return s.ally_shield[j] if j < 10 else s.kits[j - 10].memo_shield

    @staticmethod
    def _set_shield(s, j, amount):
        if j < 10:
            s.ally_shield[j] = amount
        else:
            s.kits[j - 10].memo_shield = amount

    def _grant(self, s, j, amount, turns):
        amount *= 1. + self.shield_bonus
        limit = ((self.p(2) * self.stat(s, self.i, "atk") + self.p(2, 1))
                 * self.p(2, 3) * (1. + self.shield_bonus))
        shown = self._shield_value(s, j)
        if shown > self.pool[j]:
            self.underlying[j] = shown
        self.pool[j] = min(limit, min(shown, self.pool[j]) + amount)
        self._set_shield(s, j, max(shown, self.pool[j]))
        self.put("shield", j, turns)
        if amount > 0:
            s.emit("shield", actor=j, source=self.i, amount=amount)
            if j == s.aha_slot:
                s._aha_sustain()

    def expire(self, s, key, actor):
        if key == "redoubt":
            self.redoubt[actor] = 0.
        if key == "shield":
            shown = self._shield_value(s, actor)
            if shown <= self.pool[actor] + 1e-8:
                self._set_shield(s, actor, min(shown, self.underlying[actor]))
            self.pool[actor] = self.underlying[actor] = 0.

    def _skill(self, s, target, opening=False):
        if not opening:
            self.sp(s, -1)
        self.bond = target
        self.summon(s, self.DRAGON, self.p(4, 4))
        if self.e >= 6:
            self._aura(s, self.AURA, True)
        power = self.p(2) * self.stat(s, self.i, "atk") + self.p(2, 1)
        for j in _party(s):
            self._grant(s, j, power, self.p(2, 2))
        self.gain(s, 30)

    def act(self, s, kind, arg):
        if kind == "skill":
            self._skill(s, arg)
        else:
            self._basic(s, arg, (.30, .70))

    def ult(self, s, arg):
        self.pay_ult(s)
        if self.e >= 1:
            self.sp(s, int(self.rank(1)))
            if self.bond >= 0:
                self.put("penetration", self.bond, self.rank(1, 2))
        # Skill03 appends to DanHengPT_Passive_Count, including charges
        # that were unused when a second Ultimate was cast.
        self.enhanced += int(self.p(3, 2) + (self.rank(2) if self.e >= 2 else 0))
        if self.e >= 2:
            self.advance_summon(s, self.DRAGON, 1.)
        targets = s.live_targets()
        for t in targets:
            self.hit(s, t, self.p(3), "ult", tough=20)
        if self.e >= 6 and self.bond >= 0:
            for t in targets:
                self.hit(s, t, self.rank(6, 1), "additional", actor=self.bond)
        power = self.p(3, 3) * self.stat(s, self.i, "atk") + self.p(3, 4)
        for j in _party(s):
            self._grant(s, j, power, self.p(3, 5))
        self.finish(s, targets, "ult")

    def ode(self, s, targeted, params):
        self.ode_bonus, _, self.ode_hits, self.ode_ratio, self.ode_shield = params
        if targeted:
            self.ode_free = True
            self.advance_summon(s, self.DRAGON, 1.)

    def summon_turn(self, s, key):
        party = _party(s)
        if self.bond not in party or self.i not in party:
            self._dismiss(s)
            return
        empowered = self.ode_free or self.enhanced > 0
        if empowered and not self.ode_free:
            self.enhanced -= 1
        mult = self.ode_shield if self.ode_free else 1.
        self.ode_free = False
        if self.e >= 2 and empowered:
            mult *= self.rank(2, 2)
        for j in _allies(s):
            s.cleanse(j)
        atk = self.stat(s, self.i, "atk")
        for j in party:
            self._grant(s, j, mult * (self.p(4) * atk + self.p(4, 1)), self.p(4, 2))
        weakest = min(party, key=lambda j: self._shield_value(s, j))
        extra = self.trace(103, 1) * atk + self.trace(103, 2)
        self._grant(s, weakest, mult * extra, self.trace(103, 3))
        if not empowered:
            return
        targets = s.live_targets()
        for _ in range(4):
            for t in targets:
                self.hit(s, t, self.p(3, 1) / 4, "fua", tough=5, mods={"summon": True})
        power = self.rank(2, 1) if self.e >= 2 else 1.
        for t in targets:
            self.hit(s, t, self.p(3, 7) * power, "additional", actor=self.bond)
        if self.ode_hits:
            self.ode_hits -= 1
            amount = self.ode_ratio * s.ally_shield[self.bond]
            for t in targets:
                self.hit(s, t, 1., "additional", actor=self.bond, stat="flat", flat=amount)
        if s.live_targets():
            highest = max(s.live_targets(), key=lambda t: s.boss_hp if t == "boss" else t.hp)
            self.hit(s, highest, self.trace(103) * power, "additional", actor=self.bond)
        self.finish(s, targets, "fua", is_summon=True)

    def _redoubt(self, s):
        # Ability23051 samples summon ownership when the buff is applied.
        # The current Bondmate owns Souldragon, even with another caster.
        dmg, bonus, turns, heal, extra = self.redoubt_params
        party = _allies(s)
        for j in party:
            has_summon = j == self.bond or any(
                owner == j and key != self.DRAGON for owner, key in s.summons)
            self.redoubt[j] = dmg + (bonus if has_summon else 0.)
            self.put("redoubt", j, turns)
        atk = self.stat(s, self.i, "atk")
        for j in party:
            self.heal(s, j, atk * heal)
        if party:
            self.heal(s, min(party, key=s.ally_hp.__getitem__), atk * extra)

    def _dismiss(self, s):
        self.dismiss(s, self.DRAGON)
        self.bond = -1
        self.ode_free = False
        if self.e >= 6:
            self._aura(s, self.AURA, False)

    def observe(self, s, event, **kw):
        j = kw.get("actor", -1)
        if event == "before_ultimate" and j == self.i and self.redoubt_params:
            self._redoubt(s)
        elif event == "phase":
            self.after_entry(s)
        elif event in ("before_action", "after_action", "attacked", "turn_start"):
            if self.bond >= 0 and min(s.ally_hp[self.bond], s.ally_hp[self.i]) <= 0:
                self._dismiss(s)
            self._refresh(s)
        elif event == "before_damage" and self.pool[j] > 0:
            amount = kw["packet"]["damage"]
            self.pool[j] = max(0., self.pool[j] - amount)
            self.underlying[j] = max(0., self.underlying[j] - amount)
        elif event == "attack" and j == self.bond and self.bond >= 0 and not kw.get("is_summon"):
            self.gain(s, self.trace(102, 1))
            self.advance_summon(s, self.DRAGON, self.trace(102, 2))

    def stats(self, s, actor, target, tag):
        out = {}
        if self.active("penetration", actor):
            out["pen"] = self.rank(1, 1)
        if self.bond >= 0:
            if self.e >= 6:
                out["vuln"] = self.rank(6)
            if actor == self.bond:
                out["flat_atk"] = self.source_atk * self.trace(101)
                out["dmg"] = self.ode_bonus
                if self.e >= 4:
                    out["dr"] = self.rank(4)
                if self.e >= 6:
                    out["ignore"] = self.rank(6, 2)
        if actor in range(4):
            if (s.units[self.i].cavern_id == "128" and self.pool[actor] > 0
                    and s.ally_shield[actor] > 0):
                out["cd"] = .15
            bonus = self.redoubt[actor]
            if actor == self.i and self.concert:
                bonus += self.concert * sum(s.ally_shield[j] > 0 for j in _allies(s))
            if bonus:
                out["dmg"] = out.get("dmg", 0.) + bonus
        return out

    def memo_mods(self, s, owner):
        return {key: -value for key, value in self.stats(s, owner, None, "summon").items()
                if key != "vuln"}


class Huohuo(_Support):
    """Novaflare version 11217. Divine Provision heals in three passes."""

    target_memos = True

    def setup(self, s):
        super().setup(s)
        self.provision = self.cleanses = 0
        self.revives = int(self.rank(2, 1)) if self.e >= 2 else 0
        self.low_hp_healing = 0.

    def _renew(self, opening=False):
        # A2's opening grant has its own duration. E1 extends the later
        # Talent grants from Skill and Ultimate only.
        turns = self.trace(101, 1) if opening else self.p(4) + (self.rank(1) if self.e >= 1 else 0)
        self.provision = int(turns)
        self.cleanses = int(self.p(4, 6))

    def entry(self, s):
        self.gain(s, self.trace(101))
        self._renew(opening=True)
        if s.use_tech[self.i]:
            for t in s.live_targets():
                self.debuff(s, t, "Horror-Struck", int(self.p(7, 2)), self.p(7))

    def _restore(self, s, j, ratio, amount):
        if self.e >= 6:
            self.put("woven", j, self.rank(6, 1))
        if self.e >= 4:
            self.low_hp_healing = self.rank(4) * (1 - _hp_ratio(s, j))
        try:
            restoration = ratio * s.ally_max_hp[self.i] + amount
            if j < 10:
                self.heal(s, j, restoration)
            else:
                s.kits[j - 10].restore(s, restoration, self.i)
        finally:
            self.low_hp_healing = 0.

    def _talent_packet(self, s, j):
        # OnPhase1/OnBeforeSkillUse grant Energy per packet, not per HP
        # actually restored. Only a successful dispel spends one charge.
        self.gain(s, self.trace(103))
        if self.cleanses > 0 and j < 10 and s.cc[j] > 0:
            s.cleanse(j)
            self.cleanses -= 1
        self._restore(s, j, self.p(4, 2), self.p(4, 4))

    def _talent(self, s, j):
        if self.provision <= 0 or j not in _party(s):
            return
        self._talent_packet(s, j)
        self._talent_packet(s, min(_party(s), key=lambda t: _hp_ratio(s, t)))
        for t in _party(s):
            if _hp_ratio(s, t) <= self.p(4, 5):
                self._talent_packet(s, t)

    def act(self, s, kind, arg):
        if kind == "basic":
            self._basic(s, arg, (.2, .2, .2, .4), stat="hp")
            return
        self.sp(s, -1)
        if arg < 10:
            s.cleanse(arg)
        self._restore(s, arg, self.p(2), self.p(2, 1))
        # Netherwing can be targeted directly but has no place in the
        # ordinary collateral row. Other memos sit beside the summoner.
        party = [j for j in _party(s) if j < 10 or s.units[j - 10].char_id != "1407"]
        idx = party.index(arg) if arg in party else -2
        for pos in (idx - 1, idx + 1):
            if 0 <= pos < len(party):
                self._restore(s, party[pos], self.p(2, 2), self.p(2, 3))
        self.gain(s, 30)
        self._renew()

    def ult(self, s, arg):
        self.pay_ult(s)
        self._talent(s, self.i)
        for j in _party(s):
            if j != self.i:
                if j < 10:
                    s.gain_energy(j, fixed=s.units[j].max_energy * self.p(3))
                self.put("tail", j, self.p(3, 2))
        self._renew()

    def stats(self, s, actor, target, tag):
        out = {}
        if actor == self.i:
            out["cc_res"] = self.trace(102)
            out["healing"] = self.low_hp_healing
        if self.provision > 0 and self.e >= 1:
            out["spd"] = self.rank(1, 2)
            if actor == self.i:
                out["healing"] += self.rank(1, 1)
        if self.active("woven", actor):
            out["dmg"] = self.rank(6)
        if self.active("tail", actor):
            out["atk"] = self.p(3, 1)
            if s.units[actor % 10].max_energy >= self.trace(102, 1):
                out["atk"] += self.trace(102, 2)
        return out

    def memo_mods(self, s, owner):
        base = self.stats(s, owner, None, "summon")
        direct = self.stats(s, 10 + owner, None, "summon")
        return {k: direct.get(k, 0.) - base.get(k, 0.) for k in ("atk", "dmg")}

    def memo_event(self, s, event, owner, **kw):
        if event == "start":
            self._talent(s, 10 + owner)
        super().memo_event(s, event, owner, **kw)

    def observe(self, s, event, **kw):
        j = kw.get("actor", -1)
        if event == "turn_start" and not kw.get("extra"):
            self._talent(s, j)
            if j == self.i:
                self.provision = max(0, self.provision - 1)
        elif event == "before_ultimate" and j != self.i:
            self._talent(s, j)
        elif event == "fatal" and self.revives and self.provision and s.ally_hp[j] <= 0:
            self.revives -= 1
            self.provision -= 1
            s.cleanse(j)
            # The revive is HealByTargetMaxHP with the fallen ally as the
            # healer. It does not use Huohuo's healing bonuses or E6.
            s.heal_unit(j, self.rank(2) * s.ally_max_hp[j], j)
        elif event == "before_damage":
            source = kw.get("target", kw["source"])
            if source == "boss" or hasattr(source, "elem"):
                if self.has_debuff(s, source, "Horror-Struck"):
                    kw["packet"]["damage"] *= 1 - self.p(7, 1)


class Pela(_Support):
    """The technique, Exposed and E4 are three separate enemy effects."""

    def setup(self, s):
        super().setup(s)
        self.wipe = False

    def actions(self, s):
        return Kit.actions(self, s)

    def entry(self, s):
        if not s.use_tech[self.i] or s.tech_starter != self.i:
            return
        targets = s.live_targets()
        if targets:
            t = s._random_target("Preemptive Strike", targets)
            self.hit(s, t, self.p(7, 3), "tech", tough=20)
            self.finish(s, [t], "tech")
        # The maze attack lands before its party-wide DEF reduction.
        for t in targets:
            self.debuff(s, t, "Preemptive Strike", int(self.p(7, 2)), self.p(7))

    def act(self, s, kind, arg):
        if kind == "basic":
            self._basic(s, arg, (.5, .5))
            return
        self.sp(s, -1)
        t = s._resolve_enemy_target(arg)
        if t is None:
            return
        removed = s.dispel(t)
        if self.e >= 4:
            self.debuff(s, t, "Full Analysis", int(self.rank(4, 2)), self.rank(4))
        self.gain(s, 30)
        self.hit(s, t, self.p(2), tough=20)
        self.finish(s, [t], spent=not s.repeating)
        if removed:
            self.wipe = True
            if self.e >= 2:
                self.put("charge", self.i, self.rank(2, 1))

    def ult(self, s, arg):
        self.pay_ult(s)
        targets = s.live_targets()
        for t in targets:
            self.debuff(s, t, "Exposed", int(self.p(3, 2)), self.p(3))
        for t in targets:
            self.hit(s, t, self.p(3, 3), "ult", tough=20)
        self.finish(s, targets, "ult")

    def stats(self, s, actor, target, tag):
        out = {"ehr": self.trace(102)}
        if actor == self.i and self.active("charge", actor):
            out["spd"] = self.rank(2)
        if target is not None:
            if self.has_debuff(s, target, "Exposed"):
                out["ignore"] = self.p(3, 1)
            if self.has_debuff(s, target, "Preemptive Strike"):
                out["ignore"] = out.get("ignore", 0) + self.p(7, 1)
            if s.units[actor].element == "Ice" and self.has_debuff(s, target, "Full Analysis"):
                out["pen"] = self.rank(4, 1)
            if actor == self.i:
                out["dmg"] = self.trace(101) if self.has_debuff(s, target) else 0.
                if self.wipe:
                    out["dmg"] += self.trace(103)
        return out

    def observe(self, s, event, **kw):
        if event == "kill" and self.e >= 1:
            self.gain(s, self.rank(1))
        elif event == "attack" and kw["actor"] == self.i:
            eligible = [t for t in kw["targets"] if self.has_debuff(s, t)]
            if eligible:
                self.gain(s, self.p(4))
                if self.e >= 6:
                    for t in eligible:
                        self.hit(s, t, self.rank(6), "additional")
            self.wipe = False


class Sparkle(_Support):
    """Novaflare 11306. Figment is vulnerability, not DMG Bonus."""

    target_memos = True
    AURA = "Figment"

    def setup(self, s):
        super().setup(s)
        self.reserve = self.figment = self.spent = 0
        self.free = False
        self.dream_cd = [0.] * 14
        s.sp_cap += int(self.p(4, 2)) + int(self.e >= 4)

    def entry(self, s):
        if self.e >= 1:
            self.put("speed", self.i, self.rank(1, 2))
        if s.use_tech[self.i]:
            self.sp(s, int(self.p(7)))
            self.gain(s, self.p(7, 1))

    def free_skill(self, s):
        return self.free

    def _spread(self, s, selected=None):
        # Strip Sparkle's own prior conversion. Refresh all eligible
        # recipients together so the order of the slots is irrelevant.
        cd = self.stat(s, self.i, "cd")
        if self.active("dream", self.i):
            cd -= self.dream_cd[self.i]
        ratio = self.p(2) + (self.rank(6) if self.e >= 6 else 0)
        for j in _party(s):
            if j == selected or (j != self.i and self.e >= 6 and self.active("cipher", j)):
                self.dream_cd[j] = ratio * cd + self.p(2, 1)
                self.put("dream", j, self.p(2, 2))

    def act(self, s, kind, arg):
        if kind == "basic":
            self.basic(s, arg, energy=20 + self.trace(101))
            return
        if self.free:
            self.free = False
        else:
            self.sp(s, -1)
        if self.e >= 1:
            self.put("speed", self.i, self.rank(1, 2))
        self._spread(s, arg)
        if arg != self.i:
            _advance(s, arg, self.p(2, 3))
        self.gain(s, 30)

    def ult(self, s, arg):
        self.pay_ult(s)
        recover = int(self.p(3, 1)) + int(self.e >= 4)
        used = self.sp(s, recover)
        self.reserve = min(int(self.p(3, 4)), self.reserve + max(0, recover - used))
        for j in _party(s):
            self.put("cipher", j, self.p(3, 3))
        if self.e >= 6 and any(self.active("dream", j) for j in _party(s)):
            self._spread(s)

    def expire(self, s, key, actor):
        if key == "figment":
            self.figment = 0
            self._aura(s, self.AURA, False)

    def stats(self, s, actor, target, tag):
        cipher = self.active("cipher", actor)
        out = {"atk": self.trace(103), "vuln": self.figment * (self.p(4, 1) + cipher * self.p(3, 2))}
        if self.active("dream", actor):
            out["cd"] = self.dream_cd[actor]
            out["pen"] = self.trace(103, 1)
        if self.e >= 1:
            if cipher:
                out["atk"] += self.rank(1)
            if actor == self.i and self.active("speed", actor):
                out["spd"] = self.rank(1, 1)
        if self.e >= 2:
            out["ignore"] = self.figment * self.rank(2)
        return out

    def memo_mods(self, s, owner):
        base = self.stats(s, owner, None, "summon")
        direct = self.stats(s, 10 + owner, None, "summon")
        return {k: direct.get(k, 0.) - base.get(k, 0.) for k in ("atk", "cd", "pen", "vuln")}

    def observe(self, s, event, **kw):
        if event == "phase" and self.figment:
            self._aura(s, self.AURA, True)
        elif event == "turn_start":
            self.spent = 0
        elif event == "sp" and kw["delta"] < 0 and kw["actor"] >= 0:
            points = int(-kw["delta"])
            self.spent += points
            self.figment = min(int(self.p(4, 3)), self.figment + points)
            self.put("figment", self.i, self.p(4))
            self._aura(s, self.AURA, True)
            # The event's magnitude affects Figment, not Energy.
            if self.active("dream", kw["actor"]):
                self.gain(s, self.trace(101, 1))
        elif event == "turn_end":
            if self.spent >= self.trace(102):
                self.free = True
            self.spent = 0
            gap = min(self.reserve, max(0, s.sp_cap - s.sp))
            if gap:
                self.reserve -= self.sp(s, gap)


class RuanMei(_Support):
    """Overtone and Zone use Ruan Mei's turn start. Rebloom is per enemy."""

    REBLOOM = "Thanatoplum Rebloom"

    def setup(self, s):
        super().setup(s)
        self.overtone = self.zone = 0
        self.extended = set()
        self.candle = 0.

    def _refresh(self, s):
        self.candle = _stairs(self.stat(s, self.i, "be"), *(self.trace(103, j) for j in range(4)))

    def entry(self, s):
        if s.use_tech[self.i]:
            self._skill(s, opening=True)
        self._refresh(s)

    def actions(self, s):
        out = [("basic", self.i, t) for t in s._enemy_target_options()]
        if s.sp > 0:
            out.append(("skill", self.i, -1))
        return out

    def _skill(self, s, opening=False):
        if not opening:
            self.sp(s, -1)
        self.overtone = int(self.p(2, 2))
        self.gain(s, 30)
        self._refresh(s)

    def act(self, s, kind, arg):
        if kind == "skill":
            self._skill(s)
        else:
            self.basic(s, arg)

    def ult(self, s, arg):
        self.pay_ult(s)
        self.zone = int(self.p(3, 1) + (self.rank(6) if self.e >= 6 else 0))

    def stats(self, s, actor, target, tag):
        out = {"be": self.trace(101)}
        if actor != self.i:
            out["spd"] = self.p(4)
        if actor == self.i and self.active("chatoyant", actor):
            out["be"] += self.rank(4)
        if self.overtone:
            out.update(dmg=self.p(2) + self.candle, wbe=self.p(2, 1))
        if self.zone:
            out["pen"] = self.p(3)
            if self.e >= 1:
                out["ignore"] = self.rank(1)
        if self.e >= 2 and (s.broken if target == "boss" else getattr(target, "broken", False)):
            out["atk"] = self.rank(2)
        return out

    def _ice_break(self, s, target, ratio):
        # Displayed Toughness scale (10 per standard Basic). The engine
        # handles DEF, RES, vulnerability, damage reduction and the bar state.
        maximum = BOSS_TOUGH[s.phase] if target == "boss" else target.max_tough
        damage = 3767.5535 * (.5 + maximum / 40.) * (1 + self.stat(s, self.i, "be")) * ratio
        self.hit(s, target, 1., "break", stat="flat", flat=damage, can_crit=False)

    def observe(self, s, event, **kw):
        if event in ("turn_start", "before_action", "phase"):
            self._refresh(s)
        if event == "turn_start" and kw["actor"] == self.i and not kw.get("extra"):
            self.gain(s, self.trace(102))
            self.zone = max(0, self.zone - 1)
            self.overtone = max(0, self.overtone - 1)
        elif event == "phase":
            self.extended.clear()
        elif event == "attack" and self.zone:
            for t in kw["targets"]:
                code = self.code(s, t)
                if code not in self.extended and not self.has_debuff(s, t, self.REBLOOM):
                    # AvatarStatusConfig 10013033 is a dispellable debuff
                    # whose lifetime is governed by recovery, not a turn cap.
                    self.debuff(s, t, self.REBLOOM, float("inf"), float("inf"))
        elif event == "break":
            t = kw["target"]
            self.extended.discard(self.code(s, t))
            if self.e >= 4:
                # OnBeforeBeingBreak precedes the Talent's OnBeingBreak.
                self.put("chatoyant", self.i, self.rank(4, 1))
                self._refresh(s)
            self._ice_break(s, t, self.p(4, 1) + (self.rank(6, 1) if self.e >= 6 else 0))
        elif event == "before_recovery":
            t = kw["target"]
            code = self.code(s, t)
            if s.debuffs.pop((code, self.REBLOOM), 0):
                self.extended.add(code)
                kw["packet"]["delay"] += self.p(3, 2) * self.stat(s, self.i, "be") + self.p(3, 3)
                self._ice_break(s, t, self.p(3, 4))
            else:
                self.extended.discard(code)


class Welt(_Support):
    """Novaflare 11004. Separate per-hit, per-attack and enemy turn clocks."""

    GRAVITY = "Gravity imprisonment"
    IMPRISON = "Synthetic Black Hole"
    SLOW = "Edge of the Void"
    WEIGHTLESS = "Weightless"

    def setup(self, s):
        super().setup(s)
        self.retribution = [0] * 4
        self.delay_count = {}
        self.attacked = [set() for _ in range(4)]
        self.punishment = 0.

    def _refresh(self, s):
        self.punishment = _stairs(self.stat(s, self.i, "ehr"), *(self.trace(103, j) for j in range(4)))

    def entry(self, s):
        self.gain(s, self.trace(101, 3))
        self._refresh(s)
        if s.use_tech[self.i] and s.active_dim_slot in (-1, self.i):
            for t in s.live_targets():
                if self.debuff(s, t, self.GRAVITY, 1, self.p(7)):
                    self.delay(s, t, self.p(7, 1))

    def actions(self, s):
        return Kit.actions(self, s)

    def enemy_spd(self, s, target):
        return -sum(amount for effect, amount in (
            (self.GRAVITY, self.p(7, 2)), (self.IMPRISON, self.p(3, 3)),
            (self.SLOW, self.p(2, 2)), (self.WEIGHTLESS, self.p(4, 2))
        ) if self.has_debuff(s, target, effect))

    def _slowed(self, s, target):
        return s.enemy_speed_mod(target) < 0

    def _strike(self, s, t, coef, tag, tough, seen):
        # Check Slow before this hit. A first successful Slow can affect
        # subsequent bounces to the same target in the current cast.
        slowed = self._slowed(s, t)
        code = self.code(s, t)
        mods = {}
        if self.e >= 6 and tag in ("skill", "ult") and slowed:
            mods.update(crit=self.rank(6), cd=self.rank(6, 1))
        self.hit(s, t, coef, tag, tough=tough, mods=mods.copy())
        if code not in seen:
            seen[code] = t
            if tag in ("basic", "skill"):
                self.hit(s, t, coef * self.trace(102, int(tag == "skill")), "additional", mods=mods.copy())
            if self.e >= 1 and tag != "basic" and self.has_debuff(s, t, self.WEIGHTLESS):
                self.hit(s, t, self.rank(1) * self.p(3), "additional", mods=mods.copy())
        if slowed:
            self.hit(s, t, self.p(4), "additional", mods=mods)
            if self.e >= 2:
                self.gain(s, self.rank(2))
        if tag == "skill":
            self.debuff(s, t, self.SLOW, int(self.p(2, 3)), self.p(2, 1))

    def act(self, s, kind, arg):
        self._refresh(s)
        t = s._resolve_enemy_target(arg)
        if t is None:
            return
        seen = {}
        if kind == "basic":
            self.sp(s, 1)
            self.gain(s, 20 + s.lc_effs[self.i].attack_energy)
            s._adv_gauge(self.i, 10000 * s.lc_effs[self.i].basic_aa_self)
            self._strike(s, t, self.p(1), "basic", 10, seen)
        else:
            self.sp(s, -1)
            for i in range(5):
                if i:
                    living = s.live_targets()
                    if not living:
                        break
                    t = s._random_target("Edge of the Void", living)
                self.gain(s, 6)
                self._strike(s, t, self.p(2), "skill", 10, seen)
        self.finish(s, list(seen.values()), kind, spent=kind == "skill" and not s.repeating)

    def ult(self, s, arg):
        self.pay_ult(s, 5 + self.trace(103, 4))
        self._refresh(s)
        targets = s.live_targets()
        seen = {}
        for portion in (.1, .9):
            for t in targets:
                self._strike(s, t, portion * self.p(3), "ult", 20 * portion, seen)
        for t in targets:
            if self.debuff(s, t, self.IMPRISON, 1, self.p(3, 2)):
                self.delay(s, t, self.p(3, 1))
        self.finish(s, targets, "ult")
        for t in s.live_targets():
            self.debuff(s, t, self.WEIGHTLESS, int(self.p(3, 6)), float("inf"))

    def stats(self, s, actor, target, tag):
        out = {"dmg": self.retribution[actor] * self.trace(101)}
        if actor == self.i:
            out["atk"] = self.punishment
        if target is not None and self.has_debuff(s, target, self.WEIGHTLESS):
            out["ignore"] = self.p(4, 1)
            if self.e >= 4:
                out["pen"] = self.rank(4)
        return out

    def expire(self, s, key, actor):
        if key == "retribution":
            self.retribution[actor] = 0

    def observe(self, s, event, **kw):
        j = kw.get("actor", -1)
        if event == "before_hit" and j >= 0 and kw["tag"] not in ("break", "dot", "additional"):
            t = kw["target"]
            code = self.code(s, t)
            if self.has_debuff(s, t, self.WEIGHTLESS) and code not in self.attacked[j]:
                if not self.attacked[j]:
                    if self.retribution[j] < self.trace(101, 1):
                        self.retribution[j] += 1
                        # The first packet's initial modifiers were already
                        # read when this pre-hit listener was dispatched.
                        mods = kw["mods"]
                        mods["dmg"] = mods.get("dmg", 0.) + self.trace(101)
                    self.put("retribution", j, self.trace(101, 2))
                self.attacked[j].add(code)
                if self.delay_count.get(code, 0) < self.p(3, 5):
                    self.delay_count[code] = self.delay_count.get(code, 0) + 1
                    self.delay(s, t, self.p(3, 4))
        elif event == "attack" and j >= 0:
            self.attacked[j].clear()
        elif event == "enemy_turn":
            self.delay_count.pop(self.code(s, kw["target"]), None)
        elif event == "phase":
            self.delay_count.clear()
            for group in self.attacked:
                group.clear()
        elif event in ("turn_start", "before_action"):
            self._refresh(s)


class ElationTrailblazer(_Support):
    """8009 and 8010. One full Elation Skill is one attack, not nine."""

    STAGE = "Save the World. Just Because."

    def setup(self, s):
        super().setup(s)
        self.cloud = self.laughter = 0.
        self.ready_cb = False
        self.light = 0
        self.starward = [0.] * 14
        self.pending = []
        self.extra_ratio = self.snapshot = self.true_ratio = 0.
        self.dispatching = self.recording = False

    def _refresh(self, s):
        self.cloud = _stairs(self.stat(s, self.i, "atk"), *(self.trace(101, j) for j in range(4)))

    def entry(self, s):
        self._refresh(s)
        if s.use_tech[self.i]:
            # The overworld script compares an integer roll against 60.
            # This is the first use, without a previous failed roll.
            self.laughter = self.p(7, 0 if s.rng.randrange(100) >= 60 else 2)
            for j in _party(s):
                self.put("laughter", j, self.p(7, 4))

    def actions(self, s):
        out = [("basic", self.i, t) for t in s._enemy_target_options()]
        if s.sp > 0:
            out.append(("skill", self.i, -1))
        return out

    def _max_cb(self, s):
        return max((s.cb(j) for j in _allies(s)), default=0)

    def act(self, s, kind, arg):
        if kind == "basic":
            self.basic(s, arg)
            return
        self.sp(s, -1)
        self.gain(s, 30)
        self._refresh(s)
        if self.e >= 1:
            self.light = min(int(self.rank(1, 1)), self.light + 1)
        if self.ready_cb:
            self.ready_cb = False
            s.gain_cb(self.i, self.trace(103))
        targets = s.live_targets()
        for t in targets:
            self.hit(s, t, self.p(2), "skill", tough=20)
        # Skill02 checks the held CB flag *before* its regular +20 grant.
        # The bonus wave is Elation DMG, not a second Elation Skill.
        bonus = s.cb(self.i) > 0
        if bonus:
            points = self._max_cb(s)
            for t in targets:
                self.hit(s, t, self.p(4, 2), "elation", points=points)
        self.finish(s, targets, "skill", spent=not s.repeating, elation=bonus)
        s.gain_cb(self.i, self.p(2, 1))

    def ult_targets(self, s):
        return _party(s)

    def _ascended(self, s):
        if s.aha_slot < 0 or s.ascend <= 0:
            return (0., 0., 0.)
        level = 1 + int(s.units[s.aha_slot].eidolon >= 2)
        return skill_data.params(self.cid, self.e, 29, level=level)

    def ult(self, s, arg):
        self.pay_ult(s)
        s.gain_punchline(int(self.p(3, 5)))
        if arg < 10:
            s.cleanse(arg)
        extra_cd, ratio, true_ratio = self._ascended(s)
        for j in _party(s) if extra_cd else [arg]:
            self.starward[j] = self.p(3) + extra_cd
            self.put("starward", j, self.p(3, 1))
        if self.e >= 2:
            self.put("history", arg, self.rank(2, 1))
        if arg in s.elation_slots:
            s.gain_cb(arg, self.p(3, 3) + self.light * self.rank(1))
            self.light = 0
            if arg == s.aha_slot and ratio:
                # Before Aha's cast the release script selects the largest
                # ElationEchoPoint and records this special cast's damage.
                self.pending.append((self.i, self._max_cb(s), ratio, 0.))
            self.pending.append((arg, int(self.p(3, 4)), 0., true_ratio if arg == s.aha_slot else 0.))
        else:
            _advance(s, arg, self.p(3, 2))
        self.sp(s, int(self.trace(102, 1)))
        self._dispatch(s)

    def _dispatch(self, s):
        if self.dispatching:
            return
        self.dispatching = True
        try:
            while self.pending and s.live_targets():
                actor, points, self.extra_ratio, self.true_ratio = self.pending.pop(0)
                s.trigger_elation(actor, points)
        finally:
            self.extra_ratio = self.true_ratio = 0.
            self.dispatching = self.recording = False

    def elation(self, s, points):
        self._refresh(s)
        if self.e >= 6:
            self.put("legend", self.i, self.rank(6, 1))
        if self.e >= 4:
            for t in s.live_targets():
                self.debuff(s, t, self.STAGE, int(self.rank(4, 1)), float("inf"))
        scale = 1 + self.extra_ratio
        mods = {"merry": .20} if self.i == 0 and s.as_buff == "empire" else {}
        if self.extra_ratio:
            self.snapshot = 0.
            self.recording = True
        seen = {}
        for _ in range(int(self.p(20))):
            living = s.live_targets()
            if not living:
                break
            t = s._random_target("I Said Elation", living)
            seen[self.code(s, t)] = t
            self.hit(s, t, self.p(20, 1) * scale, "elation", points=points, mods=mods)
        targets = s.live_targets()
        for t in targets:
            seen[self.code(s, t)] = t
            self.hit(s, t, self.p(20, 2) * scale / len(targets),
                     "elation", tough=20, points=points, mods=mods)
        self.gain(s, 5)
        self.finish(s, list(seen.values()), "elation")

    def stats(self, s, actor, target, tag):
        out = {}
        if actor == self.i:
            out.update(crit=self.trace(102), elation=self.cloud)
            if self.active("legend", actor):
                out["cd"] = self.rank(6)
        if self.active("laughter", actor):
            out["elation"] = out.get("elation", 0) + self.laughter
        if self.active("starward", actor):
            out["cd"] = out.get("cd", 0) + self.starward[actor]
        if self.active("history", actor):
            out["elation"] = out.get("elation", 0) + self.rank(2)
        if target is not None and self.has_debuff(s, target, self.STAGE):
            out["vuln"] = self.rank(4)
        return out

    def memo_mods(self, s, owner):
        base = self.stats(s, owner, None, "summon")
        direct = self.stats(s, 10 + owner, None, "summon")
        return {k: direct.get(k, 0.) - base.get(k, 0.) for k in ("cd", "elation")}

    def observe(self, s, event, **kw):
        if event in ("turn_start", "before_action", "after_action"):
            self._refresh(s)
        elif event == "hit" and self.recording and kw["actor"] == self.i:
            # IgnoreConvert means the source packet before any translated
            # True DMG. The engine's hit event fires before those riders.
            self.snapshot += kw["damage"]
        elif event == "attack" and kw["actor"] == self.i:
            self.recording = False
            self.gain(s, self.p(4), fixed=True)
            s.gain_punchline(int(self.p(4, 1)))
        elif event == "attack" and self.true_ratio and kw["actor"] == s.aha_slot and kw["elation"]:
            # AhaTrueDamage listens to OnAfterAttack, before the engine's
            # post-skill kill settlement and possible wave change.
            targets = s.live_targets()
            for t in targets:
                self.hit(s, t, 1., "additional", actor=s.aha_slot, stat="flat",
                         flat=self.true_ratio * self.snapshot / len(targets),
                         mods={"true_damage": True}, can_crit=False)
            self.snapshot = self.true_ratio = 0.
        elif event == "elation_skill":
            self.ready_cb = True
        elif event == "phase":
            self._dispatch(s)


KITS = {
    "1412": Cerydra, "1414": DanHengPT, "1217": Huohuo, "1106": Pela,
    "1303": RuanMei, "1306": Sparkle, "1004": Welt,
    "8009": ElationTrailblazer, "8010": ElationTrailblazer,
}
