"""Offline Star Rail hit formulas and probability kernels. See DAMAGE.md for scope."""

from __future__ import annotations

from dataclasses import dataclass
from math import fsum, isfinite
from random import Random
from typing import Sequence

ELATION_80 = 7535.107


def _number(name, value, low=None, high=None):
    value = float(value)
    if (
        not isfinite(value)
        or (low is not None and value < low)
        or (high is not None and value > high)
    ):
        raise ValueError(f"Invalid {name}: {value}")
    return value


def _count(name, value, minimum=0):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def hit_damage(
    base: float,
    *,
    kind="ordinary",
    attacker_level=80,
    enemy_level=100,
    dmg_bonus=0.0,
    crit=False,
    crit_dmg=0.0,
    def_shred=0.0,
    def_ignore=0.0,
    resistance=0.0,
    res_pen=0.0,
    vulnerability=0.0,
    broken=False,
    reduction=0.0,
    elation=0.0,
    punchline=0.0,
    merrymake=0.0,
    original=1.0,
    weaken=0.0,
    elation_base=None,
) -> float:
    """An unrounded hit. Ratios are fractions. See DAMAGE.md for the three base units.

    Pass the effective enemy vulnerability and resistance for the hit's element.
    Use punchline for either current Instant points or applicable Certified Banger.
    """
    base = _number("base", base, 0)
    if kind == "true":
        return base
    if kind not in ("ordinary", "elation"):
        raise ValueError("kind must be ordinary, elation or true")
    a = 200 + 10 * _number("attacker_level", attacker_level, 1)
    d = 200 + 10 * _number("enemy_level", enemy_level, 1)
    defense = d * max(
        0.0, 1.0 - (_number("def_shred", def_shred) + _number("def_ignore", def_ignore, 0))
    )
    net_res = _number("resistance", resistance) - _number("res_pen", res_pen)
    mult = (a / (a + defense)) * (1 - min(0.9, max(-1.0, net_res)))
    mult *= 1 + _number("vulnerability", vulnerability, -1)
    mult *= (1 - _number("reduction", reduction, 0, 1)) * (1.0 if broken else 0.9)
    mult *= _number("original", original, 0)
    if crit:
        mult *= 1 + _number("crit_dmg", crit_dmg, 0)
    if kind == "ordinary":
        mult *= 1 + _number("dmg_bonus", dmg_bonus, -1)
        mult *= 1 - _number("weaken", weaken, 0, 1)
    else:
        if elation_base is None:
            if attacker_level != 80:
                raise ValueError("Supply elation_base for levels other than 80")
            elation_base = ELATION_80
        points = _number("punchline", punchline, 0)
        mult *= _number("elation_base", elation_base, 0)
        mult *= (1 + _number("elation", elation, -1)) * (1 + 5 * points / (points + 240))
        mult *= 1 + _number("merrymake", merrymake, -1)
    return _number("final damage", base * mult, 0)


class StateLimitExceeded(RuntimeError):
    """The exact calculation would exceed the caller's state budget."""


@dataclass(frozen=True, slots=True)
class Outcome:
    hp: tuple[float, ...]
    kills: tuple[int, ...]
    energy: float
    source: str
    unused_hits: int | None = None


def _vector(name, arg, n, default):
    if arg is None:
        arg = default
    if isinstance(arg, (int, float)):
        arg = (arg,) * n
    result = tuple(_number(name, v, 0) for v in arg)
    if len(result) != n:
        raise ValueError(f"{name} must contain one value per target")
    return result


def _binomial(n, p):
    """Compute relative masses outwards from a mode to avoid huge binomial factors."""
    if p == 0 or n == 0:
        yield 0, 1.0
        return
    if p == 1:
        yield n, 1.0
        return
    mode = min(n, int((n + 1) * p))
    mass = [0.0] * (n + 1)
    mass[mode] = 1.0
    for k in range(mode, 0, -1):
        mass[k - 1] = mass[k] * k * (1 - p) / ((n - k + 1) * p)
    for k in range(mode, n):
        mass[k + 1] = mass[k] * (n - k) * p / ((k + 1) * (1 - p))
    total = fsum(mass)
    for k, value in enumerate(mass):
        if value / total == 0:
            raise StateLimitExceeded("Nonzero binomial tail below floating-point range")
        yield k, value / total


