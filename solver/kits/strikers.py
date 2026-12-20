"""4.7 attack kits. Coefficients, ranks and major traces come from skill_data.

Only branch-local state lives here. Target references that survive an action are
negative enemy codes, never Add objects from another simulator branch. Packet
shares and event order are from ConfigAbility, see docs/KITS_STRIKERS.md.
"""
from __future__ import annotations

from itertools import product
from math import floor

from pommy import BOSS_HP

from .base import Kit


def _hp(s, target):
    return s.boss_hp if target == "boss" else target.hp


def _ratio(s, target):
    maximum = BOSS_HP[s.phase] if target == "boss" else target.max_hp
    return _hp(s, target) / max(1., maximum)


def _own_end(event, kw, slot):
    return event == "turn_end" and kw["actor"] == slot and not kw.get("extra")


def _tick(turns):
    return max(0, turns - 1)


def _live(s, code):
    """Look up the exact target without the engine's automatic retarget."""
    if code is None:
        return None
    if code == -10:
        return "boss" if s.boss_hp > 0 else None
    idx = -11 - code
    if 0 <= idx < len(s.adds) and not s.adds[idx].dead:
        return s.adds[idx]
    return None


def _living(s):
    # The first Voracity bar can be at 0 HP without the target being dead.
    return [t for t in s.live_targets() if _hp(s, t) > 0]


def _elect(s, options, reason):
    if not options:
        return None
    if len(options) == 1:
        return options[0]
    return s._random_target(reason, options)


def _label(s, code):
    target = _live(s, code)
    if target == "boss":
        return "King Pom-Pom"
    return f"{target.elem} Daybreak" if target is not None else f"target {code}"


class _Striker(Kit):
    """Common packet primitives. Only the outer skill closes an attack."""

    _acting = None

    def event(self, s, event, **kw):
        normal_clock = not kw.get("extra")
        if event == "turn_start" and normal_clock:
            self._acting = kw["actor"]
        self.observe(s, event, **kw)
        if event == "turn_end" and normal_clock:
            self._acting = None

    def _lasting(self, turns, actor=None):
        # Newly applied modifiers normally skip the recipient's current end
        # step. Explicit LifeStepImmediately (IL Outroar) bypasses this.
        return int(turns) + int(self._acting == (self.i if actor is None else actor))

    def _guaranteed(self, s, target, name, turns):
        # None of these statuses have a base chance (the scripts AddModifier
        # directly). Do not roll against Effect RES or consume a random draw.
        return self.debuff(s, target, name, turns=turns, chance=float("inf"))

    def ult_targets(self, s):
        return s._enemy_target_options()

    def _attack_entry(self, s):
        return s.use_tech[self.i] and s.tech_starter == self.i

    def _parts(self, s, target, coef, tag, parts, tough, **kwargs):
        return sum(self.hit(s, target, part * coef, tag, tough=part * tough, **kwargs)
                   for part in parts)

    def _aoe(self, s, coef, tag, tough, parts=(1.,), **kwargs):
        targets = s.live_targets()
        for part in parts:
            for target in targets:
                self.hit(s, target, part * coef, tag, tough=part * tough, **kwargs)
        return targets

    def _blast(self, s, arg, center_coef, side_coef, parts, tag="skill", **kwargs):
        center, sides = s._blast(arg)
        for part in parts:
            self.hit(s, center, part * center_coef, tag, tough=part * 20, **kwargs)
            for target in sides:
                self.hit(s, target, part * side_coef, tag, tough=part * 10, **kwargs)
        return [center, *sides]

    def _aoe_bounces(self, s, label, main, bounce, count, tough, bounce_tough):
        targets = self._aoe(s, main, "ult", tough)
        for _ in range(int(count)):
            fresh = _living(s)
            if not fresh:
                break
            self.hit(s, s._random_target(label, fresh), bounce, "ult", tough=bounce_tough)
        self.finish(s, targets, "ult")

    def _basic_resources(self, s, energy=20, gain=1):
        if gain:
            self.sp(s, gain)
        effect = s.lc_effs[self.i]
        self.gain(s, energy + effect.attack_energy)
        if effect.basic_aa_self:
            s._adv_gauge(self.i, 10000 * effect.basic_aa_self)

    def _split_basic(self, s, arg, parts, **kwargs):
        self._basic_resources(s)
        target = s._resolve_enemy_target(arg)
        self._parts(s, target, self.p(1), "basic", parts, 10, **kwargs)
        self.finish(s, [target], "basic")

    def _tech(self, s, coef, tough=0., **kwargs):
        targets = self._aoe(s, coef, "tech", tough, **kwargs)
        self.finish(s, targets, "tech")


