"""Runtime services for character kits shared by the encounter simulators."""
from __future__ import annotations

from copy import deepcopy
from . import create_kit
import skill_data


class KitEngine:
    def _init_kits(self):
        self.kits = tuple(create_kit(u) for u in self.units)
        self.listeners = tuple(k for k in self.kits if k is not None)
        self.sp_cap = 5
        self.repeating = False
        self.cc = [0] * len(self.units)
        self.summons = {}
        self.summon_input = None
        self.next_segment = None
        self.suspended = ()
        self.debuffs = {}
        self.enemy_buffs = {}
        self.event_depth = 0
        self._reading_stats = ()
        self._currently_acting = -1
        self._current_tag = ""
        self._initial_spd = tuple(self.spd)
        self._initial_max_hp = tuple(self.ally_max_hp)
        self._setting_up = True
        for k in self.listeners:
            k.setup(self)
        self._setting_up = False
        self.refresh_stats()

    def _clone_kits(self, cp):
        cp.ally_max_hp = self.ally_max_hp.copy()
        cp.spd = self.spd.copy()
        cp.cc = self.cc.copy()
        cp.debuffs = self.debuffs.copy()
        cp.enemy_buffs = self.enemy_buffs.copy()
        cp.summons = deepcopy(self.summons) if self.summons else {}
        if self.listeners:
            cp.kits = deepcopy(self.kits)
            cp.listeners = tuple(k for k in cp.kits if k is not None)

    def emit(self, event, **kw):
        if not self.listeners or self._setting_up:
            return
        if self.event_depth > 48:
            raise RuntimeError(f"Recursive combat event {event} at {self.av}")
        self.event_depth += 1
        try:
            for handler in self.listeners:
                handler.event(self, event, **kw)
        finally:
            self.event_depth -= 1

    def modifiers(self, actor, target, tag):
        values = {}
        if not self.listeners or self._setting_up:
            return values
        for k in self.listeners:
            # A CD-sharing effect can request its caster’s CD. Never let it
            # contribute to the same calculation twice, even in a buff cycle.
            if k.i in self._reading_stats:
                continue
            self._reading_stats += (k.i,)
            try:
                changes = k.stats(self, actor, target, tag)
            finally:
                self._reading_stats = self._reading_stats[:-1]
            if changes:
                for key, amount in changes.items():
                    values[key] = values.get(key, 0.) + amount
        return values

    def raw_stat(self, actor, key):
        u = self.units[actor]
        if key == "atk":
            return u.atk + self.stage_atk + (.12 * u.base_atk * self.lushaka_count if actor == 0 else 0.)
        if key == "def":
            return u.defense + self.stage_def
        if key == "hp":
            return self._initial_max_hp[actor]
        if key == "spd":
            return self._initial_spd[actor]
        if key == "crit":
            return self.crit_stats(actor)[0]
        if key == "cd":
            return self.crit_stats(actor)[1]
        if key == "energy_regen":
            return u.err
        if key == "aggro":
            return skill_data.aggro(u.char_id)
        if key == "dmg":
            return u.dmg_bonus
        return getattr(u, key, 0.)

    def live_stat(self, actor, key):
        if key == "spd":
            return self.spd[actor]
        if key == "hp":
            return self.ally_max_hp[actor]
        extra = self.modifiers(actor, None, "panel")
        value = self.raw_stat(actor, key)
        if key in ("atk", "def"):
            return value + self.raw_stat(actor, "base_" + key) * extra.get(key, 0.) + extra.get("flat_" + key, 0.)
        if key == "aggro":
            return max(0., value * (1 + extra.get(key, 0.)))
        return value + extra.get(key, 0.)

    def refresh_stats(self):
        if self._setting_up or not (self.listeners or self.yao_zone_speed):
            return
        zone = self.yao_zone_speed if self.zone else 0.
        new_hp, new_spd = [], []
        for i, u in enumerate(self.units):
            x = self.modifiers(i, None, "panel")
            new_spd.append(max(1., self._initial_spd[i] + (zone + x.get("spd", 0.)) * u.base_spd + x.get("flat_spd", 0.)))
            new_hp.append(max(1., self._initial_max_hp[i] + x.get("hp", 0.) * u.base_hp + x.get("flat_hp", 0.)))
        for i, value in enumerate(new_hp):
            if self.ally_max_hp[i] != value:
                self.ally_hp[i] = min(value, self.ally_hp[i] * value / self.ally_max_hp[i])
        self.ally_max_hp[:] = new_hp
        if self.spd != new_spd:
            self.spd[:] = new_spd
            self._refresh_instant_speed()

    def spend_sp(self, actor, delta, virtual=False):
        if self.repeating or not delta:
            return 0
        if virtual:
            self.emit("sp", actor=actor, delta=delta, attempted=delta, virtual=True)
            return delta
        packet = {"delta": delta}
        if self.listeners:
            self.emit("before_sp", actor=actor, packet=packet)
        previous = self.sp
        self.sp = min(self.sp_cap, max(0, previous + packet["delta"]))
        actual = self.sp - previous
        if self.listeners:
            self.emit("sp", actor=actor, delta=actual, attempted=delta, virtual=False)
        return actual

    def heal_unit(self, target, amount, source=-1):
        if amount <= 0:
            return 0.
        if source >= 0:
            amount *= max(0., 1 + self.live_stat(source, "healing"))
        if self.listeners:
            amount *= max(0., 1 + self.live_stat(target, "heal_taken"))
        prior = self.ally_hp[target]
        self.ally_hp[target] = min(self.ally_max_hp[target], prior + amount)
        actual = self.ally_hp[target] - prior
        if actual and self.offteam_moon:
            self.offteam_moon.check(self, target)
        if self.listeners:
            if actual:
                self.emit("hp", actor=target, delta=actual, source=source)
            self.emit("heal", actor=target, source=source, amount=amount, actual=actual)
        if source >= 0 and target == self.aha_slot and source != target:
            self._aha_sustain()
        return actual

    def drain_unit(self, target, amount, source):
        if self.listeners:
            packet = {"amount": amount}
            self.emit("before_drain", actor=target, source=source, packet=packet)
            amount = packet["amount"]
        actual = min(max(0., amount), max(0., self.ally_hp[target] - 1.))
        self.ally_hp[target] -= actual
        if actual:
            self.emit("hp", actor=target, delta=-actual, source=source)
        return actual

    def cleanse(self, slot):
        removed = self.cc[slot] > 0
        self.cc[slot] = 0
        return int(removed)

    def enemy_code(self, target):
        if isinstance(target, int):
            return target
        if target == "boss":
            return -10
        return next((-11 - j for j, enemy in enumerate(self.adds) if target is enemy), -1)

    def dispel(self, target):
        code = self.enemy_code(target)
        if self.enemy_buffs.get(code, 0) > 0:
            self.enemy_buffs[code] -= 1
            return 1
        return 0

    def debuff_count(self, target):
        code = self.enemy_code(target)
        return sum(1 for (c, _), turns in self.debuffs.items() if c == code and turns > 0)

    def apply_debuff(self, actor, target, name, turns=2, chance=1.):
        if target is None or (target != "boss" and target.dead):
            return False
        res = self.effect_res(target)
        odds = chance * (1 + self.live_stat(actor, "ehr")) * (1 - res)
        if odds < 1. and self.rng.random() >= odds:
            return False
        key = (self.enemy_code(target), name)
        self.debuffs[key] = max(turns, self.debuffs.get(key, 0))
        self.emit("debuff", actor=actor, target=target, name=name)
        return True

    def effect_res(self, target):
        # Lv90, template plus level scaling, capped at 40%.
        return .4 if target == "boss" else .3

    def has_weakness(self, target, elem):
        if target == "boss" and elem in ("Physical", "Fire", "Quantum", "Imaginary"):
            return True
        if target != "boss" and getattr(target, "disheartened", False) and target.elem == elem:
            return True
        code = self.enemy_code(target)
        return any(c == code and (elem + " Weakness") in name and turns > 0
                   for (c, name), turns in self.debuffs.items())

    def enemy_speed_mod(self, target):
        return sum(k.enemy_spd(self, target) for k in self.listeners)

    def enemy_speed(self, target, base):
        return max(1., base * (1. + self.enemy_speed_mod(target)))

    def enemy_end(self, target):
        code = self.enemy_code(target)
        self.emit("enemy_turn", target=target)
        for key in tuple(self.debuffs):
            if key[0] == code:
                self.debuffs[key] -= 1
                if self.debuffs[key] <= 0:
                    self.debuffs.pop(key)

    def aggro_weights(self):
        weights = {i: self.live_stat(i, "aggro") for i in range(4) if self.ally_hp[i] > 0}
        for k in self.listeners:
            if hasattr(k, "memo_aggro"):
                val = k.memo_aggro(self)
                if val > 0:
                    weights[10 + k.i] = val
        return weights

    def roll_target(self, target="boss"):
        for k in self.listeners:
            if hasattr(k, "taunt_target"):
                forced = k.taunt_target(self, target)
                if forced is not None and forced >= 0:
                    if not self.hit_seq:
                        self.first_odds = ((forced, 1.),)
                    return forced
        weights = self.aggro_weights()
        if not weights:
            return 0
        if not self.hit_seq:
            total = sum(weights.values())
            self.first_odds = tuple((i, weight / total) for i, weight in weights.items())
        if len(set(weights.values())) == 1:
            rolled = tuple(weights)[self.rng.randrange(len(weights))]
        else:
            rolled = self.rng.choices(tuple(weights), tuple(weights.values()))[0]
        return self._hit_target(rolled)

    def hit_memos(self, raw, target="boss", energy=10.):
        for k in self.listeners:
            if hasattr(k, "memo_aggro") and k.memo_aggro(self) > 0 and hasattr(k, "receive_memo_hit"):
                self.gain_energy(k.i, energy)
                k.receive_memo_hit(self, raw, target)

    def receive_single(self, slot, raw, energy, target="boss"):
        if 10 <= slot <= 13:
            k = self.kits[slot - 10]
            self.gain_energy(slot - 10, energy)
            k.receive_memo_hit(self, raw, target)
            return f"{self.units[slot - 10].name}'s memosprite"
        self.gain_energy(slot, energy)
        self._enemy_hit(slot, raw, target=target)
        return self.units[slot].name

    def repeat_skill(self, actor, arg):
        if self.repeating:
            return
        self.repeating = True
        old_tag, prev_actor = self._current_tag, self._currently_acting
        self._current_tag, self._currently_acting = "skill", actor
        try:
            self._log(f"[COPY] {self.units[actor].name} Skill{self._target_label(arg, actor)}")
            self._perform_turn(actor, "skill", arg, False, "")
        finally:
            self.repeating = False
            self._current_tag, self._currently_acting = old_tag, prev_actor
