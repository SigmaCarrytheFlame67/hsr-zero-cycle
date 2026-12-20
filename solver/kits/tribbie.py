"""Tribbie's 4.7 action and damage listeners. See docs/KITS_TRIBBIE.md."""

from __future__ import annotations

from .base import Kit


class Tribbie(Kit):
    def setup(self, s):
        self.numinosity = self.zone = self.stacks = self.stack_time = 0
        self.used = set()
        # A joint attack can emit the owner's and memosprite's packets before
        # either attack notification. Keep those two totals independent.
        self.damage = {}
        self.pursued = 0.
        self.in_zone_hit = False

    def entry(self, s):
        if s.use_tech[self.i]:
            self.numinosity = int(self.p(7))
        self.gain(s, self.trace(103))

    def actions(self, s):
        moves = [("basic", self.i, code) for code in s._enemy_target_options()]
        if s.sp > 0:
            moves.append(("skill", self.i, -1))
        return moves

    def act(self, s, kind, arg):
        if kind == "skill":
            self.sp(s, -1)
            self.numinosity = int(self.p(2, 1))
            self.gain(s, 30)
            return
        center, adjacent = s._blast(arg)
        self.sp(s, 1)
        self.gain(s, 20 + s.lc_effs[self.i].attack_energy)
        advance = s.lc_effs[self.i].basic_aa_self
        if advance:
            s._adv_gauge(self.i, 10000. * advance)
        self.hit(s, center, self.p(1), "basic", stat="hp", tough=10)
        for target in adjacent:
            self.hit(s, target, self.p(1, 1), "basic", stat="hp", tough=5)
        self.finish(s, [center, *adjacent], "basic")

    def ult(self, s, arg):
        self.pay_ult(s)
        self.used.clear()
        self.zone = int(self.p(3, 3))
        # The flat HP conversion, enemy vulnerability and Zone listener are
        # already active for the opening damage of Guess Who Lives Here.
        s.refresh_stats()
        live = s.live_targets()
        for t in live:
            self.hit(s, t, self.p(3), "ult", stat="hp", tough=20)
        self.finish(s, live, "ult")
        if self.e >= 6:
            self.follow(s, "busy", self.i)

    def resolve(self, s, key, arg):
        if key != "busy" or s.ally_hp[self.i] <= 0 or s.cleared:
            return
        # Do not retain the previous attack's target list across a phase.
        live = s.live_targets()
        if not live:
            return
        s._log("[FuA] Tribbie • Busy as Tribbie")
        for t in live:
            self.hit(s, t, self.p(4), "fua", stat="hp", tough=5)
        self.finish(s, live, "fua")
        self.gain(s, 5)
        self.stacks = min(int(self.trace(101, 1)), self.stacks + 1)
        self.stack_time = int(self.trace(101, 2))

    def _converted_hp(self, s):
        # SKL03_PointB2 sums MaxHP - HPConvert for living Avatars. Include
        # external HP bonuses, excluding our own conversion and companions.
        total = 0.
        for j, u in enumerate(s.units):
            if s.ally_hp[j] <= 0:
                continue
            mods = s.modifiers(j, None, "pre_conversion")
            total += (self.panel(s, j, "hp") + u.base_hp * mods.get("hp", 0.)
                      + mods.get("flat_hp", 0.))
        return self.trace(102) * total

    def stats(self, s, actor, target, tag):
        out = {}
        if self.numinosity:
            out["pen"] = self.p(2)
            if self.e >= 4:
                out["ignore"] = self.rank(4)
        if self.zone:
            out["vuln"] = self.p(3, 1)
            if actor == self.i and tag == "panel":
                out["flat_hp"] = self._converted_hp(s)
        if actor == self.i:
            out["dmg"] = self.stacks * self.trace(101)
            if tag == "fua" and self.e >= 6:
                out["dmg"] += self.rank(6)
        return out

    def _highest(self, s, targets):
        """One random tie break after comparing current HP of hit targets."""
        scored = []
        for t in targets:
            if t == "boss":
                if s.boss_hp > 0:
                    scored.append((s.boss_hp, t))
            elif not t.dead and t.hp > 0:
                scored.append((t.hp, t))
        if not scored:
            return None
        best = max(hp for hp, _ in scored)
        tied = [t for hp, t in scored if hp == best]
        return s._random_target("Tribbie Zone", tied) if len(tied) > 1 else tied[0]

    def _zone_hits(self, s, target, count, total):
        # Pursued is a Quantum Additional DMG packet owned by Tribbie. There
        # is no follow-up bonus on it, and it never starts another attack.
        rate = self.p(3, 2)
        if self.e >= 2:
            rate *= self.rank(2)
            count += int(self.rank(2, 1))
        self.in_zone_hit = True
        self.pursued = 0.
        try:
            for _ in range(count):
                self.hit(s, target, rate, "additional", stat="hp")
            if self.e >= 1:
                # The listener reads the attack's sum of FinalDamageBase
                # across targets, after Pursued. Avoid converting True DMG.
                true_damage = self.rank(1) * (total + self.pursued)
                if true_damage > 0:
                    self.hit(s, target, 0., "true", elem="True", stat="flat",
                             flat=true_damage, can_crit=False, mods={"true_damage": True})
        finally:
            self.in_zone_hit = False
            self.pursued = 0.

    def _attack(self, s, actor, tag, targets, summon):
        total = self.damage.pop((actor, summon), 0.)
        # Distinct target count, not number of bounces or hit packets.
        unique = {self.code(s, t): t for t in targets if t is not None}
        count = len(unique)
        if not count:
            return
        if actor != self.i:
            self.gain(s, count * self.trace(103, 1))
        if not self.zone:
            return
        target = self._highest(s, unique.values())
        if target is None:
            return
        if actor == self.i and (tag == "fua" or
                                (tag == "ult" and any(getattr(k, "fua_ults", False) for k in s.kits))):
            # Cyrene owns Ode to Passage's DEF modifier. The additional hit
            # belongs to this Zone, exclusively on Tribbie's follow-ups.
            count += sum(getattr(k, "passage", 0) for k in s.kits)
        self._zone_hits(s, target, count, total)

    def event(self, s, event, **kw):
        j = kw.get("actor")
        if event == "hit" and self.zone and self.e >= 1:
            if self.in_zone_hit:
                if j == self.i and kw["tag"] == "additional":
                    self.pursued += kw["damage"]
            elif kw["tag"] != "true":
                key = (j, bool(kw.get("is_summon")))
                self.damage[key] = self.damage.get(key, 0.) + kw["damage"]
        elif event == "attack" and not self.in_zone_hit:
            self._attack(s, j, kw["tag"], kw["targets"], bool(kw.get("is_summon")))
        elif event == "after_action":
            if kw["kind"] == "ult" and j != self.i and j not in self.used:
                self.used.add(j)
                self.follow(s, "busy", j)
            self.damage.clear()
        elif event == "turn_start" and j == self.i and not kw["extra"]:
            self.numinosity = max(0, self.numinosity - 1)
            self.zone = max(0, self.zone - 1)
            self.damage.clear()
        elif event == "turn_end" and j == self.i and not kw["extra"]:
            self.stack_time = max(0, self.stack_time - 1)
            if not self.stack_time:
                self.stacks = 0
        elif event in ("phase", "before_action", "enemy_turn", "summon_turn"):
            self.damage.clear()


KITS = {"1403": Tribbie}
