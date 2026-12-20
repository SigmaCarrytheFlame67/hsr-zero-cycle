"""Himeko • Nova, Hunt March 7th and Tingyun, release 4.7.

See docs/KITS_NOVA.md for script anchors and assumptions. A manual Assist
spends the caller's action. Starblazer's attack is an inserted action by
Himeko, whose own stats, Skill effects and Energy apply to its packets.
"""
from __future__ import annotations

from dataclasses import replace

import skill_data

from .base import Kit


# Companion forms in the two AstralExpress ID groups. The first Himeko
# is the original 1003. Nova's own Assist never changes the protocol.
_VERDICT = frozenset(("1002", "1213", "1414", "1313",
                      "8001", "8002", "8003", "8004", "8005", "8006",
                      "8007", "8008", "8009", "8010"))
_DECIMATION = frozenset(("1001", "1224", "1413", "1003", "1004"))
_SAIL = "23060"


def _protocol(cid):
    if cid in _VERDICT:
        return "verdict"
    if cid in _DECIMATION:
        return "decimation"
    return ""


def _tingyun_casts(s):
    if s.tingyun_slot < 0:
        return 0
    enabled = s.use_tech[s.tingyun_slot]
    # Existing UI switch means Tingyun used enough Techniques for a full bar.
    # An integer count permits a one-use comparison with the same team.
    return (2 if enabled else 0) if isinstance(enabled, bool) else max(0, int(enabled))


def _living(s):
    return [t for t in s.live_targets() if t == "boss" or t.hp > 0]


def _normal_end(event, kw):
    return event == "turn_end" and not kw.get("extra")


class NovaEngine:
    """Team action available to the active player while Starblazer is present."""

    def _can_himeko_assist(self, actor):
        if self.himeko_slot < 0 or self.cc[self.himeko_slot] or self.cc[actor]:
            return False
        if self.ally_hp[self.himeko_slot] <= 0 or self.active_kind == "circuit":
            return False
        nova = self.kits[self.himeko_slot]
        return actor == self.himeko_slot or nova.uses > 0

    def _press_himeko_assist(self, actor, extra_kind=""):
        if not self._can_himeko_assist(actor):
            raise ValueError("No available Starblazer Assist")
        h = self.himeko_slot
        nova = self.kits[h]
        if actor != h:
            nova.uses -= 1
        # Skill51/52/53Fake posts a Character_AssistSkill action, followed
        # by the caller's optional extra turn. No attack occurs on the press.
        self.inserts.enqueue(("kit_auto:nova_manual", h, actor))
        companion = _protocol(self.units[actor].char_id)
        if actor != h and extra_kind != "himeko_assist" and (companion or nova.e >= 2):
            self.inserts.enqueue(("himeko_assist", actor, -1))


