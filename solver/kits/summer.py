"""Summer Songbirds, Fervor and Dance Partners, pinned to the 4.7 release.

See docs/KITS_SUMMER.md for script references and limits. Distinguish packets,
whole attacks, abilities, and turns. They advance different resource clocks.
"""
from __future__ import annotations

from math import floor

import skill_data
from pommy import BOSS_TOUGH
from .base import Kit
from .memory import Memomaster, _memo_event
from .support import _Support, _allies, _party


class SummerEngine:
    """Bridges for mechanics the ordinary post-hit event cannot express."""

    def _summer_energy_cap(self, actor):
        limit = self.units[actor].max_energy
        if actor == self.robin_slot and self.units[actor].eidolon >= 6 and self.kits[actor].fever:
            return 2 * limit
        return limit

    def _guest_blocks(self, target):
        guest = self._currently_acting
        return (guest >= 0 and guest != target and
                guest in self.kits[self.robin_slot].guests)

    def _songbird_attack_start(self, actor, tag, mods):
        # Robin's attack proc is OnBeforeAttack, ahead of offensive stat reads.
        # Riders use their parent's open attack. Passive packets are not casts.
        robin = self.kits[self.robin_slot]
        if (tag not in ("basic", "skill", "fua", "ult", "elation", "summon", "tech", "farm")
                or robin.attacking or getattr(self, "_in_reactive_proc", False)
                or (mods and mods.get("true_damage"))):
            return mods
        memo = bool(mods and mods.get("summon") and isinstance(self.kits[actor], Memomaster))
        if memo:
            before = robin.memo_mods(self, actor)
        robin.begin_attack(self, actor, memo)
        if memo:
            # Memomaster assembled its deltas before this attack began. Apply
            # the first packet's newly granted A2 conversion to that packet.
            after = robin.memo_mods(self, actor)
            mods = dict(mods)
            for key in before.keys() | after.keys():
                mods[key] = mods.get(key, 0.) + after.get(key, 0.) - before.get(key, 0.)
        return mods

    def has_weakness(self, target, elem):
        if super().has_weakness(target, elem):
            return True
        if self.dahlia_slot < 0:
            return False
        kit = self.kits[self.dahlia_slot]
        return kit.has_debuff(self, target, "Wilt") and any(
            self.units[j].element == elem for j in kit.dancers)


def _signature(s, i, cone_id):
    u = s.units[i]
    if str(u.cone_id) == cone_id:
        return skill_data.table("light_cone_ranks")[cone_id]["params"][u.superimposition - 1]
    return ()


def _aoe_actions(s, i):
    out = [("basic", i, t) for t in s._enemy_target_options()]
    if s.sp > 0:
        out.append(("skill", i, -1))
    return out


def _skill(kit, s, attack=True):
    kit.sp(s, -1)
    cone = s.lc_effs[kit.i]
    kit.gain(s, 30 + cone.skill_energy + (cone.attack_energy if attack else 0))
    if cone.skill_punchline:
        s.gain_punchline(cone.skill_punchline)


_NEW_TURN = ("turn_start", "enemy_turn", "summon_turn", "instant_start")


