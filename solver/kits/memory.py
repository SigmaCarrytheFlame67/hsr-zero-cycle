"""4.7 Remembrance kits and Mortenax Blade. See docs/KITS_MEMORY.md.

Memosprites share offensive panel stats with the summoner. Their separate
lifetimes, gauges, HP fractions and commands are copied with their owner.
"""
from __future__ import annotations

from math import floor

from pommy import BOSS_HP
from .base import Kit
from .globals import Mooncocoon


def _tick(n):
    return max(0, n - 1)


def _basics(s, i):
    return [("basic", i, t) for t in s._enemy_target_options()]


def _add_unique(targets, target):
    if target is not None and all(t is not target for t in targets):
        targets.append(target)


def _memo_event(s, event, owner, **kw):
    """Notify subscribers without posing as an ordinary character action."""
    if s.pe_slot >= 0:
        if event == "start" and s.kits[owner].memo_friendly(s):
            s._pearl_turn(10 + owner)
        elif event == "action":
            s.dream_cd_turns[4 + owner] = _tick(s.dream_cd_turns[4 + owner])
        elif event == "retire":
            s.pearl_memo_proc &= ~(1 << owner)
            s.dream_cd_turns[4 + owner] = 0
    for kit in s.kits:
        handler = getattr(kit, "memo_event", None)
        if handler is not None:
            handler(s, event, owner, **kw)


def _memos(s):
    return [k for k in s.kits if isinstance(k, Memomaster) and k.memo_friendly(s)]


def _advance_party(s, fraction):
    for j, hp in enumerate(s.ally_hp):
        if hp > 0:
            s._adv_gauge(j, 10000 * fraction)
    for k in _memos(s):
        k.advance_summon(s, k.key, fraction)


def _is_rem(unit):
    return unit.path.lower() in ("memory", "remembrance") or str(unit.char_id) in (
        "8007", "8008", "1402", "1407", "1409", "1413", "1415", "1512")


def _hp_basic(kit, s, arg, skill=1, portions=(1.,)):
    target = s._resolve_enemy_target(arg)
    kit.sp(s, 1)
    kit.gain(s, 20 + s.lc_effs[kit.i].attack_energy)
    aa = s.lc_effs[kit.i].basic_aa_self
    if aa:
        s._adv_gauge(kit.i, 10000 * aa)
    for p in portions:
        kit.hit(s, target, p * kit.p(skill), "basic", stat="hp", tough=p * 10)
    kit.finish(s, [target], "basic")


class Memomaster(Kit):
    """Store HP by fraction to preserve percentage across max-HP changes."""

    key = ""
    aggro = 100

    def setup(self, s):
        self.present = False
        self.fraction = 0.
        self.memo_shield = 0.
        self.native_speed = 0.
        self.haste = 0.
        self.speed_bonus = 0.

    def memo_max(self, s):
        raise NotImplementedError

    def memo_hp(self, s):
        return self.fraction * self.memo_max(s) if self.present else 0.

    def memo_aggro(self, s):
        return self.aggro if self.present and self.fraction > 0 else 0

    def memo_friendly(self, s):
        return self.memo_aggro(s) > 0

    def _create(self, s, spd=0., advance=0., fraction=1.):
        self.present = True
        self.fraction = fraction
        self.native_speed = spd
        self.haste = self.speed_bonus = 0.
        if spd:
            self.summon(s, self.key, spd, advance)
        _memo_event(s, "create", self.i)

    def _update_memo_speed(self, s):
        scheduled = s.summons.get((self.i, self.key))
        if scheduled is not None:
            scheduled.spd = self.native_speed * (1. + self.haste + self.speed_bonus)

    def _retire(self, s):
        self.dismiss(s, self.key)
        self.present = False
        self.fraction = 0.
        self.memo_shield = 0.
        _memo_event(s, "retire", self.i)

    def _die(self, s):
        self._retire(s)

    def _lose(self, s, amount, *, lethal=False):
        if not self.present:
            return
        total = self.memo_max(s)
        lost = min(amount, self.memo_hp(s) - (0 if lethal else 1))
        if lost <= 0:
            return
        self.fraction = max(0., self.fraction - lost / total)
        _memo_event(s, "loss", self.i, amount=lost)
        if self.fraction < 1e-12:
            self._die(s)

    def receive_memo_hit(self, s, raw_damage, source):
        if self.memo_aggro(s):
            defense = self.stat(s, self.i, "def")
            constant = getattr(s, "defense_constant", 1100.)
            damage = raw_damage * constant / (constant + defense)
            damage *= max(0., 1 - self.stat(s, self.i, "dr"))
            if s.pe_slot >= 0:
                damage = s._pearl_protect(damage, self.fraction)
            absorbed = min(self.memo_shield, damage)
            self.memo_shield -= absorbed
            damage -= absorbed
            self._lose(s, damage, lethal=True)

    def restore(self, s, amount, source):
        if self.memo_friendly(s) and amount > 0:
            if source >= 0:
                amount *= max(0., 1 + self.stat(s, source, "healing"))
            amount *= max(0., 1 + self.stat(s, self.i, "heal_taken"))
            self.fraction = min(1., self.fraction + amount / self.memo_max(s))
            _memo_event(s, "heal", self.i, amount=amount, source=source)

    def _memo_hit(self, s, target, coef, tag="summon", *, mods=None, **kw):
        # The tag names the *attack* (e.g. an Ultimate). The summon flag
        # identifies the packet's source, including the second half of a joint.
        extra = {"summon": True, **(mods or {})}
        if s.pe_slot >= 0:
            # Dreamlit Actor's party buff is timed per recipient. Undo
            # the owner's copy before reading the memosprite's clock.
            delta = bool(s.dream_cd_turns[4 + self.i]) - bool(s.dream_cd_turns[self.i])
            if delta:
                extra["cd"] = extra.get("cd", 0.) + .12 * delta
        for kit in s.kits:
            fn = getattr(kit, "memo_mods", None)
            if fn is None:
                continue
            for key, value in fn(s, self.i).items():
                old = extra.get(key, 0.)
                extra[key] = old + value + (old * value if key == "final" else 0.)
        return self.hit(s, target, coef, tag, mods=extra, **kw)

    def _memo_done(self, s, *, attack=True):
        _memo_event(s, "action", self.i, attack=attack)