class HimekoNova(Kit):
    """One pool of territorial uses, one active protocol, separate counters."""

    def setup(self, s):
        self.cap = 2 if self.e >= 2 else 1
        self.uses = 1
        self.semaphore = self.source = self.sail = self.sail_turns = 0
        self.max_source = int(self.rank(6, 1) if self.e >= 6 else self.p(8, 2))
        self.quota = int(self.p(22, 7) + (self.rank(1, 3) if self.e else 0))
        self.remaining = self.quota
        self.protocol = ""
        self.verdict = self.decimation = 0
        self.auto_pending = self.suppress_charge = self.driving = False
        self.co_drive = self.in_assist = self.in_turn = False
        self.continuation = None
        self.last_sequence = ()
        self.lc = ()
        u = s.units[self.i]
        if str(u.cone_id) == _SAIL:
            self.lc = tuple(skill_data.table("light_cone_ranks")[_SAIL]["params"][u.superimposition - 1])
            # The static LC catalogue supplies a full-stack estimate. Replace
            # it for this combatant only. Sail is granted in OnBeforeSkillUse.
            s.lc_effs[self.i] = replace(s.lc_effs[self.i], skill_dmg=0., ult_dmg=0.,
                                       skill_energy=0., def_ignore=self.lc[6])

    def actions(self, s):
        out = [("basic", self.i, t) for t in s._enemy_target_options()]
        if not self.semaphore and s.sp > 0:
            out.append(("skill", self.i, -1))
        return out

    def _skill(self, s, *, technique=False):
        if not technique:
            self.sp(s, -1)
        self.uses = self.cap
        self.semaphore = int(self.p(2, 1))
        self.gain(s, 30 + s.lc_effs[self.i].skill_energy)

    def act(self, s, kind, arg):
        if kind == "basic":
            self.basic(s, arg)
        else:
            self._skill(s)

    def _trigger(self, s):
        if (self.auto_pending or self.remaining <= 0 or self.driving or
                self.continuation is not None or s.cc[self.i] or not _living(s)):
            return
        if self.protocol == "verdict":
            if self.verdict < self.p(25, 8) - (self.rank(1) if self.e else 0):
                return
        elif self.protocol == "decimation":
            if self.decimation < self.p(26, 8) - (self.rank(1, 1) if self.e else 0):
                return
        else:
            return
        self.auto_pending = True
        s.inserts.enqueue(("kit_auto:nova_" + self.protocol, self.i, self.i))

    def event(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event == "turn_start" and actor == self.i and not kw.get("extra"):
            self.in_turn = True
            # Skill02_OnListen.OnPhase1 priority -11 precedes the check
            # for full stock in OnlistenField. Expiration is Phase1End.
            if self.semaphore:
                self.uses = self.cap
                self.semaphore -= 1
            if self.uses >= self.cap:
                self.gain(s, self.trace(101))
        elif _normal_end(event, kw) and actor == self.i:
            self.in_turn = False
            self.sail_turns = max(0, self.sail_turns - 1)
            if not self.sail_turns:
                self.sail = 0
        elif event == "before_ultimate":
            if actor == self.i:
                self.remaining = self.quota
            elif self.protocol == "verdict" and not s.repeating:
                self.verdict = min(int(self.p(25, 8)), self.verdict + 1)
                self._trigger(s)
        elif event == "attack" and self.protocol == "decimation" and not self.suppress_charge:
            # Each enemy sets one HitFlag during this attack. Extra damage
            # and repeated bounces on that same enemy are not more targets.
            count = len({self.code(s, t) for t in kw["targets"]})
            self.decimation = min(int(self.p(26, 8)), self.decimation + count)
            self._trigger(s)
        elif event == "phase":
            if self.continuation is not None:
                s.inserts.enqueue(("kit_auto:nova_restart", self.i, -1))
            else:
                self._trigger(s)

    def stats(self, s, actor, target, tag):
        own = actor == self.i
        cd = pen = 0.
        dmg = self.p(2) if self.semaphore else 0.
        if self.co_drive:
            if own:
                cd += self.p(4)
                pen += self.p(4, 1) + (self.rank(4) if self.e >= 4 else 0.)
            elif self.e >= 4:
                pen += self.p(4, 1)
        if self.protocol == "verdict" and own:
            dmg += self.p(25, 7) + (self.p(25, 9) if tag == "ult" else 0.)
        elif self.protocol == "decimation":
            cd += self.p(26, 7) + (self.p(26, 9) if tag == "skill" else 0.)
        if own:
            if self.e >= 6 and self.in_assist and tag == "skill":
                dmg += self.rank(6, 2)
            if self.lc:
                if self.in_assist and tag == "skill":
                    dmg += self.lc[3] * self.sail
                elif tag == "ult" and self.sail >= self.lc[4]:
                    dmg += self.lc[5] * self.sail
        return {"cd": cd, "dmg": dmg, "pen": pen, "ignore_weakness": own and self.co_drive}

    def resolve(self, s, key, arg):
        if key == "nova_restart":
            if self.continuation is not None:
                left, mask = self.continuation
                self.continuation = None
                self._starblazer(s, left, mask)
            return
        if key == "nova_entry":
            s._log("[TECH] Himeko • Nova SKILL (Navigator's Semaphore)")
            s.emit("before_action", actor=self.i, kind="skill", actual_kind="tech", arg=-1)
            self._skill(s, technique=True)
            s.emit("after_action", actor=self.i, kind="skill", actual_kind="tech", arg=-1)
            return
        auto = key in ("nova_verdict", "nova_decimation")
        if auto:
            self.auto_pending = False
        if s.cc[self.i] or not _living(s):
            return
        if auto:
            if not self.remaining:
                return
            self.remaining -= 1
            if key == "nova_verdict":
                cost = self.p(25, 8) - (self.rank(1) if self.e else 0)
                self.verdict = max(0, self.verdict - int(cost))
            else:
                cost = self.p(26, 8) - (self.rank(1, 1) if self.e else 0)
                self.decimation = max(0, self.decimation - int(cost))
        self._assist(s, arg, key)
        self._trigger(s)

    def _assist(self, s, caller, key):
        own = caller == self.i
        special = key.removeprefix("nova_") if key != "nova_manual" else ""
        if not own:
            special = _protocol(s.units[caller].char_id)
            if special:
                self.protocol = special
        sid = {"verdict": 25, "decimation": 26}.get(special, 22)
        self.co_drive = self.in_assist = True
        self.suppress_charge = key == "nova_decimation"
        s.emit("before_action", actor=self.i, kind="skill", actual_kind="assist", arg=-1)
        if self.lc:
            self.gain(s, self.lc[1])
            self.sail = min(int(self.lc[2]), self.sail + 1)
            self.sail_turns = 2 + int(self.in_turn)
        if self.e >= 6:
            self.source = min(self.max_source, self.source + 1)
        if not own:
            s.gain_energy(caller, self.p(sid, 6))
        targets = s.live_targets()
        area = self.p(sid, 3 if own else 0)
        bounces = int(self.p(sid, 4 if own else 1) + (self.rank(1, 2) if own and self.e else 0))
        coef = self.p(sid, 5 if own else 2)
        origin = s.units[caller].name if key == "nova_manual" else special.title()
        s._log(f"[ASSIST] Himeko • Nova via {origin}, {bounces} bounces, "
               f"uses {self.uses}/{self.cap}, Sail {self.sail}, Source {self.source}")
        for t in targets:
            self._hit(s, t, area, 10, "skill")
        self.gain(s, 18 + s.lc_effs[self.i].skill_energy)
        for _ in range(bounces):
            t = s._bounce_target("Starblazer Assist", targets)
            self._hit(s, t, coef, 5, "skill")
        self.finish(s, targets, "skill")
        self.in_assist = self.suppress_charge = False
        s.emit("after_action", actor=self.i, kind="skill", actual_kind="assist", arg=-1)

    def _hit(self, s, target, coef, tough, tag="ult"):
        # E2 modifies the original damage of Assist and Ultimate. E6's
        # Assist bonus enters the ordinary DMG bucket in stats().
        return s._deal_hit(self.i, target, coef, kind="ordinary", tag=tag,
                           is_skill=tag == "skill", is_ult=tag == "ult",
                           original=self.rank(2) if self.e >= 2 else 1.,
                           tough_dmg=tough, include_limbo=True)


    @staticmethod
    def pack_pulses(*before_beams):
        """Choose an optional Pulse immediately before each numbered beam."""
        if any(i not in range(1, 7) for i in before_beams):
            raise ValueError("Pulse positions are numbered from 1 to 6")
        return -2000 - sum(1 << (i - 1) for i in set(before_beams))

    def ult_targets(self, s):
        if s.all_targets:
            return [-2000 - mask for mask in range(64)]
        return [self.i]

    def label(self, s, kind, arg):
        if -2063 <= arg <= -2000:
            mask = -2000 - arg
            choices = ", ".join(str(i + 1) for i in range(6) if mask & (1 << i))
            return f"Pulse before beams {choices}" if choices else "Final Pulse only"
        return ""

    def ult(self, s, arg):
        self.pay_ult(s)
        self.remaining = self.quota
        self.source = min(self.max_source, self.source + int(self.trace(103)))
        mask = -2000 - arg if -2063 <= arg <= -2000 else None
        self._starblazer(s, 6, mask)

    def _pulse(self, s, targets):
        # Skill12_B2 and B3 bounce *before* the AoE. Only B3 adds the
        # trace multiplier. The E6 packet has no StanceValue of its own.
        pool, self.source = self.source, 0
        if pool > 1:
            coef = self.p(9, 2) + (self.trace(103, 2) if pool >= self.trace(103, 1) else 0.)
            for _ in range(pool):
                self._hit(s, s._bounce_target("Orbital Annihilation Pulse", targets), coef, 2)
        if self.e >= 6 and pool >= self.rank(6, 3):
            for target in targets:
                self._hit(s, target, self.rank(6, 4), 0)
        for target in targets:
            self._hit(s, target, self.p(9), 2)
        return f"P{pool}"

    def _starblazer(self, s, left, mask):
        targets = s.live_targets()
        if not targets:
            return
        self.driving = True
        sequence = []
        while left:
            # UseSkillOneMore prefers Pulse at three on entry, then waits
            # for full stock after each beam (six at E6).
            threshold = self.trace(103, 1) if not sequence else self.max_source
            use = self.source >= threshold if mask is None else mask & (1 << (6 - left))
            if use and self.source:
                sequence.append(self._pulse(s, _living(s)))
                if not _living(s):
                    break
            self.source = min(self.max_source, self.source + int(self.p(8, 1)) + int(self.e >= 6))
            for target in _living(s):
                self._hit(s, target, self.p(8), 2)
            sequence.append("B")
            left -= 1
            if not _living(s):
                break
        if not left and self.source and _living(s):
            sequence.append(self._pulse(s, _living(s)))
        if left and s.phase == 1 and not _living(s):
            # ReStartUltraSkill continues across a monster phase change.
            # No second energy cost, opening deposit, Eagle proc or E2 reset.
            self.continuation = (left, mask)
        for _ in range(int(self.p(14))):
            self._hit(s, s._bounce_target("Starblazer final", targets), self.p(14, 1), 4)
        self.last_sequence = tuple(sequence)
        s._log("[NOVA] " + " ".join(sequence) + " then triple final hit")
        # SkillPerformFinish(SkipAttackSettlement=true) on each control.
        # Only Skill31 issues DamagePerformFinish for the sequence. One
        # Ranger tally follows from that reading. See KITS_NOVA.md for
        # the outstanding direct observation needed to verify it.
        self.finish(s, targets, "ult")
        self.driving = False
        self._trigger(s)


class MarchHunt(Kit):
    _OFFENSE = frozenset(("Erudition", "Destruction", "Hunt", "The Hunt", "Remembrance", "Elation"))

    def setup(self, s):
        self.shifu = -1
        self.charge = self.last_hits = self.sword_stacks = 0
        self.sword_target = None
        self.enhanced_ult = self.e2_used = self.pending = False
        self.attacked = False
        self.in_eba = False
        self.selected = -1
        self.buffs = [0] * len(s.units)
        self.turn = -1
        u = s.units[self.i]
        self.sword = ()
        if u.cone_name == "Swordplay":
            self.sword = tuple(skill_data.table("light_cone_ranks")["21010"]["params"][u.superimposition - 1])

    def entry(self, s):
        techniques = sum(1 for i, value in enumerate(s.use_tech)
                         if value and i not in (self.i, s.tingyun_slot))
        self.charge = min(int(self.p(7)), techniques + _tingyun_casts(s))
        if s.use_tech[self.i]:
            self.gain(s, self.p(7, 1))

    def _add(self, s, amount):
        prior = self.charge
        self.charge = max(0, min(int(self.p(4, 2)), self.charge + int(amount)))
        if prior < self.p(4) <= self.charge:
            # SetActionDelay(0), not a Windfury extra turn. A normal start
            # still triggers E4 and an ordinary turn end expires buffs.
            s._adv_gauge(self.i, 10000)
            s._log(f"[MARCH] {self.charge} Charge, advance to Enhanced Basic")

    def _has_master(self, s):
        return self.shifu >= 0 and s.ally_hp[self.shifu] > 0

    def actions(self, s):
        if self.charge >= self.p(4):
            return [("eba", self.i, t) for t in s._enemy_target_options()]
        out = [("basic", self.i, t) for t in s._enemy_target_options()]
        if s.sp > 0:
            out.extend(("skill", self.i, i) for i, hp in enumerate(s.ally_hp) if i != self.i and hp > 0)
        return out

    def ult_targets(self, s):
        return s._enemy_target_options()

    def stats(self, s, actor, target, tag):
        values = {}
        active = self._has_master(s)
        if actor == self.i:
            if active and self.e:
                values["spd"] = self.rank(1)
            if self.charge >= self.p(4):
                values["dmg"] = self.p(4, 1)
            if self.in_eba and self.enhanced_ult and self.e >= 6 and tag == "basic":
                values["cd"] = self.rank(6)
            if active and target is not None and s.has_weakness(target, s.units[self.shifu].element):
                values["ignore_weakness"] = True
        if active and actor == self.shifu:
            values["spd"] = self.p(2)
        if self.buffs[actor]:
            values["cd"] = values.get("cd", 0.) + self.trace(103)
            values["be"] = self.trace(103, 1)
        return values

    def _path_hit(self, s, target, parts, coef, tough, tag):
        master = s.units[self.shifu] if self._has_master(s) else None
        damage = master and master.path in self._OFFENSE
        if master and not damage:
            tough *= 1 + self.p(2, 2)
        for ratio in parts:
            self.hit(s, target, ratio * coef, tag, tough=tough * ratio)
        if damage:
            self.hit(s, target, self.p(2, 1), "additional", elem=master.element)

    def act(self, s, kind, arg):
        if kind == "skill":
            if arg == self.i or arg < 0 or arg >= len(s.units):
                raise ValueError("March needs another ally as Shifu")
            self.sp(s, -1)
            self.shifu = arg
            self.gain(s, 30 + s.lc_effs[self.i].skill_energy)
        elif kind == "basic":
            self.sp(s, 1)
            self.gain(s, 20 + s.lc_effs[self.i].attack_energy)
            target = s._resolve_enemy_target(arg)
            self._path_hit(s, target, (.4, .6), self.p(1), 10, "basic")
            self.finish(s, [target], "basic")
            self._add(s, self.p(1, 1))
        elif kind == "eba":
            self._enhanced(s, arg)
        else:
            raise ValueError(f"Unknown March action {kind}")

    def _enhanced(self, s, arg):
        count = int(self.p(8, 3) + (self.p(3, 1) if self.enhanced_ult else 0))
        odds = self.p(8, 1) + (self.p(3, 2) if self.enhanced_ult else 0)
        for _ in range(int(self.p(8, 2))):
            if s.rng.random() >= odds:
                break
            count += 1
        self.last_hits = count
        self.in_eba = True
        self.gain(s, 30 + s.lc_effs[self.i].attack_energy)
        target = s._resolve_enemy_target(arg)
        for _ in range(count):
            self._path_hit(s, target, (1.,), self.p(8), 5, "basic")
        self.finish(s, [target], "basic")
        self.in_eba = self.enhanced_ult = False
        self._add(s, -self.p(4))
        if self._has_master(s):
            self.buffs[self.shifu] = int(self.trace(103, 2)) + int(self.turn == self.shifu)
        s._log(f"[MARCH] Enhanced Basic {count} hits, {self.charge} Charge left")

    def ult(self, s, arg):
        self.pay_ult(s)
        target = s._resolve_enemy_target(arg)
        self.hit(s, target, self.p(3), "ult", tough=30)
        self.enhanced_ult = True
        self.finish(s, [target], "ult")

    def event(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event == "turn_start" and not kw.get("extra"):
            self.turn = actor
            if actor == self.i and self.e >= 4:
                self.gain(s, self.rank(4))
        elif _normal_end(event, kw):
            self.turn = -1
            self.buffs[actor] = max(0, self.buffs[actor] - 1)
            if actor == self.i:
                self.e2_used = False
        elif event == "before_hit" and actor == self.i and self.sword:
            code = self.code(s, kw["target"])
            if self.sword_target != code:
                self.sword_target = code
                self.sword_stacks = 0
            mods = kw["mods"]
            mods["dmg"] = mods.get("dmg", 0.) + self.sword_stacks * self.sword[0]
        elif event == "hit" and actor == self.i and self.sword:
            # OnBeforeHit clears the previous enemy's bonus. OnAfterHit
            # grants one stack for the *next* packet on the same target.
            self.sword_stacks = min(int(self.sword[1]), self.sword_stacks + 1)
        elif event == "phase":
            self.sword_target = None
            self.sword_stacks = 0
        elif actor == self.shifu and self._has_master(s):
            if event == "before_action":
                self.attacked = False
                self.selected = kw.get("arg", -1)
            elif event == "attack":
                self.attacked = True
                self._add(s, 1)
                if (self.e >= 2 and kw["tag"] in ("basic", "skill") and not self.pending
                        and not self.e2_used and not s.cc[self.i] and kw["targets"]):
                    self.pending = True
                    targets = kw["targets"]
                    if len(targets) == 1:
                        arg = self.code(s, targets[0])
                    else:
                        arg = self.selected if self.selected <= -10 else -1
                    self.follow(s, "march_shifu", arg)
            elif event == "after_action" and kw["kind"] == "ult" and not self.attacked:
                self._add(s, 1)

    def resolve(self, s, key, arg):
        self.pending = False
        targets = _living(s)
        if not targets or s.cc[self.i] or self.e2_used:
            return
        target = next((t for t in targets if self.code(s, t) == arg), None)
        if target is None:
            target = s._random_target("March E2", targets)
        self.e2_used = True
        s._log("[FuA] March 7th (Hunt) E2" + s._target_label(self.code(s, target)))
        self._path_hit(s, target, (.4, .6), self.rank(2), self.rank(2, 3) / 3, "fua")
        self.gain(s, self.rank(2, 1))
        self.finish(s, [target], "fua")
        self._add(s, self.rank(2, 2))


class Tingyun(Kit):
    """Benediction and the Ultimate use independent recipients and timers."""

    def setup(self, s):
        self.bene = self.turn = -1
        self.bene_turns = self.haste = 0
        self.bonus_atk = 0.
        self.ult_turns = [0] * len(s.units)
        self.e1_turns = [0] * len(s.units)
        self.e2_used = [False] * len(s.units)

    def entry(self, s):
        for _ in range(_tingyun_casts(s)):
            self.gain(s, self.p(7))

    def ult_targets(self, s):
        return [i for i, hp in enumerate(s.ally_hp) if hp > 0]

    def actions(self, s):
        out = [("basic", self.i, t) for t in s._enemy_target_options()]
        if s.sp > 0:
            out.extend(("skill", self.i, i) for i in self.ult_targets(s))
        return out

    def stats(self, s, actor, target, tag):
        return {
            "flat_atk": self.bonus_atk if actor == self.bene and self.bene_turns else 0.,
            "dmg": ((self.p(3, 2) if self.ult_turns[actor] else 0.)
                    + (self.trace(102) if actor == self.i and tag == "basic" else 0.)),
            "spd": ((self.trace(101) if actor == self.i and self.haste else 0.)
                    + (self.rank(1) if self.e1_turns[actor] else 0.)),
        }

    def act(self, s, kind, arg):
        if kind == "basic":
            target = s._resolve_enemy_target(arg)
            self.sp(s, 1)
            self.gain(s, 20 + s.lc_effs[self.i].attack_energy)
            for ratio in (.3, .7):
                self.hit(s, target, self.p(1) * ratio, "basic", tough=10 * ratio)
            self.finish(s, [target], "basic")
            return
        self.sp(s, -1)
        self.gain(s, 30 + s.lc_effs[self.i].skill_energy)
        self.haste = 1 + int(self.turn == self.i)
        # Skill02 reads the recipient's BaseAttack and Tingyun's current
        # Attack once, before replacing the old buff. Snapshot the delta.
        self.bonus_atk = min(s.units[arg].base_atk * self.p(2, 1),
                             self.stat(s, self.i, "atk") * self.p(2, 3))
        self.bene = arg
        self.bene_turns = int(self.p(2, 2)) + int(self.turn == arg)

    def ult(self, s, arg):
        self.pay_ult(s)
        # LifeStepImmediately=true for Skill03DamageUp.
        self.ult_turns[arg] = int(self.p(3, 1))
        s.gain_energy(arg, fixed=self.p(3) + (self.rank(6) if self.e >= 6 else 0))

    def event(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event == "turn_start" and not kw.get("extra"):
            self.turn = actor
            self.e2_used[actor] = False
            if actor == self.i:
                self.gain(s, self.trace(103))
        elif _normal_end(event, kw):
            self.turn = -1
            self.ult_turns[actor] = max(0, self.ult_turns[actor] - 1)
            self.e1_turns[actor] = max(0, self.e1_turns[actor] - 1)
            if actor == self.i:
                self.haste = max(0, self.haste - 1)
            if actor == self.bene:
                self.bene_turns -= 1
                if self.bene_turns <= 0:
                    self.bene = -1
                    self.bonus_atk = 0.
        elif self.bene >= 0:
            if event == "kill" and actor == self.bene and self.e >= 2 and not self.e2_used[actor]:
                self.e2_used[actor] = True
                s.gain_energy(actor, self.rank(2))
            elif event == "after_action" and actor == self.bene and kw["kind"] == "ult" and self.e:
                self.e1_turns[actor] = 1 + int(self.turn == actor)
            elif event == "attack" and kw["targets"]:
                # InheritCaster=TargetSelf. The current beneficiary owns
                # both Lightning riders and receives credit for their kills.
                if actor == self.bene:
                    targets = [t for t in kw["targets"] if t in s.live_targets()]
                    if targets:
                        target = targets[0] if len(targets) == 1 else s._random_target("Benediction", targets)
                        coef = self.p(2) + (self.rank(4) if self.e >= 4 else 0.)
                        self.hit(s, target, coef, "additional", elem="Lightning", actor=self.bene)
                if actor == self.i and kw["tag"] == "basic":
                    self.hit(s, kw["targets"][0], self.p(4), "additional",
                             elem="Lightning", actor=self.bene)


KITS = {"1510": HimekoNova, "1224": MarchHunt, "1202": Tingyun}