class RobinSummeretto(Memomaster, _Support):
    """1512 and servant 11512. The three performers share one HP bar."""

    key = "Summer Songbirds"
    countdown = "Fever countdown"

    def setup(self, s):
        Memomaster.setup(self, s)
        _Support.setup(self, s)
        self.vibes = self.groove = self.members = 0
        self.cap = self.p(4, 4) + (self.rank(2) if self.e >= 2 else 0)
        self.tally = 0.
        self.fever = self.first_fever_paid = self.queued = False
        self.deliverer = False
        self.attacking = set()
        self.guests = {}
        self.chords = {}
        self.cone = _signature(s, self.i, "23063")
        self._new_turn()

    def _new_turn(self):
        self.groove_used = False
        self.sustained = set()
        self.e2_used = set()

    def entry(self, s):
        if self.cone:
            self.put("melody", self.i, self.cone[3])
        if s.use_tech[self.i]:
            # The entry gauge applies the Technique and cone advances once.
            for j in _allies(s):
                self.put("melody_dmg", j, 2)
            self._grant(s, self.i, self.p(7), ability=False)

    def memo_max(self, s):
        return s.ally_max_hp[self.i] * self.p(4)

    def _chord(self, s, source):
        # The release script removes the previous converted ATK BEFORE the
        # comparison. A new grant snapshots the current Vibes and HP.
        self.chords.pop(source, None)
        actor = source % 10
        atk = self.stat(s, actor, "atk")
        if source >= 10:
            atk -= self.chords.get(actor, {}).get("flat_atk", 0.)
        if atk > self.stat(s, self.i, "atk"):
            buff = (self.trace(101) + self.trace(101, 1) * self.vibes) * s.ally_max_hp[self.i]
            self.chords[source] = {"flat_atk": buff}
        else:
            self.chords[source] = {"cd": self.trace(101, 2) + self.trace(101, 3) * self.vibes}
        self.put("chord", source, self.trace(101, 4))

    def expire(self, s, key, actor):
        if key == "chord":
            self.chords.pop(actor, None)

    def _use_groove(self, s):
        if self.groove and not self.groove_used:
            self.groove -= 1
            self.groove_used = True
            self.gain(s, self.trace(102, 1), fixed=True)

    def _grant(self, s, source, n, *, ability=True):
        self._use_groove(s)
        if self.e >= 2 and ability and source not in self.e2_used:
            self.e2_used.add(source)
            n += self.rank(2, 1)
        self.vibes = min(self.cap, self.vibes + n)
        self._chord(s, source)
        self._audition(s)

    def _sustain(self, s, source, recipient):
        if source < 0:
            return
        if source not in self.sustained:
            self.sustained.add(source)
            self._grant(s, source, 1, ability=s._currently_acting == source)
        if recipient % 10 == self.i and source % 10 != self.i:
            # The first incoming heal/shield creates the modifier and
            # immediately spends one layer, even on a party-wide heal.
            fresh = self.groove == 0
            self.groove = min(self.trace(102, 2), self.groove + self.trace(102))
            if fresh:
                self._use_groove(s)

    def begin_attack(self, s, actor, is_summon):
        if actor in self.attacking or actor < 0:
            return
        self.attacking.add(actor)
        source = actor
        if is_summon and isinstance(s.kits[actor], Memomaster):
            source += 10
        self._grant(s, source, 1 + (self.p(3, 1) if actor in self.guests else 0))

    def _audition(self, s):
        if not self.present:
            return
        if self.vibes >= self.p(4, 5):
            self.members = max(self.members, 2)
        if self.vibes >= self.p(4, 6) and self.members < 3:
            self.members = 3
            s.cleanse(self.i)
            # Servant_RobinSServant, TurnInsertAbility Fever_Phase01.
            # The threshold-crossing attack does not get the Zone retroactively.
            self.queued = True
            self.follow(s, "fever")
        if self.fever and self.e >= 4:
            self.speed_bonus = self.rank(4, 1) + self.vibes * self.rank(4, 2)
            self._update_memo_speed(s)

    def resolve(self, s, key, arg):
        if key != "fever":
            raise ValueError(key)
        if not self.queued or self.members != 3:
            return
        self.queued = False
        self.fever = True
        s.cleanse(self.i)
        # MFeverState can start between Robin's turn start and her action
        # (e.g. after an ally's inserted Ultimate). Release that input slot.
        if s.active_unit == self.i:
            s._end_turn(self.i, s.active_extra, s.active_kind)
            s.active_unit, s.active_extra, s.active_kind = -1, False, ""
        self.summon(s, self.key, self.native_speed * (1. + self.haste))
        self.summon(s, self.countdown, self.p(1151203, 8))
        if self.e >= 4:
            self._grant(s, self.i, self.rank(4), ability=False)
        if self.e >= 6 and not self.first_fever_paid:
            self.first_fever_paid = True
            self.gain(s, self.rank(6, 1), fixed=True)
        s._log(f"[ROBIN] Fever starts at {self.vibes:g} Vibes")

    def _die(self, s):
        if not self.present:
            return
        self.fever = self.queued = False
        self.tally = 0.
        self.members = 0
        self.dismiss(s, self.countdown)
        self._retire(s)
        s.energy[self.i] = min(s.energy[self.i], s.units[self.i].max_energy)
        s._adv_gauge(self.i, 10000 * self.p(1151206))
        s._log("[ROBIN] Summer Songbirds leave, Robin advances by 50%")

    def summon_turn(self, s, key):
        if not self.fever:
            return
        if key == self.countdown:
            if self.e >= 6:
                self.gain(s, self.rank(6, 1), fixed=True)
            deduction = max(self.p(1151203, 5), self.vibes * self.p(1151203, 9))
            self.vibes = max(0., self.vibes - deduction)
            s._log(f"[ROBIN] Fever countdown leaves {self.vibes:g} Vibes")
            if not self.vibes:
                self._die(s)
            else:
                self._audition(s)
            return
        if key != self.key:
            raise ValueError(key)
        live = s.live_targets()
        if not live:
            return
        _memo_event(s, "start", self.i)
        self.begin_attack(s, self.i, True)
        mult = self.p(1151201, 1) * (1 + (self.rank(6) if self.e >= 6 else 0.))
        s._log(f"[ROBIN] Chirrup Quartet at {self.vibes:g} Vibes")
        # AvatarServantSkillConfig 1151201, SPBase 20, AoE stance 30 / 3.
        self.gain(s, 20)
        for t in live:
            self._memo_hit(s, t, 0., stat="flat", flat=self.memo_max(s) * mult, tough=10)
        if self.e >= 1 and self.tally > 0 and s.live_targets():
            target = max(s.live_targets(), key=lambda t: s.boss_hp if t == "boss" else t.hp)
            true = self.tally * (self.rank(1) + self.rank(1, 1) * self.vibes)
            self.hit(s, target, 0., "summon", stat="flat", flat=true, can_crit=False,
                     mods={"true_damage": True, "summon": True})
            self.tally *= 1 - self.rank(1, 3)
        self.finish(s, live, "summon", is_summon=True)
        self._memo_done(s)

    def actions(self, s):
        return [] if self.fever else _aoe_actions(s, self.i)

    def act(self, s, kind, arg):
        if kind == "basic":
            self._basic(s, arg, (1.,), "hp")
        elif kind == "skill":
            _skill(self, s, attack=False)
            if not self.present:
                self.members = 1
                self._create(s)
                self.native_speed = self.p(4, 1) * s.spd[self.i]
                self.gain(s, self.p(1151205))
                self._audition(s)
            else:
                self._grant(s, self.i, self.p(2, 1))
                self.restore(s, self.memo_max(s) * self.p(2), self.i)
        else:
            raise ValueError(kind)
        if s.units[self.i].cavern_name == "World-Remaking Deliverer":
            self.deliverer = self.present

    def ult_targets(self, s):
        return [j for j in _allies(s) if j != self.i]

    def ult(self, s, arg):
        if arg not in self.ult_targets(s):
            raise ValueError("Special Guest requires another living character")
        if not s.repeating:
            s.energy[self.i] = max(0., s.energy[self.i] - s.units[self.i].max_energy)
        s._adv_gauge(arg, 10000 * self.p(3))
        self.guests[arg] = 2
        s.gain_energy(arg, fixed=self.p(3, 2) * s.units[arg].max_energy)
        self.gain(s, 5)
        if self.cone:
            self.sp(s, 1)

    def observe(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event in _NEW_TURN:
            self._new_turn()
            if self.fever:
                s.cleanse(self.i)
            if event == "turn_start" and not kw["extra"] and actor in self.guests:
                self.guests[actor] -= 1
                if not self.guests[actor]:
                    del self.guests[actor]
        elif event in ("heal", "shield"):
            self._sustain(s, kw["source"], actor)
        elif event == "attack":
            self.begin_attack(s, actor, kw.get("is_summon", False))
            self.attacking.discard(actor)
        elif event == "hit" and self.present and self.e >= 1 and not kw.get("is_true"):
            self.tally += self.rank(1, 2) * max(0., kw["damage"])

    def memo_event(self, s, event, owner, **kw):
        _Support.memo_event(self, s, event, owner, **kw)
        if event == "heal":
            self._sustain(s, kw["source"], 10 + owner)

    def memo_mods(self, s, owner):
        memo, hero = self.chords.get(10 + owner, {}), self.chords.get(owner, {})
        return {k: memo.get(k, 0.) - hero.get(k, 0.) for k in memo.keys() | hero.keys()}

    def stats(self, s, actor, target, tag):
        m = dict(self.chords.get(actor, {}))
        if self.active("melody", self.i):
            m["spd"] = self.cone[2]
        m["dmg"] = self.p(7, 1) if self.active("melody_dmg", actor) else 0.
        if self.deliverer:
            m["dmg"] += .15
            if actor == self.i:
                m["hp"] = .24
        if self.e >= 2:
            m["pen"] = self.rank(2, 2)
        if self.members:
            m["vuln"] = self.p(1151203, self.members + 1)
        if self.fever:
            m["ignore"] = self.p(4, 7) + self.p(4, 8) * self.vibes
            if actor == self.i:
                m["dmg"] += self.p(1151203) + self.p(1151203, 1) * self.vibes
        if actor == self.i:
            m["crit"] = self.trace(103)
        return m


class AventurineWaveflair(_Support):
    """1513. Fervor requests a separate Elation Skill, never an Instant."""

    def setup(self, s):
        super().setup(s)
        self.fervor = self.casts = self.a6_count = 0
        self.cap = int(self.rank(2) if self.e >= 2 else self.p(4, 3))
        self.next_threshold = int(self.p(4))
        self.upgraded = False
        self.deferred = []
        self.aha_bonus = 0.
        self.cone = _signature(s, self.i, "23064")
        self.last_skill = None
        self.uptrend = False

    def entry(self, s):
        if self.cone:
            self.sp(s, 1)

    def opening(self, s):
        if s.tech_starter != self.i or not s.use_tech[self.i]:
            return
        # The entry hit precedes the King's Ranger summoning action.
        live = s.live_targets()
        for t in live:
            self.hit(s, t, self.p(7), "tech", tough=20)
        self.finish(s, live, "tech")
        s.gain_cb(self.i, self.p(7, 2))
        self._add(s, self.p(7, 1))

    def _ascended(self, s):
        if s.ascend and s.aha_slot >= 0 and s.n_elation == 2:
            level = 2 if s.units[s.aha_slot].eidolon >= 2 else 1
            return skill_data.params(self.cid, self.e, 29, level=level)
        return ()

    def _add(self, s, value):
        self.fervor = min(self.cap, self.fervor + int(value))
        end = self.cap if self.e >= 1 else self.p(4)
        while self.next_threshold <= min(end, self.fervor):
            threshold = self.next_threshold
            self.next_threshold += int(self.p(4))
            if s.cc[self.i]:
                self.deferred.append(threshold)
            else:
                self.follow(s, "cheers", threshold)

    def resolve(self, s, key, arg):
        if key != "cheers":
            raise ValueError(key)
        if s.cc[self.i]:
            self.deferred.append(arg)
            return
        if not s.live_targets():
            return
        s._log(f"[WAVEFLAIR] Fervor crossed {arg}, fixed {self.p(4, 4):g} Punchline")
        s.trigger_elation(self.i, int(self.p(4, 4)))
        # The one-use flag is granted on insert FINISH, not when requested.
        self.upgraded = True

    def _a6(self, s):
        if self.a6_count >= self.trace(103, 4):
            return
        self.a6_count += 1
        for j in _party(s):
            self.put("gilded", j, self.trace(103, 2))
        self._add(s, self.trace(103, 3))

    def observe(self, s, event, **kw):
        actor = kw.get("actor")
        if self.deferred and not s.cc[self.i] and event in (
                "turn_start", "turn_end", "after_action", "phase", "enemy_turn"):
            for threshold in self.deferred:
                self.follow(s, "cheers", threshold)
            self.deferred.clear()
        if event == "attack" and actor != self.i:
            # Talent is an attack listener. A6 is a separate ability listener.
            self._add(s, self.p(4, 6))
            s.gain_punchline(self.p(4, 5))
            ace = self._ascended(s)
            if ace:
                self._add(s, ace[2])
                s.gain_punchline(ace[3])
            if s.n_elation == 1 or ace:
                s.gain_cb(self.i, self.trace(102, 1))
                s.gain_punchline(self.trace(102, 3))
                self.aha_bonus += self.trace(102, 2)
                s.aha_spd += self.trace(102, 2)
            if kw.get("tag") == "fua":
                self._a6(s)
        elif event == "after_action" and actor != self.i and kw["kind"] in ("basic", "skill", "ult"):
            self._a6(s)
        elif event == "instant_end":
            s.aha_spd -= self.aha_bonus
            self.aha_bonus = 0.
        elif event == "elation_skill" and actor == self.i:
            self.casts += 1
            if self.e >= 2:
                self._add(s, self.rank(2, 1))
            if self.cone and self.casts % int(self.cone[3]) == 0:
                self.sp(s, 1)

    def actions(self, s):
        return _aoe_actions(s, self.i)

    def _attack(self, s, sid, tag, tough):
        live = s.live_targets()
        for t in live:
            self.hit(s, t, self.p(sid), tag, tough=tough)
        points = s.cb(self.i)
        if points > 0:
            for t in live:
                self.hit(s, t, self.p(4, sid - 1), "elation", points=points)
        self.finish(s, live, tag, spent=sid == 2, elation=points > 0)

    def act(self, s, kind, arg):
        if kind == "basic":
            self._basic(s, arg, (.25,) * 4)
        elif kind == "skill":
            _skill(self, s)
            self.a6_count = 0
            if self.e >= 4:
                for j in _party(s):
                    self.put("sunlight", j, self.rank(4, 1))
            self._attack(s, 2, "skill", 10)
            s.gain_punchline(self.p(2, 1))
            self._add(s, self.p(2, 2))
        else:
            raise ValueError(kind)

    def ult(self, s, arg):
        self.pay_ult(s)
        self._attack(s, 3, "ult", 20)
        self.put("speed", self.i, self.p(3, 4))
        s.gain_punchline(self.p(3, 2))
        self._add(s, self.p(3, 1))

    def elation(self, s, points):
        in_instant = s._instant_damage is not None
        enhanced = ((in_instant and self.upgraded) or
                    (self.e >= 6 and self.casts >= self.rank(6)))
        sid = 21 if enhanced else 20
        spent = self.fervor if enhanced else 0
        if enhanced and in_instant:
            self.upgraded = False
            self.fervor = 0
            self.next_threshold = int(self.p(4))
        if self.cone and self.last_skill is not None and self.last_skill != sid:
            self.uptrend = True
        self.last_skill = sid
        if self.cone:
            # Updraft and Uptrend are OnBeforeSkillUse, including this cast.
            s.refresh_stats()
        live = s.live_targets()
        if not live:
            return
        tag = "fua" if s.n_elation == 1 or self._ascended(s) else "elation"
        bonus = .20 if s.as_buff == "empire" and self.i == 0 else 0.
        label = "All In!" if enhanced else "Cheers!"
        s._log(f"[WAVEFLAIR] {label} ({points:g} PL, {spent} bonus bounces)")

        def hit(t, coef, tough):
            # Follow-up classification and Elation damage can coexist.
            s._deal_hit(self.i, t, coef, tag=tag, kind="elation", points=points,
                        tough_dmg=tough, merry=bonus, include_limbo=True)

        # The first and last AoE frames straddle the bounces. Extra Fervor
        # bounces have no StanceValue in ElationSkill_Phase12.
        frames = 5 if enhanced else 2
        aoe = self.p(sid) / frames
        aoe_tough = (20 if enhanced else 10) / frames
        self.gain(s, 5)
        for t in live:
            hit(t, aoe, aoe_tough)
        for _ in range(int(self.p(sid, 2 if enhanced else 1))):
            hit(s._bounce_target(label, live), self.p(sid, 3 if enhanced else 2),
                5. if enhanced else 10. / 3)
        for _ in range(spent):
            hit(s._bounce_target("Fervor", live), self.p(21, 1), 0.)
        for _ in range(frames - 1):
            for t in live:
                hit(t, aoe, aoe_tough)
        self.finish(s, live, tag, elation=True)

    def elation_bonus(self, s, actor):
        # Included in elation_stat so that Yao's Zone and Great Boon see it.
        bonus = self.trace(102, 4) if s.n_elation > 1 else 0.
        if actor == self.i:
            if s.n_elation > 1:
                bonus += self.trace(102)
            excess = s.spd[self.i] - self.trace(101)
            if excess >= -1e-8:
                steps = floor((min(excess, self.trace(101, 4)) + 1e-8) / self.trace(101, 2))
                bonus += self.trace(101, 1) + steps * self.trace(101, 3)
            if self.uptrend:
                bonus += self.cone[2]
        return bonus

    def _recipient(self, actor):
        return {"cd": self.trace(103, 1) if self.active("gilded", actor) else 0.,
                "ignore": self.rank(4) if self.active("sunlight", actor) else 0.}

    def memo_mods(self, s, owner):
        memo, unit = self._recipient(10 + owner), self._recipient(owner)
        return {k: memo[k] - unit[k] for k in memo}

    def stats(self, s, actor, target, tag):
        m = self._recipient(actor)
        ace = self._ascended(s)
        m["spd"] = ace[1] if ace else 0.
        if actor == self.i:
            m["cd"] += self.trace(103)
            if self.active("speed", self.i):
                m["spd"] += self.p(3, 3)
            if self.cone and self.last_skill is not None:
                m["spd"] += self.cone[1]
            if self.e >= 1:
                m["pen"] = self.rank(1)
            if self.e >= 6:
                m["merry"] = self.rank(6, 1)
        return m


class TheDahlia(_Support):
    """1321. A direct packet, a conversion, and a whole attack are distinct."""

    actions = Kit.actions
    break_base = 3767.5535

    def setup(self, s):
        super().setup(s)
        self.dancers = (self.i,)
        self.cone = _signature(s, self.i, "23050")
        self.cone_pair = ()
        self.cone_ready = True
        self.zone = self.followups = 0
        self.fua_ready = True
        self.a2_used = self.entry_pending = self.in_ult = False
        self.shared = 0.
        self.stance = {}
        self.e1_used = set()
        self.implants = {}

    def _set_dancers(self, s, first=False):
        others = [j for j in _allies(s) if j != self.i]
        if first and s.tech_starter in others:
            partner = s.tech_starter
        elif others:
            partner = max(others, key=lambda j: self.stat(s, j, "be"))
        else:
            self.dancers = (self.i,)
            return
        self.dancers = (self.i, partner)
        if first:
            self.cone_pair = self.dancers

    def _share(self, s, turns):
        self.shared = self.trace(101) * self.stat(s, self.i, "be") + self.trace(101, 2)
        for j in _allies(s):
            if j != self.i:
                self.put("funeral", j, turns)

    def _on_spawn(self, s, targets):
        if self.e >= 2:
            for t in targets:
                self.debuff(s, t, "Wilt", self.rank(2, 1), float("inf"))

    def entry(self, s):
        self._set_dancers(s, first=True)
        self.gain(s, self.p(4, 3))
        self._share(s, self.trace(101, 1))
        if s.use_tech[self.i] and s.active_dim_slot in (-1, self.i):
            self.zone = self.p(2, 1)
            self.entry_pending = True
        self._on_spawn(s, s.live_targets())

    def after_entry(self, s):
        # Initial Rangers were created after the encounter's opening attack.
        self._on_spawn(s, [t for t in s.adds if not self.has_debuff(s, t, "Wilt")])
        self.entry_pending = False

    def opening_stance(self, s, actor, base):
        """For entry StanceBreak without a StanceValue in the damage packet."""
        if not s.has_weakness("boss", s.units[actor].element):
            return
        amount = base * (1 + s.modifiers(actor, "boss", "tech").get("wbe", 0.))
        broken = s.broken
        s._apply_dmg("boss", 0., tough_dmg=amount, killer=actor)
        self.record(s, actor, "boss", amount, broken, True, "tech", False)

    def opening_end(self, s):
        # Priority -59 fallback. A regular overworld hit may have only a
        # StanceBreak event and no actual OnAfterAttack callback.
        if self.entry_pending:
            actor = s.tech_starter
            if (actor, -10) not in self.stance:
                self.opening_stance(s, actor, 10)
            self._super(s, actor, "boss", self.stance.pop((actor, -10), 0.), self.p(7, 1))
            self.entry_pending = False

    def _super(self, s, actor, target, amount, ratio):
        if not amount or ratio <= 0:
            return
        # The normal hit pipeline supplies DEF, RES, vulnerability, DR and
        # Toughness state once. Break packets bypass ordinary DMG% and CRIT.
        base = self.break_base * amount / 10. * (1. + self.stat(s, actor, "be")) * ratio
        self.hit(s, target, 0., "break", stat="flat", flat=base, actor=actor, can_crit=False)

    def record(self, s, actor, target, amount, was_broken, matched, tag, summon):
        # OnBeforeBeingStanceDamage. No conversion on the breaking packet
        # without the Zone. The Zone still records through MuteBreak.
        if (summon or not amount or tag in ("dot", "additional", "break")
                or not (was_broken or (self.zone and matched))):
            return
        if actor not in self.dancers and self.e < 1:
            return
        key = actor, self.code(s, target)
        self.stance[key] = self.stance.get(key, 0.) + amount
        if actor == self.i and tag == "fua":
            # Each bounce has its own temporary recorder in addition to the
            # Dance Partner conversion once at the end of the whole attack.
            self._super(s, actor, target, amount, self.p(4, 2))

    def _fixed(self, s, actor, t, amount):
        broken = s.broken if t == "boss" else getattr(t, "broken", False)
        s._apply_dmg(t, 0., tough_dmg=amount, killer=actor)
        self.record(s, actor, t, amount, broken, True, "fixed", False)

    def _e1(self, s, actor, target):
        code = self.code(s, target)
        if code in self.e1_used:
            return
        if target == "boss":
            locked = s.boss_weakness_protected() and not s.broken
            maximum = BOSS_TOUGH[s.phase]
        else:
            locked = target.ff and not getattr(target, "broken", False)
            maximum = getattr(target, "max_tough", 480 / 3)
        if locked:
            return
        self.e1_used.add(code)
        chunk = min(self.rank(1, 2), max(self.rank(1, 1), self.rank(1) * maximum))
        self._fixed(s, actor, target, chunk)
        s._log(f"[DAHLIA] E1 on {'King' if target == 'boss' else target.elem}: {chunk:g} Toughness")

    def _implant(self, s, actor, t):
        self.put("espouse", actor, self.trace(103, 3))
        if self.cone and actor == self.i and self.cone_ready:
            self.cone_ready = False
            self.sp(s, 1)
        if (self.in_ult or s._currently_acting == actor) and s.units[actor].element == "Fire":
            self.implants.setdefault(actor, set()).add(self.code(s, t))

    def _attack_end(self, s, actor, targets):
        partner = actor in self.dancers
        marks = self.implants.pop(actor, set())
        opener = self.entry_pending and actor == s.tech_starter
        if opener:
            self.entry_pending = False
        if partner and actor != self.i and self.fua_ready and not s.cc[self.i] and s.live_targets():
            self.fua_ready = False
            self.follow(s, "dance")
        # Fixed damage tasks have default priority. The conversion callback
        # is priority +100, after those tasks. IgnoreAttackerAddRatio on both.
        unique = {self.code(s, t): t for t in targets}
        for code, t in unique.items():
            if partner and self.e >= 1:
                self._e1(s, actor, t)
            if code in marks:
                self._fixed(s, actor, t, self.trace(103, 4))
        if marks:
            maximum = s.units[actor].max_energy
            remaining = max(0., maximum * self.trace(103) - s.energy[actor])
            s.gain_energy(actor, fixed=min(remaining, maximum * self.trace(103, 1)))
        ratio = self.p(4, 4) if partner or self.e >= 1 else 0.
        if partner and self.e >= 1:
            ratio += self.rank(1, 3)
        for code, t in unique.items():
            stance = self.stance.pop((actor, code), 0.)
            self._super(s, actor, t, stance, ratio)
            if opener:
                self._super(s, actor, t, stance, self.p(7, 1))
        # Some joint attacks use different target lists for the riders.
        self.stance = {k: n for k, n in self.stance.items() if k[0] != actor}

    def resolve(self, s, key, arg):
        if key != "dance":
            raise ValueError(key)
        live = s.live_targets()
        if not live or s.cc[self.i]:
            self.fua_ready = True
            return
        count = int(self.p(4, 1))
        if self.e >= 4:
            count += int(self.rank(4, 2))
            for t in live:
                self.debuff(s, t, "Dahlia E4", self.rank(4, 1), float("inf"))
        if self.followups % self.trace(102) == 0:
            self.sp(s, 1)
        self.followups += 1
        if self.e >= 6:
            for j in self.dancers:
                s._adv_gauge(j, 10000 * self.rank(6, 1))
        s._log(f"[DAHLIA] Follow-up {self.followups} ({count} bounces)")
        hit_targets = {}
        for _ in range(count):
            t = s._bounce_target("Dance Partners", live)
            hit_targets[self.code(s, t)] = t
            self.gain(s, 2)
            s._deal_hit(self.i, t, self.p(4), kind="ordinary", tag="fua",
                        tough_dmg=3, include_limbo=True)
        self.finish(s, list(hit_targets.values()), "fua")

    def observe(self, s, event, **kw):
        actor = kw.get("actor", -1)
        if event in _NEW_TURN:
            self.a2_used = False
            if event == "turn_start" and not kw["extra"] and actor == self.i:
                self.zone = max(0, self.zone - 1)
                self.fua_ready = True
        elif event == "phase":
            self.e1_used.clear()
            self.stance.clear()
            self.implants.clear()
            self._on_spawn(s, s.live_targets())
        elif event in ("heal", "shield") and actor == self.i:
            if not self.a2_used and kw["source"] >= 0 and kw["source"] != self.i:
                self.a2_used = True
                self._share(s, self.trace(101, 3))
        elif event == "hp" and actor in self.dancers and s.ally_hp[actor] <= 0:
            self._set_dancers(s)
        elif event == "debuff" and actor >= 0:
            if kw["name"] == "Wilt" or kw["name"].endswith(" Weakness"):
                self._implant(s, actor, kw["target"])
        elif event == "attack" and not kw.get("is_summon"):
            self._attack_end(s, actor, kw["targets"])
        elif event == "after_action":
            self.implants.pop(actor, None)

    def act(self, s, kind, arg):
        if kind == "basic":
            self.basic(s, arg)
        elif kind == "skill":
            _skill(self, s)
            self.zone = self.p(2, 1)
            center, adjacent = s._blast(arg)
            targets = [center, *adjacent]
            for t in targets:
                self.hit(s, t, self.p(2), tough=10)
            self.finish(s, targets, spent=True)
        else:
            raise ValueError(kind)

    def ult(self, s, arg):
        self.pay_ult(s)
        self.cone_ready = True
        targets = s.live_targets()
        if not targets:
            return
        self.in_ult = True
        try:
            for t in targets:
                self.debuff(s, t, "Wilt", self.p(3, 1), float("inf"))
        finally:
            self.in_ult = False
        for t in targets:
            self.hit(s, t, self.p(3) / len(targets), "ult", tough=20)
        self.finish(s, targets, "ult")

    def stats(self, s, actor, target, tag):
        m = {}
        if self.zone:
            m["wbe"] = self.p(2, 2)
        if self.active("funeral", actor):
            m["be"] = self.shared
        if self.active("espouse", actor):
            m["spd"] = self.trace(103, 2)
        if self.e >= 2:
            m["pen"] = self.rank(2)
        if self.e >= 6 and actor in self.dancers:
            m["be"] = m.get("be", 0.) + self.rank(6)
        if target is not None:
            if self.has_debuff(s, target, "Wilt"):
                m["ignore"] = self.p(3, 2)
            if self.has_debuff(s, target, "Dahlia E4"):
                m["vuln"] = self.rank(4)
        if self.cone and actor in self.cone_pair and tag == "break":
            m["final"] = self.cone[1]
        return m


KITS = {"1512": RobinSummeretto, "1513": AventurineWaveflair, "1321": TheDahlia}