class RemembranceTrailblazer(Memomaster):
    key = "Mem"

    def setup(self, s):
        super().setup(s)
        self.charge = 0.
        self.energy_remainder = 0.
        self.first = True
        self.epic = 0
        self.support = {}
        self.extra_energy_used = False
        self.genesis = ()
        self.genesis_atk = self.genesis_crit = 0.

    def entry(self, s):
        s._adv_gauge(self.i, 10000 * self.trace(101))

    def after_entry(self, s):
        if s.use_tech[self.i] and s.active_dim_slot in (-1, self.i):
            targets = s.live_targets()
            for t in targets:
                self.delay(s, t, self.p(7, 1))
                self.hit(s, t, self.p(7, 2), "tech")
            self.finish(s, targets, "tech")

    def memo_max(self, s):
        return self.p(4, 1) * s.ally_max_hp[self.i] + self.p(4, 3)

    def _summon_mem(self, s):
        if not self.present:
            self._create(s, self.p(4))
            self._charge(s, self.p(1800705) + (self.trace(101, 1) if self.first else 0))
            self.first = False

    def _die(self, s):
        super()._die(s)
        self.charge = self.energy_remainder = 0.
        self.support.clear()
        s._adv_gauge(self.i, 10000 * self.p(1800706))

    def _charge(self, s, amount):
        if self.present and self.charge < 1:
            self.charge += amount
            if self.charge >= 1. - 1e-8:
                self.charge = 1.
                self.advance_summon(s, self.key, 1.)

    def actions(self, s):
        basic = [("basic", self.i, -1)] if self.epic and self.present else _basics(s, self.i)
        return basic + ([("skill", self.i, -1)] if s.sp else [])

    def act(self, s, kind, arg):
        if kind == "skill":
            self.sp(s, -1)
            if self.present:
                self.restore(s, self.p(2) * self.memo_max(s), self.i)
                self._charge(s, self.p(2, 1))
            else:
                self._summon_mem(s)
            self.gain(s, 30)
        elif self.epic and self.present:
            self.epic -= 1
            self.sp(s, 1)
            self.gain(s, 30 + s.lc_effs[self.i].attack_energy)
            targets = s.live_targets()
            for t in targets:
                self.hit(s, t, self.p(8), "basic", tough=5)
                self._memo_hit(s, t, self.p(8, 1), "basic", tough=5)
            self.finish(s, targets, "basic")
            self.finish(s, targets, "basic", is_summon=True)
            self._charge(s, self.p(8, 2))
            if self.genesis:
                _memo_event(s, "genesis", self.i)
        else:
            self.basic(s, arg)

    def ult(self, s, arg):
        self.pay_ult(s, 0)
        self._summon_mem(s)
        self._charge(s, self.p(3, 1))
        targets = s.live_targets()
        for t in targets:
            self._memo_hit(s, t, self.p(3), "ult", tough=20,
                           mods={"force_crit": self.e >= 6})
        self.finish(s, targets, "ult", is_summon=True)
        self.gain(s, 5)
        self.epic = min(self.epic + 1, int(self.trace(501)))

    def summon_turn(self, s, key):
        _memo_event(s, "start", self.i)
        if self.charge >= 1:
            self.choose(s, key)
            return
        self._charge(s, self.trace(102))
        targets = []
        for _ in range(int(self.p(1800701, 1))):
            live = s.live_targets()
            if not live:
                break
            t = s._random_target("Mem", live)
            self._memo_hit(s, t, self.p(1800701), tough=5)
            _add_unique(targets, t)
        for t in s.live_targets():
            self._memo_hit(s, t, self.p(1800701, 2), tough=10)
            _add_unique(targets, t)
        self.finish(s, targets, "summon", is_summon=True)
        self.gain(s, 10)
        self._memo_done(s)

    def choices(self, s, key):
        slots = [i for i, hp in enumerate(s.ally_hp) if hp > 0]
        return [("support", self.i, j) for j in slots + [10 + k.i for k in _memos(s)]]

    def choose_action(self, s, key, kind, arg):
        self.charge = 0.
        self.support[arg] = int(self.p(1800707, 1))
        if arg >= 10:
            k = s.kits[arg - 10]
            if k is not self:
                k.advance_summon(s, k.key, self.p(1800707, 2))
        else:
            s._adv_gauge(arg, 10000 * self.p(1800707, 2))
        self.gain(s, 10)
        self._memo_done(s, attack=False)

    @staticmethod
    def _max_energy(s, actor):
        # SPNeed includes UI costs such as Slashed Dream and Recollection.
        # Those special gauges have zero capacity for ordinary Energy.
        if str(s.units[actor].char_id) in {"1220", "1308", "1407", "1408", "1415", "1506", "1511"}:
            return 0
        return s.units[actor].max_energy or 0

    def _boost(self, s, actor, memo):
        if not (self.support.get(actor + 10 * int(memo), 0)
                or (self.e and self.support.get(actor + 10 * int(not memo), 0))):
            return 0.
        cap = self._max_energy(s, actor)
        units = max(0, floor((cap - self.trace(103)) / self.trace(103, 1)))
        extra = min(self.trace(103, 3), units * self.trace(103, 2))
        if self.e >= 4 and not cap:
            extra += self.rank(4, 1)
        return self.p(1800707) + extra

    def stats(self, s, actor, target, tag):
        boost = self._boost(s, actor, False)
        out = {"true": boost, "crit": self.rank(1) if boost and self.e else 0.}
        if self.present:
            # KitEngine excludes this kit for nested reads, preventing a
            # feedback loop between Mem's aura and its source CRIT DMG.
            out["cd"] = self.p(1800703) * self.stat(s, self.i, "cd") + self.p(1800703, 1)
        if actor == self.i and self.genesis:
            out["flat_atk"] = self.genesis_atk
            out["crit"] += self.genesis_crit
        return out

    def memo_mods(self, s, owner):
        # At E0 selecting only one of the two actors must not buff both.
        return {"true": self._boost(s, owner, True) - self._boost(s, owner, False)}

    def _tick_support(self, j):
        if j in self.support:
            self.support[j] -= 1
            if self.support[j] <= 0:
                del self.support[j]

    def event(self, s, event, **kw):
        actor = kw.get("actor")
        if event == "energy" and self.present:
            self.energy_remainder += kw["amount"]
            whole = floor((self.energy_remainder + 1e-8) / self.p(4, 2))
            self.energy_remainder -= whole * self.p(4, 2)
            self._charge(s, whole * .01)
        elif event == "turn_start" and actor == self.i:
            self.extra_energy_used = False
        elif event == "turn_end" and not kw["extra"]:
            self._tick_support(actor)
        elif event == "before_action" and self.e >= 4 and not self._max_energy(s, actor):
            self._charge(s, self.rank(4))

    def memo_event(self, s, event, owner, **kw):
        if event == "start" and self.e >= 4 and not self._max_energy(s, owner):
            self._charge(s, self.rank(4))
        elif event == "retire":
            self.support.pop(10 + owner, None)
        elif event == "action":
            self._tick_support(10 + owner)
            if self.e >= 2 and owner != self.i and not self.extra_energy_used:
                self.extra_energy_used = True
                self.gain(s, self.rank(2))

    def ode(self, s, targeted, params):
        self.genesis = params
        cyrene = next(k for k in s.kits if isinstance(k, Cyrene))
        self.genesis_atk = params[0] * s.ally_max_hp[cyrene.i]
        self.genesis_crit = params[1] * self.stat(s, cyrene.i, "crit")


