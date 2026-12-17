"""Event-driven model for explicitly profiled teams and stage clocks."""

from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction as F
from itertools import product
from math import inf
from typing import NamedTuple

import damage
import stages
from planner import Limit, Unsupported, solve
from profiles import need, prepare

EPS = 1e-9


class Unit(NamedTuple):
    hp: float
    gauge: float
    energy: float
    buffs: tuple = ()  # source key, remaining natural turns, flat speed, damage multiplier


@dataclass(frozen=True, slots=True)
class State:
    av: float
    phase: int
    enemy: tuple
    timers: tuple
    party: tuple
    sp: int
    active: int = -1
    extras: tuple = ()
    bonus: bool = False


class Choice(NamedTuple):
    actor: int
    key: str
    target: int
    label: str

    def __str__(self):
        return self.label


def tick(u):
    return u._replace(buffs=tuple((k, n - 1, v, m) for k, n, v, m in u.buffs if n > 1))


def gauge(x):
    return 0.0 if x < EPS else x


def modify(t, i, x):
    return t[:i] + (x,) + t[i + 1 :]


class Battle:
    def __init__(self, team, stage):
        stages.validate(stage)
        if stage.get("unsupported"):
            raise Unsupported(" | ".join(stage["unsupported"]))
        self.u = prepare(team)
        self.team, self.stage = team, stage
        self.names = [u["name"] for u in self.u]
        self.deadline = stage["deadline"]
        self.phases = stage["phases"]
        self.clocks = [stages.events(p) for p in self.phases]
        for group in self.clocks:
            for _, _, m in group:
                need(m.get("lock", 0) < len(self.u), "Locked target index outside party")

    def enter(self, s, k):
        if k == len(self.phases):
            return replace(s, phase=k, timers=(), enemy=())
        ph = self.phases[k]
        return replace(
            s,
            phase=k,
            enemy=(ph["hp"], *ph.get("adds", [])),
            timers=tuple(t + s.av for t, _, _ in self.clocks[k]),
        )

    def initial(self):
        party = tuple(
            Unit(u["hp"], 10000 * (1 - u.get("advance", 0)), u.get("energy", 0)) for u in self.u
        )
        return self.enter(State(0, 0, (), (), party, self.team.get("sp", 3)), 0)

    def terminal(self, s):
        if s.phase == len(self.phases):
            return True
        if self.team.get("opening_only", False) and s.active >= 0:
            return False
        if s.av >= self.deadline or not any(u.hp > 0 for u in s.party):
            return False
        return None

    def speed(self, i, u):
        return self.u[i]["speed"] + sum(v for _, _, v, _ in u.buffs)

    def witness_order(self, s):
        """Visit favorable but legal outcomes first when only looking for a witness."""
        return (
            -s.phase,
            sum(s.enemy),
            -sum(u.hp for u in s.party),
            sum(u.gauge for u in s.party),
            -sum(u.energy for u in s.party),
        )

    def describe(self, s):
        def r(x):
            return round(x, 7)

        return {
            "av": r(s.av),
            "phase": s.phase + 1 if s.enemy else "cleared",
            "enemy_hp": list(map(r, s.enemy)),
            "sp": s.sp,
            "extra": s.bonus,
            "active": None if s.active < 0 else self.names[s.active],
            "queued": [self.names[i] for i in s.extras],
            "timers": [None if t == inf else r(t) for t in s.timers],
            "party": {
                self.names[i]: dict(
                    hp=r(u.hp),
                    energy=r(u.energy),
                    speed=r(self.speed(i, u)),
                    gauge=r(u.gauge),
                    buffs=u.buffs,
                )
                for i, u in enumerate(s.party)
            },
        }

    def choices(self, s):
        for i, profile in enumerate(self.u):
            if s.party[i].hp <= 0:
                continue
            for key, a in profile["actions"].items():
                ult = a["kind"] == "ult"
                if ult:
                    if s.bonus or s.party[i].energy + EPS < a.get("cost", profile["max_energy"]):
                        continue
                elif s.active != i:
                    continue
                if s.sp + a.get("sp", 0) < 0:
                    continue
                target = a.get("target", "self")
                if target in ("ally", "other"):
                    targets = [
                        (j, " -> " + self.names[j])
                        for j, u in enumerate(s.party)
                        if u.hp > 0 and (target != "other" or j != i)
                    ]
                elif target in ("boss", "enemy"):
                    targets = [
                        (j, " -> " + (f"add {j}" if j else "boss"))
                        for j, h in enumerate(s.enemy)
                        if h > 0 and (j == 0 or target == "enemy")
                    ]
                else:
                    targets = [(i, "")]
                for j, suffix in targets:
                    tag = " [extra]" if s.bonus else ""
                    yield Choice(i, key, j, f"{self.names[i]} | {key}{suffix}{tag}")
        if s.active < 0:
            yield Choice(-1, "", -1, "Wait for next event")

    def charge(self, u, i, base=0, fixed=0):
        p = self.u[i]
        val = u.energy + base * p.get("err", 1) + fixed
        return u._replace(energy=min(p.get("max_energy", 0), val))

    def next_event(self, s):
        if s.extras:
            i = s.extras[0]
            yield (
                1,
                "Extra turn | " + self.names[i],
                replace(s, extras=s.extras[1:], active=i, bonus=True),
            )
            return
        times = [s.av + u.gauge / self.speed(i, u) if u.hp else inf for i, u in enumerate(s.party)]
        when = min(*times, *s.timers, self.deadline)
        if when >= self.deadline:
            yield 1, "Deadline", replace(s, av=self.deadline)
            return
        party = tuple(
            u._replace(gauge=gauge(u.gauge - (when - s.av) * self.speed(i, u)))
            for i, u in enumerate(s.party)
        )
        s = replace(s, av=when, party=party)
        if when in s.timers:
            e = s.timers.index(when)
            _, interval, m = self.clocks[s.phase][e]
            timers = modify(s.timers, e, when + interval if interval else inf)
            yield from self.enemy_move(replace(s, timers=timers), m)
        else:
            i = times.index(when)
            yield 1, "Turn | " + self.names[i], replace(s, active=i)

    def enemy_move(self, s, m):
        live = [i for i, u in enumerate(s.party) if u.hp]
        if m["target"] == "none":
            yield 1, m["name"], s
            return
        if m["target"] == "aoe":
            groups = [(F(1), live, "")]
        else:
            candidates = [m["lock"]] if m.get("lock") in live else live
            weight = {i: F(str(self.u[i]["taunt"])) for i in candidates}
            groups = [
                (
                    weight[i] / sum(weight.values()),
                    [j for j in live if i == j or (m["target"] == "blast" and abs(i - j) == 1)],
                    " -> " + self.names[i],
                )
                for i in candidates
            ]
        for p, group, label in groups:
            count = len(m["delay"]) ** len(group)
            if count > 20000:
                raise Limit("delay outcome budget")
            for ds in product(m["delay"], repeat=len(group)):
                party = list(s.party)
                hit = []
                for i, d in zip(group, ds):
                    u = party[i]
                    party[i] = self.charge(
                        u._replace(hp=max(0, u.hp - m["damage"]), gauge=u.gauge + 10000 * d),
                        i,
                        m["hit_energy"],
                    )
                    hit.append(f"{self.names[i]} +{d:.2%}")
                yield (
                    p / count,
                    m["name"] + label + " (" + ", ".join(hit) + ")",
                    replace(s, party=tuple(party)),
                )

    def strike(self, s, i, a, j):
        ph = self.phases[s.phase]
        unit = self.u[i]
        d = a["damage"]
        crit = a.get("crit_rate", unit.get("crit_rate", 0))
        cd = a.get("crit_dmg", unit.get("crit_dmg", 0))
        if isinstance(d, dict):
            args = dict(d)
            base = unit[args.pop("stat")] if "stat" in args else args.pop("base")
            base *= args.pop("factor", 1.0)
            for k in ("enemy_level", "resistance", "broken", "reduction", "vulnerability"):
                if k in ph:
                    args[k] = ph[k]
            if args.get("kind") == "true":
                crit = 0
            amount = damage.hit_damage(base, attacker_level=unit.get("level", 80), **args)
        else:
            amount = d
        if not isinstance(d, dict) or d.get("kind") != "true":
            for _, _, _, m in s.party[i].buffs:
                amount *= m
        target = a["target"]
        if target == "aoe":
            groups = [(n,) for n, h in enumerate(s.enemy) if h > 0]
        elif target == "bounce":
            groups = [tuple(range(len(s.enemy)))]
        else:
            groups = [(j,)]
        pools = []
        size = 1
        for indices in groups:
            hp = tuple(s.enemy[x] for x in indices)
            try:
                dist = damage.bounce_distribution(
                    hp,
                    a.get("hits", 1),
                    amount,
                    crit,
                    cd,
                    kill_energy=ph.get("kill_energy", 0),
                    err=unit.get("err", 1),
                    source=unit["name"],
                    max_states=20000,
                )
            except damage.StateLimitExceeded as e:
                raise Limit("damage outcome budget") from e
            size *= len(dist)
            if size > 20000 or any(w <= 0 for w in dist.values()):
                raise Limit("damage branch budget or loss of numeric precision")
            pools.append(tuple(dist.items()))
        for rolls in product(*pools):
            enemy = list(s.enemy)
            p = F(1)
            gain = 0
            for indices, (res, w) in zip(groups, rolls):
                p *= F(str(w))
                gain += res.energy
                for k, h in zip(indices, res.hp):
                    enemy[k] = h
            t = replace(
                s,
                enemy=tuple(enemy),
                party=modify(s.party, i, self.charge(s.party[i], i, fixed=gain)),
            )
            label = f"{sum(s.enemy) - sum(enemy):.4f} HP removed"
            if enemy[0] == 0 and (ph.get("objective", "boss") == "boss" or not any(enemy)):
                t = self.enter(t, s.phase + 1)
                label += " | phase cleared"
            yield p, label, t

    def branches(self, s, choice):
        i, key, j, _ = choice
        if i < 0:
            yield from self.next_event(s)
            return
        a = self.u[i]["actions"][key]
        ult = a["kind"] == "ult"
        actor = s.party[i]
        if ult:
            actor = actor._replace(
                energy=max(0, actor.energy - a.get("cost", self.u[i]["max_energy"]))
            )
        elif not s.bonus:
            actor = actor._replace(gauge=10000.0)
        actor = self.charge(actor, i, a.get("energy", 0), a.get("fixed", 0))
        t = replace(
            s,
            party=modify(s.party, i, actor),
            sp=min(self.team.get("max_sp", 5), s.sp + a.get("sp", 0)),
            active=s.active if ult else -1,
            bonus=False,
        )
        # Damage consumes the old buffs. End-of-action effects are applied afterwards.
        outcomes = self.strike(t, i, a, j) if "damage" in a else [(1, "", t)]
        for p, obs, t in outcomes:
            party = list(t.party)
            if not ult and not s.bonus:
                party[i] = tick(party[i])
            allies = [n for n, u in enumerate(party) if u.hp]
            targets = allies if a.get("target") == "all" else [j if "damage" not in a else i]
            extras = list(t.extras)
            for n in allies:
                u = party[n]
                if n in targets:
                    u = self.charge(u, n, fixed=a.get("gift", 0))
                    g = min(10000, u.gauge) if a.get("remove_delay") else u.gauge
                    u = u._replace(
                        gauge=gauge(g - 10000 * a.get("advance", 0)),
                        hp=min(self.u[n]["hp"], u.hp + a.get("heal", 0)),
                    )
                    if a.get("extra"):
                        extras.append(n)
                    if "buff" in a:
                        b = a["buff"]
                        buffs = tuple(x for x in u.buffs if x[0] != (i, key))
                        u = u._replace(
                            buffs=buffs
                            + (((i, key), b["turns"], b.get("speed", 0), b.get("multiplier", 1)),)
                        )
                elif n != i:
                    u = u._replace(gauge=gauge(u.gauge - 10000 * a.get("other_advance", 0)))
                party[n] = u
            yield p, obs, replace(t, party=tuple(party), extras=tuple(extras))


def run(team, stage, **kwargs):
    try:
        return solve(Battle(team, stage), **kwargs)
    except (Unsupported, KeyError, ValueError, TypeError, OverflowError) as e:
        return {"status": "UNSUPPORTED", "reason": str(e)}
