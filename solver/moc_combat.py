"""MoC damage and resource services for the Himeko / Welt / RMC / Tingyun study.

Equipment procs here cover this team's sets and cones. Unrelated Apocalyptic
Shadow stage stats, vulnerability and global passives never enter this model.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

import skill_data
from kits.engine import KitEngine
from moc_builds import H, R, T, W
from moc_data import ENEMIES, HOOLAY, LEVEL
from pommy import toughness_multiplier

HOLIDAY = "Thermae vulnerability"

# Fast paths are specific to the four kits covered by this encounter.
# Unlisted events use the full engine. The reference test routes *every*
# event to all four kits to catch a new listener or a stale packet modifier.
_RECIPIENTS = {"before_hit": (W,), "hit": (), "energy": (R,), "debuff": (),
               "before_sp": (), "sp": (), "enemy_turn": (W,)}


@dataclass(eq=False, slots=True)
class EnemyState:
    mid: int
    index: int
    gauge: float
    hp: float
    toughness: float
    flag: int = 1
    turns: int = 0
    phase: int = 1
    killer: int = -1
    burned: float = 0.
    burn_left: int = 0
    inherited_break: bool = False
    enraged: bool = False
    frenzy: bool = False
    rehearsal_armed: bool = False
    exposed: int = 0
    revelry: bool = False
    speed_bonus: float = 0.

    @property
    def data(self):
        return ENEMIES[self.mid]

    @property
    def dead(self):
        return self.hp <= 0

    @property
    def broken(self):
        return self.toughness <= 1e-7


class Combat(KitEngine):
    defense_constant = 200 + 10 * LEVEL
    stage_atk = stage_def = lushaka_count = zone = yao_zone_speed = 0
    robin_slot = pe_slot = aha_slot = -1
    himeko_slot, tingyun_slot = H, T
    offteam_moon = None

    def _prepare_equipment(self):
        self.deliverer = self.joint = False
        self._speed_state = None
        self._packet_mods = {}
        self.sees = 1 if self.units[H].cavern_id == "131" else 0
        self.sacerdos = [0] * 4
        self.sacerdos_life = [0] * 4
        self.cones = [skill_data.table("light_cone_ranks")[u.cone_id]["params"][u.superimposition - 1]
                      for u in self.units]

    def crit_stats(self, actor):
        return self.units[actor].cr, self.units[actor].cd

    def _refresh_instant_speed(self):
        # This lineup contains no Elation character.
        pass

    def live_stat(self, actor, key):
        # No temporary modifiers for these fields among this encounter's
        # four kits and sets. Other teams use the general KitEngine method.
        if key in ("def", "aggro", "ehr", "dr", "healing", "heal_taken"):
            return self.raw_stat(actor, key)
        return super().live_stat(actor, key)

    def refresh_stats(self):
        if self._setting_up:
            return
        mem = self.kits[R]
        t = self.kits[T]
        # These are the only clocks or effects in this lineup that change
        # ally SPD or max HP. Reuse the full calculation between changes.
        state = (mem.present, self.deliverer, t.haste, *t.e1_turns)
        if state != self._speed_state:
            super().refresh_stats()
            self._speed_state = state
        if mem.present:
            mem.speed_bonus = .08 if self.units[R].planar_id == "323" else 0.
            mem._update_memo_speed(self)

    def modifiers(self, actor, target, tag):
        m = super().modifiers(actor, target, tag)
        if self._setting_up:
            return m
        if self.units[R].planar_id == "323" and self.kits[R].present:
            m["spd"] = m.get("spd", 0.) + .08
        if self.deliverer and actor == R:
            m["hp"] = m.get("hp", 0.) + .24
        bonus = self.cones[R][1] + (.15 if self.deliverer else 0.)
        if actor == R and self.joint and tag == "basic":
            bonus += self.cones[R][2]
        if actor == H:
            if self.units[T].planar_id == "317":
                m["atk"] = m.get("atk", 0.) + .12
            if self.units[H].planar_id == "327":
                m["cd"] = m.get("cd", 0.) + .32
            bonus += self.cones[H][0] * min(self.units[H].max_energy, self.cones[H][1])
            if tag in ("skill", "ult"):
                bonus += self.sees * .18
        m["cd"] = m.get("cd", 0.) + self.sacerdos[actor] * .18
        m["dmg"] = m.get("dmg", 0.) + bonus
        if isinstance(target, EnemyState) and target.exposed:
            m["vuln"] = m.get("vuln", 0.) + target.data.skills["Skill03"].params[2]
        if target and (self.enemy_code(target), HOLIDAY) in self.debuffs:
            m["vuln"] = m.get("vuln", 0.) + self.cones[W][2]
        return m

    def emit(self, event, **kw):
        actor = kw.get("actor", -1)
        kind = kw.get("kind")
        # Limit modifier reuse to a single attack. None of these four kits
        # changes a damage modifier on Energy gain or post-hit. Retribution
        # changes in before_hit, and is part of the key below.
        if event not in ("before_hit", "hit", "energy"):
            self._packet_mods.clear()
        if event == "turn_start" and not kw["extra"] and actor == H:
            self.sees = max(0, self.sees - 1)
        elif event == "turn_end" and not kw["extra"]:
            if self.sacerdos_life[actor]:
                self.sacerdos_life[actor] -= 1
                if not self.sacerdos_life[actor]:
                    self.sacerdos[actor] = 0
        elif event == "before_action":
            if actor == H and kind == "skill" and self.units[H].cavern_id == "131":
                self.sees = min(3, self.sees + 1)
            if actor == T and kind in ("skill", "ult") and self.units[T].cavern_id == "121":
                j = kw["arg"]
                self.sacerdos[j] = min(2, self.sacerdos[j] + 1)
                self.sacerdos_life[j] = 2
        elif event == "after_action":
            if actor == H and kind == "ult":
                self.sees = max(0, self.sees - 1)
            if actor == R and kind in ("basic", "skill") and self.units[R].cavern_id == "127":
                self.deliverer = self.kits[R].present
        self._notify_kits(event, **kw)
        if event == "turn_start" and not kw["extra"] and self.wave == 2:
            self._lycan_turn(actor)

    def _notify_kits(self, event, **kw):
        slots = _RECIPIENTS.get(event)
        if slots is None:
            super().emit(event, **kw)
        elif not self._setting_up:
            for i in slots:
                self.kits[i].event(self, event, **kw)

    def gain_energy(self, actor, amount=0., *, fixed=0.):
        before = self.energy[actor]
        change = amount * self.units[actor].err + fixed
        self.energy[actor] = min(self.units[actor].max_energy, before + change)
        actual = self.energy[actor] - before
        if actual > 0:
            self.emit("energy", actor=actor, amount=actual)
        if self.record and change:
            self.gains.append((actor, amount, fixed, actual))
        return actual

    def live_targets(self):
        return [t for t in self.enemies if not t.dead]

    def enemy_code(self, target):
        return target if isinstance(target, int) else -10 - target.index

    def _enemy_target_options(self):
        return [self.enemy_code(t) for t in self.live_targets()]

    def _resolve_enemy_target(self, arg):
        return next((t for t in self.live_targets() if self.enemy_code(t) == arg), None)

    def _random_target(self, name, options):
        if not options:
            return None
        t = options[0] if len(options) == 1 else self.rng.choice(options)
        if self.record:
            self.draws.append((name, t.index))
        return t

    def _bounce_target(self, name, options):
        # GlobalTaskListTemplate.Bounce_SelectTarget permits limbo only
        # after every living target in the attack pool has fallen.
        return self._random_target(name, [t for t in options if not t.dead] or options)

    def effect_res(self, target):
        return target.data.effect_res

    def has_weakness(self, target, elem):
        return elem in target.data.weaknesses

    def apply_debuff(self, actor, target, name, turns=2, chance=1.):
        if actor == W and name in (self.kits[W].IMPRISON, self.kits[W].GRAVITY):
            chance *= 1. - target.data.debuff_res.get("STAT_Confine", 0.)
        ok = super().apply_debuff(actor, target, name, turns, chance)
        if self.record and isfinite(chance):
            self.draws.append((name, target.index, ok))
        return ok

    def _enemy_hit(self, actor, raw, *, target):
        defense = self.live_stat(actor, "def")
        damage = raw * self.defense_constant / (self.defense_constant + defense)
        self.ally_hp[actor] = max(0., self.ally_hp[actor] - damage)

    def _hit_target(self, rolled):
        n = len(self.hit_seq)
        forced = self.pins[n] if n < len(self.pins) else None
        if forced is not None and forced not in self.aggro_weights():
            raise ValueError(f"Invalid target override {forced} on hit {n+1}")
        slot = rolled if forced is None else forced
        self.hit_seq.append(slot)
        return slot

    def _subtract(self, t, amount, actor):
        if t.dead:
            return
        self.dealt += amount
        t.hp = max(0., t.hp - amount)
        if t.dead:
            t.killer = actor
            self.kills.append(t)

    @staticmethod
    def _mitigation(t, element, m):
        defense = t.data.defense * max(0., 1. - m.get("ignore", 0.))
        res = t.data.res.get(element, 0.) - m.get("pen", 0.)
        return 1000 / (1000 + defense) * (1 - res) * (1 + m.get("vuln", 0.))

    def _break(self, t, actor, element, m):
        t.gauge += 2500.
        t.toughness = 0.
        u = self.units[actor]
        strength = 3767.5535 * (1. + u.be) * self._mitigation(t, element, m)
        scale = {"Fire": 2., "Imaginary": .5}.get(element, 1.)
        damage = strength * scale * (.5 + t.data.toughness / 40)
        self._subtract(t, damage, actor)
        if element == "Fire":
            t.burned, t.burn_left = strength, 2
        if self.record:
            self.packets.append((actor, t.index, "break", False, damage, t.toughness))

    def _deal_hit(self, actor, target, coef, *, tag, elem=None, original=1., tough_dmg=0.,
                  mods=None, flat=0., can_crit=True, include_limbo=False, **kw):
        t = target
        if t is None or (t.dead and not include_limbo):
            return 0.
        u = self.units[actor]
        element = elem or u.element
        key = (actor, t.index, tag, self.kits[W].retribution[actor])
        if key not in self._packet_mods:
            self._packet_mods[key] = self.modifiers(actor, t, tag)
        m = self._packet_mods[key].copy()
        if mods:
            for k, v in mods.items():
                m[k] = m.get(k, 0.) + v
        self.emit("before_hit", actor=actor, target=t, tag=tag, mods=m)
        chance = u.cr + m.get("crit", 0.)
        limbo = t.dead
        dice = self.display_rng if limbo else self.rng
        crit = bool(can_crit and (m.get("force_crit") or chance >= 1 or dice.random() < chance))
        cd = u.cd + m.get("cd", 0.)
        atk = u.atk + u.base_atk * m.get("atk", 0.) + m.get("flat_atk", 0.)
        raw = (atk * coef + flat) * original * (1. + u.dmg_bonus + m.get("dmg", 0.))
        normal = raw * (1. + cd if crit else 1.) * self._mitigation(t, element, m)
        normal *= toughness_multiplier(t.broken, t.inherited_break)
        true = normal * m.get("true", 0.)
        self._subtract(t, normal + true, actor)
        if self.record:
            self.packets.append((actor, t.index, tag, crit, normal, t.toughness))
            if true:
                self.packets.append((actor, t.index, "true", False, true, t.toughness))
        # Separate the experiment of completing stance damage on a pending
        # phase transition from the uncontroversial display of late hits.
        can_finish = t.mid == HOOLAY and t.phase < t.data.phases and self.limbo_stance
        if (tough_dmg and (not t.dead or can_finish) and not t.broken and
                (self.has_weakness(t, element) or m.get("ignore_weakness"))):
            t.toughness -= tough_dmg * (1 + m.get("wbe", 0.))
            if t.broken:
                self._break(t, actor, element, m)
        self.emit("hit", actor=actor, target=t, tag=tag, damage=normal, crit=crit,
                  is_summon=bool(m.get("summon")), is_ult=tag == "ult", is_true=False)
        if not limbo and t.mid == HOOLAY and tag != "summon":
            self._dispel_terror(actor)
        return normal + true

    def _post_attack_procs(self, actor, targets, *, tag, spent_sp=False, is_summon=False, **kw):
        self.emit("attack", actor=actor, targets=targets, spent_sp=spent_sp, elation=False,
                  is_summon=is_summon, tag=tag)
        if actor == W:
            for t in targets:
                self.apply_debuff(W, t, HOLIDAY, int(self.cones[W][3]), self.cones[W][1])
        self._settle_kills()

    def _settle_kills(self):
        for t in self.kills:
            if t.mid == HOOLAY and t.phase < t.data.phases:
                self.change_bar = True
            elif t.killer >= 0:
                reward = self.elite_energy if t.data.rank == "Elite" else t.data.kill_energy
                self.gain_energy(t.killer, reward)
                self.emit("kill", actor=t.killer, target=t)
            if self.wave == 2 and t.mid != HOOLAY:
                self._end_if_unmarked()
        self.kills.clear()