class Castorice(Memomaster):
    key = "Netherwing"
    aggro = 0  # Backup unit, outside ordinary enemy targeting.
    # Castorice_RefreshMaxSpecialSP at Equilibrium >=5 uses 5.3125 * 80^2.
    CAP = 34000.

    def setup(self, s):
        super().setup(s)
        self.bud = 0.
        s.energy[self.i] = 0.
        self.converted = {}
        self.stacks = self.stack_time = 0
        self.roar = [0] * len(s.units)
        self.turns = self.breaths = self.chain = 0
        self.chain_targets = []
        self.free_breaths = 0
        self.enhanced_rebate = False
        self.overflow_rule = ()
        self.wings_bonus = 0.
        self.wings_pending = False
        self.exploding = False
        self.moon_available = True
        self.moon_group = False
        self.moon = {}

    def accepts_energy(self, s):
        return False

    def memo_max(self, s):
        return self.p(3, 2) * self.CAP

    def memo_friendly(self, s):
        return self.present and self.fraction > 0 and not self.wings_pending

    def entry(self, s):
        if s.use_tech[self.i] and s.tech_starter == self.i:
            self._dragon(s, self.p(7, 1))
        else:
            self.bud = self.CAP * self.p(7, 3)
            self._display(s)

    def _display(self, s):
        # Keep the common bar readable as percent Newbud, never regular Energy.
        s.energy[self.i] = self.bud * 100 / self.CAP

    def after_entry(self, s):
        if self.present:
            self._party_cost(s, self.p(7))

    def ult_ready(self, s):
        return not self.present and self.bud >= self.CAP - 1e-7

    def _dragon(self, s, fraction=1.):
        self.wings_bonus = 0.
        if self.overflow_rule:
            _, bonus, _, _, more, count = self.overflow_rule
            overflow = max(0., self.bud / self.CAP - 1.) * 100
            self.wings_bonus = overflow * (bonus + (more if len(s.live_targets()) <= count else 0.))
        self.bud = 0.
        self._display(s)
        self.breaths = self.chain = self.turns = 0
        self.wings_pending = False
        self.roar = [int(self.p(1140705, 1))] * len(s.units)
        self._create(s, self.p(3), 1., fraction)
        if self.e >= 2:
            self.free_breaths = int(self.rank(2))
            self.enhanced_rebate = True
            s._adv_gauge(self.i, 10000.)

    def ult(self, s, arg):
        self._dragon(s)

    def activate_ultimate(self, s):
        # Cyrene's opening Ultimate fills special resources too.
        self.bud = max(self.bud, self.CAP)
        self._display(s)

    def ode(self, s, targeted, params):
        self.overflow_rule = params

    def _convert(self, s, amount):
        if self.exploding or self.wings_pending:
            return
        if self.present:
            self.fraction = min(1., self.fraction + amount / self.memo_max(s))
        else:
            cap = 1 + (self.overflow_rule[2] if self.overflow_rule else 0)
            self.bud = min(self.CAP * cap, self.bud + amount)
            self._display(s)

    def _lost(self, s, amount, own_dragon=False):
        self.stacks = min(self.stacks + 1, int(self.p(4, 2)))
        self.stack_time = int(self.p(4, 3))
        if not own_dragon:
            self._convert(s, amount)

    def _healed(self, s, target, amount):
        used = self.converted.get(target, 0.)
        gain = max(0., min(amount * self.trace(101), self.CAP * self.trace(101, 1) - used))
        self.converted[target] = used + gain
        self._convert(s, gain)

    def _party_cost(self, s, fraction):
        for j, hp in enumerate(s.ally_hp):
            if hp > 0:
                self.drain(s, j, fraction * hp)
        for kit in _memos(s):
            if kit is not self:
                kit._lose(s, fraction * kit.memo_hp(s))

    def actions(self, s):
        codes = [-1] if self.present else s._enemy_target_options()
        return _basics(s, self.i) + [("skill", self.i, t) for t in codes]

    def _mods(self, s, t, dragon=True):
        mods = {}
        if self.e >= 1:
            ratio = s.boss_hp / BOSS_HP[s.phase] if t == "boss" else t.hp / t.max_hp
            if ratio <= self.rank(1):
                mods["final"] = self.rank(1, 3 if ratio <= self.rank(1, 1) else 2) - 1
        if dragon:
            mods["ignore_weakness"] = self.e >= 6
            mods["dmg"] = min(self.chain, self.trace(103, 1)) * self.trace(103)
        return mods

    def act(self, s, kind, arg):
        if kind == "basic":
            _hp_basic(self, s, arg, portions=(.2, .8))
            return
        if self.present:
            self._party_cost(s, self.p(9))
            targets = s.live_targets()
            for t in targets:
                self.hit(s, t, self.p(9, 1), stat="hp", tough=10, mods=self._mods(s, t, False))
                self._memo_hit(s, t, self.p(9, 2), "skill", stat="hp", tough=10,
                               mods=self._mods(s, t))
            if self.enhanced_rebate:
                self.enhanced_rebate = False
                self.bud = min(self.CAP, self.bud + self.rank(2, 2) * self.CAP)
                self._display(s)
            self.finish(s, targets, "skill", is_summon=True)
        else:
            self._party_cost(s, self.p(2))
            center, adjacent = s._blast(arg)
            targets = [center, *adjacent]
            self.hit(s, center, self.p(2, 1), stat="hp", tough=20)
            for t in adjacent:
                self.hit(s, t, self.p(2, 2), stat="hp", tough=10)
        self.finish(s, targets)

    def summon_turn(self, s, key):
        _memo_event(s, "start", self.i)
        self.chain = 0
        self.chain_targets.clear()
        self.turns += 1
        self.speed_bonus = 0.
        self._update_memo_speed(s)
        self.choose(s, key)

    def choices(self, s, key):
        return [("claw", self.i, -1), ("breath", self.i, -1)]

    def _remember_targets(self, s, targets):
        # Multiple Breath inputs belong to one attack, even when a target
        # dies during an earlier ten-packet breath. Save only stable IDs.
        for t in targets:
            code = self.code(s, t)
            if code not in self.chain_targets:
                self.chain_targets.append(code)

    def _finish_chain(self, s):
        targets = ["boss" if code == -10 else s.adds[-11 - code]
                   for code in self.chain_targets if code == -10 or 0 <= -11 - code < len(s.adds)]
        self.chain_targets.clear()
        self.finish(s, targets, "summon", is_summon=True)
        self._memo_done(s)
        self.chain = 0

    def choose_action(self, s, key, kind, arg):
        targets = s.live_targets()
        self._remember_targets(s, targets)
        if kind == "claw":
            for t in targets:
                self._memo_hit(s, t, self.p(1140701), tough=10, stat="hp", mods=self._mods(s, t))
            self._finish_chain(s)
            if self.turns >= self.p(3, 1):
                self._wings(s)
            return

        finisher = self.free_breaths == 0 and self.fraction <= self.p(1140702, 4) + 1e-8
        if self.free_breaths:
            self.free_breaths -= 1
        else:
            self._lose(s, self.memo_max(s) * self.p(1140702))
        self.breaths += 1
        self.chain += 1
        coef = self.p(1140702, min(self.breaths, 3))
        # BPLoopMax = 10, equal fractions of damage and toughness.
        for _ in range(10):
            for t in targets:
                self._memo_hit(s, t, coef / 10, tough=1, stat="hp", mods=self._mods(s, t))
        if finisher:
            self._wings(s)
        elif not any(t == "boss" or not t.pending_refill for t in s.live_targets()):
            self.speed_bonus = self.trace(102, 2)
            self._update_memo_speed(s)
            self._finish_chain(s)
        else:
            self.choose(s, key)

    def _die(self, s):
        if not self.wings_pending:
            self.wings_pending = True
            self.follow(s, "wings")

    def resolve(self, s, key, arg):
        if key == "wings" and self.wings_pending:
            self._wings(s)

    def _wings(self, s):
        self.wings_pending = False
        self.exploding = True
        coef, hits, rate, flat = self.params(1140706)
        targets = []
        for _ in range(int(hits + (self.rank(6, 1) if self.e >= 6 else 0))):
            live = s.live_targets()
            if not live:
                break
            t = s._random_target("Netherwing", live)
            self._memo_hit(s, t, coef + self.wings_bonus, stat="hp", tough=5,
                           mods=self._mods(s, t))
            _add_unique(targets, t)
        self._remember_targets(s, targets)
        # Healing takes place while Netherwing is still on field and cannot
        # generate Newbud for the next summon.
        amount = rate * s.ally_max_hp[self.i] + flat
        for j in range(len(s.units)):
            self.heal(s, j, amount)
        for k in _memos(s):
            if k is not self:
                k.restore(s, amount, self.i)
        self._finish_chain(s)
        self._retire(s)
        self.exploding = False

    def stats(self, s, actor, target, tag):
        out = {"dmg": self.p(1140705) if self.roar[actor] else 0.,
               "pen": self.p(3, 3) if self.present else 0.,
               "heal_taken": self.rank(4) if self.e >= 4 else 0.}
        if actor == self.i:
            out["dmg"] += self.p(4, 1) * self.stacks
            if self.e >= 6:
                out["pen"] += self.rank(6)
            if s.ally_hp[actor] >= self.trace(102) * s.ally_max_hp[actor]:
                out["spd"] = self.trace(102, 1)
        return out

    def _backup(self, s, j, packet, key):
        if not self.present or self.wings_pending:
            return
        shield = s.ally_shield[j] if key == "damage" else 0.
        overflow = packet[key] - max(0., s.ally_hp[j] + shield - 1.)
        if overflow > 0:
            packet[key] -= overflow
            self._lose(s, overflow * self.p(1140703), lethal=True)

    def event(self, s, event, **kw):
        j = kw.get("actor")
        if event == "hp":
            if kw["delta"] < 0:
                self._lost(s, -kw["delta"])
            elif kw["delta"] > 0:
                self.moon.pop(j, None)
        elif event == "heal":
            self._healed(s, j, kw["amount"])
        elif event == "before_damage":
            self._backup(s, j, kw["packet"], "damage")
        elif event == "before_drain":
            self._backup(s, j, kw["packet"], "amount")
        elif event == "fatal":
            if s.ally_hp[j] > 0 or (isinstance(s.kits[j], MortenaxBlade) and s.kits[j].zone):
                return
            Mooncocoon.rescue(self, s, j)
        elif event == "turn_start" and not kw["extra"]:
            self.moon_group = False
            Mooncocoon.check(self, s, j, turn=True)
        elif event == "turn_end" and not kw["extra"]:
            self.roar[j] = _tick(self.roar[j])
            if j == self.i:
                self.stack_time = _tick(self.stack_time)
                if not self.stack_time:
                    self.stacks = 0
        elif event in ("after_action", "enemy_turn", "before_action", "summon_turn"):
            self.converted.clear()
            self.moon_group = False
            for k, (_, shield) in list(self.moon.items()):
                if s.ally_shield[k] > shield:
                    del self.moon[k]

    def memo_event(self, s, event, owner, **kw):
        if event == "loss":
            self._lost(s, kw["amount"], own_dragon=owner == self.i)
        elif event == "heal" and owner != self.i:
            self._healed(s, 10 + owner, kw["amount"])
        elif event == "action":
            self.converted.clear()


