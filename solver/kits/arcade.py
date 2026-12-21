"""Silver Wolf LV.999 and Sparxie. See docs/KITS_ARCADE.md for the script map."""
from __future__ import annotations

import math

import skill_data
from .base import Kit


def _cone(u):
    return skill_data.table("light_cone_ranks")[str(u.cone_id)]["params"][u.superimposition - 1]


class _ArcadeKit(Kit):
    def setup(self, s):
        level = 2 if s.aha_slot >= 0 and s.units[s.aha_slot].eidolon >= 2 else 1
        self.ascension = skill_data.params(self.cid, self.e, 29, level=level)
        u = s.units[self.i]
        self.flowery = _cone(u) if u.cone_name == "Dazzled by a Flowery World" else None
        self.promo = self.turn_sp = self.def_stacks = 0
        if self.flowery:
            # The team cap uses a unique level modifier even with two copies.
            if not any(x and getattr(x, "flowery", None) for x in s.kits[:self.i]):
                s.sp_cap += min(self.flowery[2], s.n_elation * self.flowery[1])

    def event(self, s, event, **kw):
        if not self.flowery:
            return
        if event == "turn_start" and not kw["extra"]:
            self.turn_sp = 0
        if event == "sp" and kw["actor"] == self.i and kw["delta"] < 0:
            self.turn_sp -= kw["delta"]
            self.def_stacks = min(self.flowery[4], self.def_stacks - kw["delta"])
            if self.turn_sp >= self.flowery[6]:
                # RetainGlobalLatestUnique. A second wearer replaces the aura.
                for other in s.listeners:
                    if isinstance(other, _ArcadeKit) and other.promo:
                        s.lc_team_el -= other.promo
                        other.promo = 0
                self.promo = self.flowery[3]
                s.lc_team_el += self.promo

    def elation_ignore(self):
        return self.def_stacks * self.flowery[5] if self.flowery else 0.

    def _skill_hit(self, s, target, coef, n, tough, merry, *, limbo=False):
        s._deal_hit(self.i, target, coef, kind="elation", tag="elation", points=n,
                    merry=merry, tough_dmg=tough, include_limbo=limbo)


