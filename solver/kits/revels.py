"""Shared Elation-stage rules used by Evanescia and Yao Guang.

The two playable units have their actions in UniversalSim. Keep numbers for
one eidolon immutable across cloned search states. Aha Instant is a battle
event and its clock is distinct from Aeon ★ Aha's regular turns.
"""
from __future__ import annotations

from functools import cache
from typing import NamedTuple

import skill_data as data


class Coefficients(NamedTuple):
    basic: tuple
    skill: tuple
    ult: tuple
    talent: tuple
    technique: tuple
    elation: tuple
    ascension: tuple


@cache
def coefficients(cid, eidolon):
    return Coefficients(*(data.params(cid, eidolon, k) for k in (1, 2, 3, 4, 7, 20, 29)))


def cone_values(unit):
    return tuple(data.table("light_cone_ranks")[unit.cone_id]["params"][unit.superimposition - 1])


class RevelsEngine:
    def _setup_revels(self):
        self.eva = self.yao = None
        self.yao_zone_speed = self.yao_zone_elation = 0.
        self.yao_instant = False
        self.yao_merry = self.eva_ignore = 0.
        self.yao_skill_multiplier = 1.
        self.eva_ult_count = 0
        self.echo_pending = -1
        self.eva_duration = 2
        self.normal_owner = -1
        self.mushy_layers = ()
        self.mushy_bonus = 0.
        self.great_fortune = ()
        self.fortune_owner = -1
        for u in self.units:
            if u.char_id == "1505":
                self.eva = coefficients("1505", u.eidolon)
                if u.eidolon >= 4:
                    self.eva_ignore = data.rank("1505", 4)
                if u.eidolon >= 6:
                    self.eva_duration += int(data.rank("1505", 6, 1))
            if u.char_id == "1502":
                self.yao = coefficients("1502", u.eidolon)
                if u.eidolon >= 2:
                    self.yao_zone_speed = data.rank("1502", 2, 1)
                    self.yao_zone_elation = data.rank("1502", 2)
                if u.eidolon >= 6:
                    self.yao_merry = data.rank("1502", 6)
                    self.yao_skill_multiplier += data.rank("1502", 6, 1)
            if u.path == "Elation" and u.cone_id == "23054":
                if not self.great_fortune or u.superimposition > self.units[self.fortune_owner].superimposition:
                    self.fortune_owner, self.great_fortune = u.slot, cone_values(u)
        self.fortune = int(self.great_fortune[3]) if self.great_fortune else 0
        self.flower_vuln = 0.

    def _refresh_instant_speed(self):
        # StageAbility_Elation.MBattleEvent_Elation_BaseSpeed selects only
        # Elation allies, sorts descending, and listens for changes to SPD.
        speeds = sorted((self.spd[i] for i in self.elation_slots), reverse=True)
        self.aha_spd = self._aeon_base_spd() + sum(
            w * speed for w, speed in zip((.20, .10, .05, .025), speeds))
        # Waveflair's flat bonus lasts through a team SPD recalculation.
        # Dropping it here and subtracting it again on Instant end could
        # turn the clock negative. The first refresh precedes kit setup.
        self.aha_spd += sum(getattr(kit, "aha_bonus", 0.) for kit in getattr(self, "kits", ()))

    def _set_zone(self, turns):
        self.zone = int(turns)
        if self.yao_zone_speed:
            self.refresh_stats()

    def _eva_merry(self):
        # Rank06_ElationDamageExtra reads current EchoPoint at each hit.
        # The Ultimate's floor applies only to the Elation damage formula.
        count = min(10, int(self.cb(self.eva_slot) // 100))
        return data.rank("1505", 6) + count * data.rank("1505", 6, 2)

    def _eva_after_ultimate(self):
        self.eva_ult_count += 1
        if self.units[self.eva_slot].eidolon >= 6:
            interval = int(data.rank("1505", 6, 4))
            if (self.eva_ult_count - 1) % interval == 0:
                amount = data.rank("1505", 6, 3)
                self.gain_energy(self.eva_slot, fixed=amount)
                self._log(f"[PROC] Evanescia E6 (+{amount:g} fixed Energy)")

    def _elation_cones(self, i):
        u = self.units[i]
        if u.cavern_name == "Diviner of Distant Reach":
            self.diviner = True
        if u.cone_id == "23058" and u.path == "Elation":
            _, value, duration, *_ = cone_values(u)
            self.flower_vuln = value
            self.eva_cone_vuln = int(duration)
        elif u.cone_id == "21064" and u.path == "Elation":
            _, value, turns = cone_values(u)
            # Equip40 MEquip_21064_Sub is placed on each enemy. A recast
            # refreshes only this wearer's modifier on the living targets.
            others = tuple(row for row in self.mushy_layers if row[1] != i)
            targets = tuple((self.enemy_code(t), i, value, int(turns))
                            for t in self.live_targets())
            self._update_mushy(others + targets)

    def _update_mushy(self, layers):
        # Immutable tuples can be shared by sibling search branches.
        self.mushy_layers = layers
        # Keep the original King diagnostics available to replay consumers.
        king = tuple(row for row in layers if row[0] == -10)
        self.mushy_bonus = sum(row[2] for row in king)
        self.mushy_stacks = len(king)
        self.mushy_timer = max((row[3] for row in king), default=0)

    def _mushy_bonus_for(self, target):
        if not self.mushy_layers or target == "boss":
            return self.mushy_bonus
        code = self.enemy_code(target)
        return sum(value for c, _, value, _ in self.mushy_layers if c == code)

    def enemy_end(self, target):
        super().enemy_end(target)
        if self.mushy_layers:
            code = self.enemy_code(target)
            self._update_mushy(tuple(
                (c, owner, bonus, turns - (c == code))
                for c, owner, bonus, turns in self.mushy_layers
                if c != code or turns > 1
            ))

    def _expire_echo(self):
        # A queued Ultimate can still use the outgoing turn's last layers.
        # Only retire the ones already marked due, never the new gains in
        # an inserted action. The exact native boundary remains inferred.
        i = self.echo_pending
        if i < 0:
            return
        self.echo_pending = -1
        old = self.cb_layers[i]
        self.cb_layers[i] = [[a, d] for a, d in old if d > 0]
        if i != self.eva_slot and self.eva_slot >= 0:
            for amount, duration in old:
                if duration <= 0:
                    self._recycle_cb(i, amount)
            self._resolve_triggers()
