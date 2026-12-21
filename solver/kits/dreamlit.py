"""Dreamlit Actor 1334. See Equip46 Ability51331 and RelicSetSkillConfig.

The SkillTargetEntityList must contain one other ally and there must be no
SkillSubTargetEntityList. These are the fixed FriendSelect casts currently
implemented by UniversalSim. Huohuo uses TargetAdjoinEntity and Cyrene's
Ode selection is a separate input following a self-targeted Ultimate.
"""
from .memory import _memos


SINGLE = {
    "skill": {"1202", "1224", "1306", "1412", "1414", "1511"},
    "ult": {"1202", "1503", "1512", "8009", "8010"},
}


class DreamlitEngine:
    def _dream_setup(self):
        wearers = [i for i, u in enumerate(self.units) if u.cavern_id == "133"]
        # Keep the single-wearer timer views used by the manual simulator.
        # Row 0 is avatar Elation, 1 is team CRIT DMG, 2 is summon Elation.
        self.dream_clocks = {i: ([0] * 4, [0] * 8, [0] * 4) for i in wearers or [-1]}
        self.dream_primary = next(iter(self.dream_clocks))
        self.dream_fresh = ()
        self.dream_due = ()

    @property
    def dream_turns(self):
        return self.dream_clocks[self.dream_primary][0]

    @property
    def dream_cd_turns(self):
        return self.dream_clocks[self.dream_primary][1]

    def _dream_count(self, effect, actor):
        if len(self.dream_clocks) == 1:
            return int(self.dream_clocks[self.dream_primary][effect][actor] > 0)
        return sum(rows[effect][actor] > 0 for rows in self.dream_clocks.values())

    def _dream_on_ally(self, caster, kind, target):
        if caster not in self.dream_clocks or self.units[caster].char_id not in SINGLE[kind]:
            return
        memos = [memo.i for memo in _memos(self)]
        if 0 <= target < 4 and target != caster and self.ally_hp[target] > 0:
            self._dream_refresh(caster, 0, target)
        elif target - 10 in memos:
            self._dream_refresh(caster, 2, target - 10)
        else:
            return

        # OnBeforeSkillUse reads ModifierOwnerEntity.ElationEchoPoint.
        # The cast's own gains (e.g. Pearl's Ultimate) arrive too late.
        if self.cb(caster) >= 10.:
            for j, hp in enumerate(self.ally_hp):
                if hp > 0:
                    self._dream_refresh(caster, 1, j)
            for owner in memos:
                self._dream_refresh(caster, 1, 4 + owner)

    def _dream_refresh(self, caster, effect, recipient):
        self.dream_clocks[caster][effect][recipient] = 3
        key = (caster, effect, recipient)
        if effect != 2 and recipient == self.normal_owner and key not in self.dream_fresh:
            self.dream_fresh += (key,)
        if key in self.dream_due:
            self.dream_due = tuple(x for x in self.dream_due if x != key)

    def _dream_turn_end(self, actor, followups):
        for caster, rows in self.dream_clocks.items():
            for effect in (0, 1):
                timers = rows[effect]
                key = (caster, effect, actor)
                if timers[actor] and key not in self.dream_fresh:
                    if followups and timers[actor] == 1:
                        self.dream_due += (key,)
                    else:
                        timers[actor] -= 1
        self.dream_fresh = tuple(key for key in self.dream_fresh if key[2] != actor)

    def _pearl_expire_dream(self):
        # This was originally Pearl-only. Retain the manual replay method.
        for caster, effect, actor in self.dream_due:
            timers = self.dream_clocks[caster][effect]
            timers[actor] = max(0, timers[actor] - 1)
        self.dream_due = ()

    def _dream_memo(self, owner, retire):
        for _, cd, elation in self.dream_clocks.values():
            cd[4 + owner] = 0 if retire else max(0, cd[4 + owner] - 1)
            elation[owner] = 0 if retire else max(0, elation[owner] - 1)