class Sparxie(_ArcadeKit):
    """Engagement Farming and Bloom are one attack. Each spend is observable."""
    def setup(self, s):
        super().setup(s)
        self.cd_stacks = self.cd_turns = self.e4_turns = 0
        self.minor_streak = 0
        self.last_clicks = 0
        self.normal_turn = False
        self._reset_gifts()

    def _reset_gifts(self):
        # The prize pool refills on Bloom. Only Straight Fire clears the
        # minor-prize streak in Skill02_GrandPrize.
        self.grand = self.p(2, 2)
        self.minor = self.p(2, 1) - self.grand

    def opening(self, s):
        # Maze_Damage at -60, before the boss summons his Rangers.
        targets = s.live_targets()
        for target in targets:
            self.hit(s, target, self.p(7, 1), "tech")
        self.finish(s, targets, "tech")
        self.sp(s, self.p(7))
        s._log(f"[TECH] Sparxie: Blocked enemies (+{self.p(7)} SP)")

    def team_cd(self, s):
        return min(self.trace(103, 1), self.trace(103) * s.points)

    def elation_bonus(self, s):
        value = self.stat(s, self.i, "atk")
        steps = max(0, math.floor((value - self.trace(101)) / self.trace(101, 1) + 1e-9))
        return min(self.trace(101, 3), steps * self.trace(101, 2)) + (self.rank(4, 1) if self.e4_turns else 0.)

    def stats(self, s, actor, target, tag):
        m = {}
        if s.ascend:
            m["ignore"] = self.ascension[0]
        if self.e >= 1:
            m["pen"] = min(self.rank(1, 2), s.points * self.rank(1, 1))
        if actor == self.i:
            if self.e >= 6:
                m["pen"] += self.rank(6, 2)
            if self.cd_turns:
                m["cd"] = self.cd_stacks * self.rank(2, 1)
        return m

    def event(self, s, event, **kw):
        super().event(s, event, **kw)
        if event == "instant_end":
            if self.e >= 1:
                s.gain_punchline(self.rank(1))
            if self.e >= 2:
                self.extra(s, self.i, "Sparxie E2")
                s.thrill += self.rank(2)
        elif event == "turn_start" and not kw["extra"]:
            self.normal_turn = kw["actor"] == self.i
        elif event == "turn_end" and kw["actor"] == self.i and not kw["extra"]:
            self.normal_turn = False
            self.e4_turns = max(0, self.e4_turns - 1)
            self.cd_turns = max(0, self.cd_turns - 1)
            if not self.cd_turns:
                self.cd_stacks = 0

    @staticmethod
    def unpack(arg):
        # Keep replay encodings 0 (Basic) and 1..20 (King). Add 100 per add.
        offset, clicks = divmod(arg, 100)
        return -10 - offset, clicks

    def actions(self, s):
        targets = s._enemy_target_options()
        if not s.all_targets:
            targets = targets[:1]
        out = []
        if s.thrill + s.sp > 0:
            cap = self.p(2)
            choices = range(cap, 0, -1) if s.all_targets else (cap, 1)
            out.extend(("farm", self.i, (-10 - t) * 100 + click)
                       for t in targets for click in choices)
        out.extend(("basic", self.i, t) for t in targets)
        return out

    def _gift(self, s):
        if s.thrill > 0:
            s.thrill -= 1
            if self.e >= 2:
                self.cd_stacks = min(self.rank(2, 3), self.cd_stacks + 1)
                self.cd_turns = self.rank(2, 2) + int(self.normal_turn)
            s.spend_sp(self.i, -1, virtual=True)
        else:
            self.sp(s, -1)
        forced = self.minor_streak >= self.p(2, 3) - 1 and self.grand > 0
        chance = 1. if forced else self.grand / (self.grand + self.minor)
        straight = forced or s.rng.random() < chance
        if straight:
            self.grand -= 1
            self.minor_streak = 0
            self.sp(s, self.p(9))
            bonus = 0
            if s.ascend:
                _, every, step, cap, _ = self.ascension
                bonus = min(cap, int(s.cb(self.i) / every) * step)
            gain = self.p(9, 2) + bonus
        else:
            self.minor -= 1
            self.minor_streak += 1
            gain = self.p(9, 1)
        if not self.grand and not self.minor:
            self._reset_gifts()
        s.gain_punchline(gain)
        if s.record:
            name = "Straight Fire" if straight else "Unreal Banger"
            s._log(f"[RNG] Sparxie {name} (+{gain} PL, Straight Fire chance {chance:.2%})")

    def act(self, s, kind, arg):
        if kind == "basic":
            self.basic(s, arg)
            return
        if kind != "farm":
            raise ValueError(f"Unknown Sparxie action {kind}")
        code, limit = self.unpack(arg)
        if not limit:  # Pre-kit replays used farm(0) for an ordinary Basic.
            self.basic(s, code)
            return
        if limit > self.p(2) or not (s.sp or s.thrill):
            raise ValueError("Cannot start Engagement Farming")
        clicks = 0
        while clicks < limit and s.sp + s.thrill > 0:
            self._gift(s)
            clicks += 1
        self.last_clicks = clicks
        center, sides = s._blast(code)
        group = [center, *sides]
        cb = s.cb(self.i)
        # 150108 has BPAdd 1, SPBase 40. Farming itself is not a Skill.
        self.sp(s, 1)
        self.gain(s, 40 + s.lc_effs[self.i].attack_energy)
        if s.lc_effs[self.i].basic_aa_self:
            s._adv_gauge(self.i, 10000 * s.lc_effs[self.i].basic_aa_self)
        for t in group:
            side = int(t != center)
            self.hit(s, t, self.p(8, side) + clicks * self.p(9, 3 + side), "basic",
                     tough=5 if side else 10)
        if cb > 0:
            for t in group:
                s._deal_hit(self.i, t, self.p(4, 2 + int(t != center)), kind="elation",
                            tag="basic", points=cb, include_limbo=True)
            for _ in range(clicks):
                eligible = [t for t in group if (s.boss_hp > 0 if t == "boss" else not t.dead)]
                t = s._random_target("Sparxie Bloom", eligible or group)
                s._deal_hit(self.i, t, self.p(4), kind="elation", points=cb, tag="basic",
                            tough_dmg=5, include_limbo=True)
        self.finish(s, group, "basic", spent=True, elation=cb > 0)
        self._reset_gifts()

    def ult(self, s, arg):
        self.pay_ult(s)
        if self.e >= 4:
            self.e4_turns = self.rank(4, 2) + int(self.normal_turn)
            s.gain_punchline(self.rank(4))
        tier = min(3, s.n_elation) - 1
        s.gain_punchline(self.p(3) + self.trace(102, tier))
        s.thrill += self.trace(102, tier + 3)
        cb = s.cb(self.i)
        targets = s.live_targets()
        scale = self.p(3, 1) + self.p(3, 2) * s.elation_stat(self.i)
        for t in targets:
            self.hit(s, t, scale, "ult", tough=20)
        if cb > 0:
            for t in targets:
                s._deal_hit(self.i, t, self.p(4, 1), kind="elation", points=cb,
                            tag="ult", include_limbo=True)
        self.finish(s, targets, "ult", elation=cb > 0)

    def elation(self, s, points, *, merry=0.):
        live = s.live_targets()
        bonus = 1. + (self.ascension[4] if s.ascend else 0.)
        for target in live:
            self._skill_hit(s, target, self.p(20, 1) * bonus, points, 20 / 3, merry)
        self.gain(s, 5)
        s.thrill += self.p(20, 3)
        count = self.p(20, 2)
        if self.e >= 6:
            count = min(self.rank(6, 1), count + int(points * self.rank(6)))
        if live:
            for _ in range(count):
                target = s._bounce_target("Sparxie Elation", live)
                self._skill_hit(s, target, self.p(20) * bonus, points, 5 / 3, merry, limbo=True)
        self.finish(s, live, "elation")