class Hyacine(Memomaster):
    key = "Little Ica"

    def setup(self, s):
        super().setup(s)
        self.rain = self.tech = 0
        self.speed_up = [0] * len(s.units)
        self.memo_haste = {}
        self.first = True
        self.tally = 0.
        self.heal_stacks = self.stack_time = 0
        self.pending = set()
        self.ode_time = self.ode_rate = 0
        self.ica_healing = False

    def memo_max(self, s):
        return self.p(4) * s.ally_max_hp[self.i]

    def entry(self, s):
        if s.use_tech[self.i]:
            self.tech = int(self.p(7, 3))

    def after_entry(self, s):
        if self.tech:
            self._all_heal(s, self.p(7) * s.ally_max_hp[self.i] + self.p(7, 1))

    def _summon_ica(self, s):
        if not self.present:
            self._create(s)
            self.gain(s, self.p(1140905) + (self.p(1140905, 1) if self.first else 0))
            self.first = False

    def _die(self, s):
        self._retire(s)
        self.pending.clear()
        self.heal_stacks = self.stack_time = 0
        s._adv_gauge(self.i, 10000 * self.p(1140906))

    def _credit(self, amount):
        self.tally += amount * (1 + (self.ode_rate if self.ode_time and not self.ica_healing else 0))
        if self.present:
            self.heal_stacks = min(self.heal_stacks + 1, int(self.p(4, 4)))
            self.stack_time = int(self.p(4, 3))

    def _heal_one(self, s, j, amount):
        memo = j >= 10
        if memo:
            unit = s.kits[j - 10]
            if not getattr(unit, "present", False):
                return
            ratio = unit.fraction
        else:
            ratio = s.ally_hp[j] / s.ally_max_hp[j]
        if ratio <= self.trace(101, 1):
            # Healing bonuses are additive. Kit.heal includes the default bonus.
            bonus = self.stat(s, self.i, "healing")
            amount *= 1 + self.trace(101, 2) / (1 + bonus)
        if memo:
            unit.restore(s, amount, self.i)
        else:
            self.heal(s, j, amount)

    def _all_heal(self, s, amount, own_ica=None):
        for j in range(len(s.units)):
            self._heal_one(s, j, amount)
        for k in _memos(s):
            value = own_ica if k is self and own_ica is not None else amount
            self._heal_one(s, 10 + k.i, value)

    def _react(self, s):
        if not self.pending or not self.present or self.ica_healing:
            return
        targets, self.pending = sorted(self.pending), set()
        self.ica_healing = True
        cost, rate, flat, all_rate, all_flat = self.params(1140903)
        self._lose(s, cost * self.memo_max(s), lethal=True)
        hp = s.ally_max_hp[self.i]
        for j in targets:
            self._heal_one(s, j, rate * hp + flat)
        if self.rain:
            self._all_heal(s, all_rate * hp + all_flat)
        self.ica_healing = False

    def actions(self, s):
        return _basics(s, self.i) + ([("skill", self.i, -1)] if s.sp else [])

    def _refresh(self, s, ultimate):
        self._summon_ica(s)
        for j in range(len(s.units)):
            s.cleanse(j)
        hp = s.ally_max_hp[self.i]
        side, offset = (3, 5) if ultimate else (2, 2)
        self._all_heal(s, hp * self.p(side) + self.p(side, 1),
                       hp * self.p(side, offset) + self.p(side, offset + 1))
        self.ode_time = _tick(self.ode_time)

    def act(self, s, kind, arg):
        if kind == "basic":
            _hp_basic(self, s, arg)
        else:
            self.sp(s, -1)
            self._refresh(s, False)
            self.gain(s, 30)

    def ult(self, s, arg):
        self.pay_ult(s)
        self._refresh(s, True)
        self.rain = int(self.p(3, 4))

    def ode(self, s, targeted, params):
        self.ode_time, self.ode_rate = 2, params[0]
        if targeted:
            self.gain(s, params[1])

    def resolve(self, s, key, arg):
        if key != "rainclouds" or not self.present:
            return
        _memo_event(s, "start", self.i)
        targets = s.live_targets()
        damage = self.p(1140901) * self.tally
        self.tally *= 1 - (self.rank(6) if self.e >= 6 else self.p(1140901, 1))
        for t in targets:
            self._memo_hit(s, t, 0., stat="flat", flat=damage, tough=10,
                           mods={"dmg": self.heal_stacks * self.p(4, 2)})
        self.finish(s, targets, "summon", is_summon=True)
        self.gain(s, 5)
        self._memo_done(s)
        self.stack_time = _tick(self.stack_time)
        if not self.stack_time:
            self.heal_stacks = 0

    def stats(self, s, actor, target, tag):
        out = {"hp": self.p(7, 2) if self.tech else 0.}
        if self.rain:
            out["hp"] += self.p(3, 2) + (self.rank(1) if self.e else 0)
            out["flat_hp"] = self.p(3, 3)
        if self.speed_up[actor]:
            out["spd"] = self.rank(2)
        if self.present and self.e >= 6:
            out["pen"] = self.rank(6, 1)
        if actor == self.i:
            out["crit"] = self.trace(101)
            out["res"] = self.trace(102)
            excess = s.spd[actor] - self.trace(103)
            if excess > 0:
                out["hp"] += self.trace(103, 1)
                speed = min(floor(excess + 1e-8), self.trace(103, 4))
                out["healing"] = speed * self.trace(103, 3)
                if self.e >= 4:
                    out["cd"] = speed * self.rank(4, 1)
        return out

    def event(self, s, event, **kw):
        j = kw.get("actor")
        if event == "hp" and kw["delta"] < 0:
            if self.present:
                self.pending.add(j)
            if self.e >= 2:
                self.speed_up[j] = int(self.rank(2, 1))
        elif event == "heal" and kw.get("source") == self.i:
            self._credit(kw["amount"])
        elif event == "attack" and self.e and self.rain:
            memo = kw.get("is_summon", False) or kw["tag"] == "summon"
            self._heal_one(s, j + (10 if memo and isinstance(s.kits[j], Memomaster) else 0),
                           self.rank(1, 1) * s.ally_max_hp[self.i])
        elif event in ("turn_start", "enemy_turn", "after_action", "summon_turn"):
            self._react(s)
            if event == "turn_start" and not kw["extra"]:
                self.speed_up[j] = _tick(self.speed_up[j])
                if j == self.i:
                    self.rain = _tick(self.rain)
                    self.tech = _tick(self.tech)
            if event == "after_action" and j == self.i and self.rain and self.present:
                self.follow(s, "rainclouds")

    def memo_event(self, s, event, owner, **kw):
        k = s.kits[owner]
        if event == "loss" and k.memo_friendly(s):
            if owner != self.i and self.present:
                self.pending.add(10 + owner)
            if self.e >= 2 and k.native_speed:
                self.memo_haste[owner] = int(self.rank(2, 1))
                k.haste = self.rank(2)
                k._update_memo_speed(s)
        elif event == "start" and owner in self.memo_haste:
            self.memo_haste[owner] -= 1
            if not self.memo_haste[owner]:
                del self.memo_haste[owner]
                k.haste = 0.
                k._update_memo_speed(s)
        elif event == "retire":
            self.pending.discard(10 + owner)
            self.memo_haste.pop(owner, None)
        elif event == "heal" and kw.get("source") == self.i:
            self._credit(kw["amount"])
        elif event == "action":
            self._react(s)


