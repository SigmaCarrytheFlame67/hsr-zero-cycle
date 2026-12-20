"""Interface between a kit and the battle. Kits own only serializable per-branch state."""
from __future__ import annotations

from dataclasses import dataclass
import skill_data


@dataclass
class Summon:
    spd: float
    gauge: float = 10000.


class Kit:
    def __init__(self, i, cid, eidolon):
        self.i = i
        self.cid = str(cid)
        self.e = eidolon

    def params(self, skill_id):
        levels = getattr(self, "trace_levels", None)
        if levels and skill_id in levels:
            return skill_data.params(self.cid, self.e, skill_id, levels[skill_id])
        return skill_data.params(self.cid, self.e, skill_id)

    def p(self, skill_id, param_index=0):
        return self.params(skill_id)[param_index]

    def rank(self, n, index=0):
        return skill_data.rank(self.cid, n, index)

    def trace(self, suffix, index=0):
        return skill_data.trace(self.cid, suffix, index)

    def setup(self, s):
        pass

    def entry(self, s):
        pass

    def after_entry(self, s):
        pass

    def stats(self, s, actor, target, tag):
        return {}

    def event(self, s, event, **kw):
        pass

    def accepts_energy(self, s):
        return True

    def enemy_spd(self, s, target):
        return 0.

    def actions(self, s):
        out = [("basic", self.i, t) for t in s._enemy_target_options()]
        if s.sp > 0:
            out += [("skill", self.i, t) for t in s._enemy_target_options()]
        return out

    def act(self, s, kind, arg):
        if kind == "basic":
            self.basic(s, arg)
        else:
            raise ValueError(f"No implementation in {self.cid} for {kind}")

    def ult_ready(self, s):
        return s.energy[self.i] + 1e-6 >= s.units[self.i].max_energy > 0

    def ult_targets(self, s):
        return [self.i]

    def ult(self, s, arg):
        raise NotImplementedError(f"{self.cid} Ultimate")

    def pay_ult(self, s, refund=5):
        if s.repeating:
            return
        s.energy[self.i] = 0.
        if refund:
            s.gain_energy(self.i, refund)

    def elation(self, s, points):
        raise NotImplementedError(f"{self.cid} Elation skill")

    def hit(self, s, target, coef, tag="skill", *, tough=0, stat="atk", elem=None,
            actor=None, points=None, mods=None, flat=0, can_crit=True):
        if target is None:
            return 0.
        return s._deal_hit(self.i if actor is None else actor, target, coef,
                           kind="elation" if tag == "elation" else "ordinary",
                           tag=tag, elem=elem, points=points, is_skill=tag == "skill",
                           is_ult=tag == "ult", tough_dmg=tough, stat=stat,
                           mods=mods, flat=flat, can_crit=can_crit)

    def finish(self, s, targets, tag="skill", *, spent=False, actor=None, elation=False, is_summon=False):
        targets = [t for t in targets if t is not None]
        if targets:
            s._post_attack_procs(self.i if actor is None else actor, targets, spent_sp=spent,
                                 elation_atk=elation or tag == "elation", tag=tag, is_summon=is_summon)

    def basic(self, s, arg, coef=None, *, gain=1, energy=20, tough=10):
        if gain:
            self.sp(s, gain)
        self.gain(s, energy + s.lc_effs[self.i].attack_energy)
        if s.lc_effs[self.i].basic_aa_self:
            s._adv_gauge(self.i, 10000 * s.lc_effs[self.i].basic_aa_self)
        target = s._resolve_enemy_target(arg)
        self.hit(s, target, self.p(1) if coef is None else coef, "basic", tough=tough)
        self.finish(s, [target], "basic")

    def sp(self, s, delta):
        return s.spend_sp(self.i, delta)

    def gain(self, s, amount, fixed=False):
        return s.gain_energy(self.i, fixed=amount) if fixed else s.gain_energy(self.i, amount)

    def heal(self, s, target, amount):
        return s.heal_unit(target, amount, self.i)

    def drain(self, s, target, amount):
        return s.drain_unit(target, amount, self.i)

    def shield(self, s, target, amount):
        old = s.ally_shield[target]
        s.ally_shield[target] = max(old, amount)
        if amount > 0:
            s.emit("shield", actor=target, source=self.i, amount=amount)
        if amount > 0 and self.i != target and target == s.aha_slot:
            s._aha_sustain()
        return s.ally_shield[target] - old

    def code(self, s, target):
        return s.enemy_code(target)

    def debuff(self, s, target, name, turns=2, chance=1.):
        return s.apply_debuff(self.i, target, name, turns, chance)

    def has_debuff(self, s, target, name=None):
        code = self.code(s, target)
        if name is not None:
            return s.debuffs.get((code, name), 0) > 0
        return any(c == code and ttl > 0 for (c, _), ttl in s.debuffs.items())

    def panel(self, s, actor, key):
        return s.raw_stat(actor, key)

    def stat(self, s, actor, key):
        return s.live_stat(actor, key)

    def delay(self, s, target, fraction):
        if target == "boss":
            s.boss_gauge = max(0., s.boss_gauge + 10000 * fraction)
        elif target is not None:
            target.gauge = max(0., target.gauge + 10000 * fraction)

    def summon(self, s, key, spd, advance=0.):
        if spd <= 0:
            raise ValueError("A scheduled summon needs positive SPD")
        actor = s.summons.setdefault((self.i, key), Summon(spd))
        actor.spd = spd
        self.advance_summon(s, key, advance)
        return actor

    def advance_summon(self, s, key, fraction):
        if fraction > 0 and s.robin_slot >= 0 and s._guest_blocks(self.i):
            return
        actor = s.summons.get((self.i, key))
        if actor is not None:
            actor.gauge = max(0., actor.gauge - 10000 * fraction)

    def dismiss(self, s, key):
        s.summons.pop((self.i, key), None)

    def summon_turn(self, s, key):
        raise NotImplementedError(f"{self.cid} scheduled {key}")

    def choose(self, s, key):
        s.summon_input = (self.i, key)

    def choices(self, s, key):
        raise NotImplementedError(key)

    def choose_action(self, s, key, kind, arg):
        raise NotImplementedError((key, kind, arg))

    def extra(self, s, target, kind):
        s.inserts.enqueue(("kit_extra:" + kind, target, self.i))

    def continue_turn(self, s, kind):
        if not s.repeating:
            s.next_segment = kind

    def follow(self, s, key, arg=-1):
        s.inserts.request(f"kit:{self.i}:{arg}:{key}")

    def resolve(self, s, key, arg):
        raise NotImplementedError((key, arg))
