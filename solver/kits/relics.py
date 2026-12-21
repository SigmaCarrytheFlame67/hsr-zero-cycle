"""Conditional relic effects for the King Pom-Pom host.

Match the pinned 4.7 relic_sets.json. The planner already includes every
unconditional "properties" entry, including four-piece SPD changes. Only
add the remaining battle effects here. Use combat stats for "current" and
panel SPD for "before entering battle". MoC has its own equipment hooks.
"""
from .dreamlit import DreamlitEngine
from .engine import KitEngine

# These casts target one ally in the supported kits. A blast heal and a
# party-wide Ultimate cannot give Sacerdos to their primary target.
SINGLE_SKILL = {"1202", "1306", "1412", "1414"}
SINGLE_ULT = {"1202"}
ALLY_ULT = {"1202", "1217", "1306"}
TIMED = {"114", "121", "122", "131"}


class RelicEngine(DreamlitEngine, KitEngine):
    def _init_kits(self):
        self._dream_setup()
        self._fleet = tuple(i for i, u in enumerate(self.units) if u.planar_id == "302")
        self._izumo = tuple(
            u.planar_id == "314" and any(i != j and u.path == ally.path
                                          for j, ally in enumerate(self.units))
            for i, u in enumerate(self.units)
        )
        self._timed_sets = any(u.cavern_id in TIMED or u.planar_id == "326" for u in self.units)
        # Values are immutable, so the clone needs only one shallow copy.
        self._gear = {("navigator", i): 1 for i, u in enumerate(self.units) if u.cavern_id == "131"}
        super()._init_kits()
        for i, u in enumerate(self.units):
            if u.cavern_id == "101":
                self.spend_sp(i, 1)

    def _clone_kits(self, cp):
        super()._clone_kits(cp)
        cp._gear = self._gear.copy()
        cp.dream_clocks = {i: tuple(row.copy() for row in rows)
                           for i, rows in self.dream_clocks.items()}

    def emit(self, event, **kw):
        if event == "before_action" and kw.get("kind") in ("skill", "ult") and not self._setting_up:
            self._dream_on_ally(kw["actor"], kw["kind"], kw["arg"])
        if self._timed_sets and not self._setting_up and event in (
                "turn_start", "turn_end", "before_action", "after_action"):
            self._relic_action(event, kw)
        super().emit(event, **kw)

    def _relic_action(self, event, kw):
        i = kw["actor"]
        if i not in range(4):
            return
        g = self._gear
        u = self.units[i]
        kind = kw.get("kind")
        nav = ("navigator", i)
        if event == "turn_start" and not kw["extra"] and u.cavern_id == "131":
            g[nav] = max(0, g[nav] - 1)
        elif event == "turn_end" and not kw["extra"]:
            if g.get(("city", i)):
                g["city", i] -= 1
            key = ("messenger", i)
            if g.get(key):
                g[key] -= 1
            for owner in range(4):
                key = ("sacerdos", i, owner)
                if key in g:
                    stacks, turns = g[key]
                    if turns <= 1:
                        del g[key]
                    else:
                        g[key] = stacks, turns - 1
        elif event == "before_action":
            target = kw["arg"]
            if u.cavern_id == "131" and kind == "skill":
                g[nav] = min(3, g[nav] + 1)
            if u.cavern_id == "114" and kind == "ult" and u.char_id in ALLY_ULT:
                for j in range(4):
                    g["messenger", j] = 1 + int(self.normal_owner == j)
            if u.cavern_id == "121" and target in range(4) and (
                    (kind == "skill" and u.char_id in SINGLE_SKILL)
                    or (kind == "ult" and u.char_id in SINGLE_ULT)):
                key = ("sacerdos", target, i)
                stacks = g.get(key, (0, 0))[0]
                g[key] = min(2, stacks + 1), 2 + int(self.normal_owner == target)
        elif event == "after_action":
            if u.cavern_id == "131" and kind == "ult":
                g[nav] = max(0, g[nav] - 1)
            if u.cavern_id == "122" and kind in ("skill", "ult"):
                g["scholar", i] = kind == "ult"

    def modifiers(self, actor, target, tag):
        m = super().modifiers(actor, target, tag)
        if self._setting_up or actor not in range(4):
            return m
        u = self.units[actor]
        cav, pl = u.cavern_id, u.planar_id
        speed = self.spd[actor]
        if self._timed_sets:
            if self._gear.get(("city", actor)):
                m["atk"] = m.get("atk", 0.) + .24
            if self._gear.get(("messenger", actor)):
                m["spd"] = m.get("spd", 0.) + .12
            sacred = sum(self._gear.get(("sacerdos", actor, j), (0, 0))[0] for j in range(4))
            if sacred:
                m["cd"] = m.get("cd", 0.) + .18 * sacred
        if self._fleet:
            m["atk"] = m.get("atk", 0.) + .08 * sum(self.spd[j] >= 120 for j in self._fleet)
        if pl == "301" and speed >= 120:
            m["atk"] = m.get("atk", 0.) + .12
        if pl == "314" and self._izumo[actor]:
            m["crit"] = m.get("crit", 0.) + .12
        if pl == "319" and self.ally_max_hp[actor] >= 5000:
            m["cd"] = m.get("cd", 0.) + .28
        if pl == "320" and speed >= 135:
            m["healing"] = m.get("healing", 0.) + (.20 if speed >= 180 else .12)
        if cav == "124" and u.panel_spd < 110:
            m["crit"] = m.get("crit", 0.) + (.32 if u.panel_spd < 95 else .20)
        if target is None:
            return m
        # Genius 51081 checks the defender's current Quantum weakness.
        if cav == "108":
            m["ignore"] = m.get("ignore", 0.) + (.20 if self.has_weakness(target, "Quantum") else .10)
        elif cav == "112" and self.debuff_count(target):
            m["crit"] = m.get("crit", 0.) + .10
            code = self.enemy_code(target)
            if any(self.debuffs.get((code, key), 0) > 0 for key in ("Gravity imprisonment", "Synthetic Black Hole")):
                m["cd"] = m.get("cd", 0.) + .20
        bonus = 0.
        if cav == "102" and tag == "basic":
            bonus += .10
        elif cav == "122" and tag in ("skill", "ult"):
            bonus += .20
            if tag == "skill" and self._gear.get(("scholar", actor)):
                bonus += .25
        elif cav == "131" and tag in ("skill", "ult"):
            bonus += .18 * self._gear["navigator", actor]
        # 53061 and 53091 check the wearer's live CR. A target-specific
        # CR bonus, a forced crit or a successful roll cannot activate them.
        if ((pl == "306" and tag in ("ult", "fua"))
                or (pl == "309" and tag in ("basic", "skill"))):
            rate = self.live_stat(actor, "crit")
            if pl == "306" and rate >= .50:
                bonus += .15
            elif pl == "309" and rate >= .70:
                bonus += .20
        elif pl == "311" and speed >= 135:
            bonus += .18 if speed >= 160 else .12
        elif pl == "328" and u.max_energy >= 200:
            bonus += min(.32, .002 * (u.max_energy - 200))
        if bonus:
            m["dmg"] = m.get("dmg", 0.) + bonus
        return m