class Acheron(_Striker):
    """Slashed Dream lives in the UI Energy slot. Ordinary Energy is blocked."""

    _RAIN = ((.5, .5), (.3, .3, .4), (1.,))
    _E4 = "Shrined Fire for Mirrored Soul"

    def setup(self, s):
        self.knots = {}
        self.reserve = self.thunder = self.thunder_turns = 0
        self.in_ult = False
        self._proc_target = None
        self._proc_new = False
        self._proc_done = False
        s.energy[self.i] = 0.
        other = sum(u.path == "Nihility" for j, u in enumerate(s.units) if j != self.i)
        self.abyss = self.trace(102, int(other >= 2 or self.e >= 2)) if other else 1.

    def accepts_energy(self, s):
        return False

    def activate_ultimate(self, s):
        """Special-SP refill (Cyrene and encounter refills), never ERR."""
        if self.in_ult:
            self._refill_after_ult = True
        else:
            self._dream(s, self._best(s), int(self.p(4) - s.energy[self.i]))

    def _best(self, s, options=None):
        pool = _living(s) if options is None else options
        if not pool:
            return None

        def score(t):
            # Highest knot count, then monster rank and number of debuffs.
            return self.knots.get(self.code(s, t), 0), int(t == "boss"), s.debuff_count(t)

        best = max(map(score, pool))
        return _elect(s, [t for t in pool if score(t) == best], "Crimson Knot")

    def _dream(self, s, target, amount=1):
        if self.in_ult or amount <= 0:
            return 0
        cap = int(self.p(4))
        used = min(int(amount), max(0, cap - int(s.energy[self.i])))
        s.energy[self.i] += used
        self.reserve = min(int(self.trace(101, 1)), self.reserve + int(amount) - used)
        if target is not None and used:
            code = self.code(s, target)
            self.knots[code] = self.knots.get(code, 0) + used
        return used

    def _transfer(self, s):
        lost = sum(self.knots.pop(code) for code in tuple(self.knots) if _live(s, code) is None)
        target = self._best(s) if lost else None
        if target is not None:
            code = self.code(s, target)
            self.knots[code] = self.knots.get(code, 0) + lost

    def _vulnerability(self, s):
        if self.e >= 4:
            for target in s.live_targets():
                if not self.has_debuff(s, target, self._E4):
                    self._guaranteed(s, target, self._E4, turns=999)

    def entry(self, s):
        self._vulnerability(s)
        self._dream(s, _elect(s, _living(s), "Red Oni"), int(self.trace(101)))
        if self._attack_entry(s):
            self.reserve = min(int(self.trace(101, 1)), self.reserve + int(self.p(7, 1)))
            self._tech(s, self.p(7), 20, mods={"ignore_weakness": True})

    def after_entry(self, s):
        self._vulnerability(s)

    def _debuff(self, s, target):
        """One grant per action, relocated if its debuff also hit a better target."""
        if self.in_ult or target is None:
            return
        code = self.code(s, target)
        if not self._proc_done:
            self._proc_done = True
            self._proc_target = code
            self._proc_new = self._dream(s, target) > 0
        elif self._proc_new and code != self._proc_target:
            old = self._proc_target
            if self.knots.get(old, 0) and self.knots.get(code, 0) >= self.knots[old]:
                self.knots[old] -= 1
                if not self.knots[old]:
                    del self.knots[old]
                self.knots[code] = self.knots.get(code, 0) + 1
                self._proc_target = code

    def _reset_proc(self):
        self._proc_target = None
        self._proc_new = self._proc_done = False

    def observe(self, s, event, **kw):
        if event == "debuff" and kw["name"] != self._E4:
            self._debuff(s, kw["target"])
        elif event in ("before_action", "attack", "enemy_turn", "turn_start", "turn_end"):
            self._reset_proc()
            if event == "turn_start" and kw["actor"] == self.i and not kw.get("extra") and self.e >= 2:
                self._dream(s, self._best(s))
            elif _own_end(event, kw, self.i):
                self.thunder_turns = _tick(self.thunder_turns)
                if not self.thunder_turns:
                    self.thunder = 0
        elif event == "kill" and not self.in_ult:
            self._transfer(s)
        elif event == "phase":
            # A phase change reuses add slots, but is not a new battle wave.
            gone = sum(self.knots.pop(k) for k in tuple(self.knots) if k != -10)
            if gone:
                self.knots[-10] = self.knots.get(-10, 0) + gone
            self._vulnerability(s)
            self._reset_proc()

    def stats(self, s, actor, target, tag):
        ult = tag == "ult" or (actor == self.i and self.e >= 6 and tag in ("basic", "skill"))
        stats = {}
        if self.e >= 4 and ult:
            stats["vuln"] = self.rank(4)
        if actor != self.i:
            return stats
        if self.e and target is not None and (self.in_ult or s.debuff_count(target)):
            stats["crit"] = self.rank(1)
        if tag in ("basic", "skill", "ult"):
            stats["final"] = self.abyss - 1.
        if ult:
            stats["ignore_weakness"] = True
            stats["pen"] = (self.p(4, 1) if self.in_ult else 0.) + (self.rank(6) if self.e >= 6 else 0.)
        stats["dmg"] = self.thunder * self.trace(103)
        return stats

    def act(self, s, kind, arg):
        target = s._resolve_enemy_target(arg)
        if kind == "basic":
            self._basic_resources(s, energy=0)
            self.hit(s, target, self.p(1), "basic", tough=10,
                     mods={"ignore_weakness": self.e >= 6, "is_ult": self.e >= 6})
            self.finish(s, [target], "basic")
        else:
            self.sp(s, -1)
            self._dream(s, target, int(self.p(2, 2)))
            targets = self._blast(s, arg, self.p(2), self.p(2, 1), (.1, .1, .1, .7),
                                  mods={"ignore_weakness": self.e >= 6, "is_ult": self.e >= 6})
            self.finish(s, targets, spent=True)

    @staticmethod
    def pack_rainblades(first, second, third):
        # Stage codes -10..-14 fit in a decimal digit each.
        return -1000 + 100 * (first + 10) + 10 * (second + 10) + third + 10

    @staticmethod
    def _aims(arg):
        if arg > -1000:
            return arg, None, None
        digits = -1000 - arg
        return tuple(-10 - digits // k % 10 for k in (100, 10, 1))

    def label(self, s, kind, arg):
        if arg <= -1000:
            return "Rainblade " + " → ".join(_label(s, t) for t in self._aims(arg))
        return ""

    def ult_targets(self, s):
        choices = s._enemy_target_options()
        if getattr(s, "all_targets", False) and len(choices) > 1:
            return [self.pack_rainblades(*row) for row in product(choices, repeat=3)]
        return choices

    def ult(self, s, arg):
        self.pay_ult(s, refund=0)
        self.in_ult = True
        self._refill_after_ult = False
        targets = s.live_targets()
        mods = {"ignore_weakness": True}
        for aim, splits in zip(self._aims(arg), self._RAIN):
            target = _live(s, aim) or self._best(s)
            if target is None:
                break
            code = self.code(s, target)
            removed = min(3, self.knots.get(code, 0))
            if removed:
                self.thunder = min(int(self.trace(103, 1)), self.thunder + 1)
                self.thunder_turns = self._lasting(self.trace(103, 2))
            self._parts(s, target, self.p(3), "ult", splits, 5, mods=mods)
            if removed:
                self.knots[code] -= removed
                self._aoe(s, self.p(3, 1) * (1 + removed), "ult", 5, mods=mods)
            self._transfer(s)
        self._aoe(s, self.p(3, 2), "ult", 5, (.1, .9), mods=mods)
        for _ in range(int(self.trace(103, 3))):
            live = _living(s)
            if not live:
                break
            self.hit(s, s._random_target("Thunder Core", live), self.trace(103, 4), "ult", mods=mods)
        self.knots.clear()
        self.finish(s, targets, "ult")
        self.in_ult = False
        if self._refill_after_ult:
            self.activate_ultimate(s)
        reserve, self.reserve = self.reserve, 0
        if reserve:
            self._dream(s, _elect(s, _living(s), "Quadrivalent Ascendance"), reserve)


class ImbibitorLunae(_Striker):
    # Enhancement buttons cost no AV or SP. Branch on the confirmed Basic.
    _BASICS = ("basic", "basic1", "basic2", "basic3")
    _IDS = (1, 8, 10, 12)
    _PARTS = ((.3, .7), (.33, .33, .34), (.2,) * 5, (.142,) * 6 + (.148,))

    def setup(self, s):
        self.squama = self.heart = self.outroar = self.outroar_turns = self.pen = 0

    def entry(self, s):
        self.gain(s, self.trace(101))
        if self._attack_entry(s):
            self.squama = int(self.p(7))
            self._tech(s, self.p(7, 2))

    def actions(self, s):
        return [(kind, self.i, target) for level, kind in enumerate(self._BASICS)
                if s.sp + self.squama >= level for target in s._enemy_target_options()]

    def _stack_heart(self):
        cap = self.p(4, 1) + (self.rank(1) if self.e else 0)
        self.heart = min(int(cap), self.heart + (2 if self.e else 1))

    def act(self, s, kind, arg):
        level = self._BASICS.index(kind)
        sid = self._IDS[level]
        if level:
            free = min(level, self.squama)
            self.squama -= free
            if free:
                s.spend_sp(self.i, -free, virtual=True)
            if level > free:
                self.sp(s, free - level)
        self._basic_resources(s, energy=(20, 30, 35, 40)[level], gain=int(level == 0))
        center, sides = s._blast(arg)
        pen = self.pen * self.rank(6) if self.e >= 6 and level == 3 else 0.
        for k, share in enumerate(self._PARTS[level], start=1):
            splash = level >= 2 and k >= 4
            if splash:
                self.outroar = min(int(self.p(2, 1)), self.outroar + 1)
                self.outroar_turns = 2 if self.e >= 4 else 1
            self.hit(s, center, self.p(sid) * share, "basic", tough=10 * (level + 1) * share,
                     mods={"pen": pen})
            if splash:
                for t in sides:
                    self.hit(s, t, self.p(sid, 1) / (2 if level == 2 else 4), "basic",
                             tough=5, mods={"pen": pen})
            self._stack_heart()
        if level == 3:
            self.pen = 0
        self.finish(s, [center, *sides] if level >= 2 else [center], "basic", spent=level > 0)

    def ult(self, s, arg):
        self.pay_ult(s)
        center, sides = s._blast(arg)
        for part in (.3, .3, .4):
            self.hit(s, center, self.p(3) * part, "ult", tough=20 * part)
            for t in sides:
                self.hit(s, t, self.p(3, 1) * part, "ult", tough=20 * part)
            self._stack_heart()
        self.squama = min(int(self.p(3, 3)), self.squama + int(self.p(3, 2)) + int(self.e >= 2))
        if self.e >= 2:
            s._adv_gauge(self.i, 10000)
        self.finish(s, [center, *sides], "ult")

    def stats(self, s, actor, target, tag):
        if actor != self.i:
            return {}
        cd = self.outroar * self.p(2)
        if target is not None and s.has_weakness(target, "Imaginary"):
            cd += self.trace(103)
        return {"dmg": self.heart * self.p(4), "cd": cd, "cc_res": self.trace(102)}

    def observe(self, s, event, **kw):
        if _own_end(event, kw, self.i):
            self.heart = 0
            self.outroar_turns = _tick(self.outroar_turns)
            if not self.outroar_turns:
                self.outroar = 0
        elif (self.e >= 6 and event == "after_action" and kw["kind"] == "ult"
              and kw["actor"] != self.i):
            self.pen = min(int(self.rank(6, 1)), self.pen + 1)


class Saber(_Striker):
    def setup(self, s):
        self.cores = self.cores_gained = self.ults = 0
        self.mana_burst = True
        self.overflow = 0.
        self.enhanced = False
        self.tech_turns = self.talent_turns = self.crown_turns = 0
        self.next_ult = 1.

    def entry(self, s):
        maximum = s.units[self.i].max_energy
        if s.energy[self.i] < maximum * self.trace(102, 2):
            self.gain(s, maximum * self.trace(102, 1) - s.energy[self.i], fixed=True)
        self._cores(s, self.p(4, 7))
        if s.use_tech[self.i]:
            self.tech_turns = self._lasting(self.p(7, 1))
            self._cores(s, self.p(7, 2))

    def _cores(self, s, number):
        self.cores = min(int(self.p(4, 6)), self.cores + int(number))
        self.cores_gained += int(number)
        self._surge(s)

    def _full_skill(self, s):
        # The prospective Skill generates 30 base. Each Core is fixed Energy.
        energy = s.energy[self.i] + self.cores * self.p(4, 4)
        possible = energy + 30 * self.stat(s, self.i, "energy_regen")
        return self.cores > 0 and possible + 1e-6 >= s.units[self.i].max_energy

    def _surge(self, s):
        if self.mana_burst and self._full_skill(s):
            self.mana_burst = False
            self.sp(s, 1)
            s._adv_gauge(self.i, 10000)
            s._log("[Saber] Mana Burst, +1 SP and immediate action")

    def observe(self, s, event, **kw):
        if event == "before_ultimate" and kw["actor"] != self.i:
            self.talent_turns = self._lasting(self.p(4, 3))
            self._cores(s, self.p(4))
        elif event == "energy" and kw["actor"] == self.i:
            cap = self.rank(6, 3) if self.e >= 6 else self.trace(102)
            self.overflow = min(cap, self.overflow + max(0., kw["overflow"]))
            self._surge(s)
        elif _own_end(event, kw, self.i):
            self.tech_turns = _tick(self.tech_turns)
            self.talent_turns = _tick(self.talent_turns)
            self.crown_turns = _tick(self.crown_turns)
        elif event in ("after_action", "break"):
            self._surge(s)

    def stats(self, s, actor, target, tag):
        if actor != self.i:
            return {}
        ult = tag == "ult"
        pen = 0.
        if self.e >= 4:
            pen = self.rank(4) + min(self.ults, self.rank(4, 2)) * self.rank(4, 1)
        if self.e >= 6 and ult:
            pen += self.rank(6)
        return {
            "crit": self.trace(101),
            "cd": (min(self.cores_gained, self.trace(103, 3)) * self.trace(103, 2)
                   + (self.trace(103) if self.crown_turns else 0.)),
            "atk": self.p(7) if self.tech_turns else 0.,
            "dmg": ((self.p(4, 2) if self.talent_turns else 0.)
                    + (self.rank(1) if ult and self.e else 0.)),
            "pen": pen,
            "ignore": min(self.cores_gained, self.rank(2, 2)) * self.rank(2, 1) if self.e >= 2 else 0.,
            "final": self.next_ult - 1. if ult else 0.,
        }

    def actions(self, s):
        if self.enhanced:
            return [("basic", self.i, -1)]
        return super().actions(s)

    def act(self, s, kind, arg):
        if kind == "basic" and self.enhanced:
            self.enhanced = False
            self.mana_burst = True
            self._cores(s, self.p(8, 1))
            self._basic_resources(s, energy=30)
            targets = s.live_targets()
            n = len(targets)
            # Skill11 checks number alive once and places its extra hit
            # between the two halves of the ordinary AoE.
            for t in targets:
                self.hit(s, t, self.p(8) / 2, "basic", tough=10)
            if n in (1, 2):
                for t in targets:
                    self.hit(s, t, self.p(8, 4 - n), "basic")
            for t in targets:
                self.hit(s, t, self.p(8) / 2, "basic", tough=10)
            self.finish(s, targets, "basic")
        elif kind == "basic":
            self.basic(s, arg)
        else:
            self.sp(s, -1)
            self.crown_turns = self._lasting(self.trace(103, 1))
            used = self.cores if self._full_skill(s) else 0
            if not used:
                self._cores(s, self.p(2, 2))
            bonus = used * (self.p(2, 3) + (self.rank(2) if self.e >= 2 else 0.))
            targets = self._blast(s, arg, self.p(2) + bonus, self.p(2, 1) + bonus, (.1, .1, .1, .7))
            self.gain(s, 30)
            if used:
                self.cores -= used
                self.gain(s, used * self.p(4, 4), fixed=True)
            self.finish(s, targets, spent=True)
        if self.e >= 1:
            self._cores(s, self.rank(1, 1))

    def ult_targets(self, s):
        return [self.i]

    def ult(self, s, arg):
        self.pay_ult(s)
        # The caster also receives Dragon Reactor Core. Apply this after
        # the Energy payment so Mana Burst never checks a stale full bar.
        self.talent_turns = self._lasting(self.p(4, 3))
        self._cores(s, self.p(4))
        self._aoe_bounces(s, "Excalibur", self.p(3), self.p(3, 1), self.p(3, 2),
                          40, 20 / self.p(3, 2))
        self.next_ult = 1.
        self.enhanced = True
        self.ults += 1
        stock, self.overflow = self.overflow, 0.
        if stock:
            self.gain(s, stock, fixed=True)
        if self.e >= 6 and (self.ults - 1) % int(self.rank(6, 1)) == 0:
            self.gain(s, self.rank(6, 2), fixed=True)


class Gilgamesh(_Striker):
    def setup(self, s):
        self.saber = s._find("1014")
        self.interest = self.interest_gained = self.tally = self.golden = self.spent_golden = 0
        self.burden_turns = self.ack_turns = 0
        self.piqued = self.joint_pending = self.in_joint = False

    def _interest(self, count):
        self.interest += int(count)
        self.interest_gained += int(count)
        if self.interest >= self.p(4, 1):
            self.piqued = True

    def entry(self, s):
        if self.e >= 2:
            self._interest(self.rank(2))
        if s.use_tech[self.i] and s.active_dim_slot in (-1, self.i):
            self._interest(self.p(7, 2))
            self._tech(s, self.p(7, 1))

    def actions(self, s):
        if self.piqued:
            return [("skill", self.i, arg) for arg in s._enemy_target_options()]
        # While Lazy the automatic Basic has no player target selection.
        return [("basic", self.i, s._enemy_target_options()[0])]

    def act(self, s, kind, arg):
        if kind == "basic":
            self._split_basic(s, arg, (.3, .3, .4))
            return
        if self.e >= 1:
            self.gain(s, self.rank(1, 1), fixed=True)
        self.ack_turns = self._lasting(self.p(2, 5))
        center = self.p(2) + (self.rank(2, 2) if self.e >= 2 else 0.)
        side = self.p(2, 1) + (self.rank(2, 3) if self.e >= 2 else 0.)
        targets = self._blast(s, arg, center, side, (.1, .1, .2, .2, .4))
        self.gain(s, 30)
        self.finish(s, targets)
        self.interest = 0

    def ult_targets(self, s):
        return [self.i]

    def ult(self, s, arg):
        self.pay_ult(s)
        self._interest(self.trace(101, 2) + (self.rank(2, 1) if self.e >= 2 else 0))
        self.spent_golden, self.golden = self.golden, 0
        bounce = self.p(3, 1) + (self.rank(6) if self.e >= 6 else 0.)
        self._aoe_bounces(s, "Enuma Elish", self.p(3), bounce, self.p(3, 2), 40, 2)
        self.spent_golden = 0

    def _other_ultimate(self, s, actor, kw):
        self.burden_turns = self._lasting(self.p(4))
        if self.e >= 6:
            self.golden = min(int(self.rank(6, 2)), self.golden + 1)
        self._interest(self.trace(101))
        # UltraSPListener excludes MaxSpecialSP and memosprites. Selectable
        # half-cost Ultimates spend the chosen amount, not Max Energy.
        u = s.units[actor]
        kit = s.kits[actor]
        if u.char_id in ("1506", "1511") or (kit and not kit.accepts_energy(s)):
            return
        cost = kw.get("cost", 240 if u.char_id == "1505" else u.max_energy)
        self.gain(s, self.trace(101, 1) * cost, fixed=True)

    def observe(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event == "before_ultimate" and 0 <= actor < len(s.units) and actor != self.i:
            self._other_ultimate(s, actor, kw)
        elif event == "before_action" and 0 <= actor < len(s.units) and actor != self.i and kw["kind"] != "end":
            self._interest(1)
        elif _own_end(event, kw, self.i):
            self.ack_turns = _tick(self.ack_turns)
            self.burden_turns = _tick(self.burden_turns)
        elif event == "attack" and not self.in_joint:
            if actor != self.i and (kw["tag"] in ("fua", "summon") or kw.get("is_summon")):
                self._interest(1)
            if self.saber >= 0 and actor in (self.i, self.saber) and kw["tag"] != "tech":
                self.tally = min(int(self.p(5, 4)), self.tally + 1)
            if self.saber >= 0 and self.tally >= self.p(5, 4) and not self.joint_pending:
                self.joint_pending = True
                self.follow(s, "permission")

    def resolve(self, s, key, arg):
        self.joint_pending = False
        if self.saber < 0 or not _living(s) or s.cc[self.i] or s.cc[self.saber]:
            return
        self.in_joint = True
        # WaitParallelTimeStamp puts Saber's packet at .46 seconds and
        # Gilgamesh's first at 2.67. Only the latter carries Stance and SPBase.
        targets = self._aoe(s, self.p(5, 1), "fua", 0, actor=self.saber)
        self.finish(s, targets, "fua", actor=self.saber)
        targets = self._aoe(s, self.p(5), "fua", 20, (.2, .2, .2, .4))
        self.gain(s, 10)
        self.finish(s, targets, "fua")
        self._interest(self.p(5, 2))
        self.tally = 0
        s.gain_energy(self.saber, fixed=self.p(5, 3))
        s.kits[self.saber].next_ult = self.p(5, 5)
        self.in_joint = False

    def stats(self, s, actor, target, tag):
        excess = max(0., s.units[actor].max_energy - self.trace(103, 2))
        extra = min(self.trace(103, 4), excess * self.trace(103, 3))
        stats = {"atk": self.trace(103) + extra, "cd": self.trace(103, 1) + extra}
        if self.e >= 6:
            stats["pen"] = self.rank(6, 1)
        if self.ack_turns and (actor == self.i or self.e >= 1):
            stats["ignore"] = self.p(2, 4)
        if actor == self.i:
            stats["spd"] = self.interest * self.p(4, 3)
            stats["cd"] += min(self.interest_gained, self.trace(102, 1)) * self.trace(102)
            if self.e and self.ack_turns:
                stats["atk"] += self.rank(1)
            if self.e >= 4:
                stats["energy_regen"] = self.rank(4)
            if tag == "ult":
                if self.burden_turns:
                    stats["dmg"] = self.p(4, 2)
                if self.e >= 6:
                    stats["cd"] += self.spent_golden * self.rank(6, 3)
        return stats


class Archer(_Striker):
    _WEAK = "Archer: Quantum Weakness"

    def setup(self, s):
        self.rin = s._find("1508")
        self.charges = int(self.trace(102))
        self.casts = self.turn_casts = self.guardian = 0
        self.pending = False
        s.sp_cap += int(self.trace(101))

    def entry(self, s):
        if self._attack_entry(s):
            self.charges += int(self.p(7, 1))
            self._tech(s, self.p(7), 20)

    def actions(self, s):
        out = []
        if self.casts:
            out.append(("end", self.i, -1))
        else:
            out.extend(("basic", self.i, t) for t in s._enemy_target_options())
        if s.sp >= 2 and self.casts < self.p(2, 4):
            out.extend(("skill", self.i, t) for t in s._enemy_target_options())
        return out

    def act(self, s, kind, arg):
        if kind == "end":
            self.casts = 0
            return
        if kind == "basic":
            self._split_basic(s, arg, (.3, .35, .35))
            return
        if not s.repeating:
            self.sp(s, -2)
            self.casts += 1
        self.turn_casts += 1
        self.gain(s, 30)
        target = s._resolve_enemy_target(arg)
        self.hit(s, target, self.p(2), tough=20)
        self.finish(s, [target], spent=True)
        # DamagePerformFinish checks Rin first. E1 restores 2 before checking
        # whether Archer can spend another 2 during this same turn.
        if self.e and self.turn_casts == self.rank(1):
            self.sp(s, int(self.rank(1, 1)))
        if s.repeating:
            return
        joint = self.rin >= 0 and s.kits[self.rin].joint_pending
        if self.casts < self.p(2, 4) and (s.sp >= 2 or joint) and _living(s):
            self.continue_turn(s, "circuit")
        else:
            self.casts = 0

    def ult(self, s, arg):
        self.pay_ult(s)
        target = s._resolve_enemy_target(arg)
        if self.e >= 2:
            self._guaranteed(s, target, self._WEAK, turns=int(self.rank(2, 1)))
        self._parts(s, target, self.p(3), "ult", (.04,) * 14 + (.44,), 30)
        self.finish(s, [target], "ult")
        self.charges = min(int(self.p(3, 2)), self.charges + int(self.p(3, 1)))

    def observe(self, s, event, **kw):
        if event == "turn_start" and kw["actor"] == self.i and not kw.get("extra"):
            self.turn_casts = self.casts = 0
            if self.e >= 6:
                self.sp(s, 1)
        elif _own_end(event, kw, self.i):
            self.guardian = _tick(self.guardian)
            self.casts = self.turn_casts = 0
        elif event == "sp" and kw["attempted"] > 0 and s.sp >= self.trace(103, 2):
            self.guardian = self._lasting(self.trace(103, 1))
        elif (event == "attack" and kw["actor"] != self.i and kw["targets"]
              and self.charges and not self.pending and not s.cc[self.i]):
            self.pending = True
            self.follow(s, "mind_eye", self.code(s, kw["targets"][0]))

    def resolve(self, s, key, arg):
        self.pending = False
        if not self.charges or s.cc[self.i]:
            return
        target = _live(s, arg) or _elect(s, _living(s), "Mind's Eye")
        if target is not None:
            self.charges -= 1
            self.hit(s, target, self.p(4), "fua", tough=10)
            self.gain(s, 5)
            self.sp(s, 1)
            self.finish(s, [target], "fua")

    def stats(self, s, actor, target, tag):
        stats = {}
        if self.e >= 2 and target is not None and s.units[actor].element == "Quantum":
            if self.has_debuff(s, target, self._WEAK):
                stats["pen"] = self.rank(2)
        if actor == self.i:
            if self.guardian:
                stats["cd"] = self.trace(103)
            if tag == "ult" and self.e >= 4:
                stats["dmg"] = self.rank(4)
            if tag == "skill":
                maximum = self.p(2, 2) + (self.rank(6) if self.e >= 6 else 0)
                stats["dmg"] = min(maximum, max(0, self.casts - 1)) * self.p(2, 1)
                if self.e >= 6:
                    stats["ignore"] = self.rank(6, 1)
        return stats


class RinTohsaka(_Striker):
    _VULN = "An Gal Ta Ki Gal Šè"

    def setup(self, s):
        self.archer = s._find("1015")
        self.gems = int(self.p(4))
        self.shadow = self.haste = self.last_bounces = 0
        self.buff_stacks = [0] * len(s.units)
        self.buff_turns = [0] * len(s.units)
        self.joint_pending = self.joint_used = False
        s.sp_cap += int(self.trace(101))

    def entry(self, s):
        self.haste = self._lasting(self.trace(102, 1))
        if s.use_tech[self.i]:
            self._add(self.p(7))

    def _add(self, n):
        self.gems = min(int(self.p(4, 5)), self.gems + int(n))

    def _enhanced(self, s):
        return self.shadow > 0 or self.gems >= self.p(4, 4) or s.sp >= self.p(4, 3)

    def actions(self, s):
        if self._enhanced(s):
            return [("basic", self.i, t) for t in s._enemy_target_options()] + [("skill", self.i, -1)]
        return super().actions(s)

    def _experiment(self, s):
        points = 0
        if not self.shadow and not s.repeating:
            # Skill21 converts one SP per loop. This also fires the ordinary
            # UnclampedDelta listener (1 Gem) and E4 can stack in the loop.
            points = max(0, int(s.sp - self.p(9, 3)))
            for _ in range(points):
                self.sp(s, -1)
                self._add(self.p(9, 4))
        pool = self.shadow or self.gems
        cost = int(self.p(9, 1))
        budget = min(int(self.p(9, 5)), pool // cost)
        targets = self._aoe(s, self.p(9), "skill", 20, (.25,) * 4)
        self.last_bounces = 0
        for _ in range(budget):
            fresh = _living(s)
            if not fresh:
                break
            self.hit(s, s._random_target("Second Magic Experiment", fresh), self.p(9, 2), tough=2)
            self.last_bounces += 1
        if not s.repeating:
            if self.shadow:
                self.shadow = 0
            else:
                used = self.last_bounces * cost
                self.gems -= used
                if self.e and used >= self.rank(1):
                    self.shadow = used
        self.gain(s, 30)
        self.finish(s, targets, spent=points > 0)
        self.haste = self._lasting(self.trace(102, 1))

    def act(self, s, kind, arg):
        if kind == "basic":
            self.basic(s, arg)
        elif self._enhanced(s) or arg == -1:
            self._experiment(s)
        else:
            self.sp(s, -1)
            target = s._resolve_enemy_target(arg)
            self.gain(s, 30)
            self.hit(s, target, self.p(2), tough=20)
            self.finish(s, [target], spent=True)

    def ult(self, s, arg):
        self.pay_ult(s)
        self.sp(s, int(self.p(3, 3)))
        self._add(self.trace(103))
        if self.e >= 6:
            self._add(self.rank(6, 1))
            self.extra(s, self.i, "rin")
        prime = s._resolve_enemy_target(arg)
        targets = [prime, *(t for t in s.live_targets() if t != prime)]
        for t in targets:
            self._guaranteed(s, t, self._VULN, turns=int(self.p(3, 5)))
        for t in targets:
            self.hit(s, t, self.p(3, int(t != prime)), "ult", tough=30 if t == prime else 20)
        self.finish(s, targets, "ult")

    def observe(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event == "sp" and 0 <= actor < len(s.units) and kw["attempted"]:
            self._add(abs(kw["attempted"]))
            cap = int(self.rank(4)) if actor == self.i and self.e >= 4 else 1
            self.buff_stacks[actor] = min(cap, self.buff_stacks[actor] + 1)
            self.buff_turns[actor] = self._lasting(self.p(4, 1), actor)
        elif event == "turn_end" and not kw.get("extra"):
            self.buff_turns[actor] = _tick(self.buff_turns[actor])
            if not self.buff_turns[actor]:
                self.buff_stacks[actor] = 0
            if actor == self.i:
                self.joint_used = False
                self.haste = _tick(self.haste)
        elif (event == "attack" and actor == self.archer and self.archer >= 0
              and kw["tag"] == "skill" and not self.joint_used and not self.joint_pending):
            partner = s.kits[self.archer]
            if (partner.casts and (s.sp <= self.p(5, 2) or partner.casts == 5)
                    and not s.cc[self.i] and not s.cc[self.archer]):
                self.joint_pending = True
                self.follow(s, "freeform")

    def resolve(self, s, key, arg):
        self.joint_pending = False
        if self.joint_used or not _living(s) or s.cc[self.i] or s.cc[self.archer]:
            return
        self.joint_used = True
        # Archer hits at 4.4516..4.675 s, Rin follows at 4.75..5.0499 s.
        targets = self._aoe(s, self.p(5, 3), "fua", 0, (.25,) * 4, actor=self.archer)
        self.finish(s, targets, "fua", actor=self.archer)
        targets = self._aoe(s, self.p(5), "fua", 20, (.2,) * 5)
        self.gain(s, 10)
        self.finish(s, targets, "fua")
        self.sp(s, int(self.p(5, 1)))

    def stats(self, s, actor, target, tag):
        stats = {}
        if actor in (self.i, self.archer):
            stats.update(atk=self.trace(101, 1), pen=self.trace(101, 2))
        if actor == self.i:
            if self.haste:
                stats["spd"] = self.trace(102)
            if self.e >= 6:
                stats["pen"] += self.rank(6)
            if self.e >= 2 and tag == "skill":
                stats["dmg"] = self.rank(2)
        if self.e >= 2 and tag == "skill":
            stats["final"] = self.rank(2, 1) - 1.
        if target is not None and self.has_debuff(s, target, self._VULN):
            stats["vuln"] = self.p(3, 4)
        if self.buff_stacks[actor]:
            stats["cd"] = self.buff_stacks[actor] * self.p(4, 2)
        return stats


class Ashveil(_Striker):
    _DEF = "Ashveil: Bait DEF Down"
    _VULN = "Ashveil: Beware"
    _RES = "Ashveil: All-Type RES Down"

    def setup(self, s):
        self.bait = None
        self.charges = int(self.p(4))
        self.gluttony = self.gained = self.atk_turns = 0
        self.pending = False
        self._bait_attacker = None

    def _aura(self, s, reapply=False):
        if self.bait is None:
            return
        # Bait itself is Other. The DEF reduction and the two rank auras
        # have Debuff status. Entry auras are not an active ability use.
        for target in s.live_targets():
            code = self.code(s, target)
            if reapply:
                self._guaranteed(s, target, self._DEF, turns=999)
            else:
                s.debuffs[code, self._DEF] = 999
            if self.e >= 1:
                s.debuffs[code, self._VULN] = 999
            if self.e >= 6:
                s.debuffs[code, self._RES] = 999

    def _find_bait(self, s):
        target = _live(s, self.bait)
        if target is None:
            target = min(_living(s), key=lambda t: _hp(s, t), default=None)
            self.bait = self.code(s, target) if target is not None else None
            self._aura(s)
        return target

    def entry(self, s):
        self._find_bait(s)
        if s.use_tech[self.i]:
            self.charges = min(int(self.p(4, 1)), self.charges + int(self.p(7, 2)))
            self._tech(s, self.p(7, 1))

    def after_entry(self, s):
        self._find_bait(s)
        self._aura(s)

    def _eat(self, n):
        cap = self.rank(2) if self.e >= 2 else self.p(4, 5)
        self.gluttony = min(int(cap), self.gluttony + int(n))
        self.gained += int(n)

    def act(self, s, kind, arg):
        if kind == "basic":
            self.basic(s, arg)
            return
        self.sp(s, -1)
        target = s._resolve_enemy_target(arg)
        same = self._find_bait(s) == target
        self.bait = self.code(s, target)
        self._aura(s, reapply=True)
        self._eat(self.trace(101))
        self.gain(s, 30)
        self._parts(s, target, self.p(2), "skill", (.6, .4), 20)
        if same:
            self.hit(s, target, self.p(2, 2))
            self.sp(s, int(self.p(2, 4)))
        self.finish(s, [target], spent=True)

    def ult(self, s, arg):
        self.pay_ult(s)
        target = s._resolve_enemy_target(arg)
        self.bait = self.code(s, target)
        self._aura(s, reapply=True)
        self._eat(self.trace(101, 1))
        if self.e >= 4:
            self.atk_turns = self._lasting(self.rank(4, 1))
        self._parts(s, target, self.p(3), "ult", (.05,) * 20, 30)
        self.finish(s, [target], "ult")
        self.charges = min(int(self.p(4, 1)), self.charges + int(self.p(3, 1)))
        self.follow(s, "banquet")

    def resolve(self, s, key, arg):
        enhanced = key == "banquet"
        if not enhanced:
            self.pending = False
        target = self._find_bait(s)
        if target is None or s.cc[self.i]:
            return
        if not enhanced:
            if self.charges < self.p(4, 2):
                return
            self.charges -= int(self.p(4, 2))
        targets = []
        paid = 0
        first = True
        while target is not None:
            if not first:
                paid += int(self.p(3, 2))
                self.gluttony -= int(self.p(3, 2))
            if target not in targets:
                targets.append(target)
            amount = self.p(4, 3) if first else self.p(3, 3)
            self._parts(s, target, amount, "fua", (.1,) * 10, 5 if first else 0)
            if first:
                self.gain(s, 5)
            first = False
            if _live(s, self.code(s, target)) is None:
                # This award changes the budget of the still-running attack.
                self._eat(self.trace(101, 3))
                target = self._find_bait(s)
            if not enhanced or self.gluttony < self.p(3, 2) or not _living(s):
                break
        self.finish(s, targets, "fua")
        self._eat(self.p(4, 4))
        if enhanced and self.e >= 2:
            self._eat(floor(paid * self.rank(2, 1)))

    def observe(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event == "before_hit" and actor != self.i and kw["target"] is not None:
            if self.bait == self.code(s, kw["target"]):
                self._bait_attacker = actor
        elif event == "attack" and actor != self.i:
            hit = self._bait_attacker == actor or any(self.code(s, t) == self.bait for t in kw["targets"])
            self._bait_attacker = None
            if hit:
                # The fixed credit precedes the charge check even at zero charges.
                self.gain(s, self.p(4, 6), fixed=True)
                if self.charges and not self.pending and not s.cc[self.i]:
                    self.pending = True
                    self.follow(s, "rancor")
        elif event == "phase":
            self.bait = None
            self._find_bait(s)
        elif event == "kill":
            self._find_bait(s)
        elif _own_end(event, kw, self.i):
            self.atk_turns = _tick(self.atk_turns)

    def stats(self, s, actor, target, tag):
        follow = tag == "fua"
        stats = {"cd": self.trace(103) + (self.trace(103, 1) if follow else 0.)}
        if self.bait is not None:
            stats["ignore"] = self.p(2, 3)
            if self.e >= 6:
                stats["pen"] = self.rank(6)
        if target is not None and self.e >= 1:
            stats["vuln"] = self.rank(1, 2) if _ratio(s, target) <= self.rank(1, 1) else self.rank(1)
        if actor == self.i:
            if self.atk_turns:
                stats["atk"] = self.rank(4)
            damage = self.trace(102) + self.gluttony * self.trace(102, 2) if follow else 0.
            if self.e >= 6:
                damage += min(self.gained, self.rank(6, 2)) * self.rank(6, 1)
            stats["dmg"] = damage
        return stats


class Seele(_Striker):
    """Strengthened 11102 version, including automatic Skill and E6 True DMG."""

    _MARK = "Butterfly Flurry"
    _BONUS = "resurgence"

    def setup(self, s):
        self.amp = self.haste = self.haste_turns = self.nightshade = self.night_turns = 0
        self.auto_ready = True
        self.auto_pending = self.in_bonus = self._skill_active = False
        self.marks = {}
        self._ult_hit = 0.

    def entry(self, s):
        if s.use_tech[self.i]:
            self.amp = self._lasting(self.p(4, 1))
            target = _elect(s, _living(s), "Phantom Illusion")
            self.hit(s, target, self.p(2), "tech", mods={"force_crit": True})
            self.finish(s, [target], "tech")

    def _resurgence(self, s):
        self.amp = self._lasting(self.p(4, 1))
        self.extra(s, self.i, self._BONUS)

    def _skill(self, s, arg, *, auto=False):
        target = s._resolve_enemy_target(arg)
        if target is None:
            return
        self._skill_active = True
        if not auto:
            self.sp(s, -1)
            self.gain(s, 30)
        self.haste = min(int(self.rank(2)) if self.e >= 2 else 1, self.haste + 1)
        self.haste_turns = self._lasting(self.p(2, 2))
        self._parts(s, target, self.p(2), "skill", (.2, .1, .1, .6), 20)
        self.finish(s, [target], spent=not auto)
        self._skill_active = False

    def act(self, s, kind, arg):
        if kind == "basic":
            self._skill_active = True
            self._split_basic(s, arg, (.3, .7))
            s._adv_gauge(self.i, 10000 * self.trace(103))
            self._skill_active = False
        else:
            self._skill(s, arg)

    def ult(self, s, arg):
        self.pay_ult(s)
        self.amp = self._lasting(self.p(4, 1))
        target = s._resolve_enemy_target(arg)
        self._skill_active = True
        self._ult_hit = 0.
        self.hit(s, target, self.p(3), "ult", tough=30)
        self.finish(s, [target], "ult")
        self._skill_active = False
        if self.e >= 6 and target in s.live_targets():
            if self._guaranteed(s, target, self._MARK, turns=int(self.rank(6, 1))):
                self.marks[self.code(s, target)] = self._ult_hit * self.rank(6)

    def _detonate(self, s, targets):
        for target in targets:
            code = self.code(s, target)
            if (code in self.marks and _live(s, code) is not None
                    and self.has_debuff(s, target, self._MARK)):
                self.hit(s, target, 0., "true", stat="flat", flat=self.marks[code],
                         mods={"true_damage": True}, can_crit=False)

    def _auto(self, s, targets):
        if not self.auto_ready or self.auto_pending or s.cc[self.i]:
            return
        # IncludeLimbo allows a killing attack to trigger selection. At
        # execution the insert retargets when that enemy no longer exists.
        low = [t for t in targets if _ratio(s, t) <= self.p(2, 3)]
        if low:
            target = min(low, key=lambda t: _hp(s, t))
            self.auto_pending = True
            # TurnInsertAction, AutoCast=True. A previously buffered Ult gets
            # to act first, unlike TurnInsertAbility (Archer or Ashveil).
            s.inserts.enqueue(("kit_auto:sheathed_blade", self.i, self.code(s, target)))

    def resolve(self, s, key, arg):
        self.auto_pending = False
        if not self.auto_ready or s.cc[self.i]:
            return
        target = _live(s, arg)
        if target is None:
            target = min(_living(s), key=lambda t: _ratio(s, t), default=None)
        if target is not None:
            self.auto_ready = False
            self._skill(s, self.code(s, target), auto=True)

    def observe(self, s, event, **kw):
        own = kw.get("actor") == self.i
        if event == "turn_start" and own:
            self.in_bonus = kw.get("kind") == self._BONUS
            if not kw.get("extra"):
                self.auto_ready = True
        elif event == "turn_end" and own:
            self.in_bonus = False
            if not kw.get("extra"):
                self.amp = _tick(self.amp)
                self.haste_turns = _tick(self.haste_turns)
                self.night_turns = _tick(self.night_turns)
                if not self.haste_turns:
                    self.haste = 0
                if not self.night_turns:
                    self.nightshade = 0
        elif event == "hit" and own and kw["tag"] == "ult" and self._skill_active:
            # Result_FinalDamageBase is recorded before separate true damage
            # riders, allied additional damage and Super Break.
            self._ult_hit += kw["damage"]
        elif event == "attack":
            if self.marks:
                self._detonate(s, kw["targets"])
            self._auto(s, kw["targets"])
        elif event == "kill":
            target = kw["target"]
            code = self.code(s, target)
            if own:
                self.nightshade = min(int(self.trace(101, 1)), self.nightshade + 1)
                self.night_turns = self._lasting(self.trace(101, 2))
                if self.e >= 4:
                    self.gain(s, self.rank(4))
                if self._skill_active and not self.in_bonus:
                    self._resurgence(s)
            if code in self.marks:
                if self.has_debuff(s, target, self._MARK):
                    self._resurgence(s)
                del self.marks[code]
        elif event == "phase":
            self.marks.clear()
        elif event == "fatal" and own:
            self.marks.clear()

    def stats(self, s, actor, target, tag):
        if actor != self.i:
            return {}
        stats = {"spd": self.haste * self.p(2, 1), "dmg": self.nightshade * self.trace(101)}
        if self.amp:
            stats["dmg"] += self.p(4)
            stats["pen"] = self.trace(102)
        if self.e and target is not None and _ratio(s, target) <= self.rank(1):
            stats.update(crit=self.rank(1, 1), ignore=self.rank(1, 2))
        return stats


KITS = {
    "1014": Saber, "1015": Archer, "1102": Seele, "1213": ImbibitorLunae,
    "1308": Acheron, "1504": Ashveil, "1508": RinTohsaka, "1509": Gilgamesh,
}