def _resolve(
    hp,
    hits,
    noncrit,
    crit_rate,
    crit_dmg,
    weights,
    kill_energy,
    source,
    err,
    max_states,
    keep_unused,
    rng,
):
    hp = tuple(_number("hp", value, 0) for value in hp)
    n = len(hp)
    if not n:
        raise ValueError("hp must contain at least one target")
    _count("hits", hits)
    _count("max_states", max_states, 1)
    rate = _number("crit_rate", crit_rate, 0, 1)
    cd = _number("crit_dmg", crit_dmg, 0)
    if cd == 0:
        rate = 0.0
    err = _number("err", err, 0)
    if noncrit is None:
        raise ValueError("noncrit must be provided")
    regular = _vector("noncrit", noncrit, n, 0.0)
    strong = tuple(_number("critical hit", x * (1 + cd), 0) for x in regular)
    weights = _vector("weights", weights, n, 1.0)
    reward = _vector("kill_energy", kill_energy, n, 0.0)
    active = tuple(i for i in range(n) if hp[i] > 0 and weights[i] > 0)
    if not active and any(hp) and hits:
        raise ValueError("At least one living target must have positive weight")

    def outcome(remaining, left):
        killed = tuple(i for i in active if remaining[i] == 0)
        energy = err * fsum(reward[i] for i in killed)
        return Outcome(tuple(remaining), killed, energy, source, left if keep_unused else None)

    def guard(size):
        if size > max_states:
            raise StateLimitExceeded(
                f"More than {max_states} states. Split at a decision "
                "point, raise max_states or sample explicitly."
            )

    if not active or not hits:
        return {outcome(hp, hits): 1.0}
    result = {}
    # Single live target, no phase carry. After a kill all extra crit rolls
    # integrate to one. Computing them together is valid for this terminal HP.
    if len(active) == 1 and not keep_unused and rng is None:
        i = active[0]
        if hits * regular[i] >= hp[i]:
            remaining = list(hp)
            remaining[i] = 0.0
            return {outcome(remaining, 0): 1.0}
        if regular[i] == 0:
            return {outcome(hp, 0): 1.0}
        if 0 < rate < 1:
            guard(hits + 1)
        for k, probability in _binomial(hits, rate):
            remaining = list(hp)
            remaining[i] = max(0.0, hp[i] - ((hits - k) * regular[i] + k * strong[i]))
            end = outcome(remaining, 0)
            result[end] = result.get(end, 0.0) + probability
        return result

    # Integer hit counts merge histories without rounding HP into buckets.
    # None is absorbing for a dead or excluded target.
    initial = tuple((0, 0) if i in active else None for i in range(n))
    states = {initial: 1.0}

    def remaining_at(i, counts):
        return hp[i] - (counts[0] * regular[i] + counts[1] * strong[i])

    def finish(state, probability, left):
        rem = list(hp)
        for i in active:
            rem[i] = remaining_at(i, state[i]) if state[i] is not None else 0.0
        end = outcome(rem, left)
        result[end] = result.get(end, 0.0) + probability

    for turn in range(hits):
        new = {}
        for state, probability in states.items():
            alive = [i for i in active if state[i] is not None]
            last_target = len(alive) == 1
            total = fsum(weights[i] for i in alive)
            if rng is not None:
                alive = rng.choices(alive, weights=[weights[i] for i in alive], k=1)
            for i in alive:
                p = probability * (weights[i] / total if rng is None else 1.0)
                rolls = (
                    ((0, 1 - rate), (1, rate))
                    if rng is None
                    else ((int(rng.random() < rate), 1.0),)
                )
                for critical, chance in rolls:
                    if not chance:
                        continue
                    a, b = state[i]
                    counts = a + 1 - critical, b + critical
                    dead = remaining_at(i, counts) <= 0
                    nxt = state[:i] + (None if dead else counts,) + state[i + 1 :]
                    mass = p * chance
                    if not mass:
                        raise StateLimitExceeded("Nonzero bounce branch below floating-point range")
                    if (dead and last_target) or turn + 1 == hits:
                        finish(nxt, mass, hits - turn - 1)
                    else:
                        new[nxt] = new.get(nxt, 0.0) + mass
                    guard(len(new) + len(result))
        states = new
        if not states:
            break
    return result