class Evernight(Memomaster):
    key = "Evey"
    aggro = 125 * 4  # base 125, +300% Solitude, Drifting, In Murk

    def setup(self, s):
        super().setup(s)
        self.memoria = self.riddle_charges = 0
        self.riddle = self.advanced = False
        self.skill_time = self.loss_time = self.ability_time = 0
        self.rem_count = min(4, max(1, sum(_is_rem(u) for u in s.units)))
        self.last_target = -10
        self.departure_spd = 0.
        self.ode_params = ()

    def entry(self, s):
        self._spawn(s)
        self.gain(s, self.trace(102, 1))
        self._more(s, self.trace(102, 2))
        if s.use_tech[self.i]:
            self.skill_time = int(self.p(2, 1))
            self._more(s, self.p(7))

    def memo_max(self, s):
        return self.p(4, 4) * s.ally_max_hp[self.i]

    def _spawn(self, s):
        if not self.present:
            self._create(s, self.p(4, 3), 1.)

    def _die(self, s, consumed=0):
        self._retire(s)
        base, per, cap = self.params(1141306)
        self.departure_spd = base + per * min(cap, consumed)
        self.advanced = False

    def _more(self, s, amount):
        self.memoria += int(amount) + (int(self.rank(2)) if self.e >= 2 else 0)
        if self.memoria >= self.p(4, 5):
            s.cleanse(self.i)
            if self.present and not self.advanced:
                self.advanced = True
                self.advance_summon(s, self.key, 1.)

    def _lost(self, s):
        self.loss_time = int(self.p(4, 2))
        self._more(s, self.p(4))

    def _ability(self, s, memo):
        # OnBeforeSkillUse consumes HP on the unit taking this action.
        if memo:
            self._lose(s, self.trace(101, 1) * self.memo_hp(s))
        else:
            self.drain(s, self.i, self.trace(101, 1) * s.ally_hp[self.i])
        self.ability_time = int(self.trace(101, 3))
        self._ally_ability(s)

    def _ally_ability(self, s):
        self.gain(s, self.trace(102, 3))
        self._more(s, self.trace(102))

    def actions(self, s):
        return _basics(s, self.i) + [("skill", self.i, -1)]

    def act(self, s, kind, arg):
        self._ability(s, False)
        if kind == "basic":
            self.last_target = arg
            _hp_basic(self, s, arg)
            return
        self.drain(s, self.i, self.p(2, 5) * s.ally_hp[self.i])
        if self.present:
            self.restore(s, self.p(2, 3) * self.memo_max(s), self.i)
        else:
            self._spawn(s)
        self.skill_time = int(self.p(2, 1))
        self._more(s, self.p(2, 2))
        if self.riddle:
            self._more(s, self.p(2, 4))
        if self.ode_params:
            self._more(s, self.ode_params[1])
        self.gain(s, 30)

    def ult(self, s, arg):
        self.pay_ult(s)
        self._ability(s, False)
        self._spawn(s)
        targets = s.live_targets()
        for t in targets:
            self._memo_hit(s, t, self.p(3) * self.p(4, 4), "ult", stat="hp", tough=30)
        self.finish(s, targets, "ult", is_summon=True)
        self.riddle = True
        self.riddle_charges += int(self.p(3, 1) + (self.rank(2, 1) if self.e >= 2 else 0))
        s.cleanse(self.i)
        if self.ode_params:
            self._more(s, self.ode_params[1])

    def summon_turn(self, s, key):
        _memo_event(s, "start", self.i)
        primary = s._resolve_enemy_target(self.last_target)
        # Skill selection precedes losses from the OnBeforeSkillUse hook.
        dew = self.memoria >= self.p(1141307, 2) and not s.cc[self.i]
        self._ability(s, True)
        if not dew:
            base, per, step, more = self.params(1141301)
            coef = (base + per * (self.memoria // step)) * self.p(4, 4)
            for weight in (.1, .1, .1, .1, .1, .5):
                self._memo_hit(s, primary, coef * weight, tough=weight * 10, stat="hp")
            self.finish(s, [primary], "summon", is_summon=True)
            self._more(s, more)
            self.gain(s, 20)
            self._memo_done(s)
            return
        count = self.memoria
        targets = s.live_targets()
        for t in targets:
            main = t is primary
            damage = self.p(1141307, 0 if main else 1) * count * self.p(4, 4)
            self._memo_hit(s, t, damage, stat="hp", tough=30 if main else 20,
                           mods={"dmg": self.ode_params[0] if self.ode_params else 0.})
        self.finish(s, targets, "summon", is_summon=True)
        self.memoria = 0
        self.riddle_charges = _tick(self.riddle_charges)
        self.sp(s, 1)
        self.gain(s, 10)
        self._die_after_dew(s, count)
        self._memo_done(s)

    def _die_after_dew(self, s, count):
        # The lethal HP cost is paid after consuming all stacks. This triggers
        # the HP-loss Talent again, including on the action that removes Evey.
        lost = self.memo_hp(s)
        self._die(s, count)
        _memo_event(s, "loss", self.i, amount=lost)
        if self.e >= 6:
            self._more(s, floor(count * self.rank(6) + 1e-8))

    def stats(self, s, actor, target, tag):
        out = {"vuln": self.p(3, 3) if self.riddle else 0.}
        if self.e >= 6:
            out["pen"] = self.rank(6, 1)
        if actor == self.i:
            out["spd"] = self.departure_spd
            out["crit"] = self.trace(101)
            out["cd"] = ((self.rank(2, 2) if self.e >= 2 else 0.)
                         + (self.p(4, 1) if self.loss_time else 0.)
                         + (self.trace(101, 2) if self.ability_time else 0.))
            out["dmg"] = ((self.p(1141303) if self.present else 0.)
                          + (self.p(3, 2) if self.riddle else 0.))
        return out

    def memo_mods(self, s, owner):
        out = {}
        if self.skill_time:
            ratio = self.p(2) + (self.ode_params[2] if self.ode_params else 0.)
            out["cd"] = self.trace(103, self.rem_count - 1) + ratio * self.stat(s, self.i, "cd")
        if self.e:
            out["final"] = self.rank(1, max(0, 4 - max(1, len(s.live_targets())))) - 1
        if self.e >= 4:
            out["wbe"] = self.rank(4) + (self.rank(4, 1) if owner == self.i else 0)
        return out

    def event(self, s, event, **kw):
        if kw.get("actor") == self.i:
            if event == "hp" and kw["delta"] < 0:
                self._lost(s)
            elif event == "turn_start" and not kw["extra"]:
                self.departure_spd = 0.
                self.skill_time = _tick(self.skill_time)
                self.loss_time = _tick(self.loss_time)
                self.ability_time = _tick(self.ability_time)
                if not self.riddle_charges:
                    self.riddle = False
        if (self.riddle or self.memoria >= self.p(4, 5)) and s.cc[self.i]:
            s.cleanse(self.i)

    def memo_event(self, s, event, owner, **kw):
        if event == "loss" and owner == self.i:
            self._lost(s)
        elif event == "start" and owner != self.i:
            self._ally_ability(s)

    def ode(self, s, targeted, params):
        self.ode_params = params


class Cyrene(Memomaster):
    # Out of Bounds. Demiurge has no independent action gauge or HP target.
    key = "Demiurge"
    aggro = 0
    ODES = {
        "8007": 1141513, "8008": 1141513, "1402": 1141514,
        "1403": 1141515, "1404": 1141516, "1407": 1141517,
        "1405": 1141518, "1409": 1141519, "1406": 1141520,
        "1408": 1141521, "1410": 1141522, "1412": 1141523,
        "1413": 1141524, "1414": 1141525,
    }
    AURAS = {"1409", "1414"}

    def setup(self, s):
        super().setup(s)
        self.recollection = 0
        s.energy[self.i] = 0.
        self.zone = self.story = self.minuets = self.egos = 0
        self.future = set(range(len(s.units))) - {self.i}
        self.contributors = set()
        self.odes = set()
        self.passage = 0
        self.generic = [0] * len(s.units)

    def memo_max(self, s):
        return s.ally_max_hp[self.i] * self.p(3)

    def memo_hp(self, s):
        return s.ally_hp[self.i] if self.present else 0.

    def accepts_energy(self, s):
        return False

    def entry(self, s):
        count = sum(str(u.char_id) in self.ODES or _is_rem(u)
                    for j, u in enumerate(s.units) if j != self.i)
        if count:
            self._collect(s, self.trace(102, count - 1))
        if self.e >= 2:
            self._collect(s, self.rank(2))
        if s.use_tech[self.i] and s.active_dim_slot in (-1, self.i):
            self.zone = int(self.p(2, 1))

    def _collect(self, s, amount):
        old = self.recollection
        self.recollection = min(self.recollection + int(amount), int(self.p(4, 2)))
        s.energy[self.i] = self.recollection
        if old < self.p(4, 3) <= self.recollection:
            s.cleanse(self.i)

    def actions(self, s):
        legal = _basics(s, self.i)
        if s.sp > 0 and not self.present:
            legal.append(("skill", self.i, -1))
        return legal

    def act(self, s, kind, arg):
        if kind == "skill":
            self.sp(s, -1)
            self._collect(s, self.p(2, 2))
            self.zone = int(self.p(2, 1))
        elif self.present:
            self._collect(s, self.p(8, 1))
            t = s._resolve_enemy_target(arg)
            targets = s.live_targets()
            self.hit(s, t, self.p(8, 2), "basic", tough=10, stat="hp")
            for p in (.3, .7):
                for target in targets:
                    self.hit(s, target, self.p(8) * p, "basic", tough=5 * p, stat="hp")
            self.finish(s, targets, "basic")
        else:
            self._collect(s, self.p(1, 1))
            _hp_basic(self, s, arg)

    def ult_ready(self, s):
        return self.recollection >= self.p(4, 4 if self.present else 3)

    def activate_ultimate(self, s):
        self._collect(s, max(0, self.p(4, 4 if self.present else 3) - self.recollection))

    def ult_targets(self, s):
        # -1 chooses manual Minuet. Fold the immediate Ode input into the
        # Ultimate branch so no unrelated turn can intervene.
        return [-1] + [j for j, u in enumerate(s.units)
                       if j != self.i and s.ally_hp[j] > 0
                       and (str(u.char_id) not in self.ODES or str(u.char_id) == "1403"
                            or hasattr(s.kits[j], "ode"))]

    def _open(self, s):
        self._create(s)
        s.refresh_stats()
        for j, u in enumerate(s.units):
            s.cleanse(j)
            if j == self.i:
                continue
            other = s.kits[j]
            if hasattr(other, "activate_ultimate"):
                other.activate_ultimate(s)
            elif j == s.sw_slot:
                s.mmr = max(s.mmr, 60)
            elif j == s.aha_slot:
                s.aha_wish = max(s.aha_wish, 8)
            else:
                full = 240 if j == s.eva_slot else (u.max_energy or 0)
                s.gain_energy(j, fixed=max(0., full - s.energy[j]))
        if self.e >= 6:
            _advance_party(s, self.rank(6))
        self.story += 1

    def _apply_odes(self, s, arg):
        for j, u in enumerate(s.units):
            cid = str(u.char_id)
            if j != arg and cid not in self.AURAS:
                continue
            if cid in self.ODES:
                if cid == "1403":
                    self.passage = int(self.p(1141515))
                elif hasattr(s.kits[j], "ode"):
                    s.kits[j].ode(s, j == arg, self.params(self.ODES[cid]))
            elif j == arg:
                self.generic[j] = int(self.p(1141502, 2))
            if j == arg:
                self.odes.add(j)

    def ult(self, s, arg):
        self.recollection -= int(self.p(14))
        s.energy[self.i] = self.recollection
        if not self.present:
            self._open(s)
        self.story += 1
        if arg < 0:
            self._minuet(s, ego=False)
        else:
            _memo_event(s, "start", self.i)
            self._apply_odes(s, arg)
            self._memo_done(s, attack=False)
        if self.story >= self.p(1141526, 1):
            self.story = 0
            self.follow(s, "ego")

    def resolve(self, s, key, arg):
        if key in ("ego", "genesis") and self.present:
            self._minuet(s, ego=key == "ego")

    def _minuet(self, s, ego):
        _memo_event(s, "start", self.i)
        self._apply_odes(s, -1)
        bounces = len(self.contributors)
        if ego:
            self.egos += 1
            if self.e >= 1:
                self._collect(s, self.rank(1))
                bounces += int(self.rank(1, 1))
            if self.e >= 6 and self.egos >= 2:
                _advance_party(s, self.rank(6, 2))
        targets = s.live_targets()
        for t in targets:
            self._memo_hit(s, t, self.p(1141501), tough=10, stat="hp")
        rate = self.p(1141526)
        if self.e >= 4:
            rate += self.rank(4) * min(self.minuets, self.rank(4, 1))
        for _ in range(bounces):
            live = s.live_targets()
            if not live:
                break
            t = s._random_target("Demiurge", live)
            self._memo_hit(s, t, rate, tough=5 / 3, stat="hp")
            _add_unique(targets, t)
        self.finish(s, targets, "summon", is_summon=True)
        self.minuets += 1
        self._memo_done(s)

    def stats(self, s, actor, target, tag):
        out = {"dmg": self.p(4, 1)}
        if self.zone or self.present:
            out["true"] = self.p(2)
            if self.e >= 2:
                out["true"] += min(len(self.odes) * self.rank(2, 2), self.rank(2, 3))
        if self.generic[actor]:
            out["dmg"] += self.p(1141502, 1)
        if self.present and actor == self.i:
            out["crit"] = self.p(3, 2)
            out["hp"] = self.p(1141503)
        if s.spd[self.i] >= self.trace(103):
            out["dmg"] += self.trace(103, 3)
            if actor == self.i:
                excess = min(self.trace(103, 2), floor(s.spd[self.i] - self.trace(103) + 1e-8))
                out["pen"] = self.trace(103, 1) * excess
        if self.e >= 6 and self.egos:
            out["ignore"] = self.rank(6, 1)
        if self.passage and str(s.units[actor].char_id) == "1403":
            out["ignore"] = out.get("ignore", 0.) + self.p(1141515, 1)
        return out

    def event(self, s, event, **kw):
        actor = kw.get("actor")
        if event == "hp" and actor == self.i and self.present:
            # Demiurge's HPSync directly sets HP. There is no second HealHP.
            self.fraction = s.ally_hp[self.i] / s.ally_max_hp[self.i]
            if kw["delta"] < 0:
                _memo_event(s, "loss", self.i, amount=-kw["delta"] * self.p(3))
        elif event == "turn_start" and actor == self.i and not kw["extra"]:
            self.zone = _tick(self.zone)
        elif event == "turn_end" and not kw["extra"]:
            self.generic[actor] = _tick(self.generic[actor])
        elif event == "after_action" or (event == "attack" and kw["tag"] == "fua"):
            if actor == self.i:
                self.future = set(range(len(s.units))) - {self.i}
            elif actor in self.future:
                self.future.remove(actor)
                self.contributors.add(actor)
                self._collect(s, self.p(4))

    def memo_event(self, s, event, owner, **kw):
        if event == "action" and owner != self.i:
            self.contributors.add(10 + owner)
            self._collect(s, self.p(4))
        elif event == "genesis" and owner in self.odes:
            self.follow(s, "genesis")


class MortenaxBlade(Kit):
    key = "Infinite Fury"
    bind = "Balefire Bind"
    taunt = "Mortenax Taunt"

    def setup(self, s):
        self.overflow = 0.
        self.zone = False
        self.charge = 0
        self.tech = 0
        self.fua_ults = self.e >= 2
        self.hp_charge_used = self.pending = False
        self.nihility = any(i != self.i and u.path.lower() in ("nihility", "warlock")
                            for i, u in enumerate(s.units))

    def _restore_floor(self, s):
        due = self.trace(101) * s.units[self.i].max_energy - s.energy[self.i]
        if due > 0:
            self.gain(s, due, fixed=True)

    def entry(self, s):
        self._restore_floor(s)
        # 150707 starts combat with a 20-point Fire stance attack. The
        # entry strike precedes the stage's Ranger force fields.
        if s.use_tech[self.i] and s.tech_starter == self.i and s.has_weakness("boss", "Fire"):
            s._apply_dmg("boss", 0., tough_dmg=20., killer=self.i)

    def after_entry(self, s):
        if s.use_tech[self.i] and s.tech_starter == self.i:
            self.tech = int(self.p(7, 1))
            for t in s.live_targets():
                self.debuff(s, t, self.taunt, turns=1, chance=1000.)

    def taunt_target(self, s, target):
        return self.i if self.has_debuff(s, target, self.taunt) else -1

    def _end_zone(self, s):
        self.zone = False
        self.hp_charge_used = self.pending = False
        self.charge = 0
        self.dismiss(s, self.key)
        self._restore_floor(s)

    def summon_turn(self, s, key):
        self._end_zone(s)

    def _bind(self, s, target):
        if target is not None:
            self.debuff(s, target, self.bind, turns=int(self.p(3, 7)), chance=1000.)

    def _charge(self, s, amount=1):
        limit = int(self.rank(2, 1) if self.e >= 2 else self.p(4))
        self.charge = min(self.charge + amount, limit)
        if self.charge == limit and s.ally_hp[self.i] > 1 and not self.pending:
            self.charge = 0
            self.pending = True
            self.gain(s, self.p(4, 1))
            self.follow(s, "rain")

    def actions(self, s):
        out = _basics(s, self.i)
        if self.zone and s.ally_hp[self.i] > 1:
            out.append(("skill", self.i, -1))
        return out

    def _rain(self, s, tag):
        base, count, bounce, cost = self.params(2)
        self.drain(s, self.i, cost * s.ally_max_hp[self.i])
        self.gain(s, 30)
        targets = s.live_targets()
        for t in targets:
            self.hit(s, t, base, tag, tough=10, stat="hp")
        for _ in range(int(count)):
            live = s.live_targets()
            if not live:
                break
            t = s._random_target("Rain of Blades", live)
            self.hit(s, t, bounce, tag, tough=5, stat="hp")
            _add_unique(targets, t)
        self.finish(s, targets, tag)

    def resolve(self, s, key, arg):
        if key == "rain" and self.zone and self.pending:
            self.pending = False
            if s.ally_hp[self.i] > 1:
                self._rain(s, "fua")
                if self.e >= 1:
                    self.advance_summon(s, self.key, -self.rank(1, 1))

    def act(self, s, kind, arg):
        if kind == "basic":
            target = s._resolve_enemy_target(arg)
            if self.zone:
                _hp_basic(self, s, arg, 8, (.2,) * 5)
            else:
                _hp_basic(self, s, arg)
            if target is not None:
                self.debuff(s, target, self.taunt, turns=1, chance=1000.)
        else:
            self._rain(s, "skill")

    def ult(self, s, arg):
        saved, self.overflow = self.overflow, 0.
        self.pay_ult(s)
        if saved:
            self.gain(s, saved, fixed=True)
        targets = s.live_targets()
        if self.zone:
            damage = self.p(14) * (self.rank(6) if self.e >= 6 else 1.)
            for t in targets:
                self.hit(s, t, damage, "ult", tough=20, stat="hp")
            self.finish(s, targets, "ult")
        else:
            for t in targets:
                self._bind(s, t)
            self.drain(s, self.i, self.p(3) * s.ally_max_hp[self.i])
            self.zone = True
            self.summon(s, self.key, self.p(3, 4))

    def stats(self, s, actor, target, tag):
        out = {"dmg": self.rank(2) if self.e >= 2 and tag in ("fua", "ult") else 0.}
        if target is not None and self.has_debuff(s, target, self.bind):
            out["ignore"] = self.p(3, 6)
            out["vuln"] = self.p(3, 3)
        if actor == self.i and self.tech:
            out["dr"] = self.p(7)
        if not self.zone:
            return out
        if self.e >= 1:
            out["pen"] = self.rank(1)
        if actor == self.i:
            out.update(crit=self.p(3, 1), cd=self.p(3, 2), aggro=self.trace(102),
                       heal_taken=self.trace(102, 2))
            out["dr"] = 1 - (1 - out.get("dr", 0.)) * (1 - self.trace(102, 1))
        out["dmg"] += self.trace(103) + (self.rank(4) if self.e >= 4 else 0.)
        if self.nihility and tag == "ult":
            out["dmg"] += self.trace(103, 1)
        elif not self.nihility and actor == self.i:
            out["dmg"] += self.trace(103, 2)
        return out

    def event(self, s, event, **kw):
        j = kw.get("actor")
        if j == self.i and event == "energy":
            self.overflow = min(self.trace(101, 1), self.overflow + kw["overflow"])
            if self.ult_ready(s):
                s.cleanse(self.i)
        if event in ("enemy_turn", "turn_end", "summon_turn"):
            self.hp_charge_used = False
            if event == "turn_end" and j == self.i and not kw["extra"]:
                self.tech = _tick(self.tech)
        if not self.zone:
            return
        if event == "attack":
            for t in kw["targets"]:
                self._bind(s, t)
            self._charge(s)
        elif j == self.i:
            if event == "attacked":
                self._bind(s, kw.get("target", "boss"))
                self._charge(s)
            elif event == "hp" and kw["delta"] > 0:
                self._charge(s, 0)
            elif event == "hp" and self.e >= 6 and not self.hp_charge_used:
                self.hp_charge_used = True
                self._charge(s)
            elif event == "fatal":
                self._end_zone(s)
                s.cleanse(self.i)
                self.heal(s, self.i, self.p(3, 5) * s.ally_max_hp[self.i])


KITS = {
    "1407": Castorice,
    "1409": Hyacine,
    "1413": Evernight,
    "1415": Cyrene,
    "1507": MortenaxBlade,
    "8007": RemembranceTrailblazer,
    "8008": RemembranceTrailblazer,
}
