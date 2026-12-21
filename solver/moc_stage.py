"""First-cycle clock, enemy actions and stage actors for group 1036, side one.

Targets and the wolf types are sampled independently unless explicitly
conditioned by the caller. The stage has no knowledge of a saved rotation.
"""
from __future__ import annotations

from moc_builds import R, W
from moc_combat import EnemyState, HOLIDAY
from moc_rage import ALLY_NAMES, MoonRage
from moc_data import (AHA_PUNCHLINE, AI, CYCLE_AV, ENEMIES, HOOLAY, REBEL,
                      INSTANT_BASE, INSTANT_COEF, INSTANT_ENERGY, INSTANT_HITS, INSTANT_ODDS, INSTANT_SPD,
                      RAGE_EVENT_SPD, SHADOW, SUMMONS, SUMMON_EVENT_SPD, WAVES, WOLF_1, WOLF_2,
                      WOLF_DELAYS, SUMMON_REQUESTS, SUMMON_TEAM_LIMIT)
from pommy import toughness_multiplier
from universal_sim import punchline_mult

NAMES = {REBEL: "Rebel", SHADOW: "Shadow", HOOLAY: "Hoolay",
         WOLF_1: "Sableclaw", WOLF_2: "Eclipse"}


class Stage(MoonRage):
    def _new_enemy(self, mid, gauge=None):
        d = ENEMIES[mid]
        if gauge is None:
            gauge = d.initial_ratio * 10000.
        self.enemies.append(EnemyState(mid, len(self.enemies), gauge, d.raw_hp, d.toughness))

    def _start_wave(self, wave):
        self.wave = wave
        self.phase = 1
        self.av = 0.
        self.enemies = []
        self.terror = [0] * 4
        self.bleed = {}
        self.moon_entries = 0
        self._reset_moon()
        self.gauge = [10000.] * 4
        self.zero_tick, self.zero_at = 0, [0] * 4
        self.wolf_gauge = 0. if wave == 2 else None
        self.instant_gauge = 10000.
        self.debuffs.clear()
        self.enemy_buffs.clear()
        for summon in self.summons.values():
            summon.gauge = 10000.
        for mid in WAVES[wave - 1]:
            self._new_enemy(mid)
        if wave > 1:
            self.emit("phase")
            # The dimension's effects pass ByIsMazeSkillAffectCurrentWave
            # on wave two. Do not repeat Trailblazer's personal 30% advance.
            self.kits[R].after_entry(self)
        self._note(f"Enter wave {wave}")

    def _next_phase(self):
        t = self.enemies[0]
        self.phase = t.phase = 2
        self._reset_moon()
        self.change_bar = False
        t.inherited_break = self.carry_break and t.broken
        t.hp, t.toughness = t.data.raw_hp, t.data.toughness
        t.gauge = 0.
        t.killer, t.turns, t.flag = -1, 0, 1
        t.burned = t.burn_left = 0
        code = self.enemy_code(t)
        # DispelStatus removes the cone's vulnerability and Welt's Skill
        # Slow. Weightless (AvatarStatusConfig 10010047) has no CanDispel.
        self.debuffs = {k: v for k, v in self.debuffs.items()
                        if k[0] != code or k[1] == self.kits[W].WEIGHTLESS}
        self.emit("phase")
        self._note("Hoolay phase 2")

    def _foes_finished(self):
        return (self.wave == 1 and not self.live_targets()) or (
            self.wave == 2 and self.enemies[0].dead and not self.change_bar)

    def _adv_gauge(self, i, amount):
        prior = self.gauge[i]
        self.gauge[i] = max(0., prior - amount)
        if prior > 1e-7 >= self.gauge[i]:
            self.zero_tick += 1
            self.zero_at[i] = self.zero_tick

    def _clock_items(self):
        for i, speed in enumerate(self.spd):
            if self.ally_hp[i] > 0:
                yield "ally", i, self.gauge[i], speed, self.zero_at[i] or 100 + i
        for key, summon in self.summons.items():
            yield "summon", key, summon.gauge, summon.spd, 120
        for t in self.live_targets():
            yield "enemy", t.index, t.gauge, self.enemy_speed(t, t.data.spd), 200 + t.index
        if self.wolf_gauge is not None:
            yield "spawn", 0, self.wolf_gauge, SUMMON_EVENT_SPD, 250
        if self.rage_gauge is not None:
            yield "rage", 0, self.rage_gauge, RAGE_EVENT_SPD, 240
        # Event 70001 appears on positive Punchline and pauses at zero.
        if self.points > 0:
            yield "instant", 0, self.instant_gauge, INSTANT_SPD, 300

    def _advance_clock(self):
        items = list(self._clock_items())
        kind, key, distance, speed, _ = min(items, key=lambda x: (x[2] / x[3], x[4]))
        dt = max(0., distance / speed)
        if self.av + dt >= CYCLE_AV - 1e-8:
            self.stop = "Cycle expired"
            self.av = CYCLE_AV
            self._note(self.stop)
            return
        self.av += dt
        for role, j, units, rate, _ in items:
            left = max(0., units - dt * rate)
            if role == "ally":
                self.gauge[j] = left
            elif role == "summon":
                self.summons[j].gauge = left
            elif role == "enemy":
                self.enemies[j].gauge = left
            elif role == "instant":
                self.instant_gauge = left
            elif role == "rage":
                self.rage_gauge = left
            else:
                self.wolf_gauge = left
        if kind == "ally":
            self._begin(key)
        elif kind == "summon":
            self.summons[key].gauge = 10000.
            self.kits[key[0]].summon_turn(self, key[1])
            self.mem_attacks += int(not self.summon_input)
            self._note(f"{key[1]} " + ("ready" if self.summon_input else "attack"))
        elif kind == "enemy":
            self._enemy_turn(self.enemies[key])
        elif kind == "instant":
            self.instant_gauge = 10000.
            self._instant()
        elif kind == "rage":
            self._moon_end()
        else:
            self.wolf_gauge = 10000.
            self._wolves()

    def _wolves(self):
        born = []
        for j in range(SUMMON_REQUESTS[self.phase]):
            if len(self.live_targets()) >= SUMMON_TEAM_LIMIT:
                break
            n = len(self.wolves)
            mid = self.rng.choice(SUMMONS)
            if n < len(self.wolf_pins) and self.wolf_pins[n] is not None:
                mid = self.wolf_pins[n]
            if mid not in SUMMONS:
                raise ValueError(f"Invalid wolf {mid}")
            self.wolves.append(mid)
            self._new_enemy(mid, 10000 * WOLF_DELAYS[j])
            born.append(NAMES[mid])
        self._note("Summon " + ", ".join(born))

    def _party(self):
        return [j for i, hp in enumerate(self.ally_hp) if hp > 0
                for j in ((i, 10+i) if getattr(self.kits[i], "present", False) else (i,))]

    def _instant_damage(self, t, points):
        # The event is a level-95 unit. Only target effects apply. Both
        # recorded Instants hit with the 10% reduction absent in the
        # phase-carry experiment. Neither is a player CRIT or ordinary hit.
        welt = self.kits[W]
        mods = welt.stats(self, -1, t, "elation")
        defense = t.data.defense * max(0., 1. - mods.get("ignore", 0.))
        elem = 1. - t.data.res.get("Quantum", 0.) + mods.get("pen", 0.)
        vulnerable = self.cones[W][2] if (self.enemy_code(t), HOLIDAY) in self.debuffs else 0.
        if t.exposed:
            vulnerable += t.data.skills["Skill03"].params[2]
        return (INSTANT_BASE * INSTANT_COEF * punchline_mult(points) * elem *
                toughness_multiplier(t.broken, t.inherited_break) *
                self.defense_constant / (self.defense_constant + defense) * (1 + vulnerable))

    def _interrupt_rehearsal(self, t):
        _, bonus, _, life = t.data.skills["Skill03"].params
        t.rehearsal_armed = False
        t.flag, t.exposed = 2, int(life)
        # A Break inside a multi-hit attack changes the vulnerability
        # for subsequent packets, even when actor, target and tag repeat.
        self._packet_mods.clear()
        self.points += int(bonus)
        self._note("Aha interrupts Performance Rehearsal, +10 Punchline and +40% damage taken")

    def _instant(self, extra=False):
        # BattleEventSkillConfig 7000103, StageAbility_Elation.Skill41_Phase2.
        # Ally Energy and enemy damage are separate outcomes on each bounce.
        points = AHA_PUNCHLINE if extra else self.points
        if self.wave == 1 and not self.enemies[0].dead:
            t = self.enemies[0]
            t.frenzy = True
            if t.flag == 4 and not t.broken:
                if (self.enemy_code(t), self.kits[W].IMPRISON) in self.debuffs:
                    t.rehearsal_armed = True
                    self._note("Rebel's Aha interruption waits for Imprisonment to end or Weakness Break")
                else:
                    self._interrupt_rehearsal(t)
        hits = []
        k = len(self.instants)
        choices = self.instant_pins[k] if k < len(self.instant_pins) else ()
        if len(choices) > INSTANT_HITS:
            raise ValueError("More targets than Aha bounces")
        for j in range(INSTANT_HITS):
            if not self.live_targets():
                break
            force = choices[j] if j < len(choices) else None
            on_ally = self.rng.random() < INSTANT_ODDS[0]
            if (force >= 0 if force is not None else on_ally):
                party = self._party()
                slot = self.rng.choice(party)
                if force is not None:
                    if force not in party:
                        raise ValueError(f"Aha cannot hit ally {force}")
                    slot = force
                self.receive_single(slot, 1., INSTANT_ENERGY, "Aha")
                hits.append(slot)
            else:
                t = self._random_target("Aha", self.live_targets())
                if force is not None:
                    t = self._resolve_enemy_target(force)
                    if t is None:
                        raise ValueError(f"Aha cannot hit enemy {force}")
                    if self.record:
                        self.draws[-1] = ("Aha", t.index)
                damage = self._instant_damage(t, points)
                hits.append(self.enemy_code(t))
                if self.record:
                    self.packets.append((-1, t.index, "Aha", False, damage, t.toughness))
                self._subtract(t, damage, -1)
        self.instants.append(tuple(hits))
        if not extra:
            self.points -= points
        self._settle_kills()
        self._note(f"Aha {points} PL  " + " ".join(ALLY_NAMES[i] for i in hits if i >= 0))

    def _strike(self, t, key):
        skill = t.data.skills[key]
        party = self._party()
        if not party:
            self.stop = "Team defeated"
            return
        if skill.target == "self":
            self._note(f"{NAMES[t.mid]} {key}")
            return
        if skill.target == "all":
            center, struck = -1, party
        elif skill.target in ("single", "blast"):
            if t.mid == REBEL:
                # The observed formation puts the first blast on R, Mem and T.
                center = party[-2 if key == "Skill01" else 1]
            else:
                center = self.roll_target(t)
            i = party.index(center)
            struck = party[max(i - 1, 0):i + 2] if skill.target == "blast" else [center]
        else:
            self.stop = f"Unmodeled enemy action {t.mid}/{key}"
            self._note(self.stop)
            return
        if t.mid == HOOLAY and key == "Skill04":
            # Param 0 is a delay. Param 2 is the player damage ratio.
            delay, pack_delay, ratio, pack_ratio = skill.params
            for i in range(4):
                self._adv_gauge(i, -10000. * delay)
            for summon in self.summons.values():
                summon.gauge += 10000. * delay
            for wolf in self.live_targets():
                if wolf is t:
                    continue
                wolf.gauge += 10000. * pack_delay
                damage = (t.data.atk * pack_ratio * self.defense_constant /
                          (self.defense_constant + wolf.data.defense) *
                          (1 - wolf.data.res.get("Lightning", 0.)) *
                          toughness_multiplier(wolf.broken, wolf.inherited_break))
                # Friendly fire cannot generate a player kill reward or
                # contribute to the player's damage total.
                wolf.hp = max(0., wolf.hp - damage)
        else:
            ratio = skill.params[0]
        for j in struck:
            adjacent = t.mid == HOOLAY and skill.target == "blast" and j != center
            self.receive_single(j, t.data.atk * (skill.params[1] if adjacent else ratio), skill.energy, t)
        if self.wave == 2:
            if t.enraged and t.mid == WOLF_2:
                heal = t.data.skills["Skill02"].params[1] * t.data.raw_hp
                t.hp = min(t.data.raw_hp, t.hp + heal)
            self._dark_attack(t, key)
        label = ({"Skill02": "Sweep the Right!", "Skill04": "Time to Rock!"}.get(key, key)
                 if t.mid == REBEL else key)
        self._note(f"{NAMES[t.mid]} {label} -> " + " ".join(ALLY_NAMES[j] for j in struck))
        if any(hp <= 0 for hp in self.ally_hp):
            self.stop = "Ally defeated"
        elif t.enraged and t.mid == WOLF_1:
            self._sableclaw_bleed(t, struck)
        return center

    def _rebel_turn(self, t):
        # OneMorePerTurn.OnPhase1 precedes the end-of-phase Imprisonment
        # retry. Aim removed that controller, so this turn has one action.
        charging = t.flag == 4
        retry = charging and t.rehearsal_armed
        if retry:
            self._interrupt_rehearsal(t)
        for step in range(1 if charging else 2):
            if t.flag == 1:
                self._strike(t, "Skill01")
                next_flag = 3
            elif t.flag == 2 or (t.flag == 3 and not step):
                self._strike(t, "Skill02")
                next_flag = 5 if t.flag == 2 else 3
            elif t.flag == 3:
                self._strike(t, "Skill03")
                next_flag = 4
            elif t.flag == 4:
                self._strike(t, "Skill04")
                next_flag = 2
            elif t.flag == 5:
                self._get_hyped(t)
                next_flag = 1
            else:
                self.stop = "Unsupported Rocking Rebel decision"
                self._note(self.stop)
                return
            if self.stop:
                return
            t.flag = next_flag
        if not retry:
            t.exposed = max(0, t.exposed - 1)

    def _get_hyped(self, t):
        speed, chance, _, _, _, ratio, _, bonus = t.data.skills["Skill05"].params
        for target in self.live_targets():
            if target is t:
                continue
            if not t.frenzy:
                target.speed_bonus = speed
                continue
            damage = (ratio * t.data.raw_hp * self.defense_constant /
                      (self.defense_constant + target.data.defense) *
                      (1 - target.data.res.get("Imaginary", 0.)) *
                      toughness_multiplier(target.broken, target.inherited_break))
            self._subtract(target, damage, -1)
            if not target.dead and self.rng.random() < chance:
                target.revelry = True
        if t.frenzy:
            self.points += int(bonus)
            t.frenzy = False
            self._note("Get Hyped! hits the other enemies and grants 10 Punchline")
        else:
            self._note("Get Hyped! increases the other enemies' SPD")

    def _enemy_turn(self, t):
        t.gauge = 10000.
        if t.burn_left:
            t.burn_left -= 1
            self._subtract(t, t.burned, 0)
            self._settle_kills()
            if t.dead:
                self._note(f"{NAMES[t.mid]} Burn")
                return
        if t.broken:
            t.toughness = t.data.toughness
            t.inherited_break = False
            self._note(f"{NAMES[t.mid]} recovers")
        t.turns += 1
        if t.mid == REBEL:
            self._rebel_turn(t)
        elif t.mid == SHADOW and t.revelry:
            t.revelry = False
            self._note("Shadow loses its turn to Revelry")
        else:
            for j in range(2 if t.mid == HOOLAY else 1):
                options = AI[t.mid].get(t.flag, ())
                if len(options) != 1:
                    self.stop = f"Unmodeled AI branch {t.mid}/{t.flag}"
                    self._note(self.stop)
                    break
                decision, = options
                t.flag = decision.next_flag or t.flag
                self._strike(t, decision.skill)
                t.speed_bonus = 0.
                self._rage_reaction(mid_pair=t.mid == HOOLAY and j == 0)
                if self.stop:
                    break
        self.enemy_end(t)
