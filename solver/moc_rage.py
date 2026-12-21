"""Hoolay's shared Bloodlust, per-unit Moon Rage and personal Irate counter.

All counters advance at attack boundaries. Damage packets, targets and
Energy procs are distinct. See docs/MOC_DATA.md for unconfirmed timing.
"""
from __future__ import annotations

from moc_builds import W
from moc_combat import Combat
from moc_data import (BLOOD_RAGE_LIMIT, HOOLAY, IRATE_DELAY, IRATE_INITIAL, IRATE_RESET,
                      IRATE_TOUGHNESS, RAGE_ATTACK_LIMIT, RAGE_SPEED_BONUS, REBEL, WOLF_RAGE_SPEED)

ALLY_NAMES = {0: "H", 1: "W", 2: "R", 3: "T", 12: "Mem"}


class MoonRage(Combat):
    def _reset_moon(self):
        self.bloodlust = self.irate = 0
        self.rage_gauge = None
        for t in self.enemies:
            t.enraged = False

    def enemy_speed(self, target, base):
        if not target.enraged:
            if target.speed_bonus:
                return max(1., base * (1. + target.speed_bonus + self.enemy_speed_mod(target)))
            return super().enemy_speed(target, base)
        bonus = (RAGE_SPEED_BONUS[self.phase] if target.mid == HOOLAY
                 else WOLF_RAGE_SPEED[target.mid])
        # Add SPD and Slow percentages on the same base. Keep the Slow
        # debuff visible to Welt even when total SPD exceeds base SPD.
        return max(1., base * (1. + bonus + self.enemy_speed_mod(target)))

    def _moon_start(self):
        boss = self.enemies[0]
        self.bloodlust = 0
        if boss.broken or (self.enemy_code(boss), self.kits[W].IMPRISON) in self.debuffs:
            self.stop = "Unmodeled Moon Rage during control or Weakness Break"
            self._note(self.stop)
            return
        self.moon_entries += 1
        self.rage_gauge = 10000.
        # The normal LycanSummon clock is moved just past RageEnd. Both
        # events have the same SPD. Order is all that matters in cycle 0.
        self.wolf_gauge = self.rage_gauge + .1
        for t in self.live_targets():
            t.enraged = True
        boss.gauge = 0.
        boss.flag = 5 if self.phase == 2 else 1
        self.irate = IRATE_INITIAL
        self._note(f"Moon Rage · {self.irate} Irate")

    def _moon_end(self):
        self.rage_gauge = None
        self.irate = 0
        for t in self.live_targets():
            if t.mid == HOOLAY and t.enraged:
                t.flag = 1
            t.enraged = False
        self._note("Moon Rage ends")

    def _remove_rage(self, t):
        # Removing a mark on Break only ends Moon Rage if it was the last.
        t.enraged = False
        if t.mid == HOOLAY:
            self.irate = 0
            t.flag = 1
        self._end_if_unmarked()

    def _end_if_unmarked(self):
        if self.rage_gauge is not None and not any(t.enraged for t in self.live_targets()):
            self._moon_end()

    def _break(self, t, actor, element, m):
        super()._break(t, actor, element, m)
        if t.mid == REBEL and t.flag == 4:
            if t.rehearsal_armed:
                self._interrupt_rehearsal(t)
            else:
                t.flag = 2
        self._remove_rage(t)

    def _lycan_debuff(self, slot):
        chance = 1.36 * (1 - self.units[slot].res)
        return chance >= 1 or (chance > 0 and self.rng.random() < chance)

    def _sableclaw_bleed(self, t, struck):
        for j in struck:
            if j == 12:
                self.stop = "Sableclaw Bleed on a summoned ally needs its own DoT clock"
                self._note(self.stop)
                return
            if self._lycan_debuff(j):
                self.bleed[t.index, j] = 2
                self._note(f"Sableclaw inflicts Bleed on {ALLY_NAMES[j]}")

    def _dispel_terror(self, actor):
        if self.terror[actor]:
            self.terror[actor] = 0
            self._note(f"{ALLY_NAMES[actor]} dispels Terror Grip by hitting Hoolay")

    def _lycan_turn(self, actor):
        if self.terror[actor] == 1:
            self.stop = "Terrified would skip the second turn after Terror Grip"
            self._note(self.stop)
            return
        self.terror[actor] = max(0, self.terror[actor] - 1)
        # Each original Sableclaw owns its own two-turn Bleed.
        for t in self.enemies[1:]:
            if not self.bleed.get((t.index, actor)):
                continue
            self.bleed[t.index, actor] -= 1
            raw = min(.30 * self.ally_max_hp[actor], 5. * t.data.atk)
            self.receive_single(actor, raw, 0., t)
            self._note(f"Sableclaw Bleed on {ALLY_NAMES[actor]}")
            if self.ally_hp[actor] <= 0:
                self.stop = "Ally defeated by Sableclaw Bleed"
                self._note(self.stop)
                return

    def _dark_attack(self, t, key):
        """Record the attack once, before emitting its trace row."""
        if self.rage_gauge is None:
            self.bloodlust += 1
        elif key == "Skill05":
            self.irate = 0
        elif self.enemies[0].enraged:
            # One team listener, plus Hoolay's own OnAfterAttack.
            self.irate = min(BLOOD_RAGE_LIMIT, self.irate + 1 + (t.mid == HOOLAY))

    def _rage_reaction(self, *, mid_pair):
        if self.wave != 2 or self.stop:
            return
        boss = self.enemies[0]
        if self.bloodlust == RAGE_ATTACK_LIMIT:
            if mid_pair:
                self.stop = "Unmodeled Moon Rage between Hoolay actions"
                self._note(self.stop)
            else:
                self._moon_start()
        elif self.irate == BLOOD_RAGE_LIMIT:
            if mid_pair or (self.enemy_code(boss), self.kits[W].IMPRISON) in self.debuffs:
                self.stop = "Unmodeled Irate interrupt"
                self._note(self.stop)
                return
            j = self._strike(boss, "Skill05")
            if not self.stop and j < 4 and self._lycan_debuff(j):
                self.terror[j] = 2
                self._note(f"Terror Grip on {ALLY_NAMES[j]}. Hit Hoolay before the second turn")

    def _post_attack_procs(self, actor, targets, **kw):
        super()._post_attack_procs(actor, targets, **kw)
        if not self.irate or self.irate == BLOOD_RAGE_LIMIT:
            return
        boss = self.enemies[0]
        if boss.dead or not boss.enraged:
            return
        self.irate -= 1
        if self.irate:
            return
        self.irate = IRATE_RESET
        boss.gauge += 10000. * IRATE_DELAY
        boss.toughness = max(0., boss.toughness - IRATE_TOUGHNESS)
        self._log(f"Irate depleted · {IRATE_TOUGHNESS:g} Toughness · {IRATE_DELAY:.0%} delay")
        if boss.broken:
            # The stage event has no elemental attacker. Do not grant an
            # ally a Break packet, kill, Energy or Burn for this event.
            boss.gauge += 2500.
            self._remove_rage(boss)