def bounce_distribution(
    hp: Sequence[float],
    hits: int,
    noncrit: float | Sequence[float],
    crit_rate: float,
    crit_dmg: float,
    *,
    weights=None,
    kill_energy=None,
    source="attacker",
    err=1.0,
    max_states=50000,
    keep_unused=False,
) -> dict[Outcome, float]:
    """Exact finite branches up to floating-point precision, or StateLimitExceeded.

    Targets are chosen anew among living, positive-weight targets on every hit.
    Energy goes to source once per newly defeated target, with no energy cap.
    Set keep_unused to preserve the number of bounces left after a full wipe.
    """
    return _resolve(
        hp,
        hits,
        noncrit,
        crit_rate,
        crit_dmg,
        weights,
        kill_energy,
        source,
        err,
        max_states,
        keep_unused,
        None,
    )


def sample_bounces(
    hp,
    hits,
    noncrit,
    crit_rate,
    crit_dmg,
    *,
    rng: Random,
    weights=None,
    kill_energy=None,
    source="attacker",
    err=1.0,
    keep_unused=False,
) -> Outcome:
    """Sample one path under the same law. Caller supplies the seeded generator."""
    if rng is None:
        raise ValueError("Supply a random.Random instance")
    outcomes = _resolve(
        hp,
        hits,
        noncrit,
        crit_rate,
        crit_dmg,
        weights,
        kill_energy,
        source,
        err,
        1,
        keep_unused,
        rng,
    )
    return next(iter(outcomes))


def box_procs(spends: int, *, previous_successes=0) -> dict[int, float]:
    """Additional SP-triggered boxes with no proc reset during these spends."""
    _count("spends", spends)
    _count("previous_successes", previous_successes)
    pmf = {0: 1.0}
    for _ in range(spends):
        new = {}
        for k, mass in pmf.items():
            p = 0.2 ** (previous_successes + k)
            if p < 1:
                new[k] = new.get(k, 0.0) + mass * (1 - p)
            if mass * p:
                new[k + 1] = new.get(k + 1, 0.0) + mass * p
        pmf = new
    return pmf


def hos_final_check(swords=2, *, bounce=30344.0, refill_remaining=0.04):
    """Rebuild HoS's last SW999 EBA from one filmed bounce under frozen multipliers.

    The two HUD readings estimate a local damage target, not total stage HP.
    Only the bounce calibrates the prediction. See DAMAGE.md for assumptions.
    """
    if _count("swords", swords) > 3:
        raise ValueError("A single enhanced basic has at most three built-in boxes")
    bounce = _number("bounce", bounce, 0.0)
    remaining = _number("refill_remaining", refill_remaining, 0.0, 1.0)
    factor = bounce / (0.024 * ELATION_80)

    def elation_hit(coefficient):
        return hit_damage(coefficient, kind="elation", original=factor, def_ignore=1.0, broken=True)

    box = elation_hit(0.90)
    sword_bonus = hit_damage(0.20 * box, kind="true")
    before = 100 * elation_hit(0.024) + 3 * box + swords * sword_bonus
    finish = elation_hit(1.0)
    total = before + finish
    observed_before, observed = 6903269, 8167604
    scale = (observed_before - 1031637) / 0.44
    required = observed_before + remaining * scale
    return dict(
        swords=swords,
        bounce=bounce,
        box=box,
        sword_bonus=sword_bonus,
        before_finisher=before,
        finisher=finish,
        total=total,
        observed_before=observed_before,
        observed=observed,
        error=total - observed,
        required=required,
        margin=total - required,
        clears=total >= required,
    )