class SilverWolf999(_ArcadeKit):
    """Special SP and overflow are displayed together as Hidden MMR."""
    def setup(self, s):
        super().setup(s)
        self.in_godmode = self.e2_pending = self.resuming = False
        self.extended = False
        self.chain = None
        self.max_score = self.p(4) + self.p(4, 1)
        self.sword_total = None
        self.crit_rate, self.crit_damage = self.p(4, 3), self.p(4, 5)

    def after_entry(self, s):
        if s.use_tech[self.i]:
            self.follow(s, "sw_bean")

    def accepts_energy(self, s):
        return False

    def activate_ultimate(self, s):
        self.gain_mmr(s, max(0, self.p(4) - s.mmr))

    def ult_ready(self, s):
        return not self.in_godmode and (s.mmr >= self.p(4) or s.ruinous_sw_ready)

    def cap(self, s):
        # Nihilux_AhaArrival_MaxScore is a separate modifier retained when
        # Nihilux_AhaArrival expires. MaxSpecialSP + MaxExtraSpecialSP = p1.
        if s.ascend:
            self.max_score = max(self.max_score, self.ascension[0])
        return self.max_score

    def gain_mmr(self, s, amount):
        if amount <= 0:
            return
        before = s.mmr
        s.mmr = min(self.cap(s), s.mmr + amount)
        if self.in_godmode and self.e >= 2:
            s.e2_bank += s.mmr - before
            self._request_e2(s)

    def _request_e2(self, s):
        # Rank02_SumScore permits one unused request. The debit and restored
        # EBA use are deferred until OnInsertActionStart, not the MMR gain.
        if (self.e >= 2 and self.in_godmode and not self.e2_pending
                and self.chain is None and s.e2_bank >= self.rank(2)):
            self.e2_pending = True
            s.inserts.enqueue(("e2", self.i, -1))

    def on_cb_gain(self, s, amount):
        if s.ascend:
            self.gain_mmr(s, math.floor(amount * self.ascension[1] + 1e-9))

    def _extend(self, s):
        # Remodifier selects positive, timed buffs attached to SW. Buffs
        # clocked on a different character or a field are deliberately skipped.
        timers = [s.respen, s.aha_cd_turns]
        for elation, cd, _ in s.dream_clocks.values():
            timers.extend((elation, cd))
        recipient_clocks = {
            "1202": ("ult_turns", "e1_turns"), "1224": ("buffs",),
            "1508": ("buff_turns",), "1407": ("roar",), "1409": ("speed_up",),
            "1415": ("generic",),
        }
        for k in s.listeners:
            # _Support and Summer use (name, recipient) keys.
            for key in getattr(k, "timers", ()):
                if key[1] == self.i and k.timers[key] > 0:
                    k.timers[key] += 1
            for attr in recipient_clocks.get(k.cid, ()):
                timers.append(getattr(k, attr))
            if k.cid == "1202" and k.bene == self.i and k.bene_turns > 0:
                k.bene_turns += 1
        for timer in timers:
            if timer[self.i] > 0:
                timer[self.i] += 1
        for layer in s.cb_layers[self.i]:
            layer[1] += 1

    def crit(self, s, cr, cd):
        used = min(s.mmr, max(0, math.ceil((1. - cr) / self.crit_rate - 1e-9)))
        cd += self.crit_damage * (s.mmr - used) + (self.ascension[2] if s.ascend else 0.)
        return min(1., cr + self.crit_rate * used), cd

    def elation_bonus(self, s):
        speed = s.spd[self.i]
        if speed < self.trace(101):
            return 0.
        excess = min(self.trace(101, 4), speed - self.trace(101))
        return self.trace(101, 1) + math.floor(excess / self.trace(101, 2)) * self.trace(101, 3)

    def event(self, s, event, **kw):
        super().event(s, event, **kw)
        if event == "sp" and self.in_godmode and kw["delta"] < 0 and s.cb(self.i) > 0:
            for _ in range(int(-kw["delta"])):
                rate = s.box_rate
                proc = rate >= 1. or s.rng.random() < rate
                if proc:
                    self.follow(s, "sw_box")
                    s.box_rate *= self.p(3, 3)
                if s.record:
                    s._log(f"[RNG] SW999 loot box at {rate:.3%} -> {'queued' if proc else 'miss'}")
        elif event == "hit" and self.sword_total is not None and not kw.get("is_true"):
            self.sword_total += kw["damage"]
        elif event == "turn_start":
            if not kw["extra"]:
                self.extended = False
            if kw["actor"] == self.i:
                self.resuming = kw["kind"] == "sw_chain"
                if kw["kind"] == "e2" and self.e2_pending:
                    self.e2_pending = False
                    s.e2_bank -= self.rank(2)
                    s.e2_given += 1
                    s.god += 1
        elif event == "after_action" and self.in_godmode:
            self._request_e2(s)
        elif event == "after_action" and s.ascend:
            self.cap(s)

    def ult(self, s, arg):
        s.ruinous_sw_ready = False
        # 150603 spends the 60-point bar. Skill03_Phase02 restores the
        # overflow, not the original total. The cone procs before Godmode.
        s.mmr = max(0, s.mmr - self.p(3))
        u = s.units[self.i]
        if u.cone_name == "Welcome to the Cosmic City" and s.city_ready:
            s.city_ready = False
            s.gain_punchline(_cone(u)[2])
        self.in_godmode = True
        s.god = self.p(4, 4)
        s.box_rate = 1.
        if self.e >= 2:
            self._extend(s)
            s.e2_bank, s.e2_given = s.mmr, 0
        self.gain_mmr(s, self.trace(103))
        s._adv_gauge(self.i, 10000.)

    def _basic_used(self, s):
        if not s.city_ready:
            s.city_basics += 1
            if s.city_basics >= _cone(s.units[self.i])[3]:
                s.city_ready, s.city_basics = True, 0

    def actions(self, s):
        if self.in_godmode:
            return [("eba", self.i, -1)]
        targets = s._enemy_target_options()
        out = [("skill", self.i, -1)] if s.sp else []
        out.extend(("basic", self.i, t) for t in (targets if s.all_targets else targets[:2]))
        return out

    def act(self, s, kind, arg):
        if kind == "eba" and self.in_godmode:
            self._enhanced(s)
            return
        if self.in_godmode or kind not in ("basic", "skill"):
            raise ValueError(f"Illegal SW999 action {kind}")
        skill = kind == "skill"
        if skill:
            self.sp(s, -1)
            s.gain_punchline(self.p(2, 1))
            targets = s.live_targets()
        else:
            self.sp(s, 1)
            if s.lc_effs[self.i].basic_aa_self:
                s._adv_gauge(self.i, 10000 * s.lc_effs[self.i].basic_aa_self)
            targets = [s._resolve_enemy_target(arg)]
        for target in targets:
            self.hit(s, target, self.p(2 if skill else 1), kind, tough=10)
        cb = s.cb(self.i)
        if cb:
            for target in targets:
                s._deal_hit(self.i, target, self.p(4, 2), kind="elation", points=cb,
                            tag=kind, include_limbo=True)
        self.finish(s, targets, kind, spent=skill, elation=cb > 0)
        if not skill:
            self._basic_used(s)

    def elation(self, s, points, *, merry=0.):
        gains = sum(self.trace(102, k + 2) for k in range(2) if points >= self.trace(102, k))
        if not self.in_godmode:
            self.gain_mmr(s, self.p(20) + gains)
            return
        live = s.live_targets()
        hit = []
        # E4 modifies AttackData, not actual Punchline, CB or B2 thresholds.
        used = points * (1 + self.rank(4)) if self.e >= 4 else points
        if live:
            for _ in range(self.p(21, 1)):
                t = s._bounce_target("SW999 Elation", live)
                self._skill_hit(s, t, self.p(21), used, 10, merry, limbo=True)
                if t not in hit:
                    hit.append(t)
        self.finish(s, hit, "elation")
        self.gain_mmr(s, gains)
        s.box_rate = 1.

    def resolve(self, s, key, arg):
        if key == "sw_exit":
            if not s.god and not self.e2_pending and self.chain is None:
                self.in_godmode = False
                s.mmr = math.floor(self.rank(1) * s.mmr + 1e-9) if self.e >= 1 else 0
                s.e2_bank = s.e2_given = 0
                s._log(f"[END] SW999 Godmode ended ({s.mmr} Hidden MMR)")
        elif key == "sw_bean":
            self._box(s, technique=True)
        elif key == "sw_box":
            if self.in_godmode:
                self._box(s)
        else:
            raise ValueError(key)

    def weights(self, s):
        weights = s.item_weights.copy()
        weights[1] *= 10. if s.sp <= 1 else (.001 if s.sp >= s.sp_cap else (.1 if s.sp >= 4 else 1.))
        weights[2] *= 10. if s.mmr < self.p(8, 5) else (
            .001 if s.mmr >= self.cap(s) else (.1 if s.mmr >= 2 * self.p(8, 5) else 1.))
        return weights

    def _roll_item(self, s):
        weights = self.weights(s)
        roll = s.rng.random() * sum(weights)
        item = 0 if roll < weights[0] else (1 if roll < sum(weights[:2]) else 2)
        s.item_weights = [1., 1., 1.]
        s.item_weights[item] = .01 * weights[item]
        return item

    def _shot(self, s, target, coef, tough, *, box=False, technique=False, enhanced=True):
        points = self.p(7) if technique else s.cb(self.i)
        is_elation = box or points > 0
        original = 1.
        merry = 0.
        if enhanced:
            original += min(self.p(8, 6), s.mmr // self.p(8, 5)) * self.p(8, 7)
            if self.e >= 6:
                merry = self.rank(6, 1)
        s._deal_hit(self.i, target, coef, kind="elation" if is_elation else "ordinary",
                    points=points, original=original, merry=merry, tough_dmg=tough,
                    tag="basic" if enhanced else "elation")

    def _box(self, s, *, embedded=False, technique=False):
        targets = s.live_targets()
        if not targets:
            return
        item = 2 if technique else self._roll_item(s)
        if item == 2:
            s.gain_punchline(self.p(3, 5))
        elif item == 1:
            self.sp(s, self.p(3, 6))
        else:
            self.sword_total = 0.
        if s.record:
            source = "99 CB technique" if technique else "embedded" if embedded else "SP"
            reward = ("Big Flipping Sword", "Kaboom Eggsplosion", "Funky Munch Bean")[item]
            s._log(f"[PROC] SW999 Top Loot Box ({source}) -> {reward}")
        for t in targets:
            self._shot(s, t, self.p(3, 2) / len(targets), 10 / len(targets),
                       box=True, technique=technique, enhanced=embedded)
        if item == 0:
            damage = self.sword_total * self.p(3, 4)
            self.sword_total = None
            remaining = s.live_targets()
            if damage > 0 and remaining:
                t = max(remaining, key=lambda x: s.boss_hp if x == "boss" else x.hp)
                s._apply_dmg(t, damage, killer=self.i)
                if s.record:
                    s.hit_log.append((self.i, "King" if t == "boss" else t.elem, "true",
                                      self.p(3, 4), False, damage, s.boss_tough))
        if not embedded:
            self.finish(s, targets, "elation")

    def _save_chain(self, s, shots, boxes):
        if s.phase > 1 and s.boss_hp <= 0:
            return
        self.chain = (shots, boxes)
        if not self.extended:
            self._extend(s)
            self.extended = True
        self.extra(s, self.i, "sw_chain")
        s._log(f"[QUEUE] SW999 resumes with {shots} shots, {boxes} boxes and the final hit")

    def _enhanced(self, s):
        targets = s.live_targets()
        if self.resuming and self.chain is not None:
            shots, boxes = self.chain
            self.chain = None
            self.resuming = False
        else:
            shots, boxes = self.p(8, 2), self.p(8, 4)
        # Skill11_Phase02 recalculates the batch size on resumption.
        batch = math.ceil(shots / boxes) if boxes else 0
        while boxes:
            for _ in range(min(shots, batch)):
                lv = s.live_targets()
                if not lv:
                    break
                target = s._random_target("SW999 bounce", lv)
                self._shot(s, target, self.p(8) / self.p(8, 2), 10 / self.p(8, 2))
                shots -= 1
            if not s.live_targets():
                break
            boxes -= 1
            self._box(s, embedded=True)
            if not s.live_targets():
                break
        lv = s.live_targets()
        if not lv:
            self.finish(s, targets, "basic", elation=s.cb(self.i) > 0 or boxes < self.p(8, 4))
            self._save_chain(s, shots, boxes)
            return
        for t in lv:
            self._shot(s, t, self.p(8, 3) / len(lv), 10 / len(lv))
        self.finish(s, targets, "basic", elation=True)
        self._basic_used(s)
        s.god -= 1
        self._request_e2(s)
        if s.god == 0 and not self.e2_pending and self.chain is None:
            self.follow(s, "sw_exit")


KITS = {"1501": Sparxie, "1506": SilverWolf999}
